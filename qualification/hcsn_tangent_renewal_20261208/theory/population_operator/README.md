# A conservative differentiable moving-boundary population operator

This directory implements the **full activity density, deterministic refractory
age history, and guarded moving boundary** of a zero-drift diffusion population.
It supports several coupled populations, explicit boundary messages between
layers, analytic forward directional derivatives, and reverse propagation
through an entire finite trajectory. It is a numerical population operator, not
a replacement of the population by two scalar variables.

The implementation and verification close a specific executable-model gap:
the moving-boundary population can now be simulated and differentiated while
retaining its probability state. They do not prove global well-posedness of the
nonlinear continuum feedback PDE, convergence of arbitrary learned networks,
multimodal quality, or an advantage over Transformer/SNN training.

## 1. Physical model and state

For population `i`, the active density satisfies

\[
 \partial_t p_i=D_i\partial_{yy}p_i+J_i(t-d)\delta(y-a),
 \qquad b_i(t)<y<L,
\]

with absorbing `p_i(b_i(t),t)=0`, reflecting `p_{i,y}(L,t)=0`, and outgoing
flux `J_i=D_i p_{i,y}(b_i(t),t)`. Here `a` is a **fixed absolute physical reset
location**. Activity which exits the absorbing boundary spends deterministic
time `d` in the refractory state before re-entering activity at `a`.

The model has a strict geometric guard `ell < b_i < u < a < L`. In the guarded
coordinate

\[
 b_i=\ell+(u-\ell)\operatorname{sigmoid}(q_i),\qquad
 m_i=\frac{(b_i-\ell)(u-b_i)}{u-\ell},
\]

the implemented controller is

\[
 \tau_i\dot q_i=b_{0i}+\sum_j W_{ij}J_j
                   +\sum_j B_{ij}b_j+u_i(t)-b_i.
\]

`W[i,j]` sends a source population's flux to receiver `i`; `B[i,j]` sends its
continuous **boundary value**. The controller's sigmoid is a coordinate map
which preserves the guard; it is not an imposed sigmoidal rate-feedback curve.
The equivalent equation for `b` contains the mobility `m_i`. It therefore must
not be mistaken for a controller with constant coefficient in `dot(b)`.

The two-population layer demonstration has diagonal `W` and only `B[1,0]`
nonzero. Source 0 sends its boundary to population 1, with no reverse edge.
This feedforward topology does not establish stability for arbitrary cyclic
`B` or `W` matrices. Signed weights are accepted by the numerical API.

The complete numerical state is:

| Field | Shape | Meaning |
| --- | --- | --- |
| `active` | `(units, cells)` | Active **cell probability masses** |
| `refractory` | `(units, delay_steps)` | Probability masses in deterministic-age bins |
| `coordinate` | `(units,)` | Guard coordinate `q` |

`b` is a message and a controller state variable. It is not a complete Markov
state for the population. The density and age history remain present in every
forward and backward step. Populations do not exchange probability mass when
they exchange messages; each population's own total mass is conserved.

## 2. Moving-domain transformation, including the Jacobian

Set

\[
 Z=L-b(t),\quad x=\frac{y-b(t)}{Z},\quad r(x,t)=Zp(y,t),\quad
 x_a=\frac{a-b}{Z}.
\]

The factor `Z` is required because `r dx=p dy`. On the fixed interval `(0,1)`,

\[
 \partial_t r=-\partial_x F+J(t-d)\delta(x-x_a),\qquad
 F=-\frac{D}{Z^2}\partial_x r-\frac{(1-x)\dot b}{Z}r.
\]

Thus the ALE velocity is `v=-(1-x) dot(b)/Z`. An increasing absorbing boundary
moves surviving probability toward smaller reference `x`. The reflecting end
has `v(1)=0`. At the absorbing end `r(0)=0`, so the boundary advective flux
vanishes; outgoing probability is the diffusion boundary flux.

The code stores integrals of `r` over reference cells, not samples of `p` or
`r`. `density_cell_averages` converts back using physical width `Z/cells`.
`physical_cell_centers` includes the derivative of physical sampling locations
with respect to the guarded boundary coordinate.

## 3. Positive conservative discretization

