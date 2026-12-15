"""EntroRR-AF R1. A complete minute of native peak offsets in samples."""
import math
from numbers import Integral

import numpy as np

K0_THRESHOLD = -1.5665878482992692


def _integer(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise ValueError(f"{name} must be an integer")
    return int(value)


def _rate(fs):
    fs = _integer(fs, "sampling frequency")
    if fs <= 0:
        raise ValueError("Sampling frequency must be positive")
    return fs


def _offsets(peaks, stop):
    samples = np.asarray([_integer(p, "peak") for p in peaks], dtype=np.int64)
    if np.any(samples < 0) or np.any(samples >= stop):
        raise ValueError("Peak outside the half-open sample range")
    if np.any(np.diff(samples) <= 0):
        raise ValueError("Peaks must increase strictly")
    return samples


def _intervals(samples, fs):
    """Both RR endpoints survive filtering so a rejected RR always breaks a run."""
    lengths = np.diff(samples)
    keep = (10 * lengths >= 3 * fs) & (lengths <= 2 * fs)
    return samples[:-1][keep], samples[1:][keep]


def _matches(values, left, right, tolerance):
    adjacent = left[1:] == right[:-1]
    starts = np.flatnonzero(adjacent[:-1] & adjacent[1:])
    triples = values[starts[:, None] + np.arange(3)]
    a = b = 0
    # Use identical starts for m=2 and m=3. Allow overlap, exclude self-matches.
    for i in range(len(triples) - 1):
        distance = np.abs(triples[i + 1:] - triples[i])
        short = distance[:, :2].max(axis=1) <= tolerance
        b += int(short.sum())
        a += int((short & (distance[:, 2] <= tolerance)).sum())
    return len(starts), a, b


def _score(left, right, fs):
    if not len(left):
        return None, "insufficient_rr", 0, None, None
    lengths = right - left
    values = lengths.astype(float) / fs
    # An exactly constant integer series can have a nonzero floating-point SD.
    sigma = 0.0 if np.all(lengths == lengths[0]) else float(np.std(values, ddof=0))
    mean = float(np.mean(values))
    r = 0.2 * sigma
    starts, a, b = _matches(values, left, right, r)
    value = None
    if len(lengths) < 30:
        state = "insufficient_rr"
    elif sigma == 0:
        state = "zero_variance"
    elif starts < 28 or starts * (starts - 1) // 2 < 378:
        state = "insufficient_templates"
    elif b < 5:
        state = "insufficient_short_matches"
    elif a == 0:
        state = "zero_long_matches"
        value = math.inf
    else:
        state = "finite"
        # Keep the operation order used to fit K0, including at equality.
        value = -math.log(a / b) + math.log(2 * r) - math.log(mean)
    return value, state, starts, a, b


def _label(value, threshold):
    if value is None:
        return "U"
    return "AF" if value >= threshold else "SR"


def classify_peaks(peaks, fs):
    """Return a JSON-safe R1 decision for one full minute.

    Pass all raw R peaks in [0, 60*fs), or None for missing source data.
    An empty sequence means that detection completed but found no peaks.
    """
    fs = _rate(fs)
    end = 60 * fs
    missing = peaks is None
    samples = _offsets([] if missing else peaks, end)
    left, right = _intervals(samples, fs)
    value, state, starts, a, b = _score(left, right, fs)
    if missing:
        state = "source_missing"
    label = _label(value, K0_THRESHOLD)
    reason = state if label == "U" else None
    n = len(samples)
    if not missing and not len(left):
        reason = ("zero_source_peaks" if n == 0 else
                  "one_source_peak" if n == 1 else "all_rr_filtered")
    head = int(samples[0]) / fs if n else None
    tail = (end - int(samples[-1])) / fs if n else None
    interior = int(np.diff(samples).max()) / fs if n >= 2 else None
    longest = max(head, tail, interior or 0.0) if n else (None if missing else 60.0)
    return {
        "rhythm": label,
        "unresolved_reason": reason,
        "entropy_state": state,
        "entropy": value if state == "finite" else None,
        "entropy_threshold": K0_THRESHOLD,
        "peak_count": None if missing else n,
        "raw_rr_count": None if missing else max(n - 1, 0),
        "kept_rr_count": None if missing else len(left),
        "template_starts": None if missing else starts,
        "short_matches": b,
        "long_matches": a,
        "head_gap_s": head,
        "tail_gap_s": tail,
        "internal_gap_s": interior,
        "max_gap_s": longest,
        "gap_at_least_30s": None if missing else longest >= 30,
    }


def classify_peak_train(peaks, fs, *, n_samples):
    """Yield decisions for full minutes of one recording, including empty minutes.

    Peaks are record-relative. Supply the true recording length in samples.
    A trailing partial minute is dropped. No RR crosses a window boundary.
    """
    fs = _rate(fs)
    n_samples = _integer(n_samples, "record length")
    if n_samples < 0:
        raise ValueError("Record length cannot be negative")
    samples = _offsets(peaks, n_samples)
    width = 60 * fs
    lo = 0
    for start in range(0, n_samples - width + 1, width):
        hi = int(samples.searchsorted(start + width))
        result = classify_peaks(samples[lo:hi] - start, fs)
        yield {"start_sample": start, "stop_sample": start + width, **result}
        lo = hi
