# Saved-v3 CE and regression decomposition

This is a post-hoc analysis of one sealed v3 ZIP. It reads that ZIP and its own
source files, writes new diagnostic JSON, and imports no model, training,
collocation or autodiff implementation. It does not change the v4 direction,
protocol, candidates or selection. The parent archive SHA256 is hardcoded.

From the repository root, replay into a fresh output directory with:

    python tools/hcsn/feedback_edit_20261221/analysis/decompose.py \
      --parent tools/hcsn/reachable_inverse_20261221/RAW_RESULTS.zip \
      --output tools/hcsn/feedback_edit_20261221/analysis/replay

The retained one-time source-bound calculation is in the results directory.
Existing nonempty outputs are rejected. No automatic retry is performed.
The receipt binds the two source files, input archive, each read archive
member, complete result JSON, environment, single-thread settings and elapsed
CPU/wall time. Timing includes imports after the initial timer and the result
write; the final receipt write and interpreter startup are outside that timer.

## Work accounting

Zero model forwards, body derivatives, model patches and new head-direction
solves are performed. This does **not** mean zero optimization work.
The script solves 16 new ordinary least-squares problems and 16 new
positive-gain, zero-ridge quadratic programs on stored statistics.
Each QP enumerates four active sets; its unconstrained set reuses the OLS
solution. There are 64 actual NumPy linear solve calls, 16 symmetric
eigenvalue estimates and 16 exact rational LDL factorizations.
These post-hoc diagnostics have their own counts/timing. They are distinct
from the already executed native v3 candidate fits and from v4's recorded
zero new regression solves. None of the new diagnostic coefficients is
patched into a model or evaluated on data.

## Mathematical scope

The CE identity and formulas are in the parent METHOD.md, sections 5-7.
Each sample's target decrease, signed realization term, KL remainder and
explicit logit bounds are retained. Force-unit residual MSE is not added to
CE as though the two were the same objective.

Saved binary64 Gram/RHS values are converted to exact dyadic rationals.
The accumulation bound assumes standard rounded binary64 arithmetic, no
overflow, and includes an absolute subnormal-rounding term. It covers the
actual binary64 row values generated and accumulated by the frozen
collocation execution. Complete rows were not saved. It does not bound
unknown ideal-real rows, continuous-law error or neural task error.

The proposed Gram spectral margin uses a NumPy eigenvalue estimate only
to choose a candidate rational shift. Positivity of the shifted matrix is
then checked by exact rational LDL. The true-row Gram perturbation and the
approximate OLS gradient residual enter the lower bound for the minimum.
Exact rational bounds and outward-rounded floating bounds are both saved.
Numerical positive-gain QP KKT residuals are retained separately; their
solutions are auxiliary surrogate diagnostics, not rigorously qualified
replacement models.

## Retained calculation

The source-bound calculation completed with wall time 1.0179161649994057
seconds and CPU time .459273219 seconds under the receipt's stated scope.
These are additional analysis costs, not native model timings.

| v3 scale | Target CE change | Linear realization term | KL remainder | Actual free CE change |
| ---: | ---: | ---: | ---: | ---: |
| 1 | -.0215793540 | .0217543709 | .0008783660 | .0010533830 |
| .5 | -.0108826688 | .0112957324 | .0003798301 | .0007928936 |
| .25 | -.0054646547 | .0057901627 | .0001412653 | .0004667733 |
| .125 | -.0027381661 | .0029464710 | .0000470732 | .0002553780 |

At scale .125 the sum of four unconstrained minimum MSEs lies in the
outward-rounded interval [.007472414832515014,.007472419640040485].
The positive lower bound rules out exact representation of those saved
forced-row targets by their eight-column designs under the stated
arithmetic assumptions. It does not rule out useful neural edits or prove
a body-error bound from aggregate statistics.

## Published result storage

The complete result is published as `results/RESULTS.json.gz`; its uncompressed
bytes match `RECEIPT.json` and `GZIP_IDENTITY.json`. Decompress with
`gzip -dc results/RESULTS.json.gz > /tmp/hcsn_saved_v3_analysis.json`.
This is storage compression only; no calculations were repeated.
