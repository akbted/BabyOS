import logging
from collections import deque
from queue import Empty, Queue
from typing import Protocol
from wave import open as open_wave

import numpy as np


class MicSource(Protocol):
    def read(self) -> np.ndarray | None: ...

    def close(self) -> None: ...


class SoundDeviceMic:
    def __init__(self, device: int, sample_rate: int, block_ms: int) -> None:
        import sounddevice as sd

        self._logger = logging.getLogger("babyos.audio")
        self._queue: Queue[np.ndarray] = Queue(maxsize=8)
        block_size = max(1, int(sample_rate * block_ms / 1000))

        def callback(indata: np.ndarray, _frames: int, _time: object, status: object) -> None:
            if status:
                self._logger.warning("audio status: %s", status)
            block = np.asarray(indata, dtype=np.int16).reshape(-1)
            if self._queue.full():
                self._queue.get_nowait()
            self._queue.put_nowait(block.copy())

        self._stream = sd.InputStream(
            device=None if device < 0 else device,
            samplerate=sample_rate,
            channels=1,
            dtype="int16",
            blocksize=block_size,
            callback=callback,
        )
        self._stream.start()

    def read(self) -> np.ndarray | None:
        try:
            return self._queue.get(timeout=1.0)
        except Empty:
            return None

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


class FileMic:
    def __init__(self, path: str, sample_rate: int, block_ms: int) -> None:
        self._sample_rate = sample_rate
        self._block_samples = max(1, int(sample_rate * block_ms / 1000))
        self._blocks: deque[np.ndarray] = deque()
        with open_wave(path, "rb") as wav:
            if wav.getsampwidth() != 2:
                raise ValueError("WAV must be 16-bit PCM")
            source_rate = wav.getframerate()
            channels = wav.getnchannels()
            raw = wav.readframes(wav.getnframes())
        samples = np.frombuffer(raw, dtype="<i2").astype(np.int16)
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1).astype(np.int16)
        if source_rate != sample_rate:
            count = round(len(samples) * sample_rate / source_rate)
            positions = np.linspace(0, len(samples) - 1, count)
            samples = np.interp(positions, np.arange(len(samples)), samples).astype(np.int16)
        for start in range(0, len(samples), self._block_samples):
            block = samples[start : start + self._block_samples]
            if len(block) == self._block_samples:
                self._blocks.append(block)

    def read(self) -> np.ndarray | None:
        if not self._blocks:
            return None
        return self._blocks.popleft()

    def close(self) -> None:
        self._blocks.clear()


class AudioRingBuffer:
    def __init__(self, max_seconds: float, sample_rate: int) -> None:
        self._max_samples = int(max_seconds * sample_rate)
        self._chunks: deque[np.ndarray] = deque()
        self._size = 0

    def push(self, samples: np.ndarray) -> None:
        chunk = np.asarray(samples, dtype=np.int16).reshape(-1)
        self._chunks.append(chunk)
        self._size += len(chunk)
        while self._size > self._max_samples and self._chunks:
            self._size -= len(self._chunks.popleft())

    def snapshot(self, seconds: float, sample_rate: int) -> np.ndarray:
        needed = int(seconds * sample_rate)
        collected: list[np.ndarray] = []
        total = 0
        for chunk in reversed(self._chunks):
            collected.append(chunk)
            total += len(chunk)
            if total >= needed:
                break
        if not collected:
            return np.empty(0, dtype=np.int16)
        data = np.concatenate(list(reversed(collected)))
        return data[-needed:]
