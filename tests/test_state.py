from babymonitor.events import Detection, State
from babymonitor.settings import Settings
from babymonitor.state import StateMachine


def make_settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, ntfy_topic="test-topic", **overrides)


def test_cry_requires_three_of_five_hits() -> None:
    machine = StateMachine(
        make_settings(cry_threshold=0.5, cry_window=5, cry_hits=3, cry_cooldown_s=60)
    )
    alerts = []
    for index, score in enumerate([0.1, 0.1, 0.8, 0.8, 0.8]):
        alert = machine.update(Detection("cry", score), now=float(index))
        if alert:
            alerts.append(alert)
    assert len(alerts) == 1
    assert alerts[0].state == State.CRYING


def test_cry_cooldown_blocks_repeat_alerts() -> None:
    machine = StateMachine(
        make_settings(cry_threshold=0.5, cry_window=5, cry_hits=1, cry_cooldown_s=60)
    )
    assert machine.update(Detection("cry", 0.9), now=1.0) is not None
    assert machine.update(Detection("cry", 0.9), now=10.0) is None
    assert machine.update(Detection("cry", 0.9), now=70.0) is not None


def test_motion_requires_quiet_then_sustained_activity() -> None:
    machine = StateMachine(
        make_settings(
            motion_threshold=5.0,
            motion_hold_s=5.0,
            motion_quiet_s=30.0,
            awake_cooldown_s=120.0,
        ),
        now=0.0,
    )
    machine.update(Detection("motion", 0.0), now=0.0)
    machine.update(Detection("motion", 0.0), now=31.0)
    assert machine.update(Detection("motion", 8.0), now=32.0) is None
    assert machine.update(Detection("motion", 8.0), now=36.0) is None
    alert = machine.update(Detection("motion", 8.0), now=37.0)
    assert alert is not None
    assert alert.kind == "awake"
    assert machine.state == State.AWAKE
    assert machine.update(Detection("motion", 8.0), now=41.0) is None


def test_dark_frames_are_uncertain_not_awake() -> None:
    machine = StateMachine(make_settings(), now=0.0)
    assert machine.update(Detection("motion", None), now=1.0) is None
    assert machine.state == State.UNCERTAIN
