# A finite-horizon escape bound for the implemented FV/B3/FIFO neuron

## Result and scope

The earlier Brownian point-reset bound concerns the continuous process.
It cannot be substituted for the numerical model: B3 deposition has a
nonzero spread, centered finite-volume transport is a discrete chain, and
the endpoint cells have their actual half-cell killing rates. Here all
three features are included directly.

For the implemented parameters h=0.05, Delta=0.0125, D=0.03125, mu=-0.5,
a=0.2, tau=0.1, b in [-0.45,-0.05], and every adapted wall velocity
|w|<=0.6, the exact-arithmetic discrete chain obeys

\[
 P(\text{upper escape during one excursion})
       <7.397672134175\,10^{-10}                 \tag{1}
\]

when the corridor length is L=2. The initial active state and every release
use the actual B3 deposition at fixed physical position a. An excursion
ends at either boundary; lower exits wait in the complete FIFO before a
new excursion begins. For one neuron and one million numerical ticks,

\[
 P(\text{upper escape by tick }10^6)
       <9.247164144440\,10^{-5}.                \tag{2}
\]

This is a bound on the complete path event and therefore on the escaped
mass of its law. It covers all admissible feedback trajectories, rather
than a single stationary boundary or a finite sample of driving signals.
It does not bound floating-point accumulation, the spatial discretization
error versus Brownian motion, or a downstream network's prediction/loss.

The formulas below give a length choice for any finite tick budget and
number of cells. For one million ticks, L=2.30 suffices for a per-neuron
escape bound below 1e-6; L=2.45 suffices for the union bound across all eight
cells below 1e-6. These are analytically qualified alternative corridor
lengths, not modifications of the already trained L=2 models. Changing
a corridor while retaining the same Call normalization is a separate
implementation decision, not an unrecorded change to a training result.

## 1. Actual transition probabilities

At tick n an active cell has physical position

\[
 X_n=b_n+(i+\tfrac12)h,\qquad 0\le i<N,\quad Nh=L.
\]

Set w=(b_{n+1}-b_n)/Delta, and let

\[
 p_\pm(w)=\Delta\left[\frac D{h^2}
                       \mathbin{\pm}\frac{\mu-w}{2h}\right],
 \qquad q=\frac{2D\Delta}{h^2}.                \tag{3}
\]

An interior cell moves one cell right with p_+, left with p_-, and stays
otherwise. All active positions are then measured in the new physical
frame b_{n+1}. At the first cell the missing left transition is replaced
by lower absorption with probability q. At the last cell the missing right
transition is replaced by upper absorption with probability q. Thus the
endpoint stay probabilities are 1-q-p_+ and 1-q-p_-, respectively.

The admitted speed box has minimum transport rate 1.5 and maximum total
exit probability 0.60625, so these are nonnegative stochastic rows. The
boundary controller itself enforces this speed box by
`b_dot=1.5*(target-b)` with target and b in the same width-0.4 interval.
The proof uses only the box and speed restrictions; input size, learned
weights, Call/Risk observations and feedback correlation do not otherwise
enter the bound.

## 2. A discrete exponential supermartingale with the correct endpoint reward

Write B=-0.45 and choose lambda>0. The active-state potential is

\[
 F_n(i)=\exp\{\lambda[b_n+(i+\tfrac12)h-B]\}.
\]

During a single excursion assign potential zero after lower absorption,
and a positive constant Q after upper absorption. Both stopped states
remain at their assigned potentials. Put t=lambda h and z=lambda Delta.
The following three functions include every admitted velocity:

\[
 M(w)=e^{zw}\left[1+\Delta\frac{2D}{h^2}(\cosh t-1)
                       +\Delta\frac{\mu-w}{h}\sinh t\right], \tag{4}
\]

\[
 A_-(w)=e^{zw}\left[1-q+p_+(w)(e^t-1)\right],             \tag{5}
\]

\[
 A_+(w)=e^{zw}\left[1-q+p_-(w)(e^{-t}-1)\right].          \tag{6}
\]

For an interior row, the next potential expectation divided by its current
potential is exactly M. At the lower row it is exactly A_-, because the
lower absorption reward is zero. At the upper row the expectation is
`F_n(N-1)*A_+(w)+q*Q`.

Suppose the maxima over [-0.6,0.6] satisfy
`M_max<=1`, `A_minus_max<=1`, and `A_plus_max<1`. Define

\[
 Q=e^{\lambda(L-h/2)}\frac{1-A_{+,\max}}q.                \tag{7}
\]

Since b_n>=B, the upper-row current potential is at least
exp(lambda(L-h/2)). Therefore

\[
 F_n(N-1)A_+(w)+qQ\le F_n(N-1).
\]

Every row has nonincreasing conditional expected potential. This remains
true when b_n and w depend on any already observed history, because the
inequality holds pointwise for every allowed velocity and boundary.

Stopping after a finite number of steps, nonnegativity gives
`Q*P(upper escape by that step)<=E[F_initial]`. Monotone convergence of the
escape events then gives the same inequality for the entire excursion.
No almost-sure finite hitting-time assertion or independence of different
excursions is required.

