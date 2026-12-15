# From a 60 s window to one label

A waveform window contains exactly 60 × fs samples of one lead in millivolts. XQRS runs independently in each window. When R peaks are supplied, the detector is skipped. Both paths use the same decision function. Use a real-valued one-dimensional array and an integer sampling rate in Hz. The 20 Hz cutoff in XQRS requires a rate above 40 Hz. This is a filter constraint, not a validated range. A NaN or masked sample yields a missing-source U. Complex amplitudes, unmasked infinities, invalid dimensions and invalid peak coordinates raise errors.

For the original v1.0.0 tag, convert masked inputs explicitly with `np.ma.asarray(ecg_mv, dtype=float).filled(np.nan)` before classification. The original array conversion could discard the mask.

## RR filtering and matching

1. Form differences of consecutive raw peaks within the half-open window. Accept durations from 0.30 through 2.00 seconds, inclusive. Check the bounds in samples to avoid rounding. Keep both endpoints.
2. Compute the mean μ and population standard deviation σ of all retained intervals in seconds. Use tolerance r = 0.2σ. Detect a constant sequence using integer lengths.
3. Start each template at three consecutive retained RR intervals that share their original endpoints. A rejected interval breaks the run. Triples can overlap and triples in different runs can be compared.
4. For each unordered pair of distinct starts, count a short match B if the absolute differences at positions one and two are both at most r. Count a long match A if position three also matches. This ensures A ≤ B.
5. When support is sufficient and A is positive, use natural logs and the correction below.

$$
S = -\ln(A/B), \qquad E = S + \ln(2r) - \ln(\mu) = S + \ln(0.4\,\sigma/\mu).
$$

The implementation keeps the original order of arithmetic operations. Larger E values favor AF. K0 was selected on the source dataset. At exactly **−1.5665878482992692** classify as AF. Smaller finite values yield SR.

## Decision order

| Condition, evaluated in order | Output | State or reason |
| --- | --- | --- |
| Missing source | U | `source_missing` |
| No peaks, one peak or no surviving RR | U | `zero_source_peaks`, `one_source_peak`, `all_rr_filtered` |
| Fewer than 30 retained RR | U | `insufficient_rr` |
| Zero population variance | U | `zero_variance` |
| Fewer than 28 starts or 378 candidate pairs | U | `insufficient_templates` |
| B < 5 | U | `insufficient_short_matches` |
| A = 0 after the above checks | AF | `zero_long_matches`, E = +∞ |
| Finite E | AF if E ≥ K0, otherwise SR | `finite` |

The JSON representation stores null for nonfinite or missing E. Inspect `entropy_state` before interpreting null. A 30 s peak gap is a quality flag, independent of the decision. An entire minute without detected peaks has a gap of 60 s. For missing source data the gap is unknown.

## Check a new recording format

- Confirm the lead, native sampling rate, voltage scale and continuity. WFDB files can use V, mV or microvolts. The array API expects mV. Retain missing samples in place. Zero filling or dropping rows can change the result.
- Verify `peak_count` and `max_gap_s` against representative waveforms before running a cohort. A different sampling rate may change the detected peaks. If you have verified peaks, use the peak API with their original sample indices.
- For one complete minute, pass `None` to `classify_peaks` when the source is missing and `[]` when the detector ran but found no peaks. Batch peak coordinates alone cannot distinguish these cases. Keep missing windows separate in the analysis.
- Evaluate AF, SR and U against the target dataset’s own reference definitions. A successful import establishes no accuracy estimate.

A sampling-rate check used channel 0 of all 23 AFDB waveforms, with 60-second windows starting at 1 and 20 minutes. Relative to the original 250 Hz signal, repeating XQRS after `scipy.signal.resample_poly(x, 2, 1)` at 500 Hz gave the same label in 42 of 46 windows. At 1,000 Hz (factor 4), 29 of 46 labels agreed. XQRS found no peaks in 0, 2 and 14 windows at 250, 500 and 1,000 Hz, respectively. Scaling the original peak indices and sampling rate together preserved all 46 decisions at both rates. This checks sensitivity to resampling. It does not measure performance on native 500 or 1,000 Hz recordings.

## Interpreting waveform warnings

WFDB 4.3.1 can report `divide by zero encountered in divide` when XQRS normalizes a local segment whose computed norm is zero during initialization. Keep the warning visible. Check the waveform, detected peaks, retained intervals and decision reason for that minute. The warning does not itself assign a label. Matching a previous run establishes reproducibility, but it cannot validate the detected beats.

An SR output identifies a candidate minute. Regular ventricular timing can occur in other rhythms. Check rhythm and beat quality independently before downstream HRV analysis.

## Reproducibility notes

The waveform adapter verifies the WFDB version, the SHA-256 of the XQRS source module and its configuration defaults. If verification fails, reinstall the unmodified WFDB 4.3.1 distribution. Changing the detector or the window alignment may change the RR series. Validate any such change separately.

The normalization follows the short-series entropy correction described by [Lake and Moorman](https://doi.org/10.1152/ajpheart.00561.2010) and [Liu et al.](https://doi.org/10.1088/1361-6579/aacc48). The support rules, common template starts and threshold above define this implementation.
