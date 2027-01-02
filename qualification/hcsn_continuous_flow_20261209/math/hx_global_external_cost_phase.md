# The full positive-cost range and the no-intervention phase

This extends the local external-cost corollary within the same frozen HX
cash-flow model. It keeps the original financial boundary b0, debt schedule,
generator, physical reset a>0 and positive refractory delay tau fixed. It
does not reprice financial debt when the neural intervention boundary moves.
The action set contains intervention followed by forced waiting, or continued
activity; it has no free permanent abandonment action.

The assumptions are exactly the conservative recovery domain of
`hx_matched_reset_global_optimality.md`. In particular delta>0, r>0 and
sigma>0, and `R < min(p,c_coupon/q)`. The source for x<=0 is explicitly

\[
f(x)=\delta b_0e^x+f_-,\qquad
f_-=R-[(1-\pi)C+p]<0.
\]

No new numerical results are claimed here. The local qualification, when
reported separately, must not be described as validating this entire range.

## 1. Exact negative-side continuation extension

Let eta, gamma and D be as in the main theorem, let `s=exp(-r tau)`, and
write `H(x)=exp(-gamma x)`. The particular ODE solution that agrees with
the original equity E for x>=0 and has Eext(0)=Eext'(0)=0 is, for x<=0,

\[
\mathcal E(x)=b_0e^x+\frac{f_-}{r}
 +A_-e^{-\gamma x}+B_-e^{\eta x},
\]

\[
A_-=\frac{(1-\eta)b_0-\eta f_-/r}{\gamma+\eta},
\qquad
B_-=\frac{-(1+\gamma)b_0-\gamma f_-/r}{\gamma+\eta}.
\]

These formulas follow by substituting the particular solution
`b0 exp(x)+f_-/r` into the original ODE and imposing its two data at zero.
The main theorem gives `f(0)=delta b0+f_-<0`. Together with
`delta=D(eta-1)(gamma+1)` and `r=D eta gamma`, it implies

\[
0<A_-<-f_-/r.
\]

Define the no-intervention continuation value on the whole line by

\[
F(x)=\mathcal E(x)-A_-H(x).
\]

The growing negative-side homogeneous mode cancels. Thus F is C2, solves
`(r-L)F=f`, has growth `|F(x)| <= C(1+exp(x))`, and tends to f_-/r as
x tends to negative infinity. Ito's formula and
`E[exp(-rt+X_t)]=exp(x-delta t)` identify it with the absolutely integrable
no-intervention payoff `E_x integral_0^infinity exp(-rt) f(X_t) dt`.
Pathwise translation of the diffusion and strict monotonicity of f show
that F is strictly increasing. In particular

\[
\inf_xF(x)=f_-/r.
\]

## 2. The maximal cost with a finite optimal threshold

For every finite c<a, retain the local corollary's definitions