Let `h=1/cells`. A step first updates `q` explicitly from the old boundary and
old numerical flux. It then forms the midpoint boundary and its secant velocity,
`b_mid=(b_old+b_new)/2`, `v_b=(b_new-b_old)/dt`. The activity solve uses these
coefficients with backward Euler. This partitioned scheme is first order in
time; a midpoint coefficient does not make it second order.

For each interior face, the Scharfetter–Gummel flux uses

\[
 \kappa=D/(L-b_{\rm mid})^2,\quad P=hv/\kappa,\quad
 \mathcal B(P)=P/(e^P-1),
\]

\[
 F_{k+1/2}=\frac{\kappa}{h^2}
       [\mathcal B(-P)m_k-\mathcal B(P)m_{k+1}].
\]

`m_k` here denotes an activity cell mass, not the boundary mobility. Both
directional transfer rates are nonnegative. A series treats the removable
zero of `mathcal B`, and stable exponential formulas treat large arguments.
The left boundary's exit coefficient is `lambda=2*kappa/h^2`, from the
half-cell distance to its zero Dirichlet value. The right boundary has no
outgoing flux.

The resulting activity generator `A` is Metzler. Its columns sum to zero,
except the first column, which sums to `-lambda`. If `R` is the old mass in
the last refractory bin and `s` is the unit-mass reset source, the active step is

\[
 (I-\Delta t A)m^{n+1}=m^n+R s,
 \qquad E^n=\Delta t\lambda m^{n+1}_0.
\]

The refractory update shifts every old age bin by one bin and inserts `E^n`
in bin zero. With `M=delay_steps`, the exact discrete delay is `d=M*dt`.
Event mass emitted in time step `n` is released in step `n+M`. Within-step
timing is a first-order approximation; this is not an exact continuous event
time simulation. The API does not differentiate integer `M` or `dt`.

### Nonnegativity and conservation of the discrete map

`I-dt*A` has positive diagonal, nonpositive off-diagonal entries, and is
strictly column diagonally dominant because of its identity term. It is a
nonsingular M-matrix with a nonnegative inverse. Therefore nonnegative input
activity, refractory mass, and reset source produce nonnegative output mass.
This property does not require an explicit diffusion CFL condition.

Multiplying the activity equation by the all-ones row gives

\[
 \sum_k m^{n+1}_k+E^n=\sum_k m^n_k+R.
\]

The age shift changes refractory mass by `E^n-R`, so activity plus refractory
mass is conserved exactly in exact arithmetic, and to solver roundoff in the
recorded executions. There is no state renormalization, negative-mass clipping,
or detached correction in either the forward map or its derivatives.

These are properties of the numerical step. They do not assert unconditional
accuracy or stability of the explicitly advanced feedback controller. Extreme
finite-precision guard saturation is rejected with an arithmetic error instead
of clipping the boundary or silently changing its derivative.

The controller uses old-state instantaneous `J`, whereas its conservatively
emitted event mass is `E=dt*lambda_mid*new_active[0]`. In general `dt*J_old`
and `E` differ. Consequently the continuous pathwise cycle-count bound from
the guarded-feedback theory cannot be applied unchanged to the discrete
controller sum `sum(dt*J_old)`. At a fixed mesh, `J_old` has the finite bound
`2*D*total_mass/((L-u)^2*h^2)`, which depends on mesh width. Inheriting a
continuum cumulative-count estimate for this controller requires numerical
error control; probability conservation by itself does not establish it.

### Differentiable numerical reset

A moving delta injection crosses cells, so a hard nearest-cell insertion would
introduce a different nonsmooth map. The implementation instead uses positive
Gaussian weights centered at `x_a`, normalized to one, with reference width
`1.5*h` by default. This is an explicitly declared **numerical regularization**
of the delta, which vanishes under spatial refinement. It is not an exact
fixed-grid representation of the physical reset law.

The reset derivative includes

\[
 \frac{dx_a}{db}=-\frac{L-a}{(L-b)^2}.
\]

Normalization here defines the injection's unit source measure. It does not
renormalize the evolving population state. The stationary comparison in the
validation suite checks convergence back to the exact point-reset diffusion.

## 4. Forward derivatives and BP

`step_jvp` differentiates the controller, guard map, midpoint geometry,
boundary velocity, SG rates, absorbing flux, moving reset weights, implicit
solve, and age shift. For `M=I-dt*A`, the implicit tangent is