### Complete velocity maximization

Each expression in (4)-(6) has the form exp(z w)(a-c w) with c,z>0 and a-cw
positive throughout the speed interval. The log has second derivative
`-c^2/(a-cw)^2<0`. Its only stationary point is `w_star=a/c-1/z`.
Thus testing the two endpoints and this stationary point when interior
finds the global maximum; no unsampled velocity can be omitted.

The accompanying script encloses these calculations with 60-digit outward
interval arithmetic. It retains all candidate values and uses interval
endpoint comparisons, never rounded display floats, to choose the upper
bound. For lambda=15.8 the maxima are bounded near

| Row | Upper bound |
|---|---:|
| Interior M | 0.999015425639263 |
| Lower A_- | 0.801317180486943 |
| Upper A_+ | 0.593375548829541 |

The continuous Brownian exponent lambda=v/D=16 is **not admitted**:
the actual discrete interior maximum is greater than 1.0002600237 at an
interior negative wall velocity. This retained negative control explains
why directly importing the continuous exponential barrier would fail.

## 3. B3 reset spread is included

For a physical reset a, let theta be its fractional coordinate relative to
the cell centers. The four B3 weights at offsets h(k-theta), k=-1,0,1,2,
are

\[
 \frac16\left((1-\theta)^3,\;4-6\theta^2+3\theta^3,\;
              1+3\theta+3\theta^2-3\theta^3,\;\theta^3\right).
 \tag{8}
\]

They sum to one, their offset mean is zero, their variance is h^2/3,
and their support lies within [-2h,2h]. The declared reset gap keeps all
four entries inside the spatial grid. Consequently the normalization
in the implementation is exactly one in exact arithmetic.

For |x|<=2t,

\[
 e^x\le 1+x+\frac{e^{2t}-1-2t}{4t^2}x^2.                \tag{9}
\]

Indeed `(exp(x)-1-x)/x^2` extends at zero and equals
`integral_0^1 (1-u)*exp(u*x) du`, a function increasing in x. Applying (9)
to x=lambda times the reset offset, and using the exact two moments,

\[
 E[e^{\lambda(X_{\rm reset}-a)}]
 \le R(t):=1+\frac{e^{2t}-1-2t}{12}.                     \tag{10}
\]

Hence each initial/reset potential expectation is at most
`exp(lambda(a-B))*R(lambda*h)`, uniformly over the reset phase. Combining
this with (7) proves the per-excursion bound

\[
 p_*\le e^{\lambda(a-B-L+h/2)}
           \frac{q R(\lambda h)}{1-A_{+,\max}}.         \tag{11}
\]

For lambda=15.8, R is less than 1.189579651. Its looser value compared with
the observed B3 moment-generating maximum near 1.10959137 is retained;
the sampled maximum is not used as a bound.

## 4. Every renewal and every cell

The exact FIFO has m=tau/Delta=8 entries. A path cannot begin more than

\[
 N_T=1+\lfloor n/m\rfloor                              \tag{12}
\]

excursions in n ticks. This is conservative because an active excursion
also takes at least one tick. Conditioning on each release history and
using the same bound (11), a union bound gives escaped mass at most
`min(1,N_T*p_*)`. For K cells, the probability that any cell escapes is
at most `min(1,K*N_T*p_*)`; independence is unnecessary. Mean escaped mass
per cell needs only the individual bound.

For a desired bound epsilon it suffices to choose an integer multiple of h
with

\[
 L\ge a-B+\frac h2+
 \frac1\lambda\log\left[
   \frac{K N_T q R(\lambda h)}{(1-A_{+,\max})\epsilon}
 \right].                                               \tag{13}
\]

The selected L=2.30 and L=2.45 alternatives are also evaluated directly
with outward arithmetic, so their reported sufficiency does not rely on
rounding a displayed length to the next grid point. This logarithmic
finite-horizon length rule is not an infinite-time stationary law for a
permanently killed corridor. At unbounded horizon such a fixed finite
corridor still has a different limit from the regenerative half-line.

## Executed checks and exclusions

[qualify_discrete_escape.py](qualify_discrete_escape.py) writes
[DISCRETE_ESCAPE_RESULTS.json](DISCRETE_ESCAPE_RESULTS.json). Besides the
analytic interval maxima it checks an explicit stochastic transition
matrix at 301 velocities and three boundary positions, all three B3 moment
identities on 4,097 phases, and 80-digit exact discrete harmonic exit
probabilities for five constant boundaries. The constant-wall generator
residual is below 9e-81; its largest B3-start escape probability is about
1.42533e-10 and lies below (11). These independent checks support the
implementation; they do not replace the inequalities proving continuum
coverage of all wall velocities and reset phases.

The bound concerns the active/lower/upper transition law only. It does not
turn a one-neuron long run into a proof of stable coupled-network training,
and it does not imply that a prediction changes by at most the escaped
mass when the feedback trajectories themselves change. Those questions
require their own sensitivity and floating-point estimates.
