"""Manuscript comparisons at fixed source cutoffs on identical peak sequences."""
import math

import numpy as np

from entrorr_af import K0_THRESHOLD, classify_peaks
from entrorr_af.core import _intervals, _label, _rate
from .threshold import score

CUTOFF = {"S": 1.5198257537444133, "CV": 0.10896167238625772,
          "P": 72.88135593220339, "COSEn": -1.5656806349333383}
# Source-fitted logistic comparator. Features in order: P, arctan(E), CV.
CENTER = np.array([66.07433187003947, -0.6417146947044636, 0.16617699216157408])
SCALE = np.array([30.29992376648749, 0.619292654597724, 0.09390480439578747])
WEIGHTS = np.array([1.6081544095767097, 1.09650768990771, 0.2513499310308223])
INTERCEPT = -0.020399945524339713
PAIRS = np.triu_indices(11, 1)


def block_cosen(values, adjacent):
    """Median across overlapping intact blocks of 12 consecutive intervals."""
    if len(values) < 12:
        return None
    valid = np.lib.stride_tricks.sliding_window_view(adjacent, 11).all(axis=1)
    blocks = np.lib.stride_tricks.sliding_window_view(values, 12)[valid]
    if not len(blocks):
        return None
    i, j = PAIRS
    short = np.abs(blocks[:, i] - blocks[:, j])
    long = np.maximum(short, np.abs(blocks[:, i+1] - blocks[:, j+1]))
    # Strict matches require a radius just above the fifth distance.
    fifth = np.partition(long, 4, axis=1)[:, 4]
    radius = np.maximum(0.03, np.nextafter(fifth, math.inf))
    a = (long < radius[:, None]).sum(axis=1)
    b = (short < radius[:, None]).sum(axis=1)
    scores = [-math.log(x / y) + math.log(2 * r) - math.log(math.fsum(row) / 12)
              for x, y, r, row in zip(a, b, radius, blocks)]
    return float(np.median(scores))


def compare_peaks(peaks, fs):
    """Label a single minute using the frozen study rules and identical peaks.

    R1 is the only production rule. LR is an independent fitted comparator.
    B1, B10 and zero_to_U are sensitivity analyses with no threshold refit.
    """
    fs = _rate(fs)
    peaks = None if peaks is None else list(peaks)
    result = classify_peaks(peaks, fs)
    samples = np.asarray([] if peaks is None else peaks, dtype=np.int64)
    left, right = _intervals(samples, fs)
    lengths = right - left
    values = lengths.astype(float) / fs
    adjacent = left[1:] == right[:-1]
    n_adj = int(adjacent.sum())
    e = score(result)
    a, b = result["long_matches"], result["short_matches"]
    s = None if e is None else (-math.log(a / b) if a else math.inf)
    cv = p = logit = None
    if len(values) >= 30:
        sigma = 0.0 if np.all(lengths == lengths[0]) else float(np.std(values))
        mean = float(np.mean(values))
        cv = sigma / mean
        if n_adj >= 29:
            changed = int(((32 * np.abs(np.diff(lengths)) >= fs) & adjacent).sum())
            p = 100 * changed / n_adj
        if e is not None and p is not None:
            x = np.array([p, math.atan(e), cv])
            logit = float(((x - CENTER) / SCALE) @ WEIGHTS + INTERCEPT)
    block = block_cosen(values, adjacent)
    # The logistic probability cutoff 0.5 is equivalent to a zero logit.
    labels = {"R1": result["rhythm"], "S": _label(s, CUTOFF["S"]),
              "CV": _label(cv, CUTOFF["CV"]), "P": _label(p, CUTOFF["P"]),
              "LR": _label(logit, 0.0),
              "COSEn": "U" if block is None else "AF" if block > CUTOFF["COSEn"] else "SR"}
    relaxed = e
    if result["entropy_state"] == "insufficient_short_matches" and b:
        relaxed = (math.inf if a == 0 else
                   -math.log(a / b) + math.log(0.4 * sigma) - math.log(mean))
    labels["B1"] = _label(relaxed, K0_THRESHOLD)
    labels["B10"] = result["rhythm"] if b and b >= 10 else "U"
    labels["zero_to_U"] = "U" if e == math.inf else result["rhythm"]
    return labels
