# Exact observable moments for an elementary value/risk family

## 1. Purpose and the retained infinite-dimensional information

The complete population has a moving absorbing boundary, upper reflection,
reset after a fixed refractory period, and an absorption flux J. In general,
finitely many ordinary moments do not determine J. That obstruction remains.

This construction instead asks which analytic **observables** can be advanced
exactly once the actual boundary and flux histories are supplied. Choosing a
reward in a fixed physical basis that diagonalizes the diffusion differential
expression and satisfies the upper reflection condition produces elementary
value and risk channels whose population readouts need only a few moments. The
flux still has to come from the full first-passage/Volterra problem and the
initial population law. A memoryful Volterra representation is an alternative
representation of that information, not a finite-state closure.

These cosh functions are not eigenfunctions in the domain of the complete
absorbing or doubly reflected Markov generator. In particular they need not
vanish at b or have zero derivative at the lower endpoint. The positive
coefficient D*nu^2 in the moment balance is therefore not a claimed positive
eigenvalue of a contractive Markov semigroup. The absorption term in (M5)
is precisely the missing boundary contribution.

All formulas below use the same zero-drift generator as the bounded
regenerative model, so its already stated positive-transmission-delay
existence theorem is not invalidated by changing an output reward. No drift
or reset rule is modified. The running reward here differs from the earlier
linear reward. Old audio checkpoints and their analytic feature definitions
are not modified by this construction.

## 2. Static optimal-reset problem and elementary solution

Let the physical diffusion generator be `L=D d²/dy²`, with `D>0`, discount
`r>0`, reflecting upper endpoint L, reset position a, and refractory time
`d>0`. The underlying controlled diffusion is reflected at the fixed lower
endpoint `lower` as well; the optimal policy stops first at `b>lower`, so this
additional endpoint is never reached under that policy. Specifying it makes
the comparison with arbitrary policies that continue below b unambiguous.
Distinguish the endpoint L from the generator in the formulas. Choose
positive reward amplitude gamma and frequency kappa such that

\[
0<\kappa<k=\sqrt{r/D},\qquad
g(y)=g_0-\gamma\cosh(\kappa(L-y)),\qquad
s=e^{-rd}.
\]

For a candidate boundary `lower < b < a < L`, write `z=L-y`, `Z=L-b`, and

\[
P(y)={g_0\over r}-{\gamma\over r-D\kappa^2}\cosh(\kappa z),
\quad
A(b)={\gamma\kappa\sinh(\kappa Z)
       \over(r-D\kappa^2)k\sinh(kZ)},
\quad U_b(y)=P(y)+A(b)\cosh(kz).
\tag{M1}
\]

Direct substitution gives `(D d²/dy²-r)U_b+g=0`, `U_b'(L)=0` and
`U_b'(b)=0`. The reset cost for which this boundary satisfies value matching is

\[
K(b)=sU_b(a)-U_b(b).
\tag{M2}
\]

The numerical example reports only boundaries with positive K. Positivity
of a cost is a separate admissibility check; the formula does not guarantee
it for arbitrary choices of `g0`, gamma and geometry.

For fixed `Z>0`, the ratio `sinh(kappa z)/sinh(kz)` is strictly decreasing on
`z>0`: its logarithmic derivative is
`kappa*coth(kappa*z)-k*coth(k*z)<0`. The inequality follows because
`x*coth(x)` is strictly increasing for positive x. It follows from (M1) that
`U_b'(y)>0` for `b<y<L`; both endpoint derivatives vanish. In particular,
`U_b''(b)>0` and `C_b(y)=U_b(y)-U_b(b)` is positive inside the continuation
interval.

Extend U constantly to the intervention region below b. On that region,
`g(y)-rU_b(b) <= g(b)-rU_b(b) = -D U_b''(b) < 0`, since g is increasing.
Above b, continuation equality holds and `U_b(y)>sU_b(a)-K`. The extension is
C1, so its generalized Itô formula has no local-time coefficient at b.
Reflection at either endpoint contributes no boundary derivative. Augmenting
the state by refractory age gives value `exp[-r(d-age)]U_b(a)` while inactive.
The bounded physical interval and positive discount give transversality;
positive d prevents infinitely many reset events in finite time. The usual
verification supermartingale then bounds every admissible stopping/reset
policy, with equality for hitting b and waiting through d. Thus (M1)-(M2)
describe an optimal-reset family under these explicitly stated dynamics and
reward, rather than merely a pair of named activation functions.

## 3. Risk, renewal and exact cost sensitivity

The same-generator discounted first-passage factor and repeated-event count
are

\[
h_b(y)={\cosh(kz)\over\cosh(kZ)},\qquad
N_b(y)={\cosh(kz)\over\cosh(kZ)-s\cosh(k(L-a))}.
\tag{M3}
\]

The denominator is positive: `cosh(kZ)>cosh(k(L-a))` and `0<s<1`.
Here h is a first-passage transform and N is a discounted renewal count,
not a vanilla put payoff. They follow from the reflecting ODE and
`N(b)=1+sN(a)`.

At a fixed physical y,

\[
A_b=A\,[k\coth(kZ)-\kappa\coth(\kappa Z)]>0,
\quad \partial_b U_b(y)=A_b\cosh(kz),
\]

