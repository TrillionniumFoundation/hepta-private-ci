# Independent review: analytic observable moments

## Decision and review scope

The theory reviewer independently read the initial and repaired analytic
source, the static optimal-reset argument, moment equations, protocol and
first scientific receipt. The reviewer also read the two-domain value BVP,
separate risk BVP, memoryful Volterra comparison and density/age finite-volume
integration code. No remaining blocking mathematical or implementation
discrepancy was found within the declared model and arithmetic domain.

This review did not rerun a BVP, a Volterra grid, a density grid, a training
loop or any dataset operation. The numerical values quoted below are the
author's preserved receipts. The reviewer independently checked all seven
semantic trajectory-artifact hashes, the four archived initial source roles,
and all source hashes in the new domain/parity receipt.

The final reviewed analytic source has SHA256
`ed2089f219d1934034a400acc6ccf390ac679b96147df90c75049c86081480cb`.
The revised theory has SHA256
`b04967fb5f89c2d939dc578e3aa35f343f42d62fecbaff69c1a44b589078c964`.
Full identities appear in `INDEPENDENT_REVIEW.json`.

## 1. Same-generator value, optimal boundary and cost sensitivity

For kappa<k=sqrt(r/D), the particular solution

\[
P=g_0/r-\gamma\cosh(\kappa(L-y))/(r-D\kappa^2)
\]

has the correct sign and solves the inhomogeneous resolvent equation. The
coefficient A in M1 enforces U'(b)=0; the upper derivative vanishes because
both hyperbolic sines vanish at y=L. The logarithmic derivative of
sinh(kappa*z)/sinh(k*z) is strictly negative, so U'(y)>0 between b and L.
Consequently U''(b)>0 and the continuation value exceeds the intervention
value above b.

The lower physical reflecting endpoint is now explicitly specified. This
makes the comparison with arbitrary policies that continue below b
well-defined, while the boundary-hitting policy stops before reaching it.
The constant extension below b has zero derivative there and at the lower
reflector. Since g is increasing,
g(y)-rU(b)<=g(b)-rU(b)=-D U''(b)<0 in the intervention region. Smooth fit
removes the interface local-time coefficient.

For the verification argument, admissible interventions are nonanticipating
and occur only while active, followed by the mandatory duration d. The cost
is paid at intervention and the inactive continuation value is
exp[-r(d-age)]U(a). There is no unaccounted running reward while inactive.
The bounded state interval and r>0 give vanishing discounted terminal value;
the positive refractory duration bounds the event count on each finite
interval and its discounted sum. These facts supply the usual verification
supermartingale for every such policy, with equality for first hitting b.

At fixed physical y, differentiating the family gives
partial_b U=A_b cosh(k(L-y)). Differentiating value matching must also include
the derivative of U_b(b), whose extra spatial term vanishes by smooth fit.
This gives K'=-A_b[cosh(kZ)-s*cosh(kZ_a)]<0 and dU/dK=-N. The denominator is
strictly positive because b<a and s<1. No division by the zero spatial
smooth-fit derivative is used.

Positive K is checked for the chosen numerical boundaries; it is not assumed
for arbitrary g0/gamma. The risk channel is a discounted hitting or renewal
quantity under this generator and reset rule, not a literal vanilla put.

## 2. Moment and refractory balances

For a fixed physical test function phi(y)=cosh(nu(L-y)), Leibniz
differentiation gives no moving-endpoint term because p(b)=0. Integrating
the diffusion term twice yields

