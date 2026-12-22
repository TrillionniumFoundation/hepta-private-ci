# Frozen protocol: replay learned reset weights through the full regenerative transient

Date: 2026-12-04, America/New_York. Freeze this file and its SHA256 before running the new numerical study.

## Scope and prior work

The prior repository already contains a conservative implicit time step, a deterministic refractory delay queue, and a discrete adjoint in `qualification/hcsn_boundary_telemetry_20261201/noisy-native-fold/transient/transient.py`. This study reuses that numerical construction. It is not a new renewal method or a new adjoint.

The immediate preceding `hx_reset_bridge` learned reset weights on identified post-reset intervals. Its `common_transition` was a killed, single-cycle transition with an absorbing atom, not the repeated-reset process. This study fills that particular prediction gap. No fitting, hyperparameter search, new data, or accuracy/speed benchmark will occur.

All source price parameters, the newly defined neural drift, reset support, true weights, learned weights, and oracle mean-rate-matched control are taken unchanged from the frozen bridge. The three learned vectors have already been fit using seeds 65161, 65167, 65171. All data and models are synthetic; this is not validation on biological recordings.

## Continuous model and initialization

Use the same fixed original-price CTMC generator Q approximating

`dX=[.48 - X - .1 A(X) - .6 L(X)^2/(L(X)^2+.03^2)]dt + sqrt(.008)dW`,

absorbed at zero and reflected at the stated numerical upper boundary. A hit records an event; the cell then waits a deterministic h=.05 and draws a new reset from {.15,.40,.65} with the selected weights w. Original prices are held at their wall values during the wait.

Unlike the preceding bridge's initial reset mixture, every model starts active at the same known x=.40 with no previous events and no refractory mass. Consequently all first-event laws are exactly independent of w; differences in this study arise only after reentry. With r_w the reset vector and b(t)=q_kill^T p(t), the exact finite-grid model is

`p'(t)=Q^T p(t)+r_w b(t-h)`, with negative-time flux zero.

The full Markov state includes refractory remaining time. Report active mass in common .1-wide spatial bins through 1.6 and refractory mass in common .005-wide remaining-time bins through .05. The union has 26 categories. Do not replace this with a killed absorbing atom or call a marginal active-plus-one-atom output the full age state.

## Positive time approximation

Adapt the prior implicit Euler active step and fixed-length queue, with L=h/dt an integer. Each interval's absorbed mass is assigned to the interval endpoint and released L steps later into r_w. The waiting duration of a numerically recorded event is exactly h; relative to the underlying continuous event time this is an endpoint time discretization, not an exact continuous-time solver. It is not an Erlang approximation.

Use the old module's unchanged `system(up,down,dt)` function, with rates extracted from the bridge's Q. The module's old diffusion constant and fixed reset are not used. Generalize only the reentry vector and retain probability accounting.

No clipping or renormalization of the main propagated probabilities is allowed. Report maximum mass error and minimum mass across all steps and models.

## Meshes and observation times

- Time refinement at 260 points, upper bound 1.3: dt=.005,.0025,.00125 (h/10,h/20,h/40).
- Primary learned prediction: 260 points, dt=.0025.
- Finer reference: 520 points, dt=.00125, using the true reset weights for comparisons.
- Separate spatial error: 260 versus 520 at dt=.00125.
- Upper-bound check: 640 points, top=1.6, dt=.00125; same dx as the 520-point reference.
- Observation times: 1,3,6,12. Time 1 is an early-sensitivity diagnostic; primary scientific comparisons are at 3,6,12.

For each learned weight and the rate-matched control, report joint projected-state TV, instantaneous two-price readout error, and cumulative expected event-count error versus the fine true reference. Also compare reset-only errors with the same fine solver, so approximation error is not hidden. Record all endpoint values even when they do not improve.

The control is granted the true *asymptotic* mean event rate as in the prior bridge. This does not assert equal finite-time count means under the common nonstationary initialization.

## Independent renewal verification

Build killed discrete-time kernels using sparse LU of `I-dt Q^T`, independently of the main banded queue update. Starting from the common initial state gives first-event kernel f0; starting from r_w gives f_w. For one-based event indices and a delay of L steps, g_w[n]=f_w[n-L] for n>L, otherwise zero.

Compute successive event densities `e_1=f0`, `e_(k+1)=e_k * g_w`. Sum them to obtain the total event sequence. The finite hard delay bounds the number of possible events at the horizon. If the generation series is stopped early, report an upper bound on all remaining expected count mass using the number of feasible generations times the last generation's total mass. The bound must be below 1e-10. Record any FFT roundoff negativity before setting such values to zero; exact convolution laws are nonnegative.

Independently reconstruct the active state by killed propagation from the common initial state plus the renewal release convolution. Refractory age masses come from event density in the appropriate last-h time windows. Verify the primary queue's projected state, price readout, and complete expected event sequence. Derive finite-time count distributions and Fano factors from `P(N_t>=k)=sum_(n<=t) e_k[n]`, and compare learned versus control at primary observation times.

The killed/no-reentry negative control must have identical law for every w and at most one event. Show that the full regenerative solution admits more than one expected event by the final horizon; this guards against repeating the earlier killed-transition mistake.

## Numerical acceptance and interpretation

Implementation gates (predeclared): main mass error <1e-9, main minimum probability >=-1e-13; independent renewal/queue maximum category or event-sequence difference <1e-8; convolution truncation bound <1e-10; FFT negative mass <1e-10 in absolute magnitude. Main probability masses must not be normalized afterward.

Approximation gates (predeclared): joint-state TV from medium to fine time step <.01; 260-versus-520 spatial TV <.01; corresponding cumulative expected-count relative differences <.01 at all observation times; upper-bound projected TV <1e-8. Report coarse-to-medium and medium-to-fine differences separately, without treating a refinement ratio as a rigorous continuum error bound.

Scientific comparisons are reported separately from implementation gates. The target is that each learned vector improves joint-state TV and price readout at times 3,6,12 versus the mean-rate-matched control, and improves the finite-time count Fano error. This is an empirical result to test, not a condition enforced by selecting weights or deleting outcomes. If any target fails, preserve and explain it. No claim of global likelihood convexity for hidden events, neural-data fit, full-network training, or hardware speed follows.

## Reproducibility

Archive the frozen protocol, its hash, exact source hashes, scripts, numerical results, primary event sequences, and independent verification. Reuse the existing bridge price snapshot and prior module rather than change them. New Python files omit `from __future__`. Do not mutate old experiments.
