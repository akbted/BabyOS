import numpy as np

from babymonitor.cry import LOG_OFFSET, _mel_filterbank


def test_mel_filterbank_matches_yamnet_layout() -> None:
    bank = _mel_filterbank(16000)
    assert bank.shape == (257, 64)
    assert np.all(bank[0] == 0.0)
    assert LOG_OFFSET == 0.001
