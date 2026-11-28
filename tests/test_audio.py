from pathlib import Path
from wave import open as open_wave

import numpy as np

from babymonitor.audio import AudioRingBuffer, FileMic


def test_file_mic_blocks_and_ring_buffer(tmp_path: Path) -> None:
    path = tmp_path / "tone.wav"
    samples = np.arange(16000, dtype="<i2")
    with open_wave(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(samples.tobytes())

    mic = FileMic(str(path), 16000, 500)
    ring = AudioRingBuffer(max_seconds=7.0, sample_rate=16000)
    count = 0
    while (block := mic.read()) is not None:
        ring.push(block)
        count += 1
    mic.close()

    assert count == 2
    assert len(ring.snapshot(5.0, 16000)) == 16000
