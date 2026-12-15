# Reproducing the study

## What can be checked

Run the examples from the repository root. The installable package contains only the inference path. The study directory holds analysis code and requires the checkout. No study recordings, annotations, individual predictions, hospital directories, manuscript files or optional review model are distributed. The study scripts include numerical parameters for the manuscript comparisons.

For the manuscript snapshot, check out `v1.0.0` before installing. The waveform and CSV walkthroughs, AFDB count check and masked-array handling were added later. The RR decision rule and K0 threshold are unchanged.

For the original direct dependency versions use Python 3.14.5 in a fresh virtual environment.

```bash
python -m pip install -r requirements-study.txt
python -m pip install .
python -m unittest discover -s tests -v
```

Obtain the WFDB signal, header and rhythm annotation files directly from the providers. Preserve the original record names. Use separate directories for the two databases. The commands read local data and print aggregate results. The two commands below expect the `.hea`, `.dat` and `.atr` files directly inside the corresponding directories. For AFDB use records with available waveforms. Avoid duplicate copies or unrelated recordings. Check the reported counts against the totals below.

```bash
python -m study.replay ltafdb data/ltafdb
python -m study.replay afdb data/afdb
```

### Fit the source threshold

Use [Long Term AF Database 1.0.0](https://doi.org/10.13026/C2QG6Q), channel 0 at 128 Hz. Sample the first hour of each six-hour interval starting at hours 0, 6, 12 and 18. Keep full minutes entirely within AFIB or within the union of N and SBR. Never extend the first annotation backward. The expected source set has 84 records and 17,326 minutes, including 9,596 AF and 7,730 SR.

We thank MEDICALgorithmics Ltd. (Warsaw, Poland) for the LTAFDB `atr` annotations and Michal Tadeusiak for coordinating the annotation project. See [the PhysioNet dataset page](https://physionet.org/content/ltafdb/1.0.0/) for attribution and the original reference.

[threshold.py](../study/threshold.py) weights each contributing record equally when constructing the empirical distribution of finite E values. It takes the left inverse at deciles 10 through 90. Ranking maximizes balanced correct output, then the lower class rate, then the lower class coverage, then favors the smaller cutoff. The selected 40th percentile gives K0. These are full-source fitting results. A separate four-fold experiment used 55 fitting, eight calibration and 21 evaluation records per fold.

### Replay a second waveform dataset

Use [MIT-BIH Atrial Fibrillation Database](https://physionet.org/content/afdb/1.0.0/), channel 0 at 250 Hz. Select four evenly spaced half-hour blocks per available waveform record. The original analysis used 23 records and 2,760 minutes. The reference comparison uses minutes labeled entirely AFIB or entirely N. Flutter, junctional rhythm, mixed and incompletely covered minutes fall outside this comparison. N is a database code for other rhythms and cannot establish sinus rhythm. The 123 minutes outside the comparison include 30 full minutes of flutter, 70 mixed minutes and 23 minutes without an initial rhythm label. The script reports these together as `unknown`. This dataset had been used in development.

| Reference | AF output | SR output | U output |
| --- | ---: | ---: | ---: |
| AFIB | 962 | 27 | 0 |
| N | 134 | 1,488 | 26 |
| Outside the comparison | 25 | 98 | 0 |

### Verify the AFDB counts

From the current `main` checkout, run the following command after installing the ECG extra. This additional check was introduced after v1.0.0. The original `study.replay` command above works on both versions.

```bash
python -m study.verify_afdb data/afdb
```

The verifier reuses the same waveform replay and separately inspects the rhythm annotations of excluded minutes. It checks the table above and the 30 AFL, 70 mixed and 23 missing-at-start minutes. All 2,760 minutes receive a model output. Only 2,637 enter the AFIB versus N comparison. The 26 U outputs belong to the N row. Excluded reference windows can still have a definite output.

Look for `"matches_published_counts": true`. Exit code 0 indicates agreement with the aggregate counts. Code 1 indicates a count mismatch. Code 2 indicates an input or command error. Check that the directory contains all 23 waveform records and their matching annotations, with no unrelated waveforms. Matching totals do not establish per-window agreement.

## Independent evaluation

The [Icentia11k dataset](https://doi.org/10.13026/kk0v-r952) supplied a separate 32-person calibration pool and an 800-person confirmation group. Each person contributed 69 full minutes from the first segment. Only 11,264 AF and 13,266 SR minutes had full references for the two-class comparison. All 55,200 minutes contributed to overall coverage.

At K0, patient-averaged correct-output rates were 96.74% for AF and 88.27% for SR. Their mean was 92.50%. U remained in both denominators. Coverage was 98.37% across all 55,200 minutes. These estimates describe the selected cohort. The separate K8 analysis reached 92.81% balanced correct output and missed two coverage criteria.

### Run the Icentia11k comparison on a separate sample

Choose a cohort before evaluating the classifier. In the study, 400 people had AF reference minutes, including 11 who also had SR minutes. Another 400 had SR reference minutes only. The confirmation sample excluded the earlier pool of 1,024 people. For a new cohort, keep calibration and evaluation participants disjoint. Include at least one AF or SR reference per person and both classes across the cohort.

Place only the selected first segments from [Icentia11k v1.0](https://physionet.org/content/icentia11k-continuous-ecg/1.0/) in a directory. Each participant needs one unpacked `*_s00.dat` waveform with matching `.hea` and `.atr` files. Nested directories are supported. The following command uses one 250 Hz channel in mV and 69 complete minutes per participant. Inference reads the waveform before loading references.

```bash
python -m study.icentia data/icentia-selected
```

An eligible minute must fit inside one explicit N or AFIB region, including the sample at the closing marker. Isolated rhythm markers, partial coverage, mixed rhythms and flutter contribute to overall coverage only. Beat labels do not determine the reference. The script reads all 69 minutes and prints aggregate JSON.

| JSON field | Interpretation |
| --- | --- |
| `K0_reference_by_output` | Pooled rows AF, SR, other or incomplete. Columns AF, SR, U. |
| `K0_percent` and `K8_percent` | Each metric is a three-element array with the estimate and its lower and upper 95% limits. |
| `K8_minus_K0_pp` | Paired difference from changing thresholds within R1. The historical pipeline is a different comparison. |
| `K0_selection` and `K8_selection` | Pooled SR output counts and AF percentage among evaluable SR outputs. K8 uses a ratio of mean counts. |

[icentia.py](../study/icentia.py) reuses the 20 fitted K8 cutoffs, retaining repetitions. It does not train on the chosen cohort. The K8 estimates describe the average over those scenarios. They are not predictions from a single optimized threshold. A new evaluation should state how participants were selected and whether overlap with the original calibration pool could be ruled out.

### Repeat the primary comparison

```bash
python -m study.icentia data/icentia-selected --historical
```

This also runs [the historical detector](../study/historical.py) on the same minutes. It high-pass filters at 0.5 Hz, low-pass filters at 40 Hz, normalizes the waveform and smooths a signed squared derivative signal over 80 ms. Adaptive thresholds select local maxima. Peaks are relocated on the original signal and short intervals undergo an amplitude check. Both pipelines then use the same RR support and entropy rules. Each uses its own fitted threshold for each scenario.

The primary result is `R1_minus_historical_K8_pp`. In the original cohort, its balanced gain was 11.43 percentage points (95% interval 10.11 to 12.78). Within R1 alone, `K8_minus_K0_pp` was 0.30 points (−0.04 to 0.66). Both calculations keep the same participants and resampling draws.

The `primary_criteria` field applies six tests to the unrounded paired differences. The balanced gain must reach 1 percentage point and have a positive lower bound. Both class-specific correct-output lower bounds must reach −1 point. All three coverage lower bounds must reach −0.5 points. All six must pass for joint success. On a new sample these are descriptive checks against the original margins.

### Compare rules on identical peaks

```python
from study.comparators import compare_peaks

peaks = [100 * i + i % 3 for i in range(60)]
print(compare_peaks(peaks, fs=100))
```

[comparators.py](../study/comparators.py) takes the same window-relative samples as `classify_peaks`. Supply the same peaks to every method. Use the labels for each method with `counts` and `evaluate` below. This module is only for study comparisons.

| Key | Rule at the fixed source operating point |
| --- | --- |
| R1 | Corrected entropy at K0 |
| S | Uncorrected sample entropy under the same support rules |
| CV | Population SD divided by mean RR, with at least 30 retained intervals |
| P | Percentage of adjacent pairs differing by at least 31.25 ms, with at least 30 intervals and 29 adjacent pairs |
| COSEn | Median over intact 12-RR blocks using 11 starts and strict matches. Increase the 30 ms radius just enough for five long matches if needed. Only scores strictly above the cutoff predict AF. |
| LR | Source-fitted logistic comparator using standardized P, arctan(E) and CV, with a probability cutoff of 0.5 |
| B1, B10 | Require at least one or ten short matches, respectively, without refitting K0 |
| zero_to_U | Assign U when adequate short matches have no continuing matches |

The logistic coefficients and alternative cutoffs are included for scoring only. None of these alternatives changes the inference package. The comparisons using S, CV, P, block COSEn and altered support were exploratory.

### Fitting and statistical conventions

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
- The repository supports inference, public waveform replay, source fitting, fixed-threshold comparisons and statistical evaluation. Exact Icentia11k cohort membership, original calibration splits, source cross-validation folds, fitting code for the logistic comparator and hospital timing inputs are not included. A new sample will generally give different results. Exact percentile limits also depend on participant order. The Icentia11k script sorts by record stem. The software cannot recreate the entire manuscript from a fresh checkout alone.

## Release verification

The standalone implementation was checked against frozen research outputs before release. The 74,734 peak windows consist of 17,326 source, 2,208 calibration-pool and 55,200 confirmation windows. K0 labels, entropy states, finite E values, B counts and 30 s gap flags matched. A separate pass from channel-0 waveforms reproduced all 17,326 source references and scores and all 2,760 AFDB references and labels. The source windows overlap between these checks.

A subsequent replay from the 800 first-segment waveforms reproduced the reference categories, K0 labels, entropy states and finite scores for all 55,200 confirmation minutes. This verification used the original cohort. The membership list is not distributed.

All nine outputs of the same-peak comparison function matched the stored labels or their specified transformations on 55,200 confirmation windows. The historical detector was replayed on all 55,200 confirmation minutes. Labels at K0 and across all 20 K8 scenarios matched the archived historical outputs.

Using the archived per-person counts, the K0 and K8 R1 point estimates, the K8 paired contrasts with the historical pipeline, and their 95% interval endpoints matched for all six metrics within 1e-10 percentage points. These are software consistency checks on existing data. They do not constitute another independent cohort.
