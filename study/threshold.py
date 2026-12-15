"""Fit the source threshold or recalibrate on a disjoint, labeled sample."""
from collections import Counter, defaultdict
from fractions import Fraction
import math

from entrorr_af.core import _label


def score(result):
    """Recover the score from the JSON representation."""
    if result["entropy_state"] == "zero_long_matches":
        return math.inf
    value = result["entropy"]
    if result["entropy_state"] == "finite":
        if value is None or not math.isfinite(value):
            raise ValueError("Expected a finite E")
        return value
    if value is not None or result["rhythm"] != "U":
        raise ValueError("Inconsistent unclassified window")
    return None


def _deciles(finite, counts):
    masses = defaultdict(Fraction)
    for group, value in finite:
        masses[value] += Fraction(1, len(counts) * counts[group])
    total = Fraction()
    grid = []
    for value, mass in sorted(masses.items()):
        total += mass
        while len(grid) < 9 and 10 * total >= len(grid) + 1:
            grid.append(value)
    return grid


def _rates(rows, threshold):
    totals, correct, covered = Counter(), Counter(), Counter()
    for group, ref, value in rows:
        key = (group, ref)
        label = _label(value, threshold)
        totals[key] += 1
        correct[key] += label == ref
        covered[key] += label != "U"

    def average(counts, ref):
        ratios = [Fraction(counts[k], n) for k, n in totals.items() if k[1] == ref]
        return sum(ratios) / len(ratios)

    qa, qs = (average(correct, r) for r in ("AF", "SR"))
    ga, gs = (average(covered, r) for r in ("AF", "SR"))
    return (qa + qs) / 2, min(qa, qs), min(ga, gs)


def fit(windows, *, anchor=None):
    """Use (group, window_id, reference, result) rows from fitting data only.

    With anchor=None, fit from scratch. For calibration, pass the source cutoff
    as anchor. Choosing and separating patients is the caller's responsibility.
    """
    if anchor is not None and not math.isfinite(anchor):
        raise ValueError("Expected a finite anchor")
    rows, finite, seen = [], [], set()
    for group, window_id, ref, result in windows:
        key = (group, window_id)
        if key in seen or ref not in ("AF", "SR"):
            raise ValueError("Expected unique windows with complete AF/SR references")
        seen.add(key)
        value = score(result)
        rows.append((group, ref, value))
        if value is not None and math.isfinite(value):
            finite.append((group, value))
    counts = Counter(group for group, value in finite)
    support = min(len({g for g, r, _ in rows if r == c}) for c in ("AF", "SR"))
    if len(counts) < 2 or support < (1 if anchor is None else 2):
        if anchor is None:
            raise ValueError("Need both classes and at least two finite-score groups")
        return {"threshold": anchor, "origin": "insufficient_support"}
    grid = _deciles(finite, counts)
    candidates = [(t, "decile", 10 * i) for i, t in enumerate(grid, 1)]
    if anchor is not None:
        candidates.append((anchor, "anchor", None))

    def rank(candidate):
        t, origin, _ = candidate
        return (*_rates(rows, t), origin == "anchor", -t)

    threshold, origin, percentile = max(candidates, key=rank)
    return {"threshold": threshold, "origin": origin, "percentile": percentile,
            "deciles": grid}
