# Complete positive-transmission-delay population operator

## Result and scope

This directory implements the positive-transmission-delay population model
studied in `../transmission_delayed_guard`. It keeps the entire numerical
active density, refractory age distribution, guarded boundary coordinate and
transmission history. The new operator has analytic JVP and VJP, retains
boundary-to-boundary coupling, and passes a strict discrete causal-delay test.
One prospectively fixed synthetic training run reduces its full trajectory
objective from 0.00352778048 to 0.0000707383870 after the prescribed 30 Adam
updates. The final boundary-coupling parameter has the wrong sign relative to
the teacher; parameter recovery is not established.

The implementation composes the frozen `population_operator/finite_volume.py`.
It changes no existing population, analytic-channel, audio, protocol or trained
artifact. There is no real-data run, classification score, test split, cloud
job, best-checkpoint selection or timing comparison in this experiment.

The continuum theorem concerns the model with strictly positive transmission
delay. This finite-volume program is a discretization of that model, not an
exact continuum flow or a proof of unconditional numerical stability for any
step size. The different zero-delay model has the classical-solution
obstruction proved in `../zero_delay_obstruction`.

## 1. Equations and retained state

For population i, the physical continuum equations being discretized are

\[
\partial_t p_i=D_i\partial_{yy}p_i+J_i(t-d)\delta_{a},\quad
p_i(t,b_i(t))=0,\quad \partial_y p_i(t,L)=0,\quad
J_i(t)=D_i\partial_y p_i(t,b_i(t)+),
\]

\[
\tau_i\dot q_i=\beta_i+\sum_j B_{ij}b_j(t)
                 +\sum_j W_{ij}J_j(t-\delta)-b_i(t)+f_i(t),
\qquad \delta>0,
\tag{P1}
\]

\[
b_i=\ell+(u-\ell)\operatorname{sigmoid}(q_i),\qquad
m_i(q_i)={db_i\over dq_i}=(u-\ell)s_i(1-s_i),
\quad \ell<u<a<L.
\]

The inherited deterministic age transport holds firing mass out of the active
population for the refractory interval d. The extra transmission history is
independent of this refractory state: a signal can arrive before the emitting
particle becomes active again. All populations in this minimal implementation
share grid geometry and the two physical delays; D, tau and baseline are
per-population parameters.

At time t_n, the numerical state is

\[
(M^n_{i,k}, R^n_{i,j}, q_i^n, H^n_{i,h}),
\]

where active M and refractory R are **cell/bin masses**, not densities. The
transmission slots contain rates and are not additional probability mass:

\[
H^n_{i,h}\simeq J_i(t_n-(h+1)\Delta t),\quad h=0,\ldots,K-1,
\qquad \delta=K\Delta t.
\tag{P2}
\]

The controller uses H[:,K-1]. After a step, H_new[:,0]=J_old and
H_new[:,1:]=H_old[:,:-1]. In particular the newest slot is still one time step
old at the next state time; this convention avoids an off-by-one zero-delay
path.

The refractory interval is d=M_age*dt. K and M_age are distinct positive
integers. Their values, dt, geometry and mesh size are fixed choices; this
module supplies no derivative with respect to them. Storing the full density
and both histories is consistent with the finite-closure obstruction in
`../no_finite_closure`.

## 2. Composition with the frozen population core

For cell width h=1/N in the fixed ALE coordinate and Z_i=L-b_i, define

\[
\lambda_i={2D_i\over Z_i^2h^2},\qquad
J_{i,\mathrm{old}}=\lambda_i M_{i,0}.
\tag{P3}
\]

Construct a separate copy of the core parameters with its instantaneous
weights set identically to zero. Pass the effective external forcing

\[
f_{\mathrm{eff}}=f+W H_{K-1}
\tag{P4}
\]

to that core. Its coordinate update is therefore exactly

\[
q^{n+1}=q^n+\Delta t\,\tau^{-1}
 [\beta+B b^n+W H^n_{K-1}+f^n-b^n].
\tag{P5}
\]

