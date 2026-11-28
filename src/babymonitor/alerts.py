import logging
import time
from typing import Protocol

import httpx

from babymonitor.events import Alert
from babymonitor.settings import Settings


class Notifier(Protocol):
    def notify(self, alert: Alert) -> bool: ...

    def close(self) -> None: ...


class NtfyNotifier:
    def __init__(
        self, settings: Settings, logger: logging.Logger, client: httpx.Client | None = None
    ) -> None:
        if not settings.ntfy_topic.strip():
            raise ValueError("BABYOS_NTFY_TOPIC is required")
        self._url = f"{settings.ntfy_url.rstrip('/')}/{settings.ntfy_topic}"
        self._priorities = {"cry": settings.ntfy_priority_cry, "awake": settings.ntfy_priority_awake}
        self._client = client or httpx.Client(timeout=settings.http_timeout_s)
        self._logger = logger

    def notify(self, alert: Alert) -> bool:
        title = "BabyOS: crying" if alert.kind == "cry" else "BabyOS: awake"
        body = f"{title} at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(alert.timestamp))}"
        headers = {
            "Title": title,
            "Priority": str(self._priorities.get(alert.kind, 3)),
            "Tags": "warning" if alert.kind == "cry" else "bell",
        }
        for attempt in range(2):
            try:
                response = self._client.post(self._url, content=body, headers=headers)
                response.raise_for_status()
                self._logger.info("alert sent kind=%s", alert.kind)
                return True
            except Exception:
                self._logger.warning(
                    "alert send failed kind=%s attempt=%d", alert.kind, attempt + 1, exc_info=True
                )
                if attempt == 0:
                    time.sleep(1.0)
        return False

    def close(self) -> None:
        self._client.close()


class NoopNotifier:
    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def notify(self, alert: Alert) -> bool:
        self._logger.info("alert suppressed kind=%s state=%s", alert.kind, alert.state.value)
        return True

    def close(self) -> None:
        return None
