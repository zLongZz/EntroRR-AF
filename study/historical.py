"""Historical filtered-derivative comparator for the paired Icentia11k study.

This module is separate from the inference package. Each detector received
its own source cutoff and its own 20 thresholds fitted on the same scenarios.
"""
from functools import lru_cache

import numpy as np
from scipy import signal

from entrorr_af import classify_peaks
from entrorr_af.core import _rate

K0 = -1.1399453531209083
K8 = (
    -0.9613790778323495, -1.1399453531209083, -0.9470534576340184, -1.1399453531209083,
    -1.1192456776829738, -0.9111878280108954, -1.1112614914673582, -1.1469097626511997,
    -1.4874425772480433, -1.1286456955346327, -0.93516531558178, -1.1399453531209083,
    -0.9111878280108954, -1.1399453531209083, -0.5298199875185539, -0.6627953911677495,
    -0.5911018859900146, -0.9111878280108954, -1.1399453531209083, -0.803482322608496,
)


@lru_cache(maxsize=4)
def _filters(fs):
    return (signal.butter(2, 0.5, btype="high", fs=fs, output="sos"),
            signal.butter(4, 40.0, btype="low", fs=fs, output="sos"))


def _thresholds(x, fs):
    """Update the adaptive threshold only after each strict local maximum."""
    peak, noise = np.percentile(x[:2*fs], [92, 50])
    threshold = np.empty_like(x)
    maxima = np.flatnonzero((x[1:-1] > x[:-2]) & (x[1:-1] > x[2:])) + 1
    begin = 0
    for i in maxima:
        limit = noise + 0.25 * (peak - noise)
        threshold[begin:i+1] = limit
        if x[i] > limit:
            peak = 0.125 * x[i] + 0.875 * peak
        else:
            noise = 0.125 * x[i] + 0.875 * noise
        begin = i + 1
    threshold[begin:] = noise + 0.25 * (peak - noise)
    return threshold


def detect(ecg_mv, fs):
    """Return indices in one full minute or None if the waveform is missing."""
    fs = _rate(fs)
    raw = np.asarray(ecg_mv, dtype=float)
    if fs <= 80 or raw.shape != (60 * fs,) or np.isinf(raw).any():
        raise ValueError("Expected 60 s at >80 Hz without infinite amplitudes")
    if np.isnan(raw).any():
        return None

    high, low = _filters(fs)
    x = signal.sosfiltfilt(low, signal.sosfiltfilt(high, raw))
    sd = np.std(x)
    if sd > 0:
        x = (x - np.mean(x)) / sd
    first = np.diff(x, prepend=x[0])
    delta = first + 0.5 * np.diff(first, prepend=first[0])
    width = int(0.08 * fs)
    enhanced = np.convolve(np.sign(delta) * delta**2, np.ones(width) / width, mode="same")
    if not np.isfinite(enhanced).all():
        raise ValueError("Nonfinite filtered waveform")

    limit = _thresholds(enhanced, fs)
    peaks, _ = signal.find_peaks(enhanced, height=0.5 * limit, distance=int(0.30 * fs))
    located = []
    radius = int(0.05 * fs)
    for i in peaks[enhanced[peaks] >= limit[peaks]]:
        left = max(0, i - radius)
        located.append(left + np.argmax(raw[left:i+radius]))
    indices = np.asarray(located, dtype=np.int64)
    if len(indices) >= 3:
        amplitude = raw[indices]
        drop = (np.diff(indices) / fs < 0.25) & (amplitude[:-1] < 0.7 * amplitude[1:])
        indices = indices[~np.r_[drop, False]]
    return indices


def historical_scores(windows, fs):
    """Use shared score and support rules, discarding the default R1 labels."""
    from .threshold import score
    return [score(classify_peaks(detect(window, fs), fs)) for window in windows]
