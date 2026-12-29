# Independent static review: finite-block circuit edit budget V1

Reviewed original: `dynamic-circuit-finite-budget-v1.md`, 2,882 bytes, SHA256 `49519fbfcbeb7246590bf68736f83784e9a69dd52d510a6e7dff50724f29bdcf`. Reviewer: runtime_loop. The complete note and its dynamic tracking V2 antecedent were read. No numerical control, model, optimizer, Rust target, or scheduling experiment was executed for this review.

## Result

The finite-horizon admission formula, its substitution into the drift budget, and the positive-contraction logarithmic block bound are valid. One sentence needs a narrow qualification: a cap strictly smaller than the steady-state cap when E0 > tau requires 0 < kappa < 1 at a finite positive k. When kappa = 0, the cap equals tau after one covering block. This does not invalidate the stated admission formula.

## 1. Exact condition for the envelope

Take finite nonnegative E0, R, tau and a in [0,1). The envelope is

    b(R) = R + a max(E0-R,0).

It satisfies b(R) <= tau if and only if

    R <= min(tau, (tau-a E0)/(1-a)).

For R >= E0, b(R) = R. If R <= tau, the second cap also holds because a E0 <= a R. Conversely either cap already requires R <= tau. For R < E0, b(R) = a E0+(1-a)R; imposing the second cap gives this bound <= tau. In this region b(R) >= R, so feasibility of the envelope also requires the first cap.

The note only claims sufficiency; the characterization above confirms that it has not lost an additional branch for E0 below R. The factor 1-a is strictly positive because k >= 1 and 0 <= kappa < 1. The k=0 case must remain separate.

With R = R0 + K delta, K > 0 and delta >= 0, an admissible drift exists for this envelope precisely when R_cap >= R0, and its largest value is (R_cap-R0)/K. A negative value must not be clamped to zero and reported feasible. The note correctly states that failure of this sufficient envelope is not physical impossibility.

For later k, a decreases while max(E0-R,0) remains nonnegative. Thus the same envelope cannot increase. A gate accepted at the registered horizon also establishes the later-block envelope, under the unchanged dynamic theorem assumptions.

## 2. Strictness and zero contraction

If E0 > tau and 0 < a < 1, then

    (tau-a E0)/(1-a) - tau = -a(E0-tau)/(1-a) < 0.

This proves strict tightening at any finite positive k when 0 < kappa < 1.

The V1 sentence claiming strict tightening without that qualification includes an exception already allowed by its definitions. For kappa = 0 and any k >= 1, a = 0 and R_cap = min(tau,tau) = tau, independent of E0. Thus the cap is exactly the steady-state cap, even when E0 > tau. The requested correction is only to that sentence; all displayed formulas and the dedicated kappa=0 paragraph remain valid.

At k=0, the actual initial bound E0 decides whether the initial condition meets tau. One must not evaluate a 0/0 cap or identify the looser envelope max(E0,R) with an unavoidable actual initial error.

## 3. Earliest positive covering block

Under 0 < kappa < 1, E0 > tau, and R < tau, both E0-R and tau-R are positive, and their ratio lies strictly between zero and one. Solving

    kappa^k <= (tau-R)/(E0-R)

requires dividing by the negative log(kappa), which reverses the logarithmic inequality. Hence k is at least the stated positive real ratio of logarithms, and its ceiling is the first integer block established by exact arithmetic.

If R = tau < E0 and 0 < kappa < 1, every finite positive a contributes a(E0-R) > 0, so the envelope remains strictly above tau. If kappa = 0, a single covering block instead gives the envelope R and permits equality R=tau. If E0 <= tau and R <= tau, every positive block is already covered.

The implementation warning is necessary: floating logarithms near an integer cannot by themselves certify an earliest admissible block. A verified inequality or outward rounding supplies a safe bound; verifying the preceding integer is additionally needed if an implementation advertises exact minimality rather than merely sufficiency.

## 4. System interpretation

The proof's block index is determined by its fair-update coverage and age assumptions, not by model-call count or wall time. The finite horizon, a valid initial-history bound, the shared norm/domain, and the adjacent complete-map drift budget must be specified before evaluating the outcome. A successful local head objective decrease does not establish any of those assumptions.

The separate current-proxy residual may use a retained exact drift prefix and actual latest update records. It must retain their original parameter clocks and materializations. That posterior certificate does not retroactively establish a prospective fair scheduler or the finite-block horizon.

These conclusions are algebraic. They do not claim a physical convergence measurement, training acceleration, useful-work reward, or completed production owner.

## Evidence

The binding retains exact original bytes of the V1 note and dynamic tracking V2. The review's file-copy/hash job is metadata work only. No values were generated by a numerical runner, and this static exception is not described as a failed experiment.
