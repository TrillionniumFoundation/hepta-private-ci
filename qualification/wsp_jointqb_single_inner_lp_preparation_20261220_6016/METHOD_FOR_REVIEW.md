# Joint Q147+B49: one frozen inner-LP proposal

Status: DESIGN/PREPARATION ONLY. No solver, candidate, new forward, or DP executed.
Proposed key: wsp601614-jointqb-inner-colab-20261220-v1

## Purpose and frozen problem

Generate at most one shared F32 output-layer proposal for the complete frozen2288-row problem. Change Q147 and Belief49 together; preserve original BP4 W1/b1 words. This is a new joint problem, not a retry of the proved-infeasible fixed-B Q147 problem. Use current saved H48 plus an exact bias1, original masks/labels/identities, actual BP4, and original reference R. Keep the old LP problem unchanged.

R is the complete17592-byte checkpoint SHA4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429. BP4 SHA1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134. Current H SHA09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f. Full identities and labels remain those of the reviewed diagnostic. Verify W1/b1 identity between R and BP4 before treating the196-dimensional head budget as the full changed parameter budget.

The sole objective is min sum_i u_i, an L1 edit cost for this fixed label target. No label search or claim of globally optimal NDU value. Achieving labels still requires a finite actual-head/Actor and root-value validation contract, separate from this proposal.

## Fixed parameters

tau=1/20 (Belief logit trust radius), eta=1/4 (per-coordinate edit cap), strict-margin seed mu=2^-30. There is exactly one LP and no tau/eta/margin grid. Variables are delta in R^196 and u in R^196, with -u_i<=delta_i<=u_i and 0<=u_i<=eta. Delta Q has147 coordinates and delta B has49.

Use all2288 rows and all legal competitors for their existing fixed winner. First-legal argmax requires > for competitors with smaller action index, >= for larger index. Do not silently strengthen structural equalities by a positive margin.

## An inner polytope for the original radius4 ball

Let d0=theta_BP4-theta_R, exact stored F32 differences. For the unrounded candidate theta=theta_BP4+delta, use
  2*d0.dot(delta)+eta*sum(u) <= rho^2-||d0||^2.
Because delta_i^2<=eta*|delta_i|<=eta*u_i, this implies ||theta-theta_R||<=rho. It permits inward radial motion even if BP4 is near the outer sphere; a tiny box centered at BP4 obtained from4-||d0|| needlessly removes that motion.

For each coordinate define e_i=2^-24*(|R_i|+4)+2^-150 and E=14*max_i e_i. Set rho=4-E. Exact RN32 of theta then differs by Euclidean norm at most E, since sqrt(196)=14, so the stored candidate lies within radius4. This derivation uses rho>0 and the induced |theta_i|<=|R_i|+4; check these conditions. Regardless of this conservative planning bound, re-read actual stored F32 words and compute the full exact squared distance<=16 before any candidate is eligible for further validation.

## Mixed Q/terminal sufficient comparisons

For state s let h_s=(H_s,1), z0_s=h_s B0, d_s=h_s delta_B, and T(z)=tanh(z/2). Write each score as ell_a+beta_a*T, with beta4=-1, beta5=+1, and beta0..3=0. Ell0/4/5=0; ell1..3=h_s(Q0_a+delta_Qa).

At each of2288 frozen z0 values, the exact rational helper yields midpoints t0,g0 and errors eps0,eps1 containing T(z0),T'(z0). Under |d_s|<=tau,
  |T(z0+d_s)-(t0+g0*d_s)| <= eps0+tau*eps1+tau^2/10 = r_s.
This follows from |T''|<=1/(3sqrt(3))<1/5 and Taylor's half-factor. For Q-versus-terminal comparisons require
  ell_a-ell_b+(beta_a-beta_b)*(t0+g0*d_s)
  >= strict_mu + |beta_a-beta_b|*r_s + storage_reserve_ab.
Q/Q and Q/STOP comparisons are already affine and require no Taylor error.

Let eQ_s,c=sum_j |h_s,j|*eQ_c,j, eB_s=sum_j |h_s,j|*eB_j. Use storage_reserve_ab=eQ_s,a+eQ_s,b+|beta_a-beta_b|*eB_s/2, with zero eQ for STOP/terminal. The half factor uses global Lipschitz |T'|<=1/2. This reserves exact RN32 storage error, not actual NumPy exp or BLAS implementation error.

## STOP/Call/Put comparisons

Do not subtract the constant tau^2/10 for comparisons involving only0,4,5. Their ideal score differences are beta_difference*T(z), and monotonicity gives an exact linear sign condition on z. For a strict comparison impose the corresponding sign with mu; for weak, with zero margin. Reserve eB_s for ordinary sign inequalities.

When fixed winner STOP and both terminal actions are legal, the ideal condition is exactly z=0. Put this equality into the LP without symmetric positive rounding reserves, which would create a contradiction. Explicitly mark that equality as requiring an exact posterior check of the stored candidate. Solver tolerance does not prove it and no generic nonzero rounding-error bound can certify exact zero. This ideal equality is NOT a necessary condition for the original floating-point sigmoid, which can round terminal values to zero at nonzero logits.

## Candidate storage and exact posterior checks

Use an integer/Fraction RN32-to-even encoder so a rational theta_BP4+binary64_solver_delta is rounded directly to F32 without a hidden intermediate double-rounding claim. Literal boundary self-checks are explicitly counted. Preserve the entire BP4 file and edit only network.w2/network.b2 byte extents. Decode the emitted F32 words independently of solver residuals.

