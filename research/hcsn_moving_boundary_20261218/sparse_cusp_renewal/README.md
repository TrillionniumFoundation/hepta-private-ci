# Fixed-macro sparse cusp renewal

This implementation reorganizes the existing corrected renewal quadrature on
a fixed macro-boundary family. The derivation and complete amplitude/shape
adjoint are in [SPARSE_CUSP_THEORY_ZH.md](../aggregate_renewal/SPARSE_CUSP_THEORY_ZH.md).
The existing uncorrected aggregate qualification does not qualify this map.

## State and inputs

`SparseCuspProfile` fixes a uniform time grid, a positive integer-grid refractory
delay, spatial quadrature, and strictly increasing integer macro indices
including 0 and N. `theta` contains one boundary height per macro index.
Macro slopes are computed directly from these heights and durations. No
small-beta threshold removes structural knots.

The base density receives h J releases using the **corrected** intensity.
For each structural interior knot j with j+d<N, one normalized unit density
rho is born from the reset atom at j+d. Its contribution to later intensity
is beta[j] J[j] E[age] times the unit first-hit flux. Unit densities are
retained even when beta[j]=0. Knots with j+d>=N have no reachable unit density
but remain in the corrected count and its gradient.

`initial_margin` and `reset_margin` are positive **relative** coordinates.
An application with absolute initial state V0 should form V0-theta[0] in its
outer differentiable graph. Supplying an independent relative margin does
not implicitly differentiate that absolute-coordinate transformation.
Drift is finite and sigma is positive. Theta, both margins, drift and sigma
have first derivatives; times, macro locations, delay, cutoff and grid do not.

## Joint differentiable outputs

`evaluate` returns a read-only full-window tape. `manual.vjp` accepts an
intensity vector upstream and a separate scalar count upstream.
`torch_bridge.SparseCuspRenewal` exposes the pair `(intensity, corrected_count)`
as CPU FP64 tensors through one first-order custom backward.

The count weights depend on beta. Replacing the count output with a fixed
weighted sum of intensity loses the direct beta chain. The backward also
retains derivatives of zero-valued correction amplitudes and of the
normalization-independent unit states. Higher-order derivatives and
terminal-density upstreams are not supported.

## Acceptance and numerical scope

All actual count and reinjection weights must be strictly positive. Their
age ranges differ, so their checks are separate. The count check is evaluated
first and can reject a late knot that has no effect on this window's intensity.
Local mass/upper-tail checks apply to the nonnegative base and unit densities.
These checks differ from the old solver's cumulative per-cohort guards.

The old solver takes interpolated fine boundary values and then differences
them. Repeated macro slopes and that fine-difference graph may differ by
floating-point rounding. Qualification compares both actual graphs on their
common accepted domain, without pruning small differences in beta.

`maximum_absolute_signed_flux_correction` measures the net signed correction,
not cancellation among individual terms. Finite/nonnegative guards and local
mass checks do not provide a relative cancellation-error bound or global
continuum accuracy. Terminal base/unit masses are diagnostic states, not the
old `active_mass` or a new global conservation identity.

## Storage and qualification

With A reachable structural knots, full histories require O((A+1)NM) named
array storage and dense propagation requires O((A+1)NM²) arithmetic. The
independent profile budget includes conservative O(M²) and O((A+1)M)
workspaces and is checked before grid construction. It is not a process-RSS
measurement. A growing number of macro knots removes the asymptotic advantage.

The frozen forward panel is described in [FORWARD_PROTOCOL_ZH.md](FORWARD_PROTOCOL_ZH.md)
and [forward_protocol_v1.json](forward_protocol_v1.json). The separate first-order
panel is [vjp_protocol_v1.json](vjp_protocol_v1.json). Each formal runner requires
a published full source commit and a fresh output directory; existing result
directories are rejected. Static source checks do not imply numerical success.

The separately published [forward results](FORWARD_RESULTS_ZH.md) pass all
20 stages; [first-order results](VJP_RESULTS_ZH.md) pass 108 coordinate
comparisons, eight rejection checks and one loss-decreasing update. Both
formal panels use published source 1130d276cc1ef48f0f2415dda4fb3464b9fd43cc.
Their fixed N=8, M=128 scope does not establish arbitrary-profile accuracy
or measured speed. In the reset cases, saved histories are smaller while
the new conservative total array estimate is slightly larger than the old one.

This is a single-window research operator. Cross-window checkpoint state,
online macro creation, trainable refractory delay, GPU/HIA execution and
full-network task performance require separate work.
