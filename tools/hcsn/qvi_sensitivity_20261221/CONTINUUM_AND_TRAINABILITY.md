# The mathematical object and a consistent refinement family

This note analyzes the real-arithmetic counterpart of the existing
[HCSNQ001 implementation](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs).
It distinguishes results about that fixed discrete model from results about a
family of grids. All proofs below are for the stated equations; floating-point
implementation accuracy is checked separately by the retained JVP/VJP tests.

## 1. State, coordinates and the meaning of an event

Each of eight cells stores a boundary `b`, 40 active probability masses, eight
remaining-age masses, and an absorbing escape mass. Its active coordinate is
`y = X - b`, with `0 < y < L`. The physical reset location `R_reset = 0.2`
becomes `R_reset - b` in that coordinate. Only normalized boundaries pass
between cells; Call/Risk observations remain local to their cell.

The object is a **population probability law with delayed regeneration**.
The emitted quantity `DT * kill * active[0]` is the probability mass crossing
the lower boundary during a step, hence an expected event-count increment.
The implementation does not sample individual binary spikes. Differentiating
this law is different from differentiating the threshold indicator of one
sample path. It updates a dense law even when the expected event rate is small.

The analytic Call/Risk fields are frozen-boundary valuation features evaluated
inside the evolving population law. The learned boundary need not solve a
nonstationary optimal-control free-boundary problem at every time. This
distinction keeps the implemented dynamics separate from a claim that a global
time-dependent QVI has already been solved.

Use `h = SPACING`, `dt = DT`, `D = SIGMA^2/2`, and `lambda = RELAXATION`.
For a prescribed step velocity `v`, the relative drift and active rates are

\[
a=\mu-v,\qquad r_+=D/h^2+a/(2h),\quad r_-=D/h^2-a/(2h),
\qquad k_\partial=2D/h^2.
\]

The lower boundary sends mass to the refractory queue. The upper boundary
sends mass permanently to `escape`. Neither boundary is reflecting.

## 2. Fixed-grid invariance, differentiability and order

### Proposition 1: invariant probability simplex and boundary interval

Let boundaries and targets belong to `I = [LOW,HIGH]`, with width `S`, and
let `v = lambda(target-b)`. Assume

\[
\lambda dt\le1,\quad h\le\frac{2D}{|\mu|+\lambda S},\quad
dt\left(\frac{3D}{h^2}+\frac{|\mu|+\lambda S}{2h}\right)\le1,
\]

and `2h < R_reset-b < L-2h` throughout `I`. If each initial law is nonnegative
and has total mass one, every subsequent law has these properties and every
boundary stays in `I`.

**Proof.** The first update is the convex combination
`b_new = (1-lambda*dt)b + lambda*dt*target`. Thus the boundary and reset
support conditions persist. The second inequality makes both interior rates
nonnegative. An interior active column has outgoing rate `2D/h^2`; an end
column has outgoing rate at most `3D/h^2+(|mu|+lambda*S)/(2h)`. The third
inequality makes every stay probability nonnegative. Each active column sends
exactly its lost mass to its neighbors, the last age slot, or the escape slot.
Each nonzero age slot moves to the preceding slot; age zero is deposited with
nonnegative B3 weights summing to one. Escape remains escaped. Therefore the
extended transition matrix is column-stochastic. This proves the claim. ∎

For the current constants, `D=.03125`, `h=.05`, `dt=.0125`, `S=.4`, and
`lambda=1.5`. Consequently

| Quantity | Bound or value |
| --- | ---: |
| Boundary speed | `abs(v) <= .6` |
| Relative drift | `-.5-v in [-1.1,.1]` |
| Right / left rates | `[1.5,13.5]` / `[11.5,23.5]` |
| End killing rate | `25` |
| Maximum outgoing rate | `48.5` |
| Minimum stay probability | `.39375` |
| Boundary update | `.98125*b + .01875*target` |
| Reset gap | `[.25,.65]`, inside the four-point deposit support margin |

**Order distinction.** Interval invariance does not assert componentwise order
of different cells or trajectories. A negative lower-layer connection gives
`d b_upper_new / d b_lower < 0` while other old-state coordinates are fixed.
The existing parameter class permits this. For the boundary submap with laws
fixed, nonnegative self/cross-boundary weights are a sufficient order condition:
the Call boundary derivative is nonpositive, the Risk derivative nonnegative,
and their signed gains in the drive both give nonnegative self derivatives.
No such weight-sign constraint is imposed by the current model.

