# Reflected reset channels: full physical-parameter JVP protocol

Written before implementation execution. User date: 2026-12-09. Create-only
work; original historical files and every earlier qualification remain frozen.

## Confirmed prior gap and exact model

The retrieved latest 20261208 dual_channel_closed_form source provides b/y
derivatives with D/r/c/L/a/d fixed. Its README explicitly says D/r/c/a/d
gradients are absent. The gauge_nonlinear_generator README also explicitly
does not provide training gradients for D/r/d/delay/geometry; its alpha
extension is not a replacement for these six parameters. The latest
continuation's moving double-absorbing corridor is a different boundary law.
This search is limited to retrieved text and inventories, not a priority claim
over every unexamined branch.

Keep the original model: zero active drift, diffusivity D, upper reflection
at L, lower intervention threshold b<a<L, fixed absolute reset a, positive
refractory duration d with no running reward, discount r, reward y-c.
The value family always compiles its matching cost K(b,p). Do not call these
derivatives fixed-K policy derivatives or claim a connection to the current
moving double-absorbing-wall flux module.

## Implementation scope

Forward-mode analytic JVP in p=(D,r,c,L,a,d), boundary b, and one explicit
coordinate. For active fields, support fixed physical y and fixed ALE x with
y=(1-x)b+xL. Include U, C=U-U(b), first-hit h, repeated-count N, K and the
renewal denominator.

For age fields, make remaining time u versus elapsed age xi explicit:
the remaining-time interface takes u as an independent coordinate; the
elapsed-age interface uses u=d-xi. Already-paid event
cost/count bookkeeping is excluded from future age value. Define
G_U=e^(-ru)U(a), G_C=G_U-U(b), G_h=e^(-ru)h(a),
G_N=e^(-ru)N(a). Verify release matching with the active field at reset a,
including its moving evaluation site and the elapsed-age moving endpoint.

Provide an unnormalized active+age cell-mass readout JVP, including supplied
mass, site, boundary and physical-parameter directions. It is a readout
derivative, not a derivative of unimplemented population dynamics.
No finite differences or mpmath.diff may implement JVPs.

## Fixed parameter roster

Rows below are (D,r,c,L,a,d,b):

1. (1,.3,1,1,.9,1.755,0)
2. (.07,1.2,2,1.4,1,.13,-.2)
3. (2,.015,2,1.5,.7,.35,-.4)
4. (.6,1e-8,1.3,1.2,.8,.27,-.1)
5. (.001,2,1.7,1.5,1,.7,-.3)
6. (.4,.03,4,4,3.5,.2,2)
7. (.6,1e-8,.5,1,.8,.27,0)
8. (.3,.7,1,1,1e-7,.23,0)
9. (1,1,1,1,.8,.4,0)

For each, active x fractions are 0,1e-10,.07,.5,.93,1. Use these for both
ALE and once-rounded physical y inputs, preserving the distinct input points:
108 active cases. Age fractions 0,.25,.8,1 in both remaining-time and
elapsed-age semantics give 72 age cases. Every case checks four channels,
six parameter derivatives, b derivative and coordinate derivative.

At physical_y exactly b/L or elapsed_age exactly d, independent two-sided
b/L/d perturbations can leave the API's admissible domain. The oracle's
analytic-extension derivatives there are boundary trace derivatives, or
admissible-direction derivatives, not unrestricted two-sided domain
derivatives. Interior shape differentiation uses the ALE chart; release
differentiation moves the elapsed-age endpoint with d. Keep all endpoints
and all original gates rather than deleting these informative trace cases.

Also check each row's compiled K gradient, release identities, already-paid
firing jumps, physical/ALE coordinate-chain identities and two full cell-mass
readout JVPs (one per age coordinate). Retain a negative control omitting the
elapsed-age d-to-u path.

## Independent reference and gates

Use 80-digit mpmath expressions built directly from the original hyperbolic
solutions and nonlocal renewal denominator, all inputs from exact binary64
values. mpmath.diff validates derivatives independently of forward mode.
No Torch is assumed or used. Verify original source values separately;
do not use the candidate as the oracle.

All value/derivative normalized absolute errors must be <=2e-8, normalized
by 1+abs(reference). For every nonzero reference of magnitude >=1e-26 also
require relative error <=2e-7. Below this resolution floor, report relative
errors when meaningful but make no uniform relative-accuracy claim.
Release/chain/readout normalized error gates are <=2e-8. Report structural
zeros and numerical cancellation explicitly; do not clip negative values.

Report actual wall time, environment, source hashes, individual rows and
all failed gates. No task training-speed or all-domain precision claim.
Before first numerical execution, notify the root agent to avoid its quiet
timing window; use only this Linux reference, not cloud allocations.
