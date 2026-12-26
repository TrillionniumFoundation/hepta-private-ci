# Source-support refinement of the frozen population-tail design

This is a new planning version. All v1 files, pilot means/variances, candidate words, candidate thresholds, two grids and confidence accounting remain unchanged. The user has authorized continuing research. This item allocates or launches no new samples; that execution boundary is not an authorization blocker.

## Source induction and floating point allowance

The completed source audit binds the original `initial`, `legal`, `due_request`, `successor` and `validate_public` AST. Initial budget is three and broken is false. Only READ consumes budget and creates a pending request. A request completes once; only failure sets broken. REPAIR requires broken and clears it. Thus repairs ≤ failed completions ≤ READs ≤3, while at most six continuing actions incur latency. With domain maxima, fee ≤3p+3c+6ld. These are generator support constants, not observed pilot extrema.

The audited 128 control fixtures cover 9,646 abstract states and 16,332 legal completion edges; actual charge words are in state keys. This supplements the induction, without executing a policy. Existing charge error cancels in each after-minus-before difference. Six products, twelve additions and six differences give at most24 relevant operations below magnitude2. The conservative error24·2^-52 is below2^-40. The largest audited charge errors are17/2^57 and41/2^57. V2 verifies source identities and arithmetic without rerunning the audit.

Consequently loss belongs to [-1,U], with U=1+exact_fee+2^-40. IID uses75660473739824331/144115188075855872 for exact_fee; OOD uses151320947479648665/144115188075855872. Balanced pooled uses max(U_iid,U_ood), not the average width.

## Coordinate support and the unchanged tail lower bound

Write f_pi(eta)=eta+20 E[(loss-eta)_+|world]. For every parent eta and frozen candidate eta_c in [-1,3], the difference is in

\[
[\eta-\eta_c-20(U-\eta_c)_+,\quad \eta-\eta_c+20(U-\eta)_+].
\]

Its width is B_eta=20((U-eta)_+ +(U-eta_c)_+). Both endpoints can be attained by opposite deterministic losses at -1 and U; finite rational mixtures lie inside. If both thresholds are ≥U, f_parent-f_candidate=eta-eta_c deterministically, so width and variance are zero. If only the parent threshold is ≥U, the candidate term can still be random. Paired mean width is2(U+1); calls width stays12. Every implemented width is computed as an exact Fraction and then rounded upward to binary64.

The grid still spans [-1,3]. Its upward-rounding argument uses F(eta+d)-F(eta)≤d, so min_grid F_parent lies at most h above its true minimum. A fixed candidate threshold upper-bounds candidate CVaR. Therefore the simultaneous population improvement lower bound remains

\[
L_{risk}=\min_{\eta\in grid}\left\{\bar X_\eta-\sqrt{2s_\eta^2\log(2M/\alpha)/n}-\frac{7B_\eta\log(2M/\alpha)}{3(n-1)}\right\}-h.
\]

The 24 groups share M=3·2·2·2·(4097+2)=98,376 coordinates; alpha=1/20 and log upper76/5 remain. The two nested grids share coordinates, so their union adds no additional points. J_lower=L_mean+L_risk/4+L_calls/100 uses the same event. A nonpositive post-grid pilot margin is reported as infeasible, never repaired by an unplanned grid.

[Maurer–Pontil, Theorem11](https://arxiv.org/html/0907.3740v1), HTML lines219–235, states “a vector of independent random variables”; its proof also treats nonidentical distributions. A fixed balanced independent draw therefore permits the original pooled treatment. Pilot-fixed thresholds, policies and sample count must precede future outcomes. V1 contains the exact sign, sharp-grid and coverage checks; v2 does not reinterpret exposed pilot results as fresh evidence.

## Bounded search correction and numerical interpretation

Aquinas identified a generic v1 doubling bug: cap14 can be crossed without testing12 or14. For a zero-variance coordinate with margin7/10, width3 and logarithm1, the smallest sufficient even total is12. V1 incorrectly reports its cap; v2 clamps the upper half-count to floor(cap/2), tests it, then bisects. Odd caps, too-small caps, deterministic coordinates and positive variance are checked against exact finite enumeration. The frozen v1 helper is executed only to retain the counterexample. All144 original plans are recomputed from their existing aggregate moments at their unchanged2^40 cap to establish that their reported counts were unaffected.

Only support widths change in the new numerical projections. Effect sensitivities remain1,1/2,1/4 with v1's uniform risk-coordinate shift and fixed pilot variances. These are conditional planning scenarios, not power guarantees or achieved confidence. The old15-label348.035247325CPU/512-world rate is a historical linear cost reference. It excludes future tail-coordinate postprocessing and does not measure a new four-policy evaluator or cloud price. Stream moments in any future implementation instead of storing a large worlds-by-grid array.
