# Independent fixed physics diagnosis: prospective verification plan

Verify the already exposed primary physical-gauge result, without importing its
audit, either original law implementation, Torch or SciPy. No neural forward,
candidate, parameter fit, new scenario, policy evaluation or fresh-pool change.
Read only the immutable original training-final core, independent reference
packet and primary source/results, with before/after byte identity checks.

The independent path uses mpmath at 80 decimal digits for sigmoid/tanh, inverse
raw lift and Gaussian Voronoi masses via reflected erfc differences. Use the
exact dyadic interpretation of stored F64 constants and inputs, with one final
conversion to F64 for each reconstructed parameter/matrix entry. This is a
numerical cross-check of the ideal algebra, not an interval proof of a machine
implementation or of Python/libm/mpmath accuracy.

Replace SciPy's matrix exponential with an independently written fixed
32-term Taylor polynomial and repeated squaring. Scale each matrix to computed
row infinity norm at most 1/8 (giving margin inside 1/4). Do not change degree,
threshold or tolerance after observing results. Check zero, diagonal,
nilpotent, rotation and a two-state conservative generator against independent
scalar exp/sin/cos formulas before processing the research input.

Recompute and report:

- Physical reconstruction for both laws; all seven invariant coordinates and
  all seven learned/reference absolute and relative discrepancies.
- The exact-real admissible scale interval and each of the six frozen raw-lift
  samples at c=0.9,1.05,1.1; reconstructed physical values, invariants, three
  generators and twelve transition tables per sample.
- All four active/reset block choices across twelve drive/duration cases;
  raw and normalized matrix errors, endpoint-sign errors, both first-hit CDFs
  and expected event counts for all three fixed prior distances.
- Identical absorbing generators and first-hit matrices for pairs sharing
  active rows; event counts versus first-hit probabilities from active starts.
- Exact dyadic row sums of the actual stored learned generators, and separately
  of the independently reconstructed reference matrices. Report any nonzero sum
  explicitly. Do not call these literal arrays exact conservative generators.

Predeclared diagnostic thresholds: physical/invariant absolute 5e-14; raw-lift
coordinates absolute 5e-12; generator absolute 1e-10; all transitions and reported
intervention scalar quantities absolute 2e-11. The independent method is expected
to agree well inside these thresholds, but every failure is retained. These
thresholds are numerical diagnostic comparisons, not outward proof enclosures.

Execute once in the existing cloud executor with one low-priority logical CPU,
BLAS threads one, 1 GiB address-space cap, CPU45s / wall60s. Inputs are already
local and approximately1MB; no ROG upload or Colab/Kaggle allocation is needed.
Keep compact complete quantitative outputs and source hashes. The full primary
result is read in place, not duplicated. No rerun or alternate exp/CDF algorithm
is allowed under this plan.