Check actual196-coordinate R4 squared norm, all2288 logit trust conditions, all ideal action comparisons using exact affine arithmetic and the frozen rigorous Taylor bounds, and every marked exact-zero equality. Record every failed row and the minimum rigorous margin. LP numerical success and small residuals are not certificates.

At most one finite endpoint is considered. A proposal with the exact R4 budget satisfied may be retained as an UNQUALIFIED proposal when an ideal posterior bound fails, with all failures explicit; it has no safe/adopted status and requires separate approval for any actual validation. If every ideal posterior condition passes, its scope is still ideal-inner-certified, not actual-FP or NDU-qualified. No baseline file is overwritten. Failed/unknown solve, no finite endpoint, or radius failure yields no eligible candidate and no retry.

The LP uses tightened trust |h_s delta_B|<=tau-eB_s so stored F32 displacement remains within tau. If any reserve>=tau, abort this frozen design before solver; do not change tau. Exact ideal clipping exclusion follows from ||B-R_B||<=4, ||h||<=7, and |h R_B|<=||R_B||_1, provided ||R_B||_1+28<700. Check the actual pinned R condition.

Keep score-margin and logit-margin minima in separate fields; they are not the same units.

## Fixed computation and resources

One SciPy linprog(method="highs-ds") call, explicit presolve=True, time_limit20 seconds, maxiter20000, primal/dual feasibility tolerances1e-9, edge strategy"steepest-devex". These documented options govern only the approximate proposal solve. No automatic method switch, solver retry, SVD, inverse, QP, training, or gradient. Freeze and record actual NumPy/SciPy/runtime identities; missing required packages fail without installation.

Maximum392 variables. For one fixed winner per state, at most2288*5=11440 comparison rows,4576 trust rows,392 absolute-value rows, and1 inner-ball row, plus variable bounds: at most16409 linear/equality rows. A score row has at most98 nonzeros (two Q heads, or one Q head plus Belief); trust rows have49. Total planned sparse nonzeros at most1346520. Record exact realized counts; these are upper bounds, not a fabricated observed problem size.

Before solve:9152 exact current-H coefficient forms and2288 rigorous tanh derivative/value enclosures. After at most one endpoint:196 exact RN32 parameter conversions,9152 exact stored-endpoint coefficient forms and at most11440 rigorous comparison checks. No extra transcendental call is needed for the posterior Taylor check. Literal RN32 self-checks are counted separately. Actual H/head/Actor/represent/DP/backward/new worlds/new labels remain0 for this proposal worker.

Fit the ordinary v14 child budget: CPUsoft45/hard46s, wall60s, AS1GiB, FSIZE4MiB, NOFILE64, single affinity/nice15. Proposed internal allocation: setup<=12 CPU seconds, single solver wall limit20 seconds, posterior/final work within total40 CPU seconds; enforce setup/overall guards. This is a finite budget, not a measured performance guarantee. The earlier147-variable solver duration does not prove the new solve duration. Timeout, memory failure, missing package, or numerical failure ends the one attempt.

Sparse coefficient arrays use roughly16MiB at the declared upper nonzero count before solver copies and Python overhead; the1GiB hard process limit remains authoritative. Fifteen ordinary private inputs fit well under8MiB: five preparation files (worker/helper/RN32 helper/method/protocol), actual BP4+R, currentH, masks/labels/identities, currentH result/profile, oldQ, original joint_deploy reference. No data are dropped to fit the route.

Save complete proposal/source/input identities, sparse-system hashes, true solver status/iterations/timing, exact posterior result and all violations, optional one checkpoint, and a reproducible rigorous comparison artifact compressed as ordinary storage. Each output<=4MiB, total<=8MiB. Inputs are re-hashed after execution. Standard cloud submission remains root's responsibility.

## Qualification and next decisions

This is candidate planning for an explicitly new current-saved-H contract. It does not certify original exp, row GEMV, mass/bank reconstruction, whole-platform equivalence, unseen worlds, or end-to-end gain. Original current-H differences and old-LP proof remain separate.

Next actual validation may consume the one stored endpoint and saved H for finite head readback without recomputing H, followed by a separately frozen original-Actor/closed-root value contract. Only an actual qualified improvement may enter a new native joint196 profile; the old147-dimensional HIA KKT consumer must reject it. No deployment or old proof binding is inherited.

If the LP is infeasible, only this tau/eta/margin/radius-inner-polytope target failed. It is not a proof that joint Q+B, another safe action set, or a first-layer repair is impossible. An unqualified stored endpoint is never presented as an improved model.

## Sources

Existing joint analytic contract: Hepta_Joint_QB_Convex_Contracts_and_Closed_Action_Sets_20261218_ZH.md,18341B,SHA121c40f752b30bced3cea030dcf0d0c230d10bece9dc153628da300fef16e380; main report section8.22 at private-ci093ed0d.

Original joint_deploy.py:4445B,SHAc91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26. Actual order is row W2@H+b2; sigmoid clip/exp/division; Python float; terminal1-2*p and2*p-1. It is not replaced by an ideal tanh when claiming actual behavior.

SciPy official highs-ds documentation, accessed2026-12-20:
https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs-ds.html
The inspected page identifies v1.18.0; this is documentation identity, not a claim that Colab has that version.
