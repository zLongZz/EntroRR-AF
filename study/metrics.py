"""Patient-weighted metrics and paired stratified bootstrap for R1."""
import numpy as np

METRICS = ("Q_AF", "Q_SR", "Q_bal", "G_AF", "G_SR", "G_all")
REFERENCE = {"AF": 0, "SR": 1, None: 2}
OUTPUT = {"AF": 0, "SR": 1, "U": 2}


def counts(reference, predictions):
    """One subject. Return a 3 x 3 table for each prediction scenario."""
    reference = list(reference)
    result = []
    for labels in predictions:
        table = np.zeros((3, 3), dtype=np.int64)
        for ref, label in zip(reference, labels, strict=True):
            table[REFERENCE[ref], OUTPUT[label]] += 1
        result.append(table)
    if not result or not reference:
        raise ValueError("Need at least one complete window and one scenario")
    return np.stack(result)


def _validate(tables):
    x = np.asarray(tables)
    if x.ndim != 4 or x.shape[2:] != (3, 3) or not x.shape[0] or not x.shape[1]:
        raise ValueError("Expected (subjects, scenarios, 3, 3) counts")
    if x.dtype.kind not in "iu" or np.any(x < 0):
        raise ValueError("Counts must be non-negative integers")
    n = x.sum(-1)
    if np.any(n != n[:, :1]) or np.any(n.sum(-1) == 0):
        raise ValueError("Each subject needs identical reference totals across scenarios")
    if np.any(n[:, 0, :2].sum(1) == 0) or np.any(n[:, 0, :2].sum(0) == 0):
        raise ValueError("Each subject needs an AF or SR reference and both classes must occur")
    return x


def _estimates(x, weights):
    f = x.mean(axis=1)
    totals = f.sum(-1)
    out = np.empty((len(weights) + 1, 6))
    for col in (0, 1, 3, 4, 5):
        if col == 5:
            num, den = f[:, :, :2].sum((1, 2)), totals.sum(1)
        else:
            c = col % 3
            num = f[:, c, c] if col < 2 else f[:, c, :2].sum(1)
            den = totals[:, c]
        valid = den > 0
        ratios = num[valid] / den[valid]
        w = weights[:, valid]
        out[:, col] = 100 * np.r_[ratios.mean(), (w @ ratios) / w.sum(1)]
    out[:, 2] = out[:, :2].mean(1)
    return out


def evaluate(tables, comparator=None, *, repeats=2000, seed=20261105):
    """Return point and 95% percentile endpoints in percent or paired pp.

    Rows are subjects in matching order. Columns of the inner count matrix
    are AF, SR, U. Rows are reference AF, SR, and all other minutes.
    """
    x = _validate(tables)
    y = None if comparator is None else _validate(comparator)
    n = x[:, 0].sum(-1)
    if y is not None and not np.array_equal(n, y[:, 0].sum(-1)):
        raise ValueError("Paired reference totals differ")
    if repeats < 1:
        raise ValueError("At least one bootstrap replicate required")
    rng = np.random.default_rng(seed)
    weights = np.zeros((repeats, len(x)), dtype=float)
    af, sr = n[:, 0] > 0, n[:, 1] > 0
    for group in (af & ~sr, af & sr, sr & ~af):
        size = int(group.sum())
        if not size:
            continue
        indices = rng.integers(0, size, size=(repeats, size))
        bins = indices + size * np.arange(repeats)[:, None]
        weights[:, group] = np.bincount(
            bins.ravel(), minlength=repeats * size
        ).reshape(repeats, size)
    values = _estimates(x, weights)
    if y is not None:
        values -= _estimates(y, weights)
    lo, hi = np.quantile(values[1:], [0.025, 0.975], axis=0)
    return {m: [float(p), float(a), float(b)]
            for m, p, a, b in zip(METRICS, values[0], lo, hi)}


def selection(tables):
    """Pooled SR counts averaged over scenarios. Only AF/SR references are evaluable."""
    f = _validate(tables).mean(axis=1).sum(axis=0)
    eligible = f[:2, 1].sum()
    return {"sr_outputs": float(f[:, 1].sum()), "evaluable": float(eligible),
            "af_among_evaluable": float(f[0, 1]),
            "af_percent": float(100 * f[0, 1] / eligible) if eligible else None}
