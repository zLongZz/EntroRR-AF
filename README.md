# EntroRR-AF

[中文说明](README.zh-CN.md) · [Decision rule](docs/method.md) · [Study reproduction](docs/reproduction.md) · [Development](CONTRIBUTING.md)

EntroRR-AF labels **one complete minute** of single-lead ECG or existing R peaks as atrial fibrillation (`AF`), sinus rhythm (`SR`) or unclassified (`U`). Each decision includes the corrected RR entropy, match counts, peak gaps and a reason for abstention. The peak-based path requires only NumPy.

This repository contains the standalone **R1** classifier for the research manuscript *EntroRR-AF: A Lightweight, Rule-Based Atrial Fibrillation Classifier for Long-Term ECG Analysis*. Version 1.0.0 is the software release number. R1 identifies the algorithm and K0 identifies its fixed source threshold. No trained model or network connection is needed at inference.

> Research software. A minute label cannot establish a patient diagnosis, AF burden or the suitability of the entire recording for HRV analysis. Keep unclassified minutes visible in your analysis.

## Quick start

Use Python 3.10 or newer. From a fresh checkout in a shell on macOS or Linux:

```bash
git clone https://github.com/zLongZz/EntroRR-AF.git
cd EntroRR-AF
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m entrorr_af --demo
```

On Windows, activate the virtual environment with `.venv\Scripts\Activate.ps1` in PowerShell. The demo generates a synthetic sequence. Expect `SR`, 59 retained intervals, 57 template starts, 513 short and 513 long matches, and an entropy near −5.1841. No ECG file is needed.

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

### Single-lead ECG or WFDB files

```bash
python -m pip install '.[ecg]'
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

## Repository map

| Path | Purpose |
| --- | --- |
| [entrorr_af/core.py](entrorr_af/core.py) | Peak validation, RR filtering, entropy, K0 decision and batch processing |
| [entrorr_af/waveform.py](entrorr_af/waveform.py) | WFDB input, voltage conversion and XQRS version checks |
| [entrorr_af/__main__.py](entrorr_af/__main__.py) | Command-line interface and synthetic example |
| [study/](study/) | Public waveform replay, threshold selection and paired evaluation |
| [tests/](tests/) | Synthetic input, algorithm boundary and statistical tests |
| [docs/](docs/) | Methods, study design and reproduction limits |

Run `python -m unittest discover -s tests -v` after installing the ECG extra. See [development notes](CONTRIBUTING.md) for the workflow.

## Citation and license

Use [CITATION.cff](CITATION.cff) and record the exact software version and commit. Cite each dataset and WFDB separately when used. The [MIT license](LICENSE) covers this repository's code. Data providers retain their own terms.
