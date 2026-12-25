# Can one policy attain both root optima on the same instruments?

The [two continuous portfolios](fluid-training.json) on 7,680 training rows
are already known. Repeated estimation on this law is a deterministic
optimization test with the prices and learned opportunities frozen.
Do not tune this optimization against evaluation people.

For each of the 24 opportunities let F and B be constant and moving root
utilities in the **same** transformed root units. Their maximizers are
unchanged by the increasing root inverse. Compute
a feasible lower estimate of each separate maximum. Upper bound the
maximum of (F+B)/2 on the common feasible polytope, with the same initial
information and prices. If the mean lower estimate exceeds the mixed upper
bound, the maximizers cannot intersect. Report the difference and the
corresponding lower bound on each optimizer's regret when scored by the
other criterion. Keep all cases, including those with inconclusive intervals.
Numerical margins and any optimizer failures must remain visible.

The curvature construction for the separate problems can be used at any
common feasible point. Add supporting affine coefficients **before** taking
the linear maximum. Compare the crude separate-tangent upper bound and the
bound obtained by paying for changing risk with conditional loss curvature.
Recover the cross-pricing table on the two actual deployed integer actions
as a diagnostic. No extrapolation to the optimization of the neural weights
or to a preference learned from people.