Its moving-domain midpoint geometry, Scharfetter--Gummel internal rates,
normalized positive reset source, implicit tridiagonal active solve, absorbing
emitted mass and deterministic refractory shift remain the inherited ones.
The source and active-state update are still differentiated through old and
new boundary positions and midpoint velocity.

The original parameter object is never modified. Both the physical parameters
and the separate internal zero-W parameters are copied into each reverse cache.
As in the inherited core, callers must not mutate retained old-state arrays
before reversing the tape.

This composition is preferable to adding W*(H_last-J_old) to the forcing and
then relying on cancellation with W*J_old inside the core. It represents the
same mathematical map and makes the absence of an instantaneous path exact in
floating-point computation.

The emitted mass E_n is computed by the implicit density update. In general

\[
E_n\ne\Delta t\,J_{\mathrm{old}}.
\]

The history and controller use J_old, while the refractory shift uses E_n.
The continuous cycle-count bound must not be applied to the discrete sum of
dt*J_old. Total active-plus-refractory mass is conserved using the emitted
mass E_n. A small numerical discrepancy between these two rates is part of the
consistent time discretization, not an additional channel of particle mass.

## 3. Complete derivatives

For any tangent, the effective forcing derivative is

\[
\dot f_{\mathrm{eff}}=\dot f+\dot W H_{K-1}+W\dot H_{K-1}.
\tag{P6}
\]

The internal core tangent for its identically zero W is also identically
zero. All D, tau, baseline, B, initial mass, age, coordinate and forcing
tangents remain active. For the new history entry,

\[
\dot J_{i,\mathrm{old}}=\lambda_i\dot M_{i,0}
 +M_{i,0}\,{2\over h^2}
  \left({\dot D_i\over Z_i^2}+{2D_i\dot b_i\over Z_i^3}\right),
\qquad \dot b_i=m_i\dot q_i.
\tag{P7}
\]

The new history tangent is (P7) in slot zero followed by the shifted old
history tangent. No history formation is detached.

For the reverse map, let g be the inherited core's cotangent to effective
forcing and let barH_new be the new-history cotangent. Then

\[
\overline W=g H_{K-1}^{\mathsf T},\qquad
\overline H_{K-1}\mathrel{+}=W^{\mathsf T}g,\qquad
\overline H_{0:K-1}\mathrel{+}=\overline H_{\mathrm{new},1:K},
\]

\[
\overline J_{\mathrm{old}}=\overline H_{\mathrm{new},0},\quad
\overline M_{i,0}\mathrel{+}=\lambda_i\overline J_i,
\]

\[
\overline D_i\mathrel{+}={2M_{i,0}\over Z_i^2h^2}\overline J_i,
\qquad
\overline q_i\mathrel{+}=
m_i{4D_iM_{i,0}\over Z_i^3h^2}\overline J_i.
\tag{P8}
\]

The internal core's hypothetical derivative with respect to its own zero W
is discarded because that parameter is constant in this composition. The
physical derivative is (P8), which includes the original W map exactly.
This is a change of parameterization, not a stopped-gradient approximation.
The external forcing cotangent is g. All other core adjoints are retained.

`rollout_vjp` also accepts one cotangent for every post-step state, so a loss
on the full boundary trajectory is differentiated through every time step.
The K=1 overlap case is tested separately. No floating finite differences are
used to compute a training gradient.

## 4. Initial law and stationary checks

The fixed initial physical law uses the continuum reflected, reset stationary
solution at each chosen boundary:

\[
T_i={ (L-b_i)^2-(L-a)^2\over2D_i},\qquad
J_i={1\over d+T_i},\qquad
p_i(y)={J_i\over D_i}\min(y-b_i,a-b_i).
\tag{P9}
\]

`continuum_stationary_state` integrates this piecewise linear density over
each physical cell exactly, sets each age bin to J_i*dt, and fills the entire
transmission history with J_i. Its first numerical cell must end below reset,
so that (P3) recovers the correct initial boundary flux. In the prescribed
case, the two total masses are 1+2.22e-16 and numerical initial flux agrees
with the continuum value to at most 1.11e-16.

