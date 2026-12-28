# R16 residual certificate experiment protocol

Recorded before R16 numerical runs. R15 results are known development observations.
Upstream commit: `791783001fdc277486e13fbbafed48560306b1fc`.
Baseline: `qualification/decentralized-cell-learning-r15-20261213/recursive/replay.py`.
Dataset: R13 `wsp/cases.npz`, SHA256 `118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`.

Question: can an exact residual bound replace R15's fixed `1e-8` gap heuristic?
For `G=lambda I + X^T X`, `T=X^T Y`, `W*=G^-1 T`, candidate `Q/D`, and
`R=GQ-DT`, a positive pairwise integer gap `m=x^T(Q_a-Q_b)` certifies the
same ordering under W* if `m*m*lambda*lambda > (x^T x)*||R_a-R_b||^2`.
Equal candidate score and equal residual columns certify an exact tie. First
maximum is the target tie rule. All witness comparisons use integers.

An integer state tracks binary-row additions and removals. The ridge lower bound
comes from those exact rows, never a rounded floating Gram matrix. No arbitrary
epsilon contributes to acceptance. This does not authenticate source permission.

Two numerical profiles are measured separately:

- `binary64_exact`: each finite binary64 weight is transcribed exactly to a
  common power-of-two denominator; scores use exact dot products.
- `q24_exact`: nearest Q24 with ties away from zero. For binary input plus
  bias, exact integer scores equal one-accumulator Q24 affine arithmetic.
  This 27-output research head is not the native CellHeadV1 deployment, which
  has a 16-action cap. No native/HIA execution is claimed here.

BLAS argmax and Cholesky are measurement comparators, not exact proof oracles.
Small-system tests use independent Fraction Gaussian elimination. They cover
near/exact ties, full withdrawal, stale/wrong candidates, nonfinite rejection,
and Q24 arithmetic. Refusal is allowed and counted.

Real-data replay reuses all 15,607 rows, 87 accounts, ridge16, original row order,
withdrawal seed8315 and batch widths1,8,64,256. Predictions precede additions
and follow removals. On refusal, the Cholesky result is a measured fallback;
only a separately successful residual certificate makes its action certified.
Report certified, fallback-certified, and still-uncertain decisions separately.
When RHS is exactly zero the exact ridge solution is zero and first-index tie
is directly certified, regardless of accumulated recurrence error.

Costs include row accounting, updates, weight conversion, exact residual
construction, exact decisions, and actual fallback. Report CPU and wall time.
The first full pass uses one timing repeat; further repeats require a concrete
interpretation need. All rows are already exposed. New user data, teacher calls,
production effects, model adoption, useful-work rewards, and chain activation
are outside this experiment. This closes a numerical acceptance condition only.
