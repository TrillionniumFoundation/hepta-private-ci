# Result entry: finite direct editing with supplied internal targets

Read [FINDINGS.zh-CN.md](FINDINGS.zh-CN.md) for the completed first qualification
and [SCIENTIFIC_SUMMARY_SANITIZED.json](SCIENTIFIC_SUMMARY_SANITIZED.json) for
structured metrics. The original pre-execution README, protocol, roster and
source manifest remain byte-for-byte frozen.

The first and only candidate/reference qualification passed 1332 checks:
eight synthetic QPs, four actual controller edits, and 24 actual/independent
fixed-point pairs. The maximum normalized numerical root error was about
`2.46232e-16`. Mixed supplied targets still had physical-boundary fit error
as large as `.37901503`; this is preserved. Passing these checks is not exact
interpolation or task-label training.

The independent saved-data audit also passed on its first attempt. It rebuilt
all 1,332 gates, 168 KKT systems and 912 error-budget fields using the standard
library and 160-digit Decimal arithmetic. No candidate, oracle, pricing
forward or root solve was rerun. See [POST_EXECUTION_REVIEW.md](POST_EXECUTION_REVIEW.md)
and [POST_EXECUTION_AUDIT.json](POST_EXECUTION_AUDIT.json).

## Reproduce the qualified calculation

The source layout is the `math/` directory containing this module and its
frozen siblings. Install the versions recorded in [requirements.txt](requirements.txt)
in a disposable Python environment, then run from the math root:

```sh
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python -B hx_direct_gain_edit/qualify.py --output /tmp/hx_direct_gain_edit_new_result.json
```

The chosen output must not already exist. The qualifier checks all 30 source
pins before numerical imports. It retains failed cases and returns a nonzero
code if any declared gate fails. A new result will have different timing and
timestamp fields; it is not expected to hash identically to the original result.
No remote compute or task data are needed for this small mathematical roster.

## Evidence layout

The complete first-run evidence is under `hx_direct_gain_edit/` relative to the
raw-evidence root: `RESULT.json`, `RUN_RECEIPT.json`, `stdout.log`, `stderr.log`
and the frozen `SOURCE_MANIFEST.json`. The source checkout keeps the manifest,
receipt, reviews and summary; the 3.58 MB full result stays in the evidence
archive. [EVIDENCE_POINTERS.json](EVIDENCE_POINTERS.json) lists exact sizes and
SHA256 identities so either layout can be checked before postprocessing.

## Reconstruct the original saved evidence

The auditor deliberately checks the original result SHA. It audits the
archived first-run record, not a new qualifier output with different timing
fields. From the math root, use the actual location of the raw-evidence root:

```sh
python -B hx_direct_gain_edit/audit_evidence.py \
  --math-root . \
  --result /path/to/raw-evidence/hx_direct_gain_edit/RESULT.json \
  --receipt /path/to/raw-evidence/hx_direct_gain_edit/RUN_RECEIPT.json \
  --output /tmp/hx_direct_gain_edit_saved_audit.json
```

The audit output is create-only and the auditor needs only the Python standard
library. The original [POST_EXECUTION_AUDIT_RUN.json](POST_EXECUTION_AUDIT_RUN.json)
preserves its first invocation and cost. Its result is an evidence-algebra
check; saved high-precision prices are not regenerated.

The evidence distinguishes the exact analytical contraction from the floating
composite map. The inverse, forward, gain/design and boundary materialization
discrepancies all enter its target-error ledger. Zero backward calls do not
mean zero factorization, pricing or root-solving work, and these single small
timings provide no BP training-speed comparison.

The value channel is net regenerative U including external costs. Half of the
24 actual returned states have negative U; these values remain in the record.
They cannot be relabeled as an always-nonnegative equity call. This module edits
five parameters of a single controller, not the separate 26-parameter Torch
network or a task-trained multimodal model.
