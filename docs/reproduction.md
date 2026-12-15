# Reproducing the study

## What can be checked

Run the examples from the repository root. The installable package contains only the inference path. The study directory holds analysis code and requires the checkout. No study recordings, annotations, individual predictions, hospital directories, manuscript files or model weights are distributed.

For the original direct dependency versions use Python 3.14.5 in a fresh virtual environment:

```bash
python -m pip install -r requirements-study.txt
python -m pip install .
python -m unittest discover -s tests -v
```

Obtain the WFDB signal, header and rhythm annotation files directly from the providers. Preserve the original record names. Use separate directories for the two databases. The commands read local data and print aggregate results.

```bash
python -m study.replay ltafdb data/ltafdb
python -m study.replay afdb data/afdb
```

### Fit the source threshold

Use [Long Term AF Database 1.0.0](https://doi.org/10.13026/C2QG6Q), channel 0 at 128 Hz. Sample the first hour of each six-hour interval starting at hours 0, 6, 12 and 18. Keep full minutes entirely within AFIB or within the union of N and SBR. Never extend the first annotation backward. The expected source set has 84 records and 17,326 minutes, including 9,596 AF and 7,730 SR.

[threshold.py](../study/threshold.py) weights each contributing record equally when constructing the empirical distribution of finite E values. It takes the left inverse at deciles 10 through 90. Ranking maximizes balanced correct output, then the lower class rate, then the lower class coverage, then favors the smaller cutoff. The selected 40th percentile gives K0. These are full-source fitting results. A separate four-fold experiment used 55 fitting, eight calibration and 21 evaluation records per fold.

### Replay a second waveform dataset

Use [MIT-BIH Atrial Fibrillation Database](https://physionet.org/content/afdb/1.0.0/), channel 0 at 250 Hz. Select four evenly spaced half-hour blocks per available waveform record. The original analysis used 23 records and 2,760 minutes. The reference comparison uses minutes labeled entirely AFIB or entirely N. Flutter, junctional rhythm, mixed and incompletely covered minutes fall outside this comparison. N is the database code used for this contrast. This dataset had been used in development.

| Reference | AF output | SR output | U output |
| --- | ---: | ---: | ---: |
| AFIB | 962 | 27 | 0 |
| N | 134 | 1,488 | 26 |
| Outside the comparison | 25 | 98 | 0 |

## Independent evaluation

The [Icentia11k dataset](https://doi.org/10.13026/kk0v-r952) supplied a separate 32-person calibration pool and an 800-person confirmation group. Each person contributed 69 full minutes from the first segment. Only 11,264 AF and 13,266 SR minutes had full references for the two-class comparison. All 55,200 minutes contributed to overall coverage.

K0 uses the source cutoff. K8 used 20 scenarios, each with four AF and four SR contributors from the separate pool and up to 20 temporally spaced windows per person. For a disjoint calibration sample, pass rows of `(group, window_id, reference, result)` to `study.threshold.fit(rows, anchor=K0_THRESHOLD)`. The anchor wins a performance tie. Never include evaluation subjects in fitting. The inference package always uses K0.

For a given class, divide the correct count by all eligible minutes of that class within each person, including U. Average those rates over people with that reference. Average the two class rates for balanced correct output. Compute coverage analogously from the fraction receiving AF or SR. At K8 first average across scenarios within each person. The bootstrap resamples people within AF-only, mixed-reference and SR-only strata and uses identical draws for both methods.

```python
from study.metrics import counts, evaluate, selection

# Synthetic participants. None marks a minute without an eligible reference.
one = counts(["AF", "SR", None], [["U", "SR", "SR"]])
two = counts(["AF", "AF"], [["AF", "AF"]])
print(evaluate([one, two])["Q_bal"])  # point, lower and upper limits in %
print(selection([one, two]))
```

For paired percentage-point differences call `evaluate(method, comparator)` with the same participants in the same order. Each participant has one matrix per scenario. Each matrix uses reference rows AF, SR and other or incomplete, with output columns AF, SR and U. Use `None` for excluded references. The default is 2,000 draws with seed 20261105.

## Findings and limits

- The K8 comparison with the historical pipeline gained 11.43 percentage points in balanced correct output. The lower confidence limits for differences in AF and overall coverage were −1.61 and −0.63 percentage points, below the prespecified −0.5 margin.
- Of 24,404 K0 SR outputs, 12,005 had a complete AF or SR reference. Among these, 242 were AF (2.02%). The AF proportion among all SR outputs is unknown. A blockwise COSEn comparator performed better on balanced correct output in this cohort.
- Hospital timing used 60 recordings and reused existing peaks with the same downstream workload. The median increment was 0.514 s per recording. This timing excludes detection from raw ECG and does not establish downstream HRV accuracy.
- The repository supports inference, public waveform replay, source fitting and statistical evaluation. Exact Icentia11k cohort membership, original calibration splits, archived comparator runs and hospital timing inputs are not included. A new sample will generally give different results. The software cannot recreate the entire manuscript from a fresh checkout alone.

## Release verification

The standalone implementation was checked against frozen research outputs before release. The 74,734 peak windows consist of 17,326 source, 2,208 calibration-pool and 55,200 confirmation windows. K0 labels, entropy states, finite E values, B counts and 30 s gap flags matched. A separate pass from channel-0 waveforms reproduced all 17,326 source references and scores and all 2,760 AFDB references and labels. The source windows overlap between these checks.

Using the archived per-person counts, the K0 and K8 R1 point estimates, the K8 paired contrasts with the historical pipeline, and their 95% interval endpoints matched for all six metrics within 1e-10 percentage points. These are software consistency checks on existing data. They do not constitute another independent cohort.
