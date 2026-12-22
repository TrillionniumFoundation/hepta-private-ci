# N10 trust-region minimax: independent mathematical peer

Reviewer: /root/native_review_r20. Conditional review of the precise proposal supplied by policy_geometry_r20; no new optimizer source is qualified here. No optimizer rerun, native actor, H task, Python, Rust or model execution by this reviewer.

## Definitions and spectral bound

At fixed outer q in 90 original-ball whitening coordinates, use actual guard residual r=A p-b, a=epsilon-r and J=derivative of r. The affine violation is a-Jd. The actual selected two-award masks contribute16 rows for each of59 aliases, hence944 rows. Add dummy a_0=0,J_0=0 for max(0,...).

The maximum is unweighted: duplication of an identical physical-node constraint does not change a maximum. Let W contain ORIGINAL INTEGER alias multiplicities, all >=1, and mu>0. With M=J^T W J+mu I, one has M>=J^T J+mu I>0 and

0 <= J M^{-1}J^T <= J(J^T J+mu I)^{-1}J^T < I.

The last matrix has eigenvalues sigma^2/(sigma^2+mu)<1. The dummy row contributes zero. Dividing W by the old1152 normalization invalidates this unweighted bound in general: J=[1],W=[1/2],mu=1/4 yields4/3>1. A weighted-Jacobian inequality is a different statement.

## Trust-constrained simplex dual

Consider P*=min_{||d||<=Delta} [(1/2)d^T M d+max_i(a_i-J_i d)], including the dummy. Assume finite Delta>0. Delta=0 needs the explicit d=0 case.

The epigraph multiplier lambda is in the945 simplex, including the dummy. Without the dummy, the non-dummy multipliers instead sum to <=1. Define b=J^T lambda. The unique quadratic minimizer on the trust ball is

d(lambda)=(M+rho I)^{-1}b,  rho>=0.

The sign is positive. The norm Lagrangian convention is rho/2*(||d||^2-Delta^2). If ||M^{-1}b||<=Delta choose rho=0; otherwise choose the unique positive rho with ||(M+rho I)^{-1}b||^2=Delta^2. In an eigensystem M=U diag(m_k) U^T this becomes sum_k (U^T b)_k^2/(m_k+rho)^2=Delta^2, a strictly decreasing function in the active case. In exact arithmetic max(0,||b||/Delta-mu) is a finite upper bracket. Actual finite code must check the bracket, computed norm, eigensystem and fixed iteration cap.

The concave dual function is

g(lambda)=lambda^T a-(1/2)b^T(M+rho I)^{-1}b-(rho/2)Delta^2.

The final term is required for active trust constraints. Strict feasibility at d=0 with a large epigraph value gives strong duality when Delta>0.

## Dual gradient bound including changing trust activity

By uniqueness and Danskin, gradient g=a-Jd(lambda). Do not positive-part clip this gradient: the dummy and simplex already encode the hinge.

For two minimizers over the SAME ball, their variational inequalities give

(delta d)^T M(delta d) <= (delta lambda)^T J(delta d).

Since M>=J^T J, this implies ||J delta d||^2<=||delta lambda||*||J delta d||, and therefore the Euclidean gradient is1-Lipschitz. More sharply L<=lambda_max(JM^{-1}J^T)<1 follows by inserting ||J delta d||^2<=L*(delta d)^T M(delta d).

This proof handles active/inactive trust transitions without differentiating rho. It applies to one FIXED inner problem: J,M,mask,a and Delta cannot change during this claim.

## Gap and approximate secular solves

For any trust-feasible d and simplex lambda, the exact gap is

(1/2)d^T M d+max_i(a_i-J_i d)-g(lambda)>=0.

If d is EXACTLY d(lambda), it simplifies to max(s)-lambda^T s with s=a-Jd. With an approximate eigensystem/secular solve this expression alone is NOT a certified gap: it is nonnegative for every simplex lambda even if d is wrong, and using a non-minimizer overestimates the inner dual value.

For ANY lambda in the simplex and ANY rho>=0, the following is a valid exact lower bound, without complementary slackness:

D(lambda,rho)=lambda^T a-(1/2)b^T(M+rho I)^{-1}b-(rho/2)Delta^2 <= P*.

For an approximate inverse solve z, H=M+rho I, e=b-Hz and a valid H>=beta I with beta>0,

D_lower=lambda^T a+(1/2)z^T H z-b^T z-(rho/2)Delta^2-||e||^2/(2 beta)

is a lower bound on D. In exact arithmetic beta=mu+rho works. A rigorous numerical certificate additionally needs bounds for scalar rounding, simplex feasibility, residual norm and beta. Otherwise call it a numerical gap estimate.

A bounded approximate inner search can be an experimental heuristic while original nonlinear acceptance remains independent; it cannot certify nonlinear infeasibility.

## Original ball and nonlinear boundaries

Delta<=0.9 times a genuine remaining whitening-ball radius preserves the IDEAL ball by the triangle inequality. Effective reconstruction and policy storage are represented floating-point operations: the unchanged original exact115-parameter metric and projection/rejection checks still decide admission.

If a represented repair changes d, reevaluate its local trust radius and primal objective before reporting a gap. An unconstrained minimizer followed by projection is not generally the constrained minimizer. The proposal's explicit secular trust solve handles the intended trust ball, but subsequent repairs still require observation.

Every outer candidate must recompute the real three-cell union and true worst residual. A frozen branch's affine predictions are not nonlinear success. Future analytic success must still pass native all30-mask/F32/original96/media/cold gates.

## Actual N10 cross-check and scope

Fixed actual result d43e66756b29a438e529793634f06816d7561f5f:
1,112,483 bytes; SHA256 7dbace00f141e8bb303a1cce83fd003b8260cf2d56f2d827d0c027bd7e6eccd2.
Independent journal review515f0dbd45865d9f054e5db6ec99f32c66e4501e:
4,911 bytes; SHA256 4fb5c547f1123a218c2617f5f99add1bc5b610413385d2a6944b217f42df2e32.

All2063 chart IDs are contiguous with one mask vector,1024 accepted/1020 rejected trials,18 derivative charts and one initial chart. Exact BigInt cross multiplication confirms the recorded maximum original-policy metric is strictly below the recorded remaining original-ball bound. This checks receipt consistency, not a replay of every iterate.

Best eligible chart36 has margin -0.0002759670732397357 and hinge loss1.891893311655079e-9. Final chart2063 has lower loss1.2154497799630189e-9 but worse margin -0.00036262495029260045. This supports investigating worst-residual objectives and conditioning; it proves neither feasibility nor infeasibility.

The reported51 active rows/multiplicity64 and h[11] separation gap have not yet been independently reconstructed by this reviewer and are excluded from this endorsement.

Decision: the stated constrained simplex dual and <=1 gradient bound are sound with original integer weights>=1, fixed mu>0, dummy0 and finite positive Delta. New optimizer source, finite-precision gap semantics, actual budget/termination and native success remain unqualified.
