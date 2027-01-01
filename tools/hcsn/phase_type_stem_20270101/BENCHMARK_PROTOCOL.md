# Frozen protocol: continuous phase-belief contribution

Protocol version: `phase_belief_v1`. Written before inspecting any new task-level held-out results. This protocol is a research specification, not a claim that any result has passed.

## Objective and claim boundary

Demonstrate that an explicitly authored continuous probability state makes a measurable causal contribution to prediction from asynchronous noisy observations. The strongest simple analytic baseline is the exact four-state Bayesian filter. The candidate should match that filter; beating it is neither required nor expected. A finite-state process with four continuous probability registers implements the same computation. This experiment does not demonstrate superiority over all state machines, Transformers, trained models, perception systems, or general foundation models.

The proposed cell is a new event-conditioned phase-renewal belief specialization. It is not the old `HCSNStem` with arbitrary linear weights filled in, and it is not the prior exact last-receipt fact-slot task. An observation is noisy sensor evidence, not a pre-decoded success/failure receipt.

## Generative law and authored parameters

The hidden phase is 0, 1, 2, or 3. Transitions proceed cyclically 0->1->2->3->0 with constant rate r. The sign is +1 in phases 0/1 and -1 in phases 2/3. Each sign's dwell distribution is Erlang-2, with mean 2/r. The stationary initial phase is uniform.

For column probability vectors, Q[j,j] = -r and Q[(j+1) mod 4,j] = r. On elapsed time d, the exact reference propagation is `scipy.linalg.expm(Q*d) @ p`. The independent oracle must not import or reuse the candidate's transition coefficients, Poisson residues, or trigonometric formulas.

Sensor s reports the true sign with declared probability a_s and the opposite sign otherwise. Sensor identity and elapsed physical time are available to every method. Arrival times and sensor identity are exogenous and independent of the latent phase. No labels, phase IDs, future observations, or evaluation outcomes are available to the candidate.

Default declared specification: r = 1.0; sensor accuracies `coarse=0.62`, `medium=0.78`, `precise=0.93`. The actually stored F32 values, promoted to F64, govern the candidate, simulator, and reference. Alternative rates or sensors are additional declared law groups, not fitted estimates. Model construction uses these specifications only: no BP, parameter fitting, loss minimization, or random weight initialization. Simulation randomness generates test observations and hidden paths only.

## State and forecast contract

`initial()` returns a uniform phase distribution. `observe(state, observation, sensor, elapsed)` first propagates the prior through elapsed physical time and then applies the observation likelihood and normalizes. Observation values are integer -1/+1. A missing observation performs no likelihood update: its time is accumulated into the next event's elapsed time, or into the final forecast's elapsed time. No model sees the hidden phase.

`forecast(state, elapsed, delay)` predicts after both the unobserved elapsed interval and action-execution delay. The scalar forecast is P(sign=+1). Forecasting is read-only; it must not mutate the state or double-advance a subsequent observation. Zero elapsed time is the identity propagation. The observation likelihood may still update a zero-elapsed event. A deterministic action chooses +1 at probability >= 0.5 and -1 otherwise.

## Frozen baselines and interventions

1. **Exact four-state Bayes:** independently assembled Q and SciPy expm, all observations retained probabilistically. This is Bayes-optimal under the declared law for the proper probability scores and terminal classification.
2. **Frozen clock:** observation likelihood updates continue, but all inter-observation intervals and forecast delays are treated as zero. This intervenes on continuous-time evolution while preserving observation availability.
3. **Delete continuous state:** replace the final posterior by the stationary uniform distribution before forecast. This deliberately removes accumulated evidence and always predicts 0.5. It is a causal ablation, not a competitive baseline.
4. **Latest sensor with exact time prior:** discard all earlier observations; form the posterior from the latest observation and stationary prior, then use the exact four-state time propagation to the target. This is stronger than copying the latest sensor reading because it accounts for delay.
5. **Latest sensor raw:** report the latest sensor's declared confidence without any continuous dynamics.
6. **Two-state Bayes with matched mean dwell:** use a symmetric telegraph process with flip rate r/2, giving the same mean dwell 2/r. Its positive-state probability relaxes toward 0.5 by exp(-r*d), followed by the same sensor likelihood update. This isolates the contribution of the two-stage dwell structure beyond a simple memoryless hazard.

Candidate interventions should be checked against the independent versions to verify that they actually change the consumed model state/time path, rather than merely changing a reported metric label.

## Evaluation groups

Predeclare at least these groups; record exact seeds and sample counts in execution receipts before generating labels:

- Frequent observations: event spacings sampled from {0.03, 0.07, 0.15, 0.30, 0.60}; terminal delays from {0.05, 0.20, 0.50}.
- Irregular observations: spacings from {0.03, 0.15, 0.40, 0.90, 1.70, 3.00}; delays from {0.05, 0.40, 0.80}.
- Longer horizon: spacings from {0.05, 0.10, 0.20, 0.40, 0.80}; delays from {0.30, 0.70, 1.20}.

Use 32 potential observation events per independent episode, uniformly selected sensors, and independently missing observations with probability 0.25. Recommend at least 2,000 independent episodes per group. Generate the latent process by independent Poisson(r*d) increments modulo four, without consulting candidate probabilities. Score one final target per episode. Multiple targets per episode require cluster-level inference; they must not be counted as independent trials.

Continuous-time numerical qualification is separate: zero, very small, irregular real-valued, and large elapsed values, probability-mass preservation, nonnegativity within stated roundoff, semigroup checks, observation evidence, and unchanged input state.

## Metrics and reporting

Report all methods' mean natural-log loss, Brier score, and classification accuracy. Log-loss uses a fixed probability clip of 1e-12 only for finite scoring; it does not change model output. Also report candidate/oracle maximum probability and state differences across entire traces, not just final actions.

Report paired per-episode baseline-minus-candidate differences with approximate normal 95% intervals and sample count. These intervals are descriptive; do not present multiple unadjusted comparisons as a single simultaneous confidence guarantee. Candidate/oracle numerical agreement is the primary correctness gate. Log loss and Brier are primary task scores; classification can tie while probability quality differs.

The preregistered numerical tolerance for candidate/oracle output difference is 2e-11 in the tested F64 regime; investigate failures instead of widening the tolerance after seeing held-out results. Causal contribution is demonstrated by changed predictions and appropriate task-score gains under time/state interventions. If frozen-clock or simpler baselines win on a finite panel, retain and report that outcome. No threshold or coefficient is retuned on held-out results.

## Interpretation and persistence

These are unseen trajectories within a completely known synthetic law. They are not evidence of open-world semantics, unknown-dynamics identification, actual phone/computer operation, or autonomous RSI. Phase readouts can expose typed predictive signals to future sensory/control cells, but that integration needs separate evidence.

Persist the exact model artifact, source revisions, protocol hash, simulator specification, seeds, environment versions, metrics and interventions. Parameter changes after results create a new candidate version, and the old panel becomes development data. A later confirmation set must be generated from newly recorded seeds after freezing the revised candidate.
