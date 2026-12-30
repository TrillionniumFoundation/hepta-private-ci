# Independent single-row audit evidence

This package audits the four original fixed candidates without fitting, selection, or model forward execution.
All 24 archived native-F32 score groups have a unique correct argmax. Exactly 12 real-softmax probabilities are
at least the exact rational 9/10, and exactly 12 are strictly below it. The large unbounded single-base-row edit
does not replace earlier constrained-edit failures. Read the Chinese report and all four/24-row tables.

The public result is SHA-bound to the original private inputs, construction archive, executed source manifest,
and native score archive. Private rational witnesses and model arrays are intentionally separate. Full post-native
weight buffers were not archived; preservation evidence includes declared-buffer reconstruction and executed
source/runtime byte checks. Numerical inverse-GELU brackets remain floating diagnostics.

## Reproduce the derived report

Run `python source/report_one_row_audit.py --root .` from this package. It only reads the fixed public audit.
An identical existing derived file may be retained; a different existing file is rejected.

## Reproduce the private audit with authorized original evidence

The audit depends on Python 3 and NumPy, plus the included standard-library rational helper.
Use `python source/audit_one_row.py --help` for explicit paths and required protocol/source/seal/native hashes.
The original frozen construction source tree, original input and input manifest, candidate archive/seal,
and native arrays/results must be supplied from their authorized private evidence set. The output directory
must be new. The auditor creates an exact private witness with mode 0600 and a separate public summary.

This report package is a derived artifact. Its creation does not rerun construction or native replay.
