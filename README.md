# EntroRR-AF

[中文说明](README.zh-CN.md) · [Manuscript release v1.0.0](https://github.com/zLongZz/EntroRR-AF/releases/tag/v1.0.0) · [Method](docs/method.md) · [Reproduce the study](docs/reproduction.md) · [Development](CONTRIBUTING.md)

EntroRR-AF uses corrected RR entropy to classify **60 seconds** of single-lead ECG as atrial fibrillation (`AF`), candidate sinus rhythm (`SR`) or unclassified (`U`). The standalone R1 classifier uses a fixed threshold (K0). Inference requires no training or rhythm annotations.

## Install and try it

Use Python 3.10 or later in a virtual environment.

```bash
git clone https://github.com/zLongZz/EntroRR-AF.git
cd EntroRR-AF
python -m pip install '.[ecg]'
python examples/waveform.py
```

The synthetic waveform example checks the array, WFDB file and command-line outputs. Expect SR followed by AF. For peaks alone, use `python -m pip install .` and `python examples/three_minutes.py`.

## Use your own recording

**Local WFDB file** — Supply the record path without an extension. Channels and sample offsets start at zero. This writes one JSON object per full minute. Omit `--all` for just the first minute.

```bash
entrorr-af data/record --lead 0 --all > labels.jsonl
```

**ECG array** — Select one lead, convert it to mV and supply its actual integer sampling rate in Hz. Here `ecg_mv` is a continuous one-dimensional recording sampled at 250 Hz. WFDB 4.3.1 XQRS detects peaks independently in each minute.

```python
from entrorr_af import classify_ecg

fs = 250
width = 60 * fs
for start in range(0, len(ecg_mv) - width + 1, width):
    row = classify_ecg(ecg_mv[start:start + width], fs)
    print(start, row["rhythm"], row["unresolved_reason"], row["gap_at_least_30s"])
```

**CSV example** — The [reader](examples/csv_ecg.py) expects one recording per file with consecutive integer indices in a `sample` column starting at zero. This example reads lead II in microvolts. Leave missing voltages blank and keep the rows in place.

```bash
python examples/csv_ecg.py record.csv --fs 250 --column II --unit uV > labels.jsonl
```

**Existing R peaks** — Import the following functions from `entrorr_af`. Call `classify_peaks(peaks, fs)` with strictly increasing integer sample indices in `[0, 60*fs)`. For a full recording, use `classify_peak_train(peaks, fs, n_samples=len(ecg_mv))` with recording-relative indices and the true sample count. Both functions take raw peak positions. Do not pass RR intervals or timestamps in seconds.

## Read the output

- Process each recording separately. Omit partial minutes and keep unrelated segments separate.
- Read `rhythm`. For U, check `unresolved_reason`. A NaN or masked ECG sample gives `source_missing`.
- `gap_at_least_30s` flags a peak gap of at least 30 seconds without overriding the decision. Review rhythm and beat quality before using SR minutes for HRV analysis. For research use only.

The [inference package](entrorr_af/) reads signals, filters RR intervals and assigns labels. The [study scripts](study/) reproduce threshold selection and comparisons. [Check peak detection](docs/method.md#check-a-new-recording-format) at the target sampling rate, especially for high-rate ECGs. Assess classification and the fraction of U on independently annotated recordings.

Run `python -m unittest discover -s tests` to check the installation. Cite [the software](CITATION.cff) with the commit used. The [MIT license](LICENSE) covers the code. Obtain datasets under their own terms.
