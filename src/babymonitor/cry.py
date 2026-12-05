from pathlib import Path
from typing import Protocol

import numpy as np

CRY_CLASS_INDEX = 20
PATCH_SECONDS = 0.96
HOP_SECONDS = 0.5
FRAME_LENGTH = 400
FRAME_HOP = 160
FFT_SIZE = 512
MEL_BINS = 64
LOG_OFFSET = 0.001


class CryDetector(Protocol):
    def score(self, samples: np.ndarray) -> float | None: ...


def _hz_to_mel(hz: float | np.ndarray) -> float | np.ndarray:
    return 1127.0 * np.log(1.0 + np.asarray(hz) / 700.0)


def _mel_filterbank(sample_rate: int) -> np.ndarray:
    bins = FFT_SIZE // 2 + 1
    frequencies = np.linspace(0.0, sample_rate / 2.0, bins)[1:]
    bin_mels = np.asarray(_hz_to_mel(frequencies))[:, None]
    edges = np.asarray(_hz_to_mel(np.linspace(125.0, 7500.0, MEL_BINS + 2)))
    lower, center, upper = edges[:-2][None, :], edges[1:-1][None, :], edges[2:][None, :]
    lower_slopes = (bin_mels - lower) / (center - lower)
    upper_slopes = (upper - bin_mels) / (upper - center)
    weights = np.maximum(0.0, np.minimum(lower_slopes, upper_slopes))
    return np.pad(weights, ((1, 0), (0, 0)))


class MelPatchCryDetector:
    def __init__(self, model_path: Path, class_map_path: Path, sample_rate: int) -> None:
        from ai_edge_litert.interpreter import Interpreter

        if not model_path.exists():
            raise FileNotFoundError(f"Missing model {model_path}; run: python scripts/download_model.py")
        if not class_map_path.exists():
            raise FileNotFoundError(f"Missing class map {class_map_path}; run: python scripts/download_model.py")

        self._interpreter = Interpreter(model_path=str(model_path))
        self._interpreter.allocate_tensors()
        self._input = self._interpreter.get_input_details()[0]
        self._output = self._interpreter.get_output_details()[0]
        expected = tuple(self._input["shape"])
        if expected != (1, 96, MEL_BINS):
            raise ValueError(f"Unexpected model input shape {expected}; expected (1, 96, {MEL_BINS})")
        if self._output["quantization"][0] == 0:
            raise ValueError("Model output must be quantized probabilities")

        self._sample_rate = sample_rate
        self._patch_samples = int(PATCH_SECONDS * sample_rate)
        self._hop_samples = int(HOP_SECONDS * sample_rate)
        self._window = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(FRAME_LENGTH) / FRAME_LENGTH)
        self._filterbank = _mel_filterbank(sample_rate)
        self._buffer = np.empty(0, dtype=np.int16)

        lines = class_map_path.read_text(encoding="utf-8").splitlines()[1:]
        label = lines[CRY_CLASS_INDEX].split(",", 2)[-1].strip().strip('"')
        if label != "Baby cry, infant cry":
            raise ValueError(f"Class index {CRY_CLASS_INDEX} is {label!r}, expected baby cry")

    def score(self, samples: np.ndarray) -> float | None:
        self._buffer = np.concatenate((self._buffer, np.asarray(samples, dtype=np.int16).reshape(-1)))
        latest: float | None = None
        while len(self._buffer) >= self._patch_samples:
            patch = self._buffer[: self._patch_samples]
            latest = self._infer(patch)
            self._buffer = self._buffer[self._hop_samples :]
        return latest

    def _infer(self, patch: np.ndarray) -> float:
        padded = np.pad(patch.astype(np.float64) / 32768.0, (0, 240))
        starts = np.arange(96) * FRAME_HOP
        frames = np.stack([padded[start : start + FRAME_LENGTH] for start in starts])
        spectrum = np.abs(np.fft.rfft(frames * self._window, n=FFT_SIZE, axis=1))
        mel = spectrum @ self._filterbank
        logmel = np.log(mel + LOG_OFFSET).astype(np.float32)

        scale, zero_point = self._input["quantization"]
        quantized = np.round(logmel / scale + zero_point).clip(-128, 127).astype(np.int8)
        self._interpreter.set_tensor(self._input["index"], quantized[None])
        self._interpreter.invoke()
        output = self._interpreter.get_tensor(self._output["index"])[0]
        out_scale, out_zero_point = self._output["quantization"]
        probabilities = out_scale * (output.astype(np.int32) - out_zero_point)
        return float(probabilities[CRY_CLASS_INDEX])
