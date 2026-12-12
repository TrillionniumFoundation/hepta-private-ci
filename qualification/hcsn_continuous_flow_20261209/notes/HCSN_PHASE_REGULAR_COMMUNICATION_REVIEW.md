# Independent review: communication across the no-intervention phase

This is a mathematical review of
`hcsn_phase_regular_communication.md`, final source SHA-256
`339a92477eb21888410b3d287630e4f410b073555a5dd813163a767114f1dfc6`.
No global-phase numerical solver, model forward, time-series simulation or
training experiment is executed by this review.

## Conclusion and relevant distinction

The proposed boundary-square message, value-excess message and finite-time
renewal-flow message are C1 across the finite-threshold/no-intervention
transition under the stated fixed physical-parameter assumptions. The raw
physical boundary and raw margin retain their kink, and the raw discounted
count is C1 there only for gamma>1. These channels have different regularity;
the proof does not impose a common smooth-pasting condition on all of them.

## Boundary and value channels

With Delta=Kc-K and A=gamma/(gamma+1), the earlier cost-phase theorem supplies
both `B~A Delta` and `B' -> -A`. The zero-extended B therefore has unequal
one-sided first derivatives at Kc. Holding physical V fixed does not remove
this kink from V-B.

For `m_B=(B/Bscale)^2`, the active-side derivative is `2BB'/Bscale^2` and
tends to zero; the difference quotient also tends to zero because the
message is O(Delta^2). Its zero extension is consequently C1. Positive
boundaries remain distinguishable in exact arithmetic, but decoding with
sqrt has unbounded slope at zero. The changed message attenuates gradients
near the phase and does not establish good optimization conditioning.

The value excess has order Delta^(gamma+1), with the coefficient given in
the source. Its derivative is the negative stationary event count, which
tends to zero for every fixed gamma>0. The excess is therefore C1 after
zero extension. This uses the stationary all-future cost semantics, not the
current-only fixed-continuation derivative.

## Risk channel

For a fixed physical observation V>0, sufficiently near Kc one has B<V and
the observation is on the continuation side. In this neighborhood

\[
 N=\frac{(B/V)^\gamma}{1-s(B/(b_0e^a))^\gamma},
 \qquad
 N_K=\frac{\gamma B^{\gamma-1}B'}{V^\gamma\rho^2}.
\]

The derivative is asymptotic to
`-gamma (A/V)^gamma Delta^(gamma-1)`. Thus it diverges on the active side
for 0<gamma<1, has a nonzero finite limit for gamma=1, and tends to zero
for gamma>1. The zero extension is C1 only in the last case.

For the explicitly changed message `(N/Nscale)^p`, the first derivative has
order Delta^(p gamma-1). The strict condition p gamma>1 is sufficient for
C1 extension. A common p requires a positive lower bound on gamma over the
parameter family. These are fixed-shape cost derivatives; no uniform
financial-parameter gradient bound follows automatically.

When implementing a powered risk message at exactly N=0, the composite
cost derivative should be handled with its mathematically defined phase
branch. A generic chain that separately forms an infinite derivative of
`N^p` and a zero derivative of N can be numerically undefined, even when
the mathematical composite is C1. This is an implementation consideration,
not an executed failure or a change to the theorem.

## Finite-time renewal flow

For fixed T>0 and tau>0, only finitely many n have T-n tau>0. In the same
near-Kc continuation neighborhood, every initial/reset gap is positive and

\[
 z_n=x+na-(n+1)c(K)
     =-(n+1)\log\Delta+O(1).
\]

Each fixed-time hitting density and its spatial derivative is a polynomial
of degree at most two times a Gaussian in z_n. Differentiating the complete
reset history gives the required `(n+1)` factor:

\[
 (j_K(T))_K=-c_K\sum_n(n+1)h_z(z_n,T-n\tau).
\]

Since `c_K=B'/B=O(Delta^-1)`, its possible singularity is dominated by
`exp[-C(log Delta)^2+O(|log Delta|)]`, with C>0 for each fixed elapsed time.
Consequently the flow and its cost derivative tend to zero, and the flow
is also o(Delta). The latter condition proves the derivative at Kc directly
by the difference quotient. This establishes C1 zero extension without
interchanging an infinite generation sum or a long-time integral.

A term at T=n tau has zero density at elapsed time zero for positive gap
and is omitted consistently. The drift may point toward or away from the
barrier; its O(z) contribution does not overcome the Gaussian suppression,
and a defective hitting law is not renormalized.

## Clarification incorporated during review

The source now explicitly restricts the raw active-side risk and displayed
finite-renewal flow formula to a neighborhood of Kc where B<V, or c<x.
For smaller costs an initial observation may already lie on the intervention
side and needs its immediate-intervention branch; that branch cannot be
silently represented by a positive-gap density formula. This clarification
does not weaken the claimed local regularity at Kc.

## Limits retained

The finite-time argument is pointwise in fixed T, positive tau, positive
volatility and fixed physical parameters. It is not a uniform statement as
T grows without bound or tau approaches zero. It does not solve arbitrary
episode-internal changes of costs or a coupled time-dependent population.

The previously qualified Torch network uses a strict local active window
and does not yet implement these global-phase messages. This proof supplies
well-defined choices for such an implementation, while leaving its stable
global solver, finite qualification and task-training evidence separate.
