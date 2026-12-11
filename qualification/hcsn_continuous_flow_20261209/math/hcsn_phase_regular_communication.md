# Differentiable communication at the finite-threshold/no-intervention phase

This exact-real note concerns the fixed-generator positive-cost family in
`hx_global_external_cost_phase.md`. It proposes an explicitly defined
communication coordinate. It does not change the physical stopping policy,
claim an implemented global-cost numerical solver, or assert arbitrary
time-varying population regularity.

## 1. What the physical boundary itself permits

For fixed admissible financial parameters, reset level a and refractory
delay tau>0, write Kc=Kmax and let B(K)=b0 exp(c(K)) for 0<K<Kc. Set B(K)=0
for K>=Kc, the optimal nonintervention phase. The earlier phase theorem gives

\[
 B(K)\sim A(K_c-K),\qquad B'(K)\longrightarrow -A,
 \qquad A=\frac{\gamma}{\gamma+1}>0.
\]

The extended physical boundary is continuous but not differentiable at Kc.
Consequently the raw margin `V-B(K)` has the same derivative discontinuity.
Replacing a binary message with a real boundary therefore does not, by
itself, prove globally smooth communication across the phase transition.

## 2. A phase-preserving C1 boundary coordinate

Choose a fixed Bscale>0 and transmit

\[
 m_B(K)=\left(\frac{B(K)}{B_{scale}}\right)^2.
\]

It is positive exactly in the finite-threshold phase, zero exactly in the
nonintervention phase, and strictly monotone with B in the active phase.
At Kc its difference quotient is O(|K-Kc|), hence its derivative is zero.
The one-sided derivative from the active phase is
`2B(K)B'(K)/Bscale^2 -> 0`; the inactive derivative is identically zero.
Thus m_B is C1 through Kc. This keeps the active/inactive phase distinction
without introducing a discrete step message.

No information about a positive B is lost mathematically, but its inverse
`B=Bscale sqrt(m_B)` has an unbounded derivative as m_B tends to zero.
A downstream controller should therefore consume m_B as its defined
feature if the purpose is smooth communication. Decoding B and then
differentiating through that square root reinstates the conditioning issue.
The new coordinate also attenuates gradients near the phase: smoothness is
not a guarantee of easy optimization.

## 3. Value and risk have different transition regularity

For a fixed physical observation V>0, the optimized continuation excess
`A_U(K,V)=U*(K,V)-F(V)` is nonnegative and has the expansion

\[
 A_U(K,V)\sim
 \frac{\gamma^\gamma}{(\gamma+1)^{\gamma+1}V^\gamma}
 (K_c-K)^{\gamma+1}.
\]

Its cost derivative is minus the discounted event count N, which tends to
zero. Extending A_U by zero on K>=Kc makes it C1 at the transition. This is
an alternative natural continuous message with a value interpretation.

The raw event count behaves instead as

\[
 N(K,V)\sim
 \left(\frac{A}{V}\right)^\gamma (K_c-K)^\gamma.
\]

Indeed `N=(B/V)^gamma/rho`, with
`rho=1-exp(-r tau)(B/(b0 exp(a)))^gamma -> 1`. Its exact derivative follows
by differentiating this expression and using B' -> -A. N has an infinite
left derivative when 0<gamma<1 and a finite nonzero left derivative when
gamma=1. It is C1 after zero extension only when gamma>1. Thus value,
boundary and discounted risk must not be assigned identical smooth-fit
claims.

If a smooth risk message is required for a fixed gamma>0, the explicit
alternative `m_N=(N/Nscale)^p`, with Nscale>0 and p gamma>1, is C1 through
Kc. A parameter family with gamma>=gamma_min>0 can choose a common
p>1/gamma_min. This is a changed risk readout, not the original count.
Uniform parameter-gradient bounds need their own compact-domain analysis;
the statement here concerns the cost derivative for fixed physical shape.
For every fixed V>0, K sufficiently close to Kc satisfies B(K)<V, or
`c(K)<x=log(V/b0)`. The active-state risk formula is used in that
neighborhood. At smaller costs an initial state may already lie on the
stopping side and requires its immediate-intervention branch instead.

## 4. Finite-time firing flow is smoother than infinite-horizon risk

Fix a finite observation time T>0 and a fixed physical initial state V>0.
Use x=log(V/b0), and restrict to the neighborhood of Kc where c(K)<x.
There is then a strictly positive initial gap and no initial event atom.
The stationary cost policy has the finite-renewal flow

\[
 j_K(T)=\sum_{n:\,T-n\tau>0}
 h\big(x+na-(n+1)c(K),T-n\tau\big),
\]

where

\[
 h(z,t)=\frac{z}{\sigma\sqrt{2\pi t^3}}
 \exp\left[-\frac{(z+\nu t)^2}{2\sigma^2t}\right],\qquad z>0,t>0.
\]

There are finitely many terms because tau>0. All elapsed times in this fixed
sum are positive constants. A term at T=n tau is zero for positive z and is
omitted. As K approaches Kc from below, `c=log(B/b0)` tends to minus
infinity, and each distance z_n grows as
`-(n+1)log(Kc-K)+O(1)`.

For each fixed positive elapsed time, h and h_z are a polynomial of degree
at most two in z times `exp(-z^2/(2 sigma^2 t)+O(z))`. Also
`c_K=B'/B=O((Kc-K)^(-1))`. The exact cost derivative is

\[
 \partial_K j_K(T)=
 -c_K\sum_{n:\,T-n\tau>0}(n+1)h_z(z_n,T-n\tau).
\]

A Gaussian in log(Kc-K) decays faster than any fixed power of Kc-K. Hence
both j_K(T) and its derivative tend to zero. Defining the nonintervention
flow to be zero proves that this finite-time flow is C1 through the
transition. The argument also proves the derivative at Kc by its difference
quotient, since j_K(T)=o(|K-Kc|).

This reconciles smooth finite-time activity with a less regular discounted
infinite-horizon count: the latter integrates over arbitrarily long future
times. The finite-time proof is pointwise in fixed T and physical parameters;
it does not establish a uniform limit as T tends to infinity or tau tends
to zero, and it does not handle arbitrary episode-internal varying costs.

## 5. Architectural consequence and remaining implementation

A network can transmit a defined C1 coordinate m_B, the value excess, or the
finite-time flow while retaining the genuine no-intervention phase. The
physical boundary itself still has its kink. The already-qualified Torch
prototype stays inside a strict local cost window and does not implement
this global-phase coordinate. Extending it requires a numerical solver that
handles the no-intervention phase, stable values/derivatives close to Kc,
and a declared message coordinate. This note supplies the mathematical
communication choices; it does not substitute for those implementation or
task-training results.
