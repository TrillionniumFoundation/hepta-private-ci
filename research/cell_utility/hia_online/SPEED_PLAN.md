# Full joint speed and certification

Primary question: Does online direct fitting still save time on the actual,
coupled, 65-feature objective after costs of producing the sufficient statistics?
Use all 7,725 rows in the original order with a fixed 512-row update block and
one final partial block. Preserve the identical squared objective and a ridge
of 4 on the bias and features. At each prefix compare

* integer recomputation, exact binary float64 matrix products and a binary
  bitmap count using intersections;
* accumulated float64 statistics and direct solve, block Woodbury in the
  smaller of row space and column space where feasible, and a conjugate-gradient
  method reusing the previous weights;
* a gradient baseline differentiating the same linear prediction and loss on
  raw rows. Disclose stopping, residual, agreement and ceiling. If limited by
  runtime, measure a few steps and label those separately, without extrapolating
  to a speed ratio of equally good solutions.

Measure cold final fit and stream updates separately. Quantize only for
evaluation. Exclude archive parsing, prepare row matrices once, include all
conversions thereafter. Check exact count equivalence, final external
predictions relative to direct fit by the same Rust interface, prefix weight
errors, and cost medians with ordered and reversed runs. Record floating point
library thread limits. The input matrix and targets are binary valued. No
claim of learning arbitrary nonlinear features. Do not promote a kernel-only
speedup as a training speedup.