\[
U_c(x)=\mathcal E(x)
 +\frac{\mathcal E'(c)}{\gamma H(c)}H(x),
\qquad
B_c=\mathcal E(c)+\frac{\mathcal E'(c)}\gamma,
\]

\[
\rho_c=1-se^{-\gamma(a-c)},
\qquad K(c)=sU_c(a)-B_c.
\]

The shifted-source proof and its Q>0 inequality work at every finite c<a,
not only near zero. Therefore

\[
K'(c)=-\rho_c Q(c)/\gamma<0.
\]

At the upper endpoint,

\[
\lim_{c\uparrow a}K(c)=-(1-s)B_a<0,
\]

because B is strictly increasing and B_0=0. At the lower endpoint,

\[
\boxed{K_{\max}
=\lim_{c\to-\infty}K(c)
=sF(a)-f_-/r.}
\]

Let `K0=sE(a)>0`. Then

\[
K_{\max}-K_0=-sA_-H(a)-f_-/r>0,
\]

using `sH(a)<1` and `0<A_-<-f_-/r`. Consequently there is a unique
`c_zero` in (0,a) with K(c_zero)=0, and K maps `(-infinity,c_zero)`
strictly decreasingly onto `(0,Kmax)`. Every positive cost below Kmax
therefore has a unique finite threshold c(K)<a and a C1 inverse. The QVI
and uniform-tail proof in the local corollary establish global optimality
over all allowed nonanticipating policies for each of these costs.

For K>=Kmax, use F as the active value and `exp(-r u)F(a)` as the waiting
value. Then

\[
-K+sF(a)\le f_-/r\le F(x),\qquad (\mathcal L-r)F+f=0.
\]

The same integrability and terminal estimates verify this QVI over the
whole policy class. The never-intervene policy attains F. Thus K>=Kmax
is a genuine no-intervention phase; it is not a finite root that a solver
should try to approximate by an arbitrary large negative number.

## 3. Conditioning near the phase boundary

For c<=0 the exact expansion is

\[
\begin{aligned}
K(c)=K_{\max}
&-\frac{\gamma+1}{\gamma}b_0e^c
-\frac{\gamma+\eta}{\gamma}B_-e^{\eta c}\\
&+sH(a)\left[
\frac{b_0}{\gamma}e^{(\gamma+1)c}
+\frac{\eta B_-}{\gamma}e^{(\gamma+\eta)c}
\right].
\end{aligned}
\]

Since eta>1 and gamma>0, the leading term gives

\[
K_{\max}-K(c)\sim
\frac{\gamma+1}{\gamma}b_0e^c.
\]

Define the physical threshold as `b_neural=b0 exp(c(K))` below Kmax,
and zero for the no-intervention phase. Then

\[
\boxed{
b_{\rm neural}(K)\sim
\frac{\gamma}{\gamma+1}(K_{\max}-K),\qquad
\lim_{K\uparrow K_{\max}}\frac{db_{\rm neural}}{dK}
=-\frac{\gamma}{\gamma+1}.}
\]

The logarithmic threshold diverges and `dc/dK` becomes unbounded, whereas
the physical-threshold one-sided derivative remains finite. At Kmax the
physical threshold is continuous but has a derivative jump to zero on
the no-intervention side. Smooth fit in the state coordinate does not
remove this parameter-space kink.

For any fixed physical input V>0, the optimized value is smoother. Below
Kmax, `dU*/dK=-N_c`, and N_c tends to zero. Above Kmax, F is independent
of K. More precisely, as K approaches Kmax from below,

\[
\boxed{
U_K^*(\log(V/b_0))-F(\log(V/b_0))
\sim
\frac{\gamma^\gamma}
{(\gamma+1)^{\gamma+1}V^\gamma}
(K_{\max}-K)^{\gamma+1}.}
\]

Thus the optimized value is C1 across this transition; higher regularity
depends on gamma. In particular a risk output with leading order
`(Kmax-K)^gamma` need not have a bounded first derivative when gamma<1.
Differentiability of the value, boundary and risk must be checked separately.

## 4. Consequences for a continuous-boundary neural interface

The positive-cost problem has an explicit phase classification in this
frozen model: a unique finite optimal threshold for 0<K<Kmax, and no
intervention for K>=Kmax. A neural interface can exploit this structure,
but it must carry the phase and must distinguish physical from logarithmic
threshold conditioning.

Ordinary BP through the finite branch is justified away from Kmax by the
proved inverse derivative. A globally C1 boundary-message claim across
Kmax would be false for this exact model. An implementation may explicitly
stay inside a declared cost margin or handle the kink as part of a piecewise
model; it cannot silently smooth the kink while claiming the same exact
optimal boundary. This conclusion answers the proposed phase-transition
mechanism within a model whose values and events have already been specified.

There is also a distinct state-space kink in the natural event-count channel.
For a fixed finite threshold, immediate intervention below c gives
`N_c(x)=exp(-gamma (x-c)_+)/rho_c`. It is continuous at c, but its left state
derivative is zero and its right derivative is `-gamma/rho_c`, which is
nonzero. The value channel has state smooth fit; the expected-count channel
has its own renewal matching condition, not the same smooth-fit condition.
Replacing N by a smoother feature may be a useful architecture decision,
but then the feature no longer equals the exact discounted event count.
