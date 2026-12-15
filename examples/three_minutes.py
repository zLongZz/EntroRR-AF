"""Three synthetic minutes. Run after installing the package with pip."""
from random import Random

from entrorr_af import classify_peak_train


def main():
    fs = 100
    width = 60 * fs
    regular = [100 * i + i % 3 for i in range(60)]
    rng = Random(0)
    irregular = [0]
    while (peak := irregular[-1] + rng.randint(45, 140)) < width:
        irregular.append(peak)

    # The last minute has no peaks. Retain it by supplying the actual duration.
    peaks = regular + [width + p for p in irregular]
    rows = list(classify_peak_train(peaks, fs, n_samples=3 * width))
    for row in rows:
        print(row["start_sample"], row["rhythm"], row["kept_rr_count"],
              row["unresolved_reason"] or "-")
    assert [row["rhythm"] for row in rows] == ["SR", "AF", "U"]


if __name__ == "__main__":
    main()
