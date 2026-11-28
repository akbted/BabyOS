from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BABYOS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    log_level: str = "INFO"
    log_dir: Path = Path("logs")

    audio_device: int = -1
    sample_rate: int = Field(default=16000, ge=8000, le=48000)
    audio_block_ms: int = Field(default=500, ge=100, le=2000)

    cry_model_path: Path = Path("assets/models/yamnet.tflite")
    cry_class_map_path: Path = Path("assets/models/yamnet_class_map.csv")
    cry_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    cry_window: int = Field(default=5, ge=1, le=60)
    cry_hits: int = Field(default=3, ge=1, le=60)
    cry_cooldown_s: float = Field(default=60.0, ge=0.0)
    cry_active_s: float = Field(default=30.0, ge=0.0)

    camera_index: int = 0
    camera_width: int = 640
    camera_height: int = 480
    camera_fps: int = Field(default=10, ge=1, le=60)
    motion_roi: tuple[float, float, float, float] = (0.2, 0.2, 0.8, 0.8)
    motion_threshold: float = Field(default=6.0, ge=0.0)
    motion_hold_s: float = Field(default=5.0, ge=0.0)
    motion_quiet_s: float = Field(default=30.0, ge=0.0)
    sleep_after_s: float = Field(default=60.0, ge=0.0)
    awake_cooldown_s: float = Field(default=120.0, ge=0.0)
    min_luma: float = Field(default=25.0, ge=0.0, le=255.0)
    max_luma_jump: float = Field(default=20.0, ge=0.0, le=255.0)

    ntfy_url: str = "https://ntfy.sh"
    ntfy_topic: str = ""
    ntfy_priority_cry: int = Field(default=5, ge=1, le=5)
    ntfy_priority_awake: int = Field(default=3, ge=1, le=5)
    http_timeout_s: float = Field(default=5.0, ge=0.1)

    db_path: Path = Path("data/babyos.db")
    clip_dir: Path = Path("data/clips")
    clip_seconds: float = Field(default=5.0, ge=1.0)

    @model_validator(mode="after")
    def validate_ranges(self) -> "Settings":
        if self.cry_hits > self.cry_window:
            raise ValueError("BABYOS_CRY_HITS cannot exceed BABYOS_CRY_WINDOW")
        x1, y1, x2, y2 = self.motion_roi
        if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
            raise ValueError("BABYOS_MOTION_ROI must be normalized and ordered: x1,y1,x2,y2")
        return self
