from dataclasses import dataclass
from enum import Enum
from time import time


class State(str, Enum):
    IDLE = "idle"
    CRYING = "crying"
    AWAKE = "awake"
    ASLEEP = "asleep"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True, slots=True)
class Detection:
    kind: str
    score: float | None
    timestamp: float = 0.0

    def __post_init__(self) -> None:
        if self.timestamp == 0.0:
            object.__setattr__(self, "timestamp", time())


@dataclass(frozen=True, slots=True)
class Alert:
    kind: str
    state: State
    timestamp: float = 0.0

    def __post_init__(self) -> None:
        if self.timestamp == 0.0:
            object.__setattr__(self, "timestamp", time())
