"""Single-lead ECG adapter for the frozen WFDB XQRS implementation."""
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import inspect
from pathlib import Path

import numpy as np

from .core import _integer, _rate, classify_peaks

UNIT_TO_MV = {"mV": 1.0, "uV": 0.001, "µV": 0.001, "μV": 0.001, "V": 1000.0}
QRS_SHA256 = "ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a"
DEFAULTS = dict(hr_init=75, hr_max=200, hr_min=25, qrs_width=0.1,
                qrs_thr_init=0.13, qrs_thr_min=0, ref_period=0.2, t_inspect_period=0)


@lru_cache(maxsize=1)
def _verified_detector():
    from wfdb.processing import XQRS

    source = Path(inspect.getfile(XQRS)).read_bytes()
    defaults = {k: p.default for k, p in inspect.signature(XQRS.Conf).parameters.items()}
    if (version("wfdb") != "4.3.1" or sha256(source).hexdigest() != QRS_SHA256
            or defaults != DEFAULTS):
        raise RuntimeError("Expected the unmodified WFDB 4.3.1 XQRS source and defaults")
    return XQRS


def classify_ecg(ecg_mv, fs):
    """Classify exactly 60 seconds of 1-D single-lead ECG in millivolts."""
    fs = _rate(fs)
    samples = np.asanyarray(ecg_mv)
    if samples.shape != (60 * fs,):
        raise ValueError("Expected exactly 60 seconds of single-lead ECG")
    if np.iscomplexobj(samples):
        raise ValueError("ECG amplitudes must be real")
    # Convert before filling so integer masks can also represent missing samples.
    if np.ma.isMaskedArray(samples):
        samples = samples.astype(float).filled(np.nan)
    signal = np.asarray(samples, dtype=float)
    if np.isinf(signal).any():
        raise ValueError("Infinite ECG amplitude")
    if np.isnan(signal).any():
        return classify_peaks(None, fs)
    if fs <= 40:
        raise ValueError("XQRS uses a 20 Hz upper cutoff and needs a sampling rate above 40 Hz")
    detector = _verified_detector()(sig=signal, fs=fs)
    detector.detect(verbose=False)
    return classify_peaks(detector.qrs_inds, fs)


def classify_record(record, *, lead=0, start=0, all_windows=False):
    """Read one or all full minutes of a local WFDB record, starting at a sample."""
    import wfdb

    lead = _integer(lead, "lead")
    start = _integer(start, "start")
    header = wfdb.rdheader(str(record))
    fs = int(header.fs)
    if fs != header.fs or fs <= 0:
        raise ValueError("WFDB record requires a positive integer sampling frequency")
    width = 60 * fs
    if start < 0 or start + width > header.sig_len or not 0 <= lead < header.n_sig:
        raise ValueError("Channel or complete 60 s window outside recording")
    stop = header.sig_len if all_windows else start + width
    for offset in range(start, stop - width + 1, width):
        data = wfdb.rdrecord(str(record), sampfrom=offset, sampto=offset + width,
                             channels=[lead])
        if data.units[0] not in UNIT_TO_MV:
            raise ValueError(f"Unsupported ECG voltage unit: {data.units[0]!r}")
        result = classify_ecg(data.p_signal[:, 0] * UNIT_TO_MV[data.units[0]], fs)
        yield {"start_sample": offset, "stop_sample": offset + width,
               "fs": fs, "lead": lead, **result}
