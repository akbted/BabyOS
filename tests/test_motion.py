import numpy as np

from babymonitor.awake import MotionDetector
from babymonitor.settings import Settings


def test_motion_detector_reports_change_and_darkness() -> None:
    settings = Settings(
        _env_file=None,
        ntfy_topic="test-topic",
        motion_threshold=2.0,
        min_luma=25.0,
        max_luma_jump=100.0,
    )
    detector = MotionDetector(settings)
    base = np.full((480, 640, 3), 40, dtype=np.uint8)
    assert detector.score(base) == 0.0

    changed = base.copy()
    changed[100:300, 200:400] = 255
    assert detector.score(changed) > 2.0

    assert detector.score(np.zeros_like(base)) is None
