# Distributed direct fitting under a per-arm raw-upload cap

Follow up the [sharded readout](../direct_shards/PLAN.md) with its
same 24 public arms, 321 features, order and task ownership. Do not
count repeated feature seeds as extra data. Reuse the prior split,
coefficients and observed scores only as fixed references. Lock code
before fitting and fitted states before scoring.

## Resource contract

Each arm's total cap is the previously serialized seven remote raw
uploads, including owner counts, labels and 20-byte frames. Worker
zero owns the root and its own rows. Count all seven copies of every
broadcast direction, seven responses, all headers, setup messages,
scales and a mandatory final validation round. Simulate the actual
in-memory application encoding and decoding of every vector. Do not
send remote rows to the solver. Timing is single-process, separate
from the eight-process study. Exclude serving costs and external
client replay input as in the owner-upload reference. No claim of
privacy for vector messages.

Compare all twelve fixed variants. The primary uses signed 16-bit
vectors with a shared binary64 scale per vector, diagonal
preconditioning and initialization by averaged local heads. Other
variants cross those settings with signed 8-bit or ordinary
binary32, identity preconditioning and zero initialization. Round
signed codes to nearest even with symmetric extrema. Use 321 lanes
for every vector. Preserve positive definiteness of the exact
operator $A^\top A+4I$, including a penalized intercept.

## Steps and costs

Initial packets include a four-byte local row count and either a
local right hand side or the previously defined locally regularized
solution. Preconditioned variants include the diagonal of the local
Gram. Initialize the diagonal by summed unpenalized diagonals plus
four. For a warm start, spend one communication round to form the
initial residual from the transmitted average. Do not spend this
round on a zero start. Reserve validation bytes first, then run the
maximum number of complete rounds fitting the cap. In each search
step broadcast a quantized direction. Each owner computes its
local matrix product on that direction and returns it in the selected
encoding. Update the approximate residual and conjugate direction
at the root, using the decoded direction. Stop on zero residual,
nonfinite or nonpositive curvature with explicit accounting.
No monotonicity or classical exact-CG convergence claim with these
quantized products.

For validation round the final model to binary32. Send it independently
to all seven remote owners. Each computes its unregularized normal
equation residual exactly on its binary32 training rows, using dyadic
integers, then returns 321 rounded binary64 numbers. Include a
conservative rounding enclosure, the exact root contribution and
the ridge term. Derive a certificate for suboptimality and coefficient
error using the ridge eigenvalue floor. Verify the certificate against
exact residuals in the trusted audit. Charge validation time separately
and within total. Do not select variants using validation or held-out
costs.

## Outcomes

Report objective gap bound, drift from the direct central solution,
residual accuracy, actual uplink and downlink costs, round counts,
timings and all stops for every arm. Evaluate clipped held-out Brier,
strict >.5 hit and decision changes with equal target task weights.
Compare the primary to the averaged and merged heads. Test whether
the primary beats model averaging in every panel and stays within
.001 Brier of centralized fitting in every panel in absolute value.
Also report any feasible variant with exact threshold agreement
over all 24 arms. Label all nonprimary outcomes exploratory.
