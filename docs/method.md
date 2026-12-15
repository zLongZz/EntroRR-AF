# From a 60 s window to one label

A waveform window contains exactly 60 × fs samples of one lead in millivolts. XQRS runs independently in each window. When R peaks are supplied, the detector is skipped. Both paths use the same decision function. A waveform containing a NaN yields a missing-source U. Infinities, invalid dimensions and invalid peak coordinates raise errors, as do detector failures.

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

## Interpreting waveform warnings

WFDB 4.3.1 can report `divide by zero encountered in divide` when XQRS normalizes a local segment whose computed norm is zero during initialization. Keep the warning visible. Check the waveform, detected peaks, retained intervals and decision reason for that minute. The warning does not itself assign a label. Matching a previous run establishes reproducibility, but it cannot validate the detected beats.

An SR output identifies a candidate minute. Regular ventricular timing can occur in other rhythms. Check rhythm and beat quality independently before downstream HRV analysis.

## Reproducibility notes

The waveform adapter verifies the WFDB version, the SHA-256 of the XQRS source module and its configuration defaults. If verification fails, reinstall the unmodified WFDB 4.3.1 distribution. Changing the detector or the window alignment may change the RR series. Validate any such change separately.

The normalization follows the short-series entropy correction described by [Lake and Moorman](https://doi.org/10.1152/ajpheart.00561.2010) and [Liu et al.](https://doi.org/10.1088/1361-6579/aacc48). The support rules, common template starts and threshold above define this implementation.
