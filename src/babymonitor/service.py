import logging
import threading
import time
from queue import Empty, Queue
from typing import Protocol

import numpy as np

from babymonitor.alerts import Notifier
from babymonitor.audio import AudioRingBuffer, MicSource
from babymonitor.awake import ActivityDetector
from babymonitor.cry import CryDetector
from babymonitor.events import Alert, Detection
from babymonitor.settings import Settings
from babymonitor.state import StateMachine
from babymonitor.storage import ClipWriter, EventStore
from babymonitor.vision import FrameSource


class RunnableService(Protocol):
    def run(self) -> None: ...

    def stop(self) -> None: ...


class MonitorService:
    def __init__(
        self,
        settings: Settings,
        logger: logging.Logger,
        mic: MicSource,
        cry: CryDetector,
        camera: FrameSource,
        activity: ActivityDetector,
        machine: StateMachine,
        notifier: Notifier,
        store: EventStore,
        clips: ClipWriter,
        ring: AudioRingBuffer,
    ) -> None:
        self._settings = settings
        self._logger = logger
        self._mic = mic
        self._cry = cry
        self._camera = camera
        self._activity = activity
        self._machine = machine
        self._notifier = notifier
        self._store = store
        self._clips = clips
        self._ring = ring
        self._events: Queue[Detection] = Queue(maxsize=64)
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._closed = False

    def _publish(self, detection: Detection) -> None:
        if self._events.full():
            try:
                self._events.get_nowait()
            except Empty:
                pass
        self._events.put_nowait(detection)

    def _audio_loop(self) -> None:
        last_report = time.monotonic()
        misses = 0
        while not self._stop.is_set():
            try:
                samples = self._mic.read()
                if samples is None:
                    misses += 1
                    if misses >= 3:
                        self._logger.info("audio source ended")
                        break
                    continue
                misses = 0
                self._ring.push(samples)
                score = self._cry.score(samples)
                if score is not None:
                    self._publish(Detection("cry", score))
                now = time.monotonic()
                if now - last_report >= 1.0:
                    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
                    self._logger.info("audio heartbeat rms=%.1f score=%s", rms, score)
                    last_report = now
            except Exception:
                self._logger.exception("audio worker failed")
                break

    def _video_loop(self) -> None:
        last_report = time.monotonic()
        misses = 0
        frames = 0
        while not self._stop.is_set():
            try:
                frame = self._camera.read()
                if frame is None:
                    misses += 1
                    if misses >= 3:
                        self._logger.info("video source ended")
                        break
                    continue
                misses = 0
                frames += 1
                score = self._activity.score(frame)
                self._publish(Detection("motion", score))
                now = time.monotonic()
                if now - last_report >= 1.0:
                    self._logger.info("video heartbeat fps=%d score=%s", frames, score)
                    frames = 0
                    last_report = now
            except Exception:
                self._logger.exception("video worker failed")
                break

    def run(self) -> None:
        self._threads = [
            threading.Thread(target=self._audio_loop, name="audio", daemon=True),
            threading.Thread(target=self._video_loop, name="video", daemon=True),
        ]
        for thread in self._threads:
            thread.start()
        try:
            while not self._stop.is_set():
                try:
                    detection = self._events.get(timeout=0.5)
                except Empty:
                    continue
                previous = self._machine.state
                alert = self._machine.update(detection)
                if self._machine.state != previous:
                    self._logger.info("state %s -> %s", previous.value, self._machine.state.value)
                    self._store.record("state", self._machine.state, note=previous.value)
                if alert is not None:
                    self._handle_alert(alert)
        finally:
            self.stop()

    def _handle_alert(self, alert: Alert) -> None:
        self._store.record_alert(alert)
        self._logger.info("alert kind=%s state=%s", alert.kind, alert.state.value)
        if alert.kind == "cry":
            clip = self._ring.snapshot(self._settings.clip_seconds, self._settings.sample_rate)
            self._clips.write(clip, self._settings.sample_rate, "cry")
        self._notifier.notify(alert)

    def stop(self) -> None:
        self._stop.set()
        if self._closed:
            return
        self._closed = True
        self._mic.close()
        self._camera.close()
        for thread in self._threads:
            thread.join(timeout=2.0)
        self._store.close()
        self._notifier.close()
