# Learned moving-boundary delayed-query pilot — frozen protocol

This is a new, small task-training increment after commit `594175c2801328694e706738ce84b86462d2a581`. The earlier moving-boundary qualification already demonstrated a two-cell full adjoint on a synthetic tracking functional, with zero task-training steps. This pilot asks whether an actual learned moving-boundary controller can retain information for the existing delayed-query task, compared with an equally sized current controller. It does not claim a new closed-form solution for a coupled moving financial optimal-stopping problem, or superiority to Transformers, production SNNs, multimodal encoders, or state-of-the-art sequence models.

## Model and physical semantics

Each arm has four cells, each with 26 active probability bins, a two-bin refractory age law at `dt = 0.025`, and one scaled log-boundary/controller coordinate. The complete stored state has 116 scalars, with 112 independent coordinates after the four mass constraints. Feedback reads three observables per cell but never replaces the full active and age laws by these moments. Initial active state and reset use the same fixed distribution in relative coordinates; their physical distributions move with the wall in the moving-boundary arm. The upper boundary is reflecting. The positive backward-Euler killed generator and explicit delayed reinjection are the same for both arms. The queue's nominal refractory parameter is `d = L*dt = 0.05`; the overall recurrence is not exact continuous-time renewal. In a fixed generator its stationary cycle time is `M+d+dt`, versus `M+d` in continuous time, where `M` is the continuous killed-chain mean first-hit time. This documented extra-tick bias is retained and probed by the clock views.

Let `m` concatenate the cell observables, `s` denote the four controller coordinates, `beta = 0.004/1.3`, `ell = beta*s`, and `B = exp(ell)`. For both arms:

```
gamma = 0.2 + 3.8 sigmoid(decay_raw)
v = 5 tanh((-gamma*s + boundary_bias + K*m)/5)
s_next = s + dt*v
q = 30 tanh((W_in*x + bias + J*m)/30)
```

The moving-boundary arm uses `u = q + (I-U)*s + v`. Its effective relative-coordinate physical drift input is exactly

```
0.48 - beta*q + U*ell - ell - ell_dot = 0.48 - beta*u,
ell_dot = beta*v.
```

Thus the intercell matrix `U` transmits actual log-boundary levels, and the moving-coordinate wall velocity `-ell_dot` is retained. Piecewise linear interpolation of `s` defines an absolutely continuous controller path; the finite-volume update is a first-order approximation, not an exact continuous-flow propagator. The finance-informed force and Call/Risk observation tables are the immutable stationary local geometry in `geometry.npz`; their origin and SHA-256 are recorded in `GEOMETRY.json`. They are not claimed to be the optimal financial value functions for the newly coupled, task-driven moving wall.

The matched **current-control** arm uses `u = q + (I-U)*s` and the same auxiliary controller ODE. Here `s` is an extra filtered current-control state at a fixed physical threshold, so there is no coordinate-wall velocity to subtract. It has exactly the same 116 stored scalars, 161 trainable scalars, initialization distribution and optimizer budget. Its recorded exponential controller coordinate is only a diagnostic; it is not a physical threshold. Omitting the velocity *gradient* while retaining the moving-boundary forward law is a deliberately wrong numerical negative control, not this scientific baseline.

The 161 trained parameters are input weights 20, input bias 4, direct moment weights 48, boundary-controller moment weights 48, intercell level weights 16, boundary bias 4, decay coordinates 4, initial controller coordinates 4, readout weights 12 and readout offset 1. Both arms use an explicit complete-state reverse pass, including the transpose killed-generator solve, escape derivative, reset age credit, all feedback paths, level transmission, wall velocity, decay and initial boundary coordinates. This is BP through the discrete complete law, not an algorithm that replaces BP.

## Qualification before fitting

`qualify` seals all source files and immutable geometry before execution. It checks every one of 161 parameter derivatives in each arm (322 central differences at epsilon `1e-4`) on four complete delayed-query episodes. Each derivative must agree within `3e-7 + 3e-5*abs(finite_difference)`. A separate joint direction at a second parameter seed must agree within `3e-6`. Normalization is fixed during every finite difference. All ten block gradient norms must exceed `1e-10`. The wrong omitted-velocity gradient must differ by more than `1e-7`. Forward and transpose Thomas solves are checked against dense linear solves at four drives, with maximum absolute error below `1e-11`.

Complete probability mass error must be below `1e-10`, state entries at least `-1e-13`, boundaries finite and positive, the physical-coordinate drift identity below `5e-15`, log-boundary motion above `1e-5`, and actual off-diagonal level transmission above `1e-6`. Model outputs must differ, excluding an accidentally identical baseline. Failure blocks fitting and is retained. Qualification seeds `870199`, `870197`, `870193`, `870191`, `870189` are separate from all fitting and evaluation seeds.

## Training, normalization and selection