\[
K'(b)=-A_b[\cosh(kZ)-s\cosh(k(L-a))]<0,
\qquad {dU\over dK}=-N_b.
\tag{M4}
\]

This gives the nondegenerate local inverse from an admitted cost to b and
the same exact cost sensitivity as the earlier linear-reward family. There
is no division by the zero smooth-fit derivative `U_b'(b)`.

Changing b in this family changes its associated K. For a time-varying
boundary the formulas below compute frozen-family observables of the actual
law. They do not replace the backward equation for the true optimal future
value of an arbitrary time-varying policy with fixed cost.

## 4. Exact finite observable equations conditional on the true flux

For a sufficiently regular moving-boundary population, let

\[
p_t=Dp_{yy}+J(t-d)\delta_a,
\quad p(t,b(t))=0,\quad p_y(t,L)=0,
\quad J(t)=Dp_y(t,b(t)+).
\]

Define active mass and fixed-physical-basis moments

\[
M=\int_b^L p\,dy,\qquad
F_\nu=\int_b^L\cosh(\nu(L-y))p\,dy.
\]

Leibniz differentiation has no moving-limit term because p(b)=0. Two
integrations by parts have no upper-density term because the test function's
derivative at L is zero. Consequently, for any positive fixed frequency nu,

\[
\dot M=-J+J(t-d),\qquad
\boxed{\dot F_\nu=D\nu^2F_\nu
 -\cosh(\nu(L-b(t)))J(t)
 +\cosh(\nu(L-a))J(t-d).}
\tag{M5}
\]

This holds for nonmonotone b as well. It does not assume a stationary law,
replace transient J by a stationary rate, or neglect the boundary-motion
term of an arbitrary test basis. The fixed physical basis and its reflecting
derivative are essential to the cancellation.

Only `M,F_kappa,F_k` are needed for active readouts:

\[
\langle C_b,p\rangle=
 [g_0/r-U_b(b)]M-{\gamma\over r-D\kappa^2}F_\kappa+A(b)F_k,
\]
\[
\langle h_b,p\rangle={F_k\over\cosh(kZ)},\qquad
\langle N_b,p\rangle={F_k\over\cosh(kZ)-s\cosh(k(L-a))}.
\tag{M6}
\]

The refractory density satisfies `rho_t+rho_age=0`, with inflow J and
outflow `J(t-d)`. A fourth moment

\[
R_r=\int_0^d e^{-r(d-v)}\rho(t,v)\,dv
\]

satisfies

\[
\dot R_r=rR_r+sJ-J(t-d).
\tag{M7}
\]

The full frozen value is the active value plus `U_b(a) R_r`. The full
frozen-family discounted-count readout, including currently refractory
particles, is

\[
\mathcal N(t)={F_k+\cosh(k(L-a))R_r
                    \over\cosh(kZ)-s\cosh(k(L-a))}.
\tag{M8}
\]

For a fixed future boundary this is an expected future discounted event
count. When b varies, (M8) is a frozen-family readout of the actual law,
not the future count under the entire changing policy.

The numerator Q has the exact identity
`Q'=rQ-[cosh(kZ)-s*cosh(k(L-a))]J`: delayed reinjection cancels. This does
not close J; it is an observable balance law. With fixed b, it reduces to
`N_total'=r N_total-J`. With moving b an additional denominator shape term
appears in the quotient derivative and must not be omitted.

## 5. Initial law, numerical implementation and limits

For the continuum stationary law at b, put `Z=L-b`, `Z_a=L-a`, and
`Phi=[d+(Z²-Z_a²)/(2D)]^{-1}`. Exact initial integrals are

\[
M=\Phi(Z^2-Z_a^2)/(2D),\quad
F_\nu={\Phi\over D\nu^2}[\cosh(\nu Z)-\cosh(\nu Z_a)],\quad
R_r=\Phi(1-e^{-rd})/r.
\tag{M9}
\]

In particular, the full stationary expected discounted count is `Phi/r`.
For an arbitrary initial law these moments must be integrated from that law;
they do not contain enough information to reconstruct its later flux.

The executable conditional propagator solves the diagonal linear moment
equations exactly for **linearly interpolated moment forcing** over each
time interval. Numerical flux, boundary interpolation and the choice of
forcing interpolation still introduce errors in an actual simulation. No
positivity clipping or renormalization conceals them. The prototype explicitly
rejects extreme parameters outside `k*(L-lower)<=40`; the mathematical
identities are not limited by that implementation bound.

The independent numerical check uses the already frozen reflected Volterra
solver for a prescribed nonmonotone boundary, and a separate conservative
density/age finite-volume solver for direct integral readouts. The interval
is shorter than d so the initial refractory law supplies a known constant
source; no hidden renewal approximation is needed for this check. This is a
limited verification of the new readout representation, not a new closed-loop
network experiment. The proof of (M5)-(M8) covers reinjection at later times
under the stated regularity, but that broader dynamics is not separately
simulated by this particular receipt.

The possible benefit is removal of the spatial grid **from these observable
readouts**, when a separately validated memoryful flux solver is used. The
reference Volterra discretization remains quadratic in temporal nodes and
stores the required history. There is no measured training or large-model
advantage yet. A finite set of moments, by itself, still cannot replace the
full population or its first-passage history.