### Proposition 2: the finite-horizon parameter-to-output map is C2

Fix a finite step count and the physical/grid constants. Restrict parameters
and input samples to a compact neighborhood where the numerical admission
checks remain valid, and retain the strict reset-support and rate margins of
Proposition 1. Then the real-arithmetic map from all 166 parameters and input
samples to the logits is twice continuously differentiable. Its Jacobian is
bounded on that compact neighborhood. The JVP/VJP compute its first derivative.

**Proof.** Logistic and softplus are smooth functions; their stable piecewise
formulas represent those same functions. The Risk denominator is
`1-exp(-R*TAU)*psi(reset-b)`, bounded below by `1-exp(-R*TAU)>0` because
`0 <= psi <= 1`. The Call scale is positive. The cardinal cubic B3 deposit is
C2 across support knots: a disappearing coefficient and its first two
derivatives vanish at the support endpoint, and adjacent pieces match through
second order. Its normalization is one in real arithmetic. The active update,
age transport and readout use finite sums and products of these functions.
Finite composition proves C2, including at B3 knots. Compactness then bounds
the Jacobian. Differentiating the actual update yields the tangent and adjoint
recurrences. ∎

This assertion is local to valid numerical neighborhoods. It does not assign a
derivative to floating-point rounding as a map between bit patterns. The
retained tests measure the accuracy of the implemented real-function derivative.

## 3. A useful Jacobian bound, and what it does not imply

For fixed boundary/velocity inputs, the extended law transition is
nonexpansive in signed-mass l1 norm. More precisely, write `m` for all active,
age and escape masses of one cell, and `a0` for its released age-zero mass.
For any tangent perturbation,

\[
\|\dot m^+\|_1\le\|\dot m\|_1+
\frac{dt}{h}|\dot v|+
\frac{3a_0}{2h}|\dot b^+|.\tag{1}
\]

**Proof.** The unchanged stochastic transition acts on `dot m` with norm at
most one. Each active column's velocity derivative has l1 norm at most `dt/h`:
the right/left derivatives are `-1/(2h)` and `+1/(2h)`, with the matching stay
derivative at end cells and no derivative of the fixed killing rate. Active
mass totals at most one. For the B3 weights at fractional coordinate `t`,
their derivative l1 norm is `(1+2t-2t^2)/h <= 3/(2h)`. Multiplication by the
released mass gives the last term. ∎

The total mass tangent is exactly zero whenever its initial value is zero.
This follows by differentiating column sums and deposit partition of unity.
It is a stronger structural statement than a small observed mass residual.

Let `B = max_i abs(dot b_i)` and `M = max_i ||dot m_i||_1`. On a fixed compact
parameter set, write the drive bound as

\[
|\dot d_i|\le L_b B+L_m M+L_f F,
\]

where `F` bounds direct parameter/input perturbations. The constants can be
computed from the actual input, self/cross weights, gains and observation
derivatives. Define

\[
\alpha=1-\lambda dt+\lambda dt\,S L_b/4,
\quad\beta=\lambda dt\,S L_m/4,
\quad f=\lambda dt\,S L_f/4,
\]

\[
u_b=\lambda(1+S L_b/4),\quad
u_m=\lambda S L_m/4,\quad u_f=\lambda S L_f/4,
\quad c_n=\frac3{2h}\max_i a_{i,0,n}.
\]

Proposition 1 and (1) give the explicit nonnegative comparison recurrence

\[
\binom{B^+}{M^+}\le
\begin{pmatrix}
\alpha&\beta\\
dt\,u_b/h+c_n\alpha&1+dt\,u_m/h+c_n\beta
\end{pmatrix}\binom BM
+\binom f{dt\,u_f/h+c_nf}F.\tag{2}
\]

Products of these two-by-two matrices bound the full finite-horizon Jacobian;
they can be evaluated along a recorded trajectory. Initially,
`M0 <= 3 B0/(2h)` because initial mass is also deposited at the learned
boundary. The affine head then provides a direct logit bound.

For the present grid, the transparent one-step version is

\[
|\dot b^+|\le.98125|\dot b|+.001875|\dot d|,
\quad |\dot v|\le1.5|\dot b|+.15|\dot d|,
\]

\[
\|\dot m^+\|_1\le\|\dot m\|_1+.25|\dot v|+30a_0|\dot b^+|.
\]

