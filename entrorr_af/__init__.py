"""EntroRR-AF. Fixed-threshold R1 window classification."""
from .core import K0_THRESHOLD, classify_peak_train, classify_peaks
from .waveform import classify_ecg, classify_record

__all__ = ["K0_THRESHOLD", "classify_peaks", "classify_peak_train",
           "classify_ecg", "classify_record"]
__version__ = "1.0.1"
