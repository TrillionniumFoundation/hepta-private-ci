# Complete HX equity and same-generator regenerative cell — v1

This protocol is written before executing the new composition. Its execution
must be scheduled by the parent so that it does not overlap the ROG paired
timing window. The deliverable is a scalar, fixed-coefficient mathematical
reference, not a coupled network, a GPU kernel, or a new general theorem.

## Model contract and historical scope

The financial parameters and original endogenous boundary are those of the
frozen complete finite-maturity `hx_price_gradient_v4.py`. In active log-distance
coordinates the process is `dX = nu dt + sigma dW`, with
`nu = r - delta - sigma**2/2`, on the half-line `X > 0`. On a lower hit it pays
`K`, waits `tau > 0` with zero running reward, and restarts at log-gap `a > 0`.
Every episode uses the same generator and the original HX running cash flow
`f_b`. Debt maturity remains a cash-flow parameter; it is not the episode length.
The prescribed initial state is active, so `x > 0`; boundary limits are separate
reported identities, not an unannounced atom-at-zero convention.

Writing `E` for the killed HX equity, `beta=(nu+sqrt(nu**2+2*sigma**2*r))/sigma**2`,
`H(x)=exp(-beta*x)`, `s=exp(-r*tau)` and `rho=1-s*H(a)`, the cell returns

    U^K(x) = E(x) + H(x) * (s*E(a)-K)/rho,
    N_r(x) = H(x)/rho,
    j(t) = sum_(n*tau<t) h(x+n*a, t-n*tau),
    M(t) = sum_(n*tau<t) F(x+n*a, t-n*tau).

`N_r` is the discounted expected number of all lower hits, including the first;
it is not a probability or a vanilla put. `j` is an expected event density and
`M` is an expected event count. For positive drift the defective hitting law is
retained without conditional renormalization. `rho` is evaluated with `expm1`.

The classical renewal-resolvent identity is already present in related work.
The exact historical semigroup source is commit
`23b96089518a3f0ceca5678d86e4944559b07b32`, pinned in
`history/semigroup_source_23b960/SOURCE_MANIFEST.json`. Its `MODEL.md` explicitly
states that original HX equity is not consumed by that differentiable network.
Its finite-generation law and the 20261208 reflected/gauge reward-reset models
remain prior work. This increment connects the full frozen HX equity evaluator
to its own half-line regenerative law and audits the joint derivative graph.
It does not claim first discovery of regeneration or the finite sum.

## Input and derivative semantics

Exactly one initial coordinate is supplied: an independent `log_margin`, or a
fixed physical `physical_value`. The latter uses the v4 high-precision boundary
and `x_theta = -b_theta/b`, `x_V = 1/V`, computed before boundary rounding.
Reset `a` is always an independent log-gap, so its physical reset point moves as
`b(theta)*exp(a)`. Every scalar output and each `j/M` sample supplies derivatives
with respect to all nine financial parameters, `a`, `tau`, and the input.
Independent-cost mode additionally supplies the partial derivative in `K`.
A declared direction can contract this same complete gradient into a JVP.
Times are external observation points held fixed during differentiation.

In matched mode `K(theta,a,tau)=s*E(a)`, its derivatives are retained and `U=E`
is evaluated by that exact identity. Thus original boundary smooth fit is
preserved and the matched total derivative of `U` is the derivative of `E`.
In independent mode `K` is a separate finite scalar. Then `U_K=-N_r`,
`U(0)=(s*E(a)-K)/rho` and `U_x(0)=-beta*(s*E(a)-K)/rho`. Choosing the same numeric
cost at one point does not make its parameter derivatives those of matched
mode. At exact matching, with `K` held constant,

    U_theta|K - dU_matched/dtheta = N_r * dK_matched/dtheta.

Financial parameter changes also change the HX running cash flow and boundary.
These are total family derivatives, not envelope derivatives at fixed reward.
No independent optimization of the HX boundary is asserted.

## Fixed qualification roster

Use exact binary64 input values converted by `mp.mpf(float)` in an independent
80-decimal-digit oracle. The oracle is the archived original closed HX resolvent
(`ExactBinaryCell`, based on the original `he_xiong_reference.py`), not the v4
local/blended numerical implementation. Perturbed oracle parameters retain
their multiprecision values. Gradients use `mp.diff`; the candidate never does.

Three financial/reset cases are fixed:

1. `r=.08, delta=.02, sigma=.23, coupon=6.39, principal=61.68, maturity=.2,
   recovery=.6, tax=.27, liquidity=.01`; `x=.02, a=.1, tau=.2037`.
2. The original `Parameters()` defaults, explicitly
   `r=.05, delta=.02, sigma=.25, coupon=6, principal=100, maturity=2,
   recovery=.6, tax=.25, liquidity=.02`; `x=.05, a=.15, tau=.2`.
   This case has negative log drift and is not retrospectively replaced if an
   admissibility or numerical condition fails.
3. The known negative-continuation control:
   `r=.08, delta=.02, sigma=.23, coupon=6.39, principal=61.68, maturity=.02,
   recovery=.6, tax=.27, liquidity=.2`; `x=.02, a=.1, tau=.2037`.
   Its positive smooth-fit root does not establish a lawful nonnegative equity.

