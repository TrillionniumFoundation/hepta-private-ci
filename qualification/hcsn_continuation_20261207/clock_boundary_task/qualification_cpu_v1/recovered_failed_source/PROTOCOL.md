# Controlled-clock orbit task pilot — design frozen before implementation and fitting

This protocol is paired with `THEORY.md`. Its scientific question is whether a
small trainable clock/controller network using the exact reference renewal
observation can learn the independent delayed-query task. The moving-boundary
coordinate is gauge-equivalent to a fixed boundary plus an auxiliary controller;
it will not be counted as extra representation or a new moving-optimal-stopping
solution. No existing held-out data or scores are used for this pilot's fitting.

## Three matched models

All arms have eight logical dynamic scalars and exactly 121 trainable scalars:
input matrix 8x5 (40), recurrent observation matrix 8x8 (64), bias 8, readout 8,
and scalar offset. Initial dynamic states are fixed zero. The same generated
initial trainable arrays are copied to each arm for each initialization seed.

1. **renewal_clock**: four cells with coordinates (A_i,s_i). Observation is
   `z = concat(2*R_i(A_i)-1, s_i)`. The first four controller outputs give
   `c=.05+2.45*sigmoid(pre_clock)`; the other four give a bounded leak target
   `tanh(pre_boundary)`. The step is `A_next=A+dt*c` and
   `s_next=exp(-2dt)*s+(1-exp(-2dt))*target`. The physical diagnostic boundary
   is `exp(.05*s)` with the compensating drift proved in THEORY.md.
2. **linear_clock**: exactly the same two-coordinate controller and parameters,
   but replace `2*R(A)-1` everywhere by `2*A/3.125-1`. This is the declared
   no-renewal-observation ablation, with the same bounded clock, auxiliary state,
   state dimension, parameter count and optimizer. Its task forward does not
   evaluate the renewal kernel; separate diagnostics may do so and are timed
   separately. It distinguishes useful renewal conditioning from a generic
   monotone accumulated-clock feature and auxiliary recurrent memory.
3. **tanh_rnn**: an eight-state standard leaky tanh RNN with the same matrices,
   bias, head and offset. `h_next=exp(-2dt)*h+(1-exp(-2dt))*tanh(Wx+Jh+b)`;
   observation and final readout features are h. It is a small matched baseline,
   not a comparison with tuned large RNNs, Transformers or multimodal encoders.

Fixed reference tuples per cell are

| Parameter | Cell 1 | Cell 2 | Cell 3 | Cell 4 |
|---|---:|---:|---:|---:|
| Initial margin x | .08 | .12 | .16 | .20 |
| Drift mu | -.50 | -.65 | -.80 | -1.00 |
| Volatility sigma | .35 | .50 | .65 | .80 |
| Reset gap g | .12 | .18 | .24 | .32 |
| Operational delay d | .05 | .08 | .12 | .16 |

The optional reference value diagnostics use r=.7 and kappa=1, with c0 and K
calibrated by the formula in THEORY.md to make reference boundary zero. They
are not additional trainable features in this pilot. Claiming a demonstrated
Call/Put contribution would require a later explicit value-observable ablation.

## Admission and qualification before any task fit

Input is batch x steps x five channels, native FP32 or FP64, finite. Allowed
internal dt values are .025, .0125 and .00625. Physical horizon may not exceed
1.25; with c_max=2.5 the decoded operational horizon is at most 3.125. Static
64-term kernel admission is checked and preserved. Longer runs are rejected
before propagation. The fixed reference parameters stay inside the already
qualified primitive domain. No extra data-dependent term truncation is used.

Use qualification seeds 880101, 880103 and 880107, never fitting/evaluation seeds.
Before fitting, require:

- exactly 121 trainable parameters for every arm and eight logical states;
- CPU FP64 autograd versus central differences on all 121 coordinates in each
  arm on two short independent episodes, scaled error below 5e-5, plus one joint
  direction on full 40-step inputs below 5e-5;
- no accidentally disconnected renewal or auxiliary path: derivative of a
  nondegenerate qualification loss with respect to the corresponding continuous
  channel gates must be nonzero (greater than 1e-9); this is a graph check;
- active plus refractory probability error below 2e-5, decoded probabilities
  within 2e-5 of [0,1], finite outputs, clocks within [c_min*T,c_max*T] to 2e-5,
  auxiliary states in [-1,1] to 2e-5;
- gauge qualification: changing beta from .05 to .10 or zero leaves all task
  predictions, features, clocks and parameter derivatives identical; only
  absolute boundary diagnostics change;
- open-loop held-control subdivision gives the same clock and auxiliary state
  at the same final time to 2e-6 in FP32 and 2e-12 in FP64;
- negative time, incompatible shape/dtype, nonfinite input and overlong physical
  horizon rejection; no claim that a static cap proves indefinite continuation;
- native FP32 versus FP64 predictions and parameter directional derivatives on
  the qualification inputs within 1e-3 scaled error. If CUDA is used, execute
  the same qualification on CUDA and record device/version results explicitly.

All failures are retained and block task fitting. Any correction requires a new
implementation seal and repeated failed qualification; it is not a task retry.

## Data, initialization and learning

