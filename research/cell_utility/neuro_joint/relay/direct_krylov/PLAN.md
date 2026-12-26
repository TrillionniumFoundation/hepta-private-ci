# Adaptive projected gradient directions with paid cross moments

Follow the narrow [line protocol](../direct_line/PLAN.md) and the
[local structural metric](../direct_roots/PLAN.md) on all 24 existing
public arms, root zero. Keep all training labels and the held-out tasks
unchanged. Earlier outcomes are exposed. Bind the source before fitting,
then the fitted state before scoring. No root or direction selection
using target quality.

## Proposed mechanism

Use the existing 8-bit diagonal line initialization and immutable exact
integer rows. All owners retain the same warm point x0, an intercept
direction e0, and all subsequently decoded 8-bit directions. At proposal j
starting from 1, evaluate the usual 8-bit gradient enclosure on the
previous accepted model, then broadcast one new 8-bit direction p_j.
Let T contain e0 and the j directions. At each owner retain the projected
training columns. The response includes binary64 representations of

- all j+1 cross products between A p_j and columns of A T,
- the inner product between A p_j and the initial residual A x0 - y,
- an upper bound on the actual current squared error, and
- only at j=1, the sum of the initial residual.

The intercept squared norm is the already reported row count.
Compute all transmitted dot products as exact dyadic integers before
conversion. The root adds its own exact local terms and the known ridge
contribution. Minimize the measured regularized objective over the whole
current span, allowing the previous coefficients to change. Normalize the
small normal matrix by its diagonal and use a symmetric eigensolve with
relative cutoff 2^-36 on positive eigenvalues. Report every rank loss.
Broadcast all j+1 coefficients as binary32, even if some vanish.

Each owner reconstructs x0 plus the weighted directions in the same order,
then rounds to binary32. Reject unless an independent sum of upward loss
changes plus the exact ridge change is strictly negative. Return the same
one-byte decision as before. Retain past directions even after rejection.
Propagate the prior global residual and nonnegative-loss certificate.
Independently check the unquantized optimal objective in each observed
span against the realized candidate and the final accepted solution.
No claim of exact CG or global convergence.

## Same messages across methods

- The primary uses root-local structural correlations on the first 65
  columns, rho=1, and the earlier global diagonal elsewhere.
- The diagonal control sets rho=0.
- A full-feature control uses rho=1/2.
- A direction alignment control applies the primary metric, then
  permutes the 64 binary history coordinates and 256 lexical coordinates
  separately using a fixed seed 825131. Keep the intercept fixed.

All methods pay identical bytes for each proposal. Stop at the last
complete round fitting C', the new raw-upload comparator. Retain C, the
original bitmap cap, in the ledger. Charge every scale, header, cross
term, repeated coefficient, loss response and decision. Keep the actual
predecessor line and one-shot projected results with their own budgets
as comparisons. Replay a scalar line search under both matched proposal
count and original C' for the primary and diagonal metrics, reporting
their exact lower or higher traffic separately. Compare outcomes within
a matched number of rounds and within a matched maximum upload.

## Evaluation

For all arms and six pair mixtures measure objective changes and
certificate looseness, independent subspace error, clipping and strict
>.5 decisions, target task-weighted Brier, actual bytes, retained
state and total time including setup, integer arithmetic and validation.
Report failures, ties, worst changes and non-improvement. Test whether
the primary beats the diagonal and permuted controls, direct scalar
updates, fixed structural span and full-precision averaged models on
every arm and remains within .001 Brier of centralized fitting. Report
training improvements that do not improve external Brier. Work stays
inside one offline process on public simulations.