For each case, use both its explicit `x` and fixed physical
`V=float(b_oracle*exp(mp.mpf(x)))`, materialized once before differentiation.
Also use case 1 at fixed physical `V=float(b_oracle*exp(mp.mpf(1e-14)))` to test
the v4 near-boundary chain. These give seven input entries. No state is built
from the candidate's rounded boundary.

Each entry has three predeclared cost treatments: matched; independent `K=1`;
and independent `K` set once to the candidate's matched numeric cost, then held
constant when differentiating. The last treatment is an explicit derivative
semantics check, not an independent source for financial truth. All 21 entries
and their costs are retained.

For every entry, compare `E(x)`, `E(a)`, `K_matched`, `N_r`, `H_r(x)`, `rho`,
`U`, the boundary policy value and its log-margin slope against the independent
oracle. Compare all financial/reset/delay/input gradients of `U`, `N_r` and
`K_matched`, plus independent `K` derivatives, using `mp.diff` of the complete
oracle composition. Repeated cost-independent oracle quantities may be cached;
no candidate or failed row is skipped. Report absolute, normalized
`abs(error)/(1+abs(reference))`, and nonzero relative errors.

The fixed scalar gates are normalized value error <= `2e-9` and gradient error
<= `2e-7`. In the extra near-boundary entry, matched `U=E` additionally retains
the v4 nonzero relative value and input-gradient gate `1e-8` (absolute `1e-28`
when the oracle value is exactly zero). For all seven inputs, the negative
control sign and its failed local necessary condition must be preserved;
no price clipping, root substitution, or “admissible” promotion is allowed.

For each of the seven inputs, evaluate time-domain activity once in matched
mode at `[0, .01, tau, tau+1e-12, .51, 1.2]`. Compare both `j` and `M` and all
11 financial/reset/delay derivatives plus the input derivative against
independent 80-digit reflection formulas and `mp.diff` through the same
financial-to-process mapping. This includes the derivative of refractory delay
at generation onset. Use normalized value gate `1e-9`, gradient gate `1e-8`.
Independent-cost modes must produce identical activity and zero `K` activity
derivatives. The first two cases must retain their declared opposite drift
signs; no defective-law renormalization is allowed.

One fixed JVP direction uses financial components
`(.001,-.002,.01,.03,.2,.01,-.004,.003,.001)` in the dataclass order
`(r,delta,sigma,coupon,principal,maturity,recovery,tax,liquidity)`,
`a=.002, tau=-.003`, input `.001` for explicit x or `.03` for physical V,
and `K=.01` only in independent mode. Compare candidate JVPs to the dot product
of independent oracle gradients, with the same normalized gradient gate.

The renewal reference is twofold: reuse the already qualified exact finite-sum
implementation with its explicit five derivatives, and for the first two
explicit-x cases run the complete causal birth-history recursion on fixed
steps `.02, .01, .005` to horizon `1.2`. Report all flow/count/delay discrepancies
against the composed cell. These coarse meshes have no new retrospective gate;
the independent multiprecision derivative checks provide the fixed gates.

## Execution, failures, and limits

Candidate sources and dependency hashes are frozen before execution. The runner
uses create-only output, records Python/library/platform versions, source
identities and total wall/process CPU cost, and exits nonzero if a declared gate
fails. No speed comparison or repeated benchmark is requested here. It may
report elapsed qualification cost only; that includes the expensive oracle.
The mathematical validity of a smooth-fit root is separate from numerical
agreement. Positive values at a finite roster do not prove global optimal
stopping/QVI/transversality. A negative candidate remains a signed formal
resolvent and is labelled accordingly. A change to drift by neural feedback,
moving boundary, stochastic or learned within-episode parameters, arbitrary
reset law, or population coupling requires a different generator/value model.
This implementation supplies an auditable single-cell computational graph; it
does not establish trainability or task quality of a multilayer HCSN.
In particular the matched value has identically zero reset-gap and delay
derivatives, so a value-only loss cannot identify those two parameters. The
firing-count/activity outputs supply additional sensitivities, without proving
that a chosen finite dataset makes the whole parameter vector identifiable.

## Pre-execution boundary-message traceability addition

The same 21/42 roster and all gates above are retained. The interface also
returns the original free boundary `b` with its nine derivatives and JVP,
directly tracing the chosen v4 entry's `b/db` numerical representation. Input,
reset-gap, refractory-delay, and independent-cost partials of `b` are zero.
It returns the physical safety margin via stable `b*expm1(x)` and its complete
boundary/coordinate chain, rather than subtracting nearly equal rounded values.
These two outputs are included in the existing value/gradient/JVP comparisons
against the original 80-digit boundary and margin, using the unchanged gates.
Fixed physical V retains HP geometry; explicit x retains the frozen v3 b/db
entry. This precision distinction is returned as metadata.

For fixed financial parameters, `b` does not depend on the initial neuronal
input. Transmitting only b therefore loses that input dependence. A margin or
activity message can retain it; making financial parameters input-conditioned
would define an additional composition, not an already implemented coupled
network in this reference.
