import argparse
import logging
from pathlib import Path

from babymonitor.alerts import NoopNotifier, NtfyNotifier
from babymonitor.audio import AudioRingBuffer, FileMic, MicSource, SoundDeviceMic
from babymonitor.awake import MotionDetector
from babymonitor.cry import MelPatchCryDetector
from babymonitor.events import State
from babymonitor.logging_setup import configure_logging
from babymonitor.service import MonitorService
from babymonitor.settings import Settings
from babymonitor.state import StateMachine
from babymonitor.storage import ClipWriter, EventStore
from babymonitor.vision import Cv2Camera, FileVideo, Picamera2Source


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Baby cry and awake monitor")
    parser.add_argument("--audio-file", type=Path, help="replay a 16 kHz WAV instead of the microphone")
    parser.add_argument("--video-file", type=Path, help="replay a video file instead of the camera")
    parser.add_argument("--camera", choices=("cv2", "picamera2"), default="cv2")
    parser.add_argument("--no-alerts", action="store_true", help="log alerts without sending ntfy")
    return parser


def build_service(settings: Settings, logger: logging.Logger, args: argparse.Namespace) -> MonitorService:
    mic: MicSource
    if args.audio_file:
        mic = FileMic(str(args.audio_file), settings.sample_rate, settings.audio_block_ms)
    else:
        mic = SoundDeviceMic(settings.audio_device, settings.sample_rate, settings.audio_block_ms)

    cry = MelPatchCryDetector(settings.cry_model_path, settings.cry_class_map_path, settings.sample_rate)

    if args.video_file:
        camera = FileVideo(str(args.video_file))
    elif args.camera == "picamera2":
        camera = Picamera2Source(settings.camera_width, settings.camera_height, settings.camera_fps)
    else:
        camera = Cv2Camera(
            settings.camera_index, settings.camera_width, settings.camera_height, settings.camera_fps
        )

    notifier = (
        NoopNotifier(logger) if args.no_alerts else NtfyNotifier(settings, logger)
    )
    return MonitorService(
        settings=settings,
        logger=logger,
        mic=mic,
        cry=cry,
        camera=camera,
        activity=MotionDetector(settings),
        machine=StateMachine(settings),
        notifier=notifier,
        store=EventStore(settings.db_path, logger),
        clips=ClipWriter(settings.clip_dir, logger),
        ring=AudioRingBuffer(max(settings.clip_seconds + 2.0, 10.0), settings.sample_rate),
    )


def main() -> None:
    args = build_parser().parse_args()
    settings = Settings()
    logger = configure_logging(settings)
    logger.info(
        "startup sample_rate=%d cry_threshold=%.2f cry_window=%d cry_hits=%d "
        "motion_threshold=%.2f motion_hold=%.1f cooldown=%.1f state=%s",
        settings.sample_rate,
        settings.cry_threshold,
        settings.cry_window,
        settings.cry_hits,
        settings.motion_threshold,
        settings.motion_hold_s,
        settings.cry_cooldown_s,
        State.IDLE.value,
    )
    service = build_service(settings, logger, args)
    service.run()


if __name__ == "__main__":
    main()