There are three fresh initialization seeds, `870211, 870217, 870223`. Each gets 128 training episodes from `seed+1000` and 64 validation episodes from `seed+2000`; the two arms share these populations and corresponding initial arrays. Arm execution order rotates by seed. Inputs have 40 steps and five channels. The first value is shown at steps 0–3; the second at a uniform integer start 14–20 for four steps; a ±1 query at steps 30–39 asks for the first or second value. Values are uniform on [-1,1]. No new test population is generated during qualification or fitting.

Final observed features are normalized using the initial encoder's **training-only** means and standard deviations, with a fixed floor of `0.001`. Normalization remains fixed through hidden training and all evaluations. A strong frozen-encoder readout comparator examines the predeclared ridge grid `0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1`, with an unpenalized intercept and a mean-squared-error convention. Zero ridge uses least squares. Earliest minimum validation MSE selects the frozen head. All eight heads and all training/validation predictions are retained, including unsuccessful statistical candidates.

Joint training starts from a fixed ridge `lambda = 0.001`, regardless of validation. The objective is `0.5 mean((prediction-target)^2) + 0.5*0.001*||readout||^2`. All 161 parameters receive exactly 80 full-batch Adam steps, learning rate `0.003`, first/second moment decays `0.9/0.999`, epsilon `1e-8`, and global gradient norm clipping at 1. There is no early stopping, learning-rate search or hidden optimizer retry. Validation at steps `0,10,...,80` selects the earliest minimum MSE. Step 0 remains eligible; if selected, the result explicitly says that hidden training was performed but was not used by that selected predictor. No minimum improvement or model win is required.

All 80 pre-update training predictions, all nine checkpoint training/validation predictions, all checkpoint parameters, every parameter-block gradient norm, every regularized training objective, selected/final/initial parameters, and the frozen comparator are archived. Failures retain exception, duration and last progress record; the other predeclared attempts still run. A failed candidate is never silently rerun. Report actual changes in every hidden parameter block, and separately whether the selected checkpoint uses them. Separate measured costs include initial feature generation, all ridge work, training and checkpoint validation. These are float64 NumPy CPU timings, including when run on Kaggle; no GPU speed or energy claim follows.

## Held-out evaluation after candidate sealing

`fit` seals candidate bytes, data bytes, qualification and `FIT.json` before `evaluate` creates any final test population. The new population seeds are `870509` and `870521`, 256 episodes each. The initial draft seeds `870501` and `870503` were instantiated solely in a target-semantics development check before any task fit; they were retired without model inference and are not final evaluation populations. See `DEVELOPMENT.md`. The selected joint model and selected frozen head are evaluated on each view; no weights, normalization or candidate selection change. Six correlated views are predeclared:

1. ID: the training input distribution.
2. Amplitude: both contents and correct answer multiplied by 1.5; masks and query unchanged.
3. Timing: first start 0–4, second start 12–24, query start 29–35, each uniform integer; contents and answer unchanged.
4. Noise: independent Gaussian standard deviation 0.03 added to the two value channels at every step; masks, query and latent clean answer unchanged.
5. Half-step: repeat each ID input twice, integrate at `dt=0.0125`, and use four refractory bins to keep delay 0.05.
6. Quarter-step: repeat each ID input four times, integrate at `dt=0.00625`, and use eight refractory bins.

Clock views compare the same physical waveform; they are diagnostics of the discrete predictor, not certified continuous-PDE error bounds. The complete matrix has 144 inference rows if all six fit attempts succeed. Rows are correlated; the experimental replication count is three initialization/training-population pairs and two common test populations, not 144 independent replications. Preserve all predictions, final features, first four complete final laws, and every final controller state. Report MSE, zero-predictor normalized MSE, inference cost, mass/state invariants, boundary motion and intercell level signal. Negative results and step-size sensitivity stay in the report.

`verify.py` checks seals, train-only normalization, all frozen-head predictions and validation choices, all checkpoint choices, actual hidden parameter changes, all 144 archived evaluation losses and their head replay. It performs no fitting or population generation. It does not independently implement the hidden dynamics; this limitation is explicit. This pilot cannot establish multimodal capacity, biological realism, event sparsity, Transformer competitiveness, asymptotic scaling, production readiness, or a training-speed advantage.

## Exact execution

Set `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1` before Python imports and use the same Python/NumPy versions for all phases. The output directory must be new for qualification. Source hashes and versions must match for later phases.

```
python experiment.py --phase qualify --output RESULTS
python experiment.py --phase fit --output RESULTS
python experiment.py --phase evaluate --output RESULTS
python verify.py --output RESULTS --report RESULTS/VERIFICATION.json
```

Separate phase commands are intentional. The evaluation phase refuses an existing evaluation-attempt marker. A completed fit cannot be repeated in the same output path. Any development or failed qualification runs must be listed separately from the sealed scientific execution and must never be represented as independent task successes.
