# Independent in-session mathematical review

These are independent checks performed by the root and sibling research agents in this session on 2026-12-08. They are not external peer review or a claim that every numerical experiment was independently rerun. The proof assumptions and limitations remain those stated in each source document.

## Whole-right-half-plane certificate

The sibling weight-training agent independently recomputed equations (14)–(20) of `outer_stability/WHOLE_RHP_SMALL_GAIN.md` and matched their terms to `verified_small_gain.py`. It checked the occupation/reset contributions in `1+2H*`, the `jg/v` term, the whole-half-plane ratios `W/(W-c_lambda)` and `W/(W-r)`, the renewal denominator and square-root inequalities, and the maximum-modulus extension. It found no blocking error. This review upheld only the original boundary H-infinity/L2 and characteristic-zero scope.

## Periodic FIFO rebase

The sibling independently checked §3 of `long_cache/PERIODIC_REBASE.md` against the actual unchanged Torch expression. It confirmed the coefficient defect `a*w_j-w_(j-1)`, the conservative five-operation roundoff bound, the blockwise geometric sum, the mass-cache bound, and the implication that a bounded nonnegative complete FIFO also bounds every new birth. Two clarifications were incorporated: the empty coefficient-defect maximum at one age bin is zero; derivative equivalence in physical coefficients requires the common exponential relations to remain enforced. The 166 neural-parameter qualification keeps those physical coefficients fixed.

## Explicit renewal poles and shifted half-plane

The root independently reviewed §§2–5 of `outer_stability/RENEWAL_SPECTRUM_AND_MARGIN.md`. The sibling separately read the same sections and `shifted_margin.py`. Both found no blocking error in the exhaustive quadratic-root argument and principal-branch choice, the simple-pole argument, corridor monotonicity, shifted square-root tail, delayed active terms `E*A`, age terms `E+delta` and `1+E`, the radius-101 half-disc geometry, or the weighted boundary gain `100/29`. This establishes the stated boundary transfer scope on `Re(s)>=-.05`; neither review inferred a full-state theorem from that certificate alone.

## Complete weighted linearized law

After the separate state-space argument was written, the root and sibling independently read §§3–7 of `outer_stability/FULL_LAW_LINEAR_STABILITY.md`. They checked the uniform stretched-exponential frequency tail for the renewal contour shift, pre-release active/age bounds including small times, the occupation norm `P*`, the constants `K_g` and `M_beta`, and zero-total-mass semigroup convergence. Both verified

`S = C pi - partial_b pi = (j/v)(chi-pi)`

and its active and age signs, which turn the reset-distribution derivative into a bounded weighted-state input. They also checked the nonzero initial boundary identity

`Zdot = lambda H z0 + s H g0`,

the impulse-response H2 bound, the direct term in `sH`, and the Cauchy–Schwarz/stable-ODE conversion into pointwise state estimates. Neither found a blocking mathematical error. The resulting claim is weighted exponential stability of the **complete linearized scalar-neuron law** at the two specified half-line stationary branches. It does not establish nonlinear stability or stability for arbitrary linked networks.

The numerical qualification accompanying this argument uses an alternate exponential-initial-law resolvent and agrees with the original susceptibility at 48 complex components to below `2.43e-104` at 110-digit precision. This was an independent algebraic construction within the theory work, not an independently operated numerical replication by the reviewers.

## Remaining nonlinear topology issue

`outer_stability/NONLINEAR_STATE_TOPOLOGY.md` retains a short-time joint-differentiability obstruction for the prescribed reset-law family in weighted L1. It prevents treating a generic C1-semiflow assertion as an automatic consequence of the linear theorem. The proposed later-time or stronger-topology routes are future proof targets, not results of the above reviews.