\[
 \delta m^{n+1}=M^{-1}
       (\delta\mathrm{rhs}+\Delta t\,\delta A\,m^{n+1}).
\]

`step_vjp` implements the adjoint with a transposed tridiagonal solve. The
rollout reverse routine accumulates parameter cotangents and propagates through
every density and age state. It returns gradients with respect to the entire
external input sequence, so an upstream learned encoder can be trained through
this population layer. It supports final-state, per-step emitted-mass, and
per-step state objectives.

This is ordinary reverse-mode differentiation of the implemented discretized
dynamics. It does not remove BP, does not approximate it with a spike surrogate,
and does not establish convergence of these gradients to a continuum shape
derivative as the mesh is refined.

The current reference implementation uses NumPy and SciPy banded solves, with
a Python loop over populations. Its leading solve work per time step scales
linearly in cells and populations, plus dense `W/B` message work; retained
trajectory storage grows with time steps, populations, activity cells, and age
bins. It is not an optimized GPU or large-model implementation. Batch examples
require separate trajectories or explicit block structure; the API has no
implicit batch dimension.

## 5. Frozen-generator dual-channel readouts

The active mass quadrature is compatible with the same-generator analytic
readouts in `../dual_channel_closed_form/`. The generic interface takes values
at current physical cell centers and computes `sum(active_mass * value)`.
There is no extra `dx` factor and no division by active probability. Optional
refractory readout values can be supplied explicitly.

For moving-boundary gradients, the readout must include both changing cell
masses and the total derivative of its physical evaluation points. The
generic `mass_weighted_readout_jvp` accepts this value tangent. It does not
silently interpret a frozen-boundary discounted value as the exact future
value of a nonstationary boundary process. Call/equity readouts are not added
as an extra physical force, which would change the stated diffusion generator.

## 6. Independent numerical validation

`VALIDATION.json` records actual execution of `verify_population.py`; it also
records SHA-256 hashes of both numerical source files. The tests use exact
physical reference solutions and central finite differences in addition to
internal identities.

| Check | Recorded result | Interpretation |
| --- | --- | --- |
| Three coupled populations, 300 moving-boundary steps | Maximum total mass error `6.33e-15`; all masses positive | Roundoff conservation and positivity, with both signs of boundary velocity |
| Deterministic-age release | Exactly zero error against the shifted event history | Integrated event mass is released after the specified discrete delay |
| Exact stationary point-reset law | Rate error `5.61e-3` at 16 cells to `2.18e-5` at 256; rate order approaches 2 | Vanishing reset regularization and FV solution approach the analytic density/rate |
| Exact killed heat eigenmode | Spatial orders `1.99974, 1.99993, 1.99998` | Independent PDE space convergence before the first reset |
| Backward-Euler time refinement | Temporal orders `0.9913, 0.9956, 0.9978` | First-order temporal behavior, with space error separated by a sparse exponential |
| Prescribed moving boundary at speeds `-0.15,+0.15` | Both manufactured physical PDE errors decrease under all refinements; final orders `1.024,1.264` | Exercises the ALE velocity sign, Jacobian, moving absorption and reflection |
| One-step JVP/VJP pairing | Error `2.60e-18` | Forward and reverse linear maps agree |
| 35-step trajectory, 3.5 delay cycles | Complete objective FD error `1.33e-11`; pairing error `2.60e-18` | Reverse gradients include delayed returns and the full moving state |
| Moving physical readout | FD error `2.83e-11` | Cell motion and mass changes are both included |
| Boundary DAG isolation | Source trajectory unchanged exactly when edge is removed; receiver boundary changes `-0.003953` | Layers really exchange `b`, in addition to their retained internal states |

The moving-boundary reference uses

\[
 p(y,t)=(L-b(t))^2-(L-y)^2,\quad b(t)=b_0+v_b t,
 \quad f=2D-2v_b(L-b(t)).
\]

It satisfies the physical absorbing and reflecting conditions. Its explicitly
declared smooth bulk source `f` appears only in the manufactured verification
problem; ordinary model steps retain the point-reset source. Comparison is to
exact cell integrals of `r=(L-b)^3(2x-x^2)`, not to a second invocation of the
same recurrence.

