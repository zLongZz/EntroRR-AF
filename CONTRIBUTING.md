# Development and verification

## How the algorithm evolved

Early work compared voting across RR variability, successive differences and entropy. Full-minute rhythm labels exposed a problem with treating every non-AF minute as sinus rhythm. The revised workflow kept a separate unclassified output and preserved the gaps left by rejected intervals. Source comparisons motivated a single corrected entropy score. Detector testing then led to XQRS in R1. The historical detector remained a study comparator.

The transfer study fixed the source cutoff before evaluating the confirmation group. A calibration experiment used separate subjects. A later integration check measured the overhead of adding labels to a workflow with existing peaks. The standalone release keeps these steps separate so evaluation cannot silently tune the default classifier.

## Working on the code

1. Create a topic branch from main. Install an editable checkout with `python -m pip install -e '.[ecg]'`.
2. Reproduce the issue with synthetic inputs in `tests/`. Include the sampling rate, exact array dimensions, expected result and Python package versions. Keep ECGs, patient identifiers and local file paths out of issues and commits.
3. Run `python -m unittest discover -s tests -v` and `python -m entrorr_af --demo`. The tests create temporary synthetic WFDB data and require no database downloads.
4. For numerical changes, compare labels, finite scores, abstention reasons, template counts and gap flags on the same inputs. Document changes to sample alignment, detector, threshold, logarithm order or support rules. Evaluate revised algorithms on held-out data and assign a new version.
5. Submit a pull request explaining the change, tests and limitations. Include aggregate counts only when data use permits it.

## Release checks

Confirm that the wheel imports outside the checkout, the CLI emits valid JSON, and the package and citation versions agree. Inspect the tracked files before publishing. Report the algorithm, threshold, software version and commit separately. The initial release is a standalone extraction of R1 and does not include the local research history.
