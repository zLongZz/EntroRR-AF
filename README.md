# EntroRR-AF

[中文说明](README.zh-CN.md) · [v1.0.0 release](https://github.com/zLongZz/EntroRR-AF/releases/tag/v1.0.0) · [Tests](https://github.com/zLongZz/EntroRR-AF/actions/workflows/tests.yml) · [Decision rule](docs/method.md) · [Study reproduction](docs/reproduction.md) · [Development](CONTRIBUTING.md)

EntroRR-AF labels **one complete minute** of single-lead ECG or existing R peaks as atrial fibrillation (`AF`), sinus rhythm (`SR`) or unclassified (`U`). Each decision includes the corrected RR entropy, match counts, peak gaps and a reason for abstention. The peak-based path requires only NumPy.

This repository contains the standalone **R1** classifier for the research manuscript *EntroRR-AF: A Lightweight, Rule-Based Atrial Fibrillation Classifier for Long-Term ECG Analysis*. Version 1.0.0 is the software release number. R1 identifies the algorithm and K0 identifies its fixed source threshold. No trained model or network connection is needed at inference.

> Research software. A minute label cannot establish a patient diagnosis, AF burden or the suitability of the entire recording for HRV analysis. Treat SR outputs as candidates for review. RR timing alone cannot verify sinus rhythm. Keep unclassified minutes visible in your analysis.

## Which code should I run?

| Input or goal | Entry point | Dependencies |
| --- | --- | --- |
| Existing R peaks, one minute or a full recording | `classify_peaks` or `classify_peak_train` | NumPy |
| Single-lead waveform or local WFDB record | `classify_ecg`, `classify_record` or `entrorr-af` | Install the `ecg` extra |
| Refit the source cutoff or check archived K8 thresholds on a separate sample | [Study scripts](docs/reproduction.md) | Checkout with the `ecg` extra |

The standalone release excludes the parent pipeline's optional review model. Unclassified minutes stay unclassified. The separate study folder contains the historical detector and a fitted logistic comparator for benchmarking. Neither is imported by the inference package.

## Quick start

Use Python 3.10 or newer. To install **only the manuscript version** in a virtual environment with Git available, run:

```bash
python -m pip install 'git+https://github.com/zLongZz/EntroRR-AF.git@v1.0.0'
python -m entrorr_af --demo
```

For **examples and study scripts**, use the current checkout instead. The commands below are for macOS or Linux. The synthetic waveform example and AFDB verification command were added after the v1.0.0 tag. The inference code and K0 threshold are unchanged.

```bash
git clone https://github.com/zLongZz/EntroRR-AF.git
cd EntroRR-AF
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m entrorr_af --demo
```

On Windows, activate the virtual environment with `.venv\Scripts\Activate.ps1` in PowerShell. The demo generates a synthetic sequence. Expect `SR`, 59 retained intervals, 57 template starts, 513 short and 513 long matches, and an entropy near −5.1841. No ECG file is needed.

Run `python examples/three_minutes.py` for a batch example. It generates three minutes of synthetic input and prints the start sample, decision, retained RR count and reason for U.

```text
0 SR 59 -
6000 AF 63 -
12000 U 0 zero_source_peaks
```

These are software checks on artificial peak sequences. They do not measure performance on ECGs.

### Existing R peaks

```python
from entrorr_af import classify_peaks, classify_peak_train

fs = 100
peaks = [100 * i + i % 3 for i in range(60)]
result = classify_peaks(peaks, fs)
print(result["rhythm"], result["entropy"], result["unresolved_reason"])

# Two complete minutes and a 1-second tail. Peaks are now record-relative.
train = peaks + [p + 6000 for p in peaks]
for row in classify_peak_train(train, fs, n_samples=12100):
    print(row["start_sample"], row["rhythm"])
```

Use **integer sample indices** in increasing order. For one minute, subtract the window start and keep peaks in `[0, 60*fs)`. Pass the full peak list before RR filtering. The API distinguishes missing input (`None`) from a completed detection with no peaks (`[]`). Use the true recording length for batch processing so empty minutes are preserved. If you know that a minute contains missing source data, handle it explicitly with `classify_peaks(None, fs)`.

### Test the waveform path without downloading a recording

```bash
python -m pip install '.[ecg]'
python examples/waveform.py
```

This example generates two minutes of artificial pulses at 200 Hz and a one-second tail. It checks agreement between the array API, a temporary WFDB file and the command line. It prints start and stop samples, label, detected peak count and entropy state. Only complete minutes appear.

```text
0 12000 SR 59 finite
12000 24000 AF 62 finite
```

### Single-lead ECG or WFDB files

With the ECG extra installed, use a local recording. The following example requires the [Long Term AF Database](https://physionet.org/content/ltafdb/1.0.0/) record 24.

```bash
# Set RECORD to a local WFDB path, without .hea or .dat
RECORD=data/ltafdb/24
entrorr-af "$RECORD" --lead 0 --start 46080
entrorr-af "$RECORD" --lead 0 --all > labels.jsonl
```

The first command on the recording processes samples 46,080 through 53,759 at 128 Hz. With the study data this yields `SR`, 49 retained RR intervals and a 30.36 s tail gap. The gap flag is a separate quality indicator. The second command streams one JSON object per full minute, omitting any partial tail. A new WFDB 4.3.1 XQRS instance is used for every minute.

In Python, call `classify_ecg(ecg_mv, fs)` on a one-dimensional array of exactly `60 * fs` samples in mV. Or iterate over `classify_record(path, lead=0, start=0, all_windows=True)`. Both functions are exported by `entrorr_af`. Native WFDB units V, mV and microvolts are converted to mV. No recording is included.

## Interpreting the output

| Field | Meaning |
| --- | --- |
| `rhythm` | AF, SR or U for this minute |
| `entropy`, `entropy_state` | Finite score or JSON null. With `zero_long_matches`, null denotes positive infinity and the label is AF. |
| `unresolved_reason` | Reason for U, otherwise null |
| `peak_count`, `raw_rr_count`, `kept_rr_count` | Peak count and RR counts before and after filtering |
| `template_starts`, `short_matches`, `long_matches` | Valid triples and their matching pair counts B and A |
| `max_gap_s`, `gap_at_least_30s` | Largest gap in raw peaks, including both edges, and whether it reaches 30 seconds |

## Current evidence

At the fixed K0 threshold, patient-averaged correct-output rates in the 800-person Icentia11k confirmation set were **96.74% for AF** and **88.27% for SR**. Their mean was **92.50%**. Coverage was 98.37% across 55,200 complete minutes. Only 24,530 had a complete reference for either class. U remains in the denominator. These estimates describe a selected research cohort.

Eight-person recalibration (K8) was a separate experiment. It achieved 92.81% balanced correct output, but two prespecified coverage criteria were missed. The combined success criterion was not met. See [study reproduction and limitations](docs/reproduction.md) for the comparison and data requirements.

To verify the AFDB reference categories and output counts on local data, run `python -m study.verify_afdb data/afdb`. See the [expected counts and exclusions](docs/reproduction.md#verify-the-afdb-counts). A reference outside the comparison and a classifier abstention are counted separately.

## Repository map

| Path | Purpose |
| --- | --- |
| [entrorr_af/core.py](entrorr_af/core.py) | Peak validation, RR filtering, entropy, K0 decision and batch processing |
| [entrorr_af/waveform.py](entrorr_af/waveform.py) | WFDB input, voltage conversion and XQRS version checks |
| [`entrorr_af/__main__.py`](entrorr_af/__main__.py) | Command-line interface and synthetic example |
| [study/replay.py](study/replay.py) and [threshold.py](study/threshold.py) | LTAFDB fitting, AFDB replay and cutoff selection |
| [study/icentia.py](study/icentia.py) and [metrics.py](study/metrics.py) | K0 and K8 evaluation, paired bootstrap and SR selection |
| [study/historical.py](study/historical.py) and [comparators.py](study/comparators.py) | Historical detector, same-peak rules and sensitivity checks |
| [examples/](examples/) | Synthetic peak and waveform examples |
| [tests/](tests/) | Synthetic input, algorithm boundary and statistical tests |
| [docs/](docs/) | Methods, study design and reproduction limits |

Run `python -m unittest discover -s tests -v` after installing the ECG extra.

For the development history, validation scope and contribution workflow, see [CONTRIBUTING.md](CONTRIBUTING.md). For dataset links, reference definitions and expected outputs, see [Reproducing the study](docs/reproduction.md).

## Citation and license

Use [CITATION.cff](CITATION.cff) and record the exact software version and commit. Cite each dataset and WFDB separately when used. The [MIT license](LICENSE) covers this repository's code. Data providers retain their own terms.