The current Call scale is `2.2024075180`, and the Risk denominator is at least
`.0908289366` on the boundary interval. Direct differentiation gives the safe
fixed-law bounds `abs(d Call/db) <= .440516` and
`abs(d Risk/db) <= 2.772062`. These constants make `L_b,L_m` concrete once the
checkpoint weights are supplied. They do not remove feedback amplification:
arbitrary learned weights need not make (2) contractive or preserve useful
gradients over arbitrary horizons. Markov mass stability and optimization
conditioning are different properties.

Nor is (1) uniform as `h -> 0`: translating a reset atom has a mass-vector
derivative of size O(1/h). A continuum gradient argument must control smooth
observables or a weak distribution norm, rather than demand a uniform l1 norm
for the derivative of a translated point mass.

## 4. A continuous population-law target

For each cell let `p(y,t)` be active density on `(0,L)`, `q(s,t)` refractory
density indexed by remaining time `0<s<tau`, and `e(t)` escaped mass. The
natural target for the stated grid is

\[
\partial_t p=-\partial_y[(\mu-\dot b)p]+D\partial_{yy}p
+q(0,t)\,\delta_{R_{reset}-b(t)},\qquad p(0,t)=p(L,t)=0,
\]

\[
\partial_t q-\partial_s q=0,\qquad q(\tau,t)=J_0(t),
\quad J_0(t)=D\partial_y p(0,t),
\quad\dot e(t)=J_L(t)=-D\partial_y p(L,t).
\]

The boundary satisfies the same learned ODE
`dot b = lambda(LOW+SPAN*sigmoid(d)-b)`, with drive formed from the local law
observations, input and current boundary coordinates. Replace the code's sums
by the corresponding integrals against `p` and `q`. In particular, the age
Call coefficient is `(exp(-r*s)*U_b(reset)-I(b))/CallScale`; the age Risk
coefficient is `exp(-r*s)*A(b)*psi(reset-b)`. The initial active law is the
point mass at `reset-b(0)`, with zero refractory and escape masses.

Integrating the equations gives

\[
\frac d{dt}\int p=-J_0-J_L+q(0,t),\quad
\frac d{dt}\int q=J_0-q(0,t),\quad \dot e=J_L,
\]

so total mass is conserved. The expected spike count is `integral J0(t) dt`.
Initial/reset atoms require a weak or mild formulation; classical density
smoothness at the instant of reinjection should not be assumed.

The upper endpoint is the moving absolute level `b(t)+L`. Keeping `L=2` is a
finite-domain model with a cemetery state. It is not the entire half-line.

### Proposition 3: permanent escape changes the infinite-time object

For arbitrary continued valid forcing of the current discrete model, active
plus refractory mass tends to zero as the number of steps tends to infinity.

**Proof.** Every interior right jump has probability at least `.01875`, and
an upper-end escape has probability `.3125`. From any active site, a path of
at most 39 right jumps and one escape occurs within 40 steps with probability
at least `epsilon=.3125*(.01875)^39=1.3864e-68`. Any refractory state releases
within eight steps, and its reset weights total one. Thus every 48-step block
escapes at least an `epsilon` fraction of the remaining nonescaped law,
uniformly over the admissible boundary trajectory. The residual mass is at
most `(1-epsilon)^k` after k blocks. ∎

This bound is deliberately conservative and implies no failure over the
existing finite test horizons. It establishes the asymptotic model identity:
permanent escape is not sustained regeneration of the whole population.
Changing that behavior would require an explicit upper-boundary model change.

### Short-horizon escape bound for the continuous target

The preceding infinite-time statement does not quantify escape during the
current duration-one task. A small explicit upper bound is available for the
**continuous target law**. Suppose boundaries are continuous and nonanticipating,
the driving noise is Brownian in the same filtration, and every active episode
starts at the fixed absolute reset `X=.2`. Lower hits are stopping times; their
release times after the fixed delay `.1` are therefore also stopping times.
The actual boundary ODE with deterministic inputs satisfies these requirements;
adapted inputs are also allowed if they preserve the Brownian-noise assumption.

During activity, absolute position obeys `dX=-.5 dt+.25 dW`, independently of the
coordinate velocity `dot b`. Every upper endpoint satisfies `b(t)+L>=1.55`.
Thus upper escape within an episode implies that this drifted Brownian motion
crosses the fixed level 1.55. Strong Markov at the episode start gives the
conditional bound

\[
\Pr(\hbox{upper escape in episode}\mid\mathcal F_{\rm start})
\le\exp\!\left(\frac{2\,MU(1.55-.2)}{SIGMA^2}\right)
=e^{-21.6}=4.161397394224149\,10^{-10}.
\]

