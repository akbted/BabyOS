from collections import deque
from time import monotonic

from babymonitor.events import Alert, Detection, State
from babymonitor.settings import Settings


class CryTracker:
    def __init__(self, settings: Settings) -> None:
        self._threshold = settings.cry_threshold
        self._hits = settings.cry_hits
        self._cooldown = settings.cry_cooldown_s
        self._active_for = settings.cry_active_s
        self._recent: deque[bool] = deque(maxlen=settings.cry_window)
        self._last_alert = float("-inf")

    def update(self, score: float, now: float) -> bool:
        self._recent.append(score >= self._threshold)
        if sum(self._recent) >= self._hits and now - self._last_alert >= self._cooldown:
            self._last_alert = now
            return True
        return False

    @property
    def last_alert(self) -> float:
        return self._last_alert

    @property
    def active_for(self) -> float:
        return self._active_for


class WakeTracker:
    def __init__(self, settings: Settings, now: float | None = None) -> None:
        self._threshold = settings.motion_threshold
        self._hold = settings.motion_hold_s
        self._quiet_required = settings.motion_quiet_s
        self._cooldown = settings.awake_cooldown_s
        self._sleep_after = settings.sleep_after_s
        self._quiet_since = monotonic() if now is None else now
        self._motion_since: float | None = None
        self._armed = False
        self._last_alert = float("-inf")

    def update(self, score: float | None, now: float) -> bool:
        if score is None:
            self._motion_since = None
            self._quiet_since = now
            return False
        if score >= self._threshold:
            self._quiet_since = now
            if self._motion_since is None:
                self._motion_since = now
            if (
                self._armed
                and now - self._motion_since >= self._hold
                and now - self._last_alert >= self._cooldown
            ):
                self._last_alert = now
                self._armed = False
                return True
            return False
        self._motion_since = None
        if now - self._quiet_since >= self._quiet_required:
            self._armed = True
        return False

    @property
    def is_moving(self) -> bool:
        return self._motion_since is not None

    def quiet_for(self, now: float) -> float:
        return now - self._quiet_since

    @property
    def sleep_after(self) -> float:
        return self._sleep_after


class StateMachine:
    def __init__(self, settings: Settings, now: float | None = None) -> None:
        self._cry = CryTracker(settings)
        self._wake = WakeTracker(settings, now)
        self.state = State.IDLE

    def update(self, detection: Detection, now: float | None = None) -> Alert | None:
        current = monotonic() if now is None else now
        if detection.kind == "cry":
            if self._cry.update(detection.score or 0.0, current):
                self.state = State.CRYING
                return Alert("cry", self.state, detection.timestamp)
            return None

        if detection.kind != "motion":
            return None

        if self._wake.update(detection.score, current):
            self.state = State.AWAKE
            return Alert("awake", self.state, detection.timestamp)

        if self.state == State.CRYING:
            if current - self._cry.last_alert < self._cry.active_for:
                return None
            if self._wake.is_moving:
                self.state = State.AWAKE
            elif self._wake.quiet_for(current) >= self._wake.sleep_after:
                self.state = State.ASLEEP
            else:
                self.state = State.IDLE
            return None

        if detection.score is None:
            self.state = State.UNCERTAIN
        elif self._wake.is_moving:
            self.state = State.AWAKE
        elif self._wake.quiet_for(current) >= self._wake.sleep_after:
            self.state = State.ASLEEP
        else:
            self.state = State.IDLE
        return None
