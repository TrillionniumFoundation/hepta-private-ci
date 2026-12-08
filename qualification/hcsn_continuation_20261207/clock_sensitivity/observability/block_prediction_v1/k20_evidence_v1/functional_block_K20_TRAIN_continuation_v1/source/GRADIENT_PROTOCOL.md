# Final K3 stationary-point diagnostic, no refit

Use only original TRAIN state arrays (no target arrays), the immutable completed
K3 NPZ and its sealed recovered metadata. Keep all8 configurations. Do not fit,
run SVD/QR, form a new model, extend K, evaluate future or select a candidate.

Pins:
TRAIN manifest 95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e.
K3 NPZ 3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9.
Recovered JSON c743d06679b9032f60f3ca519997b5170ae494d0351f5b10a0a5ba129b5da585.

Freeze two parameter points per configuration: final (after step6 A) and original
step5 B proposal before QR. Read their saved E=prediction-Y, mesh prediction,
B/A/C, common coefficients and c/d units. q and output_scale remain original;
no statistics are relearned and no TRAIN target array is opened.

Compute analytic data/mesh/ridge gradient contributions for A,B,C under the exact
single objective of BLOCK_OBJECTIVE_PROOF, using saved residuals:
GB=2/n sum Zp^T E Ap^T +2*kappa/m sum dZp^T Em Ap^T
   +2*lambda sum Lp^2 B Ap Ap^T.
GA_p=2/n B^T Zp^T E +2*kappa/m B^T dZp^T Em
   +2*lambda B^T Lp^2 B Ap.
GC=2/n S^T E +2*kappa/m dS^T Em +2*lambda Ls^2 C.
All units, lambda1e-4, kappa10, n512/m256 remain fixed.

Cross-check final GA/GC against 2*original step6 augmented stationarity, and
step5 raw GB/GC against 2*original step5 stationarity. Preserve actual Linf
discrepancy; fixed identity tolerance 2e-10*(1+reference maximum) is only a
numerical check. Store all gradient terms, sums and full arrays.

At the final orthonormal B also compute horizontal GB-B(B^T GB), and the gauge
identity B^T GB=sum GA_p Ap^T. Report absolute Frobenius/Linf and
||sum gradient terms||F / sum||individual terms||F, not a new acceptance gate.
Finite gradients much larger than cross-check roundoff provide numerical
nonstationarity evidence; they do not prove a global optimum or future gain.

No hypothetical gradient step is executed or saved. Nonzero GB algebraically
allows a sufficiently small feasible rank<=3 descent with fixed A/C in exact
arithmetic. It does not eliminate an additional rank3-capacity gap.

16 points total. Record all state/residual array decoding, coefficient products,
16 analytic gradient evaluations, 2 distinct residual contractions (fast/slow)
per data or mesh block, all checks, arrays, wall/RSS. The residuals are derived
from labels: this is not zero supervised computation or new independent N.
Retain the original FAILED job and missing timings, recovery costs and all
HOLD/UNANCHORED/retention NOT_ASSESSED/5+1UNKNOWN boundaries.

