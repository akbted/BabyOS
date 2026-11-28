import pytest

from babyos.settings import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, ntfy_topic="test-topic")
