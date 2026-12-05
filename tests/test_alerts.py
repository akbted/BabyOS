import logging

import httpx

from babymonitor.alerts import NtfyNotifier
from babymonitor.events import Alert, State
from babymonitor.settings import Settings


def test_ntfy_notifier_posts_with_priority() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(_env_file=None, ntfy_topic="test-topic")
    notifier = NtfyNotifier(settings, logging.getLogger("test"), client)

    assert notifier.notify(Alert("cry", State.CRYING, timestamp=1.0))
    assert len(requests) == 1
    assert str(requests[0].url).endswith("/test-topic")
    assert requests[0].headers["Priority"] == "5"
