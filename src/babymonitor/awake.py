from typing import Protocol

import numpy as np

from babymonitor.settings import Settings


class ActivityDetector(Protocol):
    def score(self, frame: np.ndarray) -> float | None: ...


class MotionDetector:
    def __init__(self, settings: Settings) -> None:
        import cv2

        self._cv2 = cv2
        self._roi = settings.motion_roi
        self._threshold = settings.motion_threshold
        self._min_luma = settings.min_luma
        self._max_luma_jump = settings.max_luma_jump
        self._previous: np.ndarray | None = None
        self._previous_luma: float = 0.0

    def score(self, frame: np.ndarray) -> float | None:
        height, width = frame.shape[:2]
        x1, y1, x2, y2 = self._roi
        crop = frame[int(y1 * height) : int(y2 * height), int(x1 * width) : int(x2 * width)]
        if crop.size == 0:
            return None
        small = self._cv2.resize(crop, (80, 60), interpolation=self._cv2.INTER_AREA)
        gray = self._cv2.cvtColor(small, self._cv2.COLOR_BGR2GRAY)
        gray = self._cv2.GaussianBlur(gray, (5, 5), 0)
        luma = float(gray.mean())
        if luma < self._min_luma:
            return None
        if self._previous is None:
            self._previous = gray
            self._previous_luma = luma
            return 0.0
        if abs(luma - self._previous_luma) > self._max_luma_jump:
            self._previous = gray
            self._previous_luma = luma
            return 0.0
        motion = float(np.abs(gray.astype(np.int16) - self._previous.astype(np.int16)).mean())
        self._previous = gray
        self._previous_luma = luma
        return motion