\[
D[\phi p_y-\phi' p]_b^L
 +D\int_b^L\phi''p
=-\phi(b)J+D\nu^2F_\nu.
\]

Both terms at L vanish: p_y(L)=0 and phi'(L)=0. Reset adds phi(a)J(t-d).
Thus M5 has the correct signs and no missing boundary-motion or upper-density
term. The basis functions diagonalize the diffusion **differential expression**
and satisfy the upper reflection condition. They do not satisfy the whole
absorbing/doubly-reflecting Markov-generator domain, so the positive D*nu^2
coefficient is not a positive spectral eigenvalue of that Markov semigroup.
The updated text correctly makes this distinction.

For the refractory weight w(v)=exp[-r(d-v)], integration by parts gives

\[
R_r'=rR_r+sJ-J(t-d).
\]

The plus sign on rR_r is correct: the weight increases as refractory age
approaches release. Combining it with F_k cancels the delayed reinjection:

\[
Q'=rQ-[\cosh(kZ)-s\cosh(kZ_a)]J.
\]

For a moving boundary, the full frozen count N=Q/H(b),
H(b)=cosh(kZ)-s*cosh(kZ_a), consequently obeys

\[
N'=rN-J+{k\sinh(kZ)\over H(b)}b'N.
\]

This confirms the additional denominator-shape term mentioned in the theory.
It is not legitimate to use the fixed-boundary identity N'=rN-J unchanged
when b moves.

The static initial integrals in M9 follow from integrating the triangular
stationary active law. In particular the stable hyperbolic difference used
in code has the correct identity and sign. Substitution into the full count
indeed gives Phi/r. The full value/count observables remain **frozen-family
readouts** of the current active/age law when b changes; they are not the
actual future value/count under an arbitrary nonstationary boundary policy.

## 3. Numerical implementation and its actual validation scope

The propagator implements

\[
X_{n+1}=e^{\lambda\Delta t}X_n
 +\Delta t\,\varphi_1(\lambda\Delta t)f_n
 +\Delta t\,\varphi_2(\lambda\Delta t)(f_{n+1}-f_n).
\]

This is the exact solution for a linearly interpolated forcing, including
lambda=0 via the polynomial limits. It is not an exact time integration of
the original continuum products cosh(nu Z(t))*J(t) when only their time-node
values are supplied. Flux and interpolation errors remain explicit.

The independent density comparison uses physical cell masses with no extra
grid-width multiplier. Its refractory readout averages the exponential weight
exactly within each age bin, consistent with the piecewise constant density
represented by that bin mass. The boundary forcing reproduces the prescribed
physical b at step endpoints. Old endpoint flux and newly emitted mass are
not falsely equated.

The value BVP solves two intervals joined at the absolute reset location,
with value/derivative continuity, smooth fit, upper reflection and nonlocal
reset matching. The risk BVP is separately solved with hitting value one at
b. All three target boundaries, all four Volterra grids and all three density
grids are retained. The first scientific receipt reports 13 passing gates,
maximum unknown-boundary BVP error 7.52e-10, and finest density-versus-Volterra
readout relative trajectory discrepancies approximately
8.14e-5, 1.178e-4 and 3.38e-5 for active C, active h and full frozen N.
These values were inspected, not independently rerun by this reviewer.

The comparison duration is shorter than d, so its reinjection source comes
from the known initial age law. M5-M8 are valid at later times by the analytic
balances, but the recorded numerical experiment should not be described as
a new later-renewal or closed-loop training test.

## 4. Found issues, repair and preserved evidence

The initial implementation's bound k*(L-lower)<=40 did not by itself define
a sufficient finite-output arithmetic domain. The reviewer found two explicit
classes of input admitted by that initial check:

- A very large finite reward amplitude could overflow
  gamma/(r-D*kappa^2), after which channel subtraction could return infinity
  or NaN silently.
- A very small positive frequency could underflow kappa^2 and the hyperbolic
  difference to zero, producing a zero-over-zero stationary moment.

The author preserved the initial analytic source, theory, verifier and
protocol under `initial_source/`, and kept the original scientific result
unchanged. The live patch adds representable derived-coefficient checks,
explicit positive-frequency/eigenvalue underflow rejection, checked arithmetic
and recursive finite-output guards. It also guards a scalar malformed readout
input. These repairs reject the identified failures rather than inventing
finite replacement values or clipping an observable.

The separate `DOMAIN_CHECKS.json` records 14 domain/arithmetic rejections and
66 ordinary-output comparisons against the preserved initial source. All
ordinary outputs are bitwise equal, with maximum difference zero. It does
not rerun the BVP or any scientific Volterra/density grid. The reviewer
checked the patch statically, its source identities and the unchanged original
result hash. The domain/parity calls themselves are the author's recorded
checks; this review does not relabel them as an independently repeated run.

Finite-output guards are not a uniform relative-accuracy theorem for all
ill-conditioned floating-point parameters, especially near a resonant
coefficient cancellation. The module explicitly remains a guarded research
implementation rather than an unrestricted special-function library.

## 5. No conflict with the finite-closure obstruction

The four retained numbers determine these particular readouts **conditional
on the true boundary and flux histories**. Neither J(t) nor J(t-d) is
generated by the moment vector. Distinct initial active densities or age
profiles may share these moments yet have different next flux/release
signals. A full first-passage calculation or equivalent retained history is
still required.

The cancellation in the Q equation removes the delayed-source term from one
observable balance, but it still contains the unknown actual J. It therefore
does not turn Q into an autonomous state or invalidate the earlier
no-finite-closure result. A memoryful Volterra representation can remove the
spatial grid from the *observable evaluation*, while retaining the information
needed for flux generation.

The new reward changes outputs while preserving the bounded zero-drift
generator/reset dynamics. Its smooth finite-parameter readouts are compatible
with the separately established positive-delay finite-horizon Frechet
framework. This does not yet supply a trained memoryful-Volterra network,
a full new JVP/VJP implementation for these readout moments, a memory
benchmark, or measured training/generalization superiority.