For completeness, `exp(kappa*(X-.2))` with `kappa=-2*MU/SIGMA^2=16` is a
nonnegative martingale during an unrestricted active segment. Its maximal
inequality bounds hitting 1.55 by `exp(-16*1.35)`. Stopping earlier at the
lower boundary can only remove possible upper hits. This comparison remains
valid for a moving adapted boundary and does not require independence between
successive episodes.

By time T=1, the delay permits at most `1+floor(T/.1)=11` active starts, including
the initial episode. A conditional union bound therefore yields, per cell,

\[
e(1)\le11e^{-21.6}=4.577537133646563\,10^{-9}.
\]

This bound assumes the continuous point reset and initial reset atom. It is
not a proved numerical bound for the present centered FV stencil and finite-width
B3 deposits. It also is not an eight-cell coupled output-error bound: translating
an escape estimate into a feedback/readout perturbation needs a separate
stability argument. Permanent escape changes the asymptotic model, while this
continuous-law estimate is compatible with very small short-horizon escape.

## 5. A concrete family that retains the same physical experiment

Keep `L=2`, `tau=.1`, the eight-cell topology, 166 weights, and physical input
function fixed. Use

\[
M_n=40\,2^n,\quad h_n=.05/2^n,\quad
A_n=8\,4^n,\quad dt_n=.0125/4^n.
\]

Then `A_n*dt_n=tau`, and both diffusion and delay are refined consistently.
The required end rate is **`k_boundary,n=25*4^n`**, not the fixed number 25.
The maximum Euler outgoing probability is
`.46875+.1375/2^n`, always below one. The centered-rate positivity condition
also strengthens under refinement.

| n | Active sites | Age sites | dt | End rate | Max outgoing probability |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 40 | 8 | .0125 | 25 | .60625 |
| 1 | 80 | 32 | .003125 | 100 | .53750 |
| 2 | 160 | 128 | .00078125 | 400 | .503125 |
| 3 | 320 | 512 | .0001953125 | 1600 | .4859375 |

The B3 reset occupies four sites, so its physical support shrinks with `h`.
It has exact mean `reset-b` and variance `h^2/3`; for a C2 test function its
weak deposit error is bounded by `h^2*sup(abs(phi''))/6`. Keeping a nonzero
physical smoothing width would converge to a different reset kernel.

The age queue shifts one time cell per step and represents a fixed delay,
not an Erlang holding time. Source injection and active release are lumped
within a step; their timing error vanishes with `dt`. Age observation factors
must remain evaluated at `(j+.5)*dt`, and the number of age slots must grow.

An 80-step original sample has physical duration one. Its eight unique input
frames occupy `.125` time units each. At level n, repeat each original tick
`4^n` times, giving `80*4^n` steps. Holding the count at 80 would change the
physical duration and would not be a convergence experiment. Mean-boundary
readout remains the normalized time integral. The present binary profile
hardcodes 40/8 and must not be silently reinterpreted as this larger family.

## 6. A provable constant-boundary observable and its sensitivity

There is already a useful case in which a continuum limit and a boundary
sensitivity limit can be proved without assuming smooth density at a reset.
Fix a constant boundary, reset gap `g` strictly inside `(0,L)`, positive
discount `q0`, and positive refractory time. Let `beta=mu/(2D)` and
`z=sqrt(beta^2+q0/D)`. The discounted lower-hit transform before upper escape is

\[
H_{q0}(y)=e^{-\beta y}\frac{\sinh(z(L-y))}{\sinh(zL)}.
\]

It is the solution of `D H''+mu H'=q0 H`, `H(0)=1`, `H(L)=0`.
For an initial reset state, the expected sum of discounted lower-hit events is

