# Equal-radius head repair: proposed mathematics and interpretation

This protocol is a new development experiment after prior results were disclosed. It must be frozen before any new fit or model execution. It never claims a fresh holdout.

## Shared objective and parameter space

For the fixed actual HCSN body, X=[H,1] and theta has49 rows and10 columns. All candidates preserve the original2174 protected parameter/buffer words. Let theta0 be the original actual head, T=5Y and D=diag(sd^2,0). Define

F(delta)=||X(theta0+delta)-T||_F^2 + tr((theta0+delta)^T D(theta0+delta)).
G=X^T X+D and g=X^T(Xtheta0-T)+Dtheta0.

Then F(delta)=F(0)+2<g,delta>+<delta,Gdelta>. Since sd>0 and the intercept column is nonzero, the ideal real G is positive definite. Computed F64 sufficient statistics approximate this real quadratic; stationarity/gap diagnostics are not certified floating interval proofs.

All new arms use this same quadratic, full training cohort, starting point, inner radius and final F32 serialization. Existing Adam64 cross-entropy is a context baseline and defines the stored-word norm cap; it is not the same objective or training exposure as these new arms.

## Direct constrained minimizer

For radius r>0, the real convex problem min F(delta) subject ||delta||_F<=r has a unique minimizer. If the unconstrained solution is feasible, mu=0. Otherwise the unique multiplier mu>0 satisfies

delta(mu)=-(G+mu I)^(-1)g, ||delta(mu)||_F=r.

In an eigenbasis of G, norm squared is sum_i ||g_i||^2/(lambda_i+mu)^2, continuous and strictly decreasing when g!=0. One common multiplier is required for the joint490-coordinate ball, not a separate radius per class.

The implementation starts with a deterministic norm bound, obtains a feasible high endpoint with at most64 doublings, then performs64 bisections. It adds a prescribed2^-40 relative multiplier margin and verifies the exact rational norm of the resulting stored F64 delta. This is scalar algebraic root solving, not repeated neural evaluation or neural gradient descent. A numerical failure is terminal, never a license to change the radius or objective.

Independent augmented QR solves
min_delta ||[X;sqrt(D);sqrt(mu)I]delta-[-(Xtheta0-T);-sqrt(D)theta0;0]||^2.
Agreement with the normal-equation result and stationarity are mandatory diagnostics, explicitly subject to their tolerances.

## Shared rounding reserve and actual F32 cap

The outer cap R^2 is computed exactly as a rational sum of squares of the actual F32 Adam-original differences. All comparisons use that exact value, not a printed decimal.

Compute rho_lower with rho_lower^2<=R^2 and rho_upper with rho_upper^2>=R^2 using exact rational checks. For each coordinate the pre-rounding value lies within |theta0_i|+rho_upper. Enclose this magnitude by an upward F32 value and use one full F32 ulp there as a conservative bound e_i for the combined F64 addition and F32 nearest rounding. Normal F32 spacing is vastly coarser than F64 spacing; using a full ulp covers both half-ulp errors. The enclosure must remain finite, and the actual original coordinates are F32.

Let E_upper^2>=sum_i e_i^2, verified with exact rationals. Choose a downward r<=rho_lower-E_upper. For every computed delta with exact ||delta||<=r,

||RN32(RN64(theta0+delta))-theta0|| <= ||delta||+E_upper <= rho_lower <= R.

The implementation nevertheless checks the final490 stored-word differences with Fraction. Every candidate must pass. No test outcome can trigger renormalization, a larger radius, or a second candidate.

This reserve is identical for the direct and gradient arms. The outer cap matches Adam64; it does not claim identical realized norm after quantization.

## Gradient controls

Projected gradient uses the same sufficient statistics. Let L>=||G||2 be an outward maximum absolute row sum bound. Each update is projection onto the same inner ball of
delta - (Gdelta+g)/L.
A prescribed inward projection slack protects finite precision.

Retain the64th step and a continued trajectory capped at4096 total steps or15CPU seconds. The continued arm stops if its computed convex gap
2< Gdelta+g, delta> + 2r||Gdelta+g||
is <=1e-8 times max(1, achieved objective decrease). In exact arithmetic this gap upper bounds suboptimality. Here it is reported as a numerical convergence diagnostic because G, g and reductions are floating; an iteration/time cap must not be labeled convergence.

The continued trajectory is an optimization control, not4096 model candidates. Only its two predeclared checkpoints and the direct solution are materialized; all subsequent native measurements are reported.

## What this can and cannot decide

Actual native train/test outputs, event words, class changes, old-correct breakage and NLL determine observed quality. All three new models get the same native evaluator. A better quadratic objective need not improve classification or NLL. The direct solution may lose to Adam, and every outcome remains valid evidence.

This closes a precise comparison gap: the previous unrestricted ridge changed weights far more than Adam. It does not establish universal superiority of weight programming, global non-degradation, future-data performance, or trading profit. Both neural labels and cached activations are used. The direct arm avoids neural gradient training but is an analytic label-informed head optimization, not data-free GPT knowledge extraction.