This initial state is kept fixed throughout training. No initial-law
derivative is supplied by the initializer. The general step derivative can
vary D independently of that initial state, as exercised in the joint test.
The fixed initial density has the expected derivative jump at the reset
source. The stronger classical compatibility of all time derivatives at an
initial moving boundary is not asserted.

The reset source in the finite-volume core is a normalized Gaussian with
width 1.5 grid cells, so (P9) is **not** its exact discrete stationary state.
To test fixed points without confusing that source approximation with
transmission delay, a second check obtains the inherited exact numerical
stationary law from its tridiagonal occupation solve. The baseline balances
that numerical rate, and every history slot is held at the same rate.
Both K=1 and K=7 remain fixed through 80 updates, with the largest state/rate
change below 3.26e-14. These roots have rates
(0.3711005419, 0.6360116012); the separate continuum initial rates are
(0.3703703704, 0.6349206349).

## 5. Frozen protocol and derivative evidence

`PROTOCOL.json` was written before the new implementation was run, with SHA256
`31c2e7d2815fdc774fd6a4a714e07612e01fda7bbcff390294f9f4d399c954a7`.
The fixed case has 2 populations, 32 active cells, 30 refractory bins,
dt=0.01, K=7 and 80 updates. Thus d=0.3, delta=0.07 and T=0.8: the derivative
test crosses more than two refractory periods and eleven transmission periods.
The initial boundaries are (-0.1,0.05), D=(0.25,0.35), tau=(0.5,0.7),
with guard (-2,0.8), reset 0.9 and reflecting endpoint 1.

The fixed baseline is (-0.1370370370,-0.0402380952), obtained from the initial
weights and continuum initial rates. Teacher and learner reuse it. External
forcing is identically zero. Random directions are fixed by the protocol seed
and cover initial active/age mass, q and transmission history, all D/tau/
baseline/W/B entries, and all forcing times. Scalar losses include final
state, intermediate states/history and emitted mass.

| Check | Observed result |
|---|---:|
| Mass conservation over 80 updates | 2.45e-15 maximum absolute error |
| Smallest active/age cell mass | 7.99e-4 |
| Smallest guard gap | 0.6476 |
| Full JVP/VJP inner-product difference | 1.95e-16 |
| Central-FD scalar error, both fixed steps | at most 1.85e-9 |
| Central-FD final-state/history error | at most 1.30e-9 |
| K=1 JVP/VJP inner-product difference | 2.78e-17 |
| Boundary perturbation and JVP, updates 1 through 7 | exactly zero |
| Boundary perturbation, update 8 | 1.57518e-4 |

The causal perturbation transfers a small amount of mass from the second
active cell to the first while holding q and initial history fixed. This is
an exact interface test of the discrete delayed map. Its altered initial
flux is intentionally not matched by the fixed past history, so the perturbed
law is not offered as a continuously compatible initial condition for the
continuum theorem. The base continuum initialization is compatible in initial
flux; the interface derivative is defined on the larger numerical state space.

`VALIDATION.json` stores every prescribed check, finite-difference step and
source identity. The original core hash remains
`d65f515fa9f2f994d2c2305212ffbe8d6b4df367afa23e0b766bcbee78846fb1`.

## 6. The single synthetic training run, including its negative result

The teacher coefficients are W00=0.35, W11=0.45, B10=0.2. The learner starts
from W00=0.1, W11=0.15, B10=0.05. Only those three entries are trained;
all other matrix entries, D, tau, baseline, initial state/history, geometry
and both delays remain fixed. The full objective is

\[
\mathcal L={1\over 80\cdot2}\sum_{n,i}(b^n_i-b^{n,*}_i)^2
 +{0.1\over80\cdot2}\sum_{n,i}
       \left({E^n_i\over\Delta t}-{E^{n,*}_i\over\Delta t}\right)^2.
\tag{P10}
\]

Training uses the analytic VJP above and the physical-boundary chain
barq=m(q)*barb. The emitted-rate term includes its division by dt in the
reverse chain. A separate full-objective central-FD check at the initial
parameters has error at most 3.72e-12.