There are three initialization seeds: 880211, 880217, 880223. Training seeds are
881211, 881217, 881223, respectively; validation seeds are 882211, 882217, 882223.
Each arm gets the same 128 training episodes and 64 validation episodes per
initialization. No test population is generated during qualification or fitting.
Rotate arm order by initialization. Initialization uses input entries N(0,.3),
recurrent entries N(0,.15/sqrt(8)), zero bias, readout N(0,.1), and zero offset.

Each one-second episode has 40 input intervals at dt=.025. Independent values
a,b are uniform on [-1,1]. The first appears for four intervals starting at 0;
the second for four intervals with start uniform on integers 14..20. Separate
binary masks mark those two contents. A query +1/-1 on intervals 30..39 requests
a/b, respectively. The target is an independently defined content value, not a
reference financial quantity. Archive a,b,query,start and reconstruct the target
from marked contents as a data-consistency check.

Initial-encoder raw final feature means/stds come from training inputs only.
Use a fixed standard-deviation floor .001. These buffers are then immutable
through hidden training, validation and evaluation. Native model arithmetic,
serialized parameters and predictions are FP32. CPU FP64 is used only for the
explicit analytic frozen-head solves and qualification checks.

For a strong frozen-encoder comparator, solve raw-feature norm-constrained least
squares with caps 10, 100 and 1000 using FP64 SVD, an unpenalized intercept, and
the already derived scalar secular equation. Select the smallest-cap first
minimum validation MSE. Retain all three heads and predictions. Joint learning
starts from the cap-1000 fit regardless of validation; this separates comparator
selection from the optimizer initialization.

Train all 121 scalars for exactly 80 full-batch Adam steps, learning rate .003,
betas .9/.999, epsilon 1e-8, gradient norm clipped at one. Loss is
`.5*mean(error^2)+.5*.001*sum(normalized_readout^2)`. After each update project
the actual raw-feature readout coefficient norm to at most 1000; record the
norm and any projection. This is projected BP for the joint model, not a claim
to replace BP. The analytic comparator only solves its frozen-feature head.

Validate at steps 0,10,...,80; select the earliest minimum validation MSE. Step
zero remains eligible. All attempted updates, checkpoint predictions and full
parameter arrays are retained. A selected step-zero result must explicitly say
that the selected predictor uses no learned hidden update. There is no retry,
early stopping, schedule search or initialization selection after seeing tests.

## Training-only mechanism and saturation diagnostics

At initial, selected and final checkpoints, use the first eight existing
training inputs, never held-out inputs, for these fixed diagnostics:

- Apply scalar gates eta_A and eta_s to the first/second observation halves.
  The first half is interpolated from its initial value -1 to its ordinary
  value; the second is interpolated from zero to s. Evaluate the output JVP
  with respect to each gate at one and its RMS across the eight inputs.
- Separately clamp each gate to zero without refitting. Report prediction RMS
  change and training MSE. This is an intervention/dependency diagnostic, not
  proof of an optimal causal attribution or a new held-out benchmark.
- Report terminal head norm by channel, and gradient norms for input-clock,
  input-boundary, all four recurrent channel blocks, readout halves and offset.
- Record A trajectories and R'(A)=j0(A)-j0(max(A-d,0)), the fraction of visited
  clock states with |R'|<.001, and ranges of R and s. Also evaluate the fixed
  reference R/R' on 129 operational points in [0,3.125] to show admitted-domain
  flattening. Do not extrapolate measured long-memory claims beyond that range.

If the renewal arm's behavior is carried mainly by s or is matched by the
linear-clock ablation, report that result. A physical boundary that merely moves
under coordinate pullback is not credited as a newly learned representation.

## Fresh evaluation after candidate sealing

Only after all selected candidate bytes, normalization, training/validation
data and the fit manifest are sealed may `evaluate` generate populations
883501 and 883503, each with 256 independent latent episodes. Evaluate both the
selected jointly trained predictor and the selected frozen head, all three arms
and all three initializations, without reselection, on six correlated views:

1. ID distribution.
2. Both contents and target multiplied by 1.5, with masks/query unchanged.
3. First start 0..4, second start 12..24 and query start 29..35, independently
   uniform integers; content values and target unchanged.
4. Independent N(0,.03^2) distractors in the two value channels at every interval;
   masks/query and latent clean target unchanged.
5. Repeat each ID interval twice, dt=.0125, preserving the one-second waveform.
6. Repeat each ID interval four times, dt=.00625, preserving the waveform.

There are 216 prediction rows if all nine fit attempts succeed; these are not
216 independent replications. Report raw and zero-predictor-normalized MSE,
paired per-initialization contrasts, mesh output differences, all failed or
selected-zero outcomes, and mechanism diagnostics. Mesh changes test the
controller integration/feedback, not a discretized renewal propagator.

Report measured feature generation, analytic head work, training, validation,
and inference costs separately. Synchronize CUDA around timed regions. Record
actual GPU peak allocation where used; eight logical states do not imply eight
saved autograd scalars. Include host/device transfers when they are part of a
reported end-to-end phase. No speed advantage, accuracy win, long-horizon
success or physical interpretation is required for the experiment to complete.

## Sealing and execution status

First save and hash this protocol and THEORY.md as a design seal. Implementation
must follow that seal; hash source and exact primitive dependencies separately
before qualification. Any design change creates a new design revision rather
than modifying an executed protocol in place. No task fitting or held-out
evaluation is authorized to be represented as complete by the existence of
these files. The current deliverable is a sealed design and implementation to
be qualified, with compute execution coordinated by the root agent.
