from typing import Protocol

import numpy as np


class FrameSource(Protocol):
    def read(self) -> np.ndarray | None: ...

    def close(self) -> None: ...


class Cv2Camera:
    def __init__(self, index: int, width: int, height: int, fps: int) -> None:
        import cv2

        self._capture = cv2.VideoCapture(index)
        self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._capture.set(cv2.CAP_PROP_FPS, fps)
        if not self._capture.isOpened():
            raise RuntimeError(f"Cannot open camera {index}")

    def read(self) -> np.ndarray | None:
        ok, frame = self._capture.read()
        return frame if ok else None

    def close(self) -> None:
        self._capture.release()


class Picamera2Source:
    def __init__(self, width: int, height: int, fps: int) -> None:
        from picamera2 import Picamera2

        self._camera = Picamera2()
        config = self._camera.create_preview_configuration(
            main={"size": (width, height), "format": "RGB888"},
            controls={"FrameRate": fps},
        )
        self._camera.configure(config)
        self._camera.start()

    def read(self) -> np.ndarray | None:
        import cv2

        frame = self._camera.capture_array("main")
        return cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

    def close(self) -> None:
        self._camera.stop()


class FileVideo:
    def __init__(self, path: str) -> None:
        import cv2

        self._capture = cv2.VideoCapture(path)
        if not self._capture.isOpened():
            raise RuntimeError(f"Cannot open video {path}")

    def read(self) -> np.ndarray | None:
        ok, frame = self._capture.read()
        return frame if ok else None

    def close(self) -> None:
        self._capture.release()