The protocol fixes 30 Adam updates, learning rate 0.04, default moment factors
0.9/0.999 and epsilon 1e-8, without clipping, weight decay, schedule, restarts
or seed selection. All 31 parameter points, objectives, gradients and entire
boundary/rate trajectories are stored in `TRAINING.json`.

| Quantity | Result |
|---|---:|
| Initial objective | 0.00352778047885 |
| Prescribed final objective, update 30 | 0.0000707383869541 |
| Final/initial objective | 0.02005181087 |
| Final W00 | 0.3186127011 |
| Final W11 | 0.3658230920 |
| Final B10 | -0.2631312888 |

The objective is nonmonotone. Update 7 reaches 3.3949e-6, below the final
objective; it is retained in the record and is not selected as the result.
All iterates preserve positive mass and the guard, with mass error at most
8.44e-15. The predeclared gate asks only whether the final objective is below
the initial one and forward/gradient calculations remain finite.

**The B10 sign is not recovered.** The teacher's boundary coupling is
positive while the final trained value is negative. A single unforced
trajectory and this short optimization do not identify the teacher's
parameters. This observation does not by itself prove structural
nonidentifiability either: finite optimization, correlated effects and
limited excitation can all contribute. The supported claim is that the
complete delayed density/age/history operator accepts full BP and reduces
this trajectory loss. There is no classification or generalization claim,
no successful edge-recovery claim, and no training-time advantage comparison.

The measured local wall times were 0.2245 s for the prescribed validation,
1.6120 s for the complete synthetic training receipt, and 0.2754 s for
refinement. They are execution receipts on this runtime, not a hardware
benchmark or a scaling claim.

## 7. Same physical delay under numerical refinement

The prospective refinement sequence is N=32/64/128, dt=0.01/0.005/0.0025,
M_age=30/60/120, K=7/14/28 and 80/160/320 updates. It preserves d=0.3,
delta=0.07, T=0.8, all physical coefficients, the same baseline, and the
continuum initial density. No training or parameter refitting occurs at
these grids. Fine emissions are aggregated over each coarse time bin before
comparing rates, so rates refer to the same physical time interval.

| Comparison | Boundary RMS difference | Coarse-bin emitted-rate RMS difference |
|---|---:|---:|
| 32 vs 64 cells | 8.19604e-5 | 7.54330e-4 |
| 64 vs 128 cells | 2.68615e-5 | 1.81255e-4 |

The successive RMS differences decrease by factors approximately 0.328 and
0.240. This is a short consistency observation between numerical grids,
not a continuum error estimate, inferred universal order, or global
convergence proof. The source regularization shrinks with grid size.
`REFINEMENT.json` retains every trajectory and all physical grid settings.

## 8. API and reproduction

The main API is `State`, `Grid(population_grid, transmission_steps)`, `step`,
`step_jvp`, `step_vjp`, `rollout`, `rollout_jvp` and `rollout_vjp` in
`delayed_finite_volume.py`. `State.population()` exposes the inherited active,
age and coordinate state for same-generator frozen-parameter analytic C/h
readouts. Such readouts remain external; changing b does not turn a frozen
value function into a true nonstationary future value. This synthetic
experiment fits b and emitted rate, not a C/h classifier.

Only NumPy and SciPy beyond the standard library are required. From this
directory, the output paths below must be absent before running:

```bash
python verify_delayed.py --output VALIDATION_RECHECK.json
python train_synthetic.py --output TRAINING_RECHECK.json
python verify_refinement.py --output REFINEMENT_RECHECK.json
```

Scripts refuse to overwrite an existing receipt. The complete reproducible
experiment is in these files; the frozen inherited core is referenced by a
relative path and checked by SHA256. Numerical/source receipts are self
contained and contain no dataset or machine-specific operational path.

The addition closes the gap between a positive-delay continuum construction
and a differentiable working numerical operator in this restricted class.
It does not close large-model scaling, learned delay values, arbitrary
nonlinear generators, all-modal encoders, source-law calibration, or superiority
over Transformer/SNN training. Those require separate designs and evidence.