These finite examples are not a general proof of convergence for arbitrary
nonlinear boundary histories. The source width, partitioned controller step,
mesh, and delay approximation remain numerical choices.

## 7. A real multi-update training demonstration, with its limitation

Before any optimizer run, `TRAINING_PROTOCOL.json` fixed the objective, two
population geometry, initial state, forcing, teacher, three trainable entries,
optimizer, 80-step trajectory, 30 updates, and success/failure rules. Its SHA-256
is `655e75601e3a3bfcb69b77fa0f8b58acdb8372d6192562708b60e4a9660c21eb`.
`TRAINING_RESULT.json` includes all 31 evaluations, gradients, parameters,
invariants, source hashes, and the complete target and final trajectories.

The synthetic teacher uses the same numerical scheme with
`(W[0,0], W[1,1], B[1,0])=(0.35,0.45,0.20)`. Training begins at
`(0.10,0.15,0.05)`. The loss compares both boundary trajectories and
conservatively emitted mass per unit time. There is no teacher/test adaptation,
real dataset, best-checkpoint substitution, or change of protocol after seeing
the result. The pre-fit full-objective directional gradient agrees with central
differences to at most `3.64e-11` across the three fixed step sizes.

After exactly 30 Adam updates:

| Quantity | Initial | Final update 30 |
| --- | ---: | ---: |
| Total trajectory loss | `0.02093826522` | `0.0004404921253` |
| `W[0,0]` | `0.10` | `0.3156155623` |
| `W[1,1]` | `0.15` | `0.3539855963` |
| `B[1,0]` | `0.05` | `-0.1872857456` |

The final loss is 2.10377% of its initial value, a 97.8962% reduction. Every
recorded update preserves the mass/positivity/guard checks. **The teacher's
parameters were not recovered:** the learned boundary edge even has the
opposite sign. The frozen protocol permits signed `B`; it does not impose
positive connectivity or parameter-identification success. This result proves
that the full multi-step numerical operator can be optimized through BP for
this finite trajectory objective. It does not prove parameter identifiability,
recovery of a physical mechanism, or generalization to new signals.

The reported CPU wall time is approximately 4.88 seconds for this small
demonstration, including pre-fit finite differences and all updates. It is
neither a matched timing comparison nor evidence of a training advantage over
other architectures.

## 8. Reproduction and API

Dependencies: Python 3.10 or newer, NumPy and SciPy. No Torch, autograd package,
GPU, external dataset, network request, or account is needed.

From this directory:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python verify_population.py --output VALIDATION_REPLAY.json
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python train_demonstration.py --output TRAINING_REPLAY.json
```

Replay names preserve the original retained outcomes. Wall times and tiny
floating-point details can depend on the execution environment.

Minimal use:

```python
import numpy as np
from finite_volume import Grid, Parameters, stationary_state, rollout

grid = Grid(cells=64, delay_steps=80, dt=.005,
            reset=.6, lower_guard=-.2, upper_guard=.4)
p = Parameters([.7], [1.], [0.], [[0.]])
initial, fixed = stationary_state([0.], p, grid)
p.baseline = fixed['controller_baseline']
final, emissions, tape = rollout(initial, p, grid, 100,
                                forcing=np.zeros((100, 1)), retain_tape=True)
```

For network losses, use `rollout_vjp` with final-state cotangents,
`emission_cotangents[time,unit]`, and optionally one
`intermediate_cotangents[time]` `State` per post-step state. It returns the
initial-state cotangent, parameter cotangents including `W` and `B`, and
`forcing_cotangents[time,unit]`. `rollout_jvp` provides a directional derivative
of final state and the full emission sequence.

## 9. Remaining scope boundaries

This implementation does not supply a proof of nonlinear continuum
well-posedness, arbitrary-network stability, or mean-field convergence from a
finite spiking particle network. Its coefficients use zero physical drift;
adding a call-derived force requires a new generator and new derivations.
Its delay is deterministic on a fixed time grid and is not trainable here.
Its reset is numerically regularized at a finite mesh. Its finite-horizon
gradients are discrete gradients, without a continuum gradient convergence
theorem. Its current compute/memory costs are not optimized for large models.
Real audio, multimodal learning, fair baseline comparisons, and native runtime
adoption require separate evidence.