\[
S_{q0}(g)=\frac{H_{q0}(g)}{1-e^{-q0\tau}H_{q0}(g)},\qquad
\frac{dS_{q0}}{db}=
\frac{-H'_{q0}(g)}{[1-e^{-q0\tau}H_{q0}(g)]^2}.
\]

**Proposition 4.** For the refinement family above, its discrete discounted
event sum and its derivative with respect to constant `b` converge to these
expressions with error O(`h^2+dt`), uniformly on compact interior reset gaps.

**Proof.** Let `G_h` be the active backward generator with both end killings.
Discounting events at the end of each discrete step gives the exact system

\[
(q_h I-G_h)H_h=k_\partial e_0,
\qquad q_h=(e^{q0 dt}-1)/dt=q0+O(dt).
\]

Its interior recurrence has roots `rho` satisfying
`r_plus*rho^2-(r_plus+r_minus+q_h)*rho+r_minus=0`.
Writing `rho=exp(ell*h)`, its symbol is
`D ell^2+mu ell+O(h^2)=q_h`. The two limiting roots are distinct for `q0>0`,
so `ell_h=ell+O(h^2+dt)`. Each exact grid solution is the restriction of a
two-exponential function. The first end equation, divided by the killing
rate, is
`H0-(r_plus/k_boundary)(H1-H0)+(q_h/k_boundary)H0=1`.
Since `r_plus/k_boundary=.5+O(h)`, Taylor expansion about physical position
zero cancels the half-cell first-derivative term and gives boundary value
`1+O(h^2+dt)`. The upper equation gives zero with the same order. The limiting
two-by-two boundary system is nonsingular, hence the interpolating exponential
functions and their derivatives converge uniformly with that order.

B3 deposition averages this smooth grid solution with exact first moment and
variance `h^2/3`. Its value and first derivative incur O(h^2) error, including
at knots. Thus the deposited lower-hit transform and its gap derivative
converge. Each lower hit is followed by exactly `A_n` queue shifts before
reset, giving the renewal denominator `1-exp(-q0*tau)*H_h`. This denominator
is at least `1-exp(-q0*tau)>0`. Applying the quotient rule proves the result. ∎

A small independent tridiagonal calculation on 2026-12-21 checked these formulas
at the current `mu=-.5`, `D=.03125`, `L=2`, `tau=.1`, `q0=.5`, and `g=.45`.
The continuum references are `H=.6538205461130322`,
`S=1.729379018070564`, and `dS/db=4.319354783450448`.

| Active sites | Absolute H error | Absolute S error | Absolute dS/db error |
| ---: | ---: | ---: | ---: |
| 40 | `6.791362e-3` | `4.671559e-2` | `1.764542e-1` |
| 80 | `1.707028e-3` | `1.189166e-2` | `4.524972e-2` |
| 160 | `4.273347e-4` | `2.986515e-3` | `1.138553e-2` |
| 320 | `1.068698e-4` | `7.474834e-4` | `2.850986e-3` |
| 640 | `2.671972e-5` | `1.869244e-4` | `7.130346e-4` |
| 1280 | `6.680070e-6` | `4.673443e-5` | `1.782767e-4` |

The calculation solves the displayed tridiagonal system, applies the same four
B3 weights and their boundary derivatives, and then applies the two renewal
formulas. It is a constant-boundary grid-family check, not a new trained runtime
or an observation of general nonlinear moving-boundary convergence.

The retained executable, full-precision observations, environment and timing
receipt are in [`constant_boundary/`](constant_boundary/README.md). That replay
uses the same six levels and parameters as the exploratory calculation above;
it is not retrospectively described as a preregistered experiment. The following
also reproduces the table (NumPy 2.3.5/SciPy 1.17.0):

```python
import numpy as np
from scipy.linalg import solve_banded
mu, D, q0, L, tau, gap = -.5, .03125, .5, 2., .1, .45
beta, z = mu/(2*D), np.sqrt((mu/(2*D))**2 + q0/D)
H = np.exp(-beta*gap)*np.sinh(z*(L-gap))/np.sinh(z*L)
dH_db = -H*(-beta-z/np.tanh(z*(L-gap)))
discount = np.exp(-q0*tau)
S, dS_db = H/(1-discount*H), dH_db/(1-discount*H)**2
for n in range(6):
    M, h, dt = 40*2**n, .05/2**n, .0125/4**n
    right, left, kill = D/h**2+mu/(2*h), D/h**2-mu/(2*h), 2*D/h**2
    qh = np.expm1(q0*dt)/dt
    diagonal = np.full(M, right+left+qh)
    diagonal[0], diagonal[-1] = right+kill+qh, left+kill+qh
    matrix = np.zeros((3, M))
    matrix[0, 1:], matrix[1], matrix[2, :-1] = -right, diagonal, -left
    rhs = np.zeros(M)
    rhs[0] = kill
    values = solve_banded((1, 1), matrix, rhs)
    coordinate = gap/h-.5
    base, t = int(np.floor(coordinate)), coordinate-np.floor(coordinate)
    w = np.array([(1-t)**3, 3*t**3-6*t*t+4,
                  -3*t**3+3*t*t+3*t+1, t**3])/6
    dw_db = -np.array([-(1-t)**2/2, 1.5*t*t-2*t,
                       -1.5*t*t+t+.5, t*t/2])/h
    hit = w @ values[base-1:base+3]
    d_hit = dw_db @ values[base-1:base+3]
    count, derivative = hit/(1-discount*hit), d_hit/(1-discount*hit)**2
    print(M, abs(hit-H), abs(count-S), abs(derivative-dS_db))
```

## 7. Existing full-feedback theorem and native qualification checks

An earlier research branch already contains a full finite-horizon convergence
argument for the actual FV/B3/FIFO gradients. The source is
[`FULL_FEEDBACK_ADJOINT.md` at `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md)
(blob `be13a038f3870872cb129fe81e6052426a19bfcf`). Its stated conclusions include
convergence of the full 76-parameter hidden-system sensitivities and fixed
physical zero-order-hold input directions, with smooth readout/loss composition.
It uses nonautonomous interior estimates, weak release-measure convergence,
full transition insertions, convergence of the feedback operator, and inversion
of its Volterra equation. It is stronger than finite-grid automatic
differentiation and must not be described as an unresolved project-wide theorem.

That argument explicitly depends on its
`prerequisites/ACTUAL_FORWARD_CONVERGENCE.md`,
`prerequisites/CONTINUOUS_CORRIDOR_WELLPOSEDNESS.md`,
`../FULL_RENEWAL_SENSITIVITY.md` and cohort estimates. The present document does
not independently re-prove that dependency chain. Its propositions above give
local, directly checkable finite-grid and constant-boundary results. In
particular, interior consistency alone does not replace the earlier proofs of
boundary-flux control, reinjection convergence, or nonlinear uniqueness.

The family in Section 5 has a concrete match to the earlier theorem's stated
hypotheses:

| Earlier hypothesis | Present family or coefficient check |
| --- | --- |
| `dt=tau/A`, with `dt/h^2` bounded away from zero and below `1/(3D)` | `dt/h^2=5`, while `1/(3D)=10.6666666667`; bounds 4 and 6 suffice. |
| Bounded boundary velocity and an interior reset corridor | `abs(v)<=.6`; reset gap is in `[.25,.65]`, so an interior margin `.2` suffices for `L=2`. |
| B3 initial/reset deposit, exact FIFO delay, new-frame reset, permanent upper escape | These are the current law-step conventions and are preserved by Section 5. |
| Smooth active fields and remaining-age fields, with release matching | The Call/Risk fields are analytic on the compact corridor; the smallest Risk denominator is above `.0908`. At age zero they equal the active field at the reset gap. No equality of firing and age-entry values is assumed. |
| Finite physical horizon, fixed bounded parameter vector and physical input directions | The proposed comparison fixes horizon one, checkpoint, and eight input frames across levels. |

This correspondence makes the earlier result applicable in scope, subject to
checking its dependency chain and the exact generalized implementation. It does
not make the current hardcoded 40/8 executable a refinement study, establish a
finite-precision guarantee, or supply a convergence rate for the nonlinear
coupled case. The following are precise **native qualification checks** for an
existing theoretical result, alongside the additional analytic oracle above:

1. Reproduce Proposition 4 through the generalized native grid implementation,
   comparing discounted count and boundary derivative, rather than only mass.
2. Prescribe `b(t)=-.25+.04*sin(2*pi*t)` to exercise the moving frame and reset
   location while its velocity stays inside the proven admissible bound.
   Compare cumulative lower/upper flux, active smooth moments, age observations
   and their directional derivatives on levels 0 through 3.
3. Restore the fixed learned boundary controller with the same checkpoint and
   physical input function on every level. Compare logits, boundary paths and
   integrated event counts. Keep fixed `L` error separate from domain-truncation
   error; a second study increasing `L` is necessary for a half-line claim.
4. Compare all 166 parameter directions or common joint directions, and input
   directions attached to the same eight physical input frames. Refined
   per-tick input gradients must be contracted or aggregated over those frames;
   their individual entries change scale when the time grid changes.

The fixed-grid C2 and conservation results, and the constant-boundary
observable theorem, are established here. The general moving-boundary
continuous-gradient claim has an earlier conditional proof; its prerequisite
audit and qualification against a generalized native grid are distinct tasks.
Neither follows from a single 40/8 run or from agreement of finite-grid AD
implementations.
