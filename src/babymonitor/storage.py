import logging
import sqlite3
import time
from pathlib import Path
from wave import open as open_wave

import numpy as np

from babymonitor.events import Alert, State


class EventStore:
    def __init__(self, path: Path, logger: logging.Logger) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path)
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS events ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "ts REAL NOT NULL, "
            "kind TEXT NOT NULL, "
            "state TEXT NOT NULL, "
            "score REAL, "
            "note TEXT)"
        )
        self._connection.commit()
        self._logger = logger

    def record(self, kind: str, state: State, score: float | None = None, note: str = "") -> None:
        self._connection.execute(
            "INSERT INTO events (ts, kind, state, score, note) VALUES (?, ?, ?, ?, ?)",
            (time.time(), kind, state.value, score, note),
        )
        self._connection.commit()
        self._logger.debug("recorded event kind=%s state=%s", kind, state.value)

    def record_alert(self, alert: Alert) -> None:
        self.record(alert.kind, alert.state, note="alert")

    def close(self) -> None:
        self._connection.close()


class ClipWriter:
    def __init__(self, directory: Path, logger: logging.Logger) -> None:
        self._directory = directory
        self._logger = logger
        self._directory.mkdir(parents=True, exist_ok=True)

    def write(self, samples: np.ndarray, sample_rate: int, label: str) -> Path | None:
        if samples.size == 0:
            self._logger.warning("clip skipped: no audio samples")
            return None
        name = f"{time.strftime('%Y%m%d_%H%M%S')}_{label}.wav"
        path = self._directory / name
        with open_wave(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(np.asarray(samples, dtype="<i2").tobytes())
        self._logger.info("clip saved %s", path.name)
        return path
