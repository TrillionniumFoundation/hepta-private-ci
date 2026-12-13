# Prefit independent implementation review

Review date: 2026-12-06 America/New_York (2026-12-07 UTC).
Reviewer: repository_audit, independent of the experiment implementation.
Parent research snapshot: `951e6f06b6b5a0595a3714df7767426f8e71c546`.

## Decision

**Proceed with the frozen 54-candidate fit and then the separately sealed evaluation.** No blocking arithmetic, data-leakage, candidate-identity, or physical-clock implementation issue was found in the source versions below. This is permission to run the stated finite qualification, not an endorsement of unobserved performance or of a general advantage over trained SNNs or Transformers. No fit receipt existed under this package when this review ran. The reviewer did not generate either fresh evaluation population or inspect any new task score.

| Reviewed file | SHA256 |
|---|---|
| operators.py | `7bab4b55a682bf7748cf566108879d050143bf634ca01d20eb2e03aced6b651f` |
| run_attribution.py | `68d0f60cb913cfbab75624f4e189d1b10b2d95bcb0eeff4ea8c266ccd378998e` |
| PROTOCOL.md | `c9bdbb975c2256c650b3591c723429db34ff06f77566d09fd95c41b990b30268` |

A later source or protocol change requires a new seal. This review applies to these exact bytes.

## Independently repeated qualification

The reviewer imported the current stable-workspace source and ran only `qualify()`, with all four numerical-thread environment variables set to `1` before Python startup. Runtime versions were Python 3.12.16, NumPy 2.3.5, and SciPy 1.17.0. Qualification uses random input with seed 860099 and initialization seed 860097, without task labels.

All four inherited arms (hcsn, financial_polynomial, generic_polynomial, tanh) produced final states bitwise identical to the original FP32 backend, with maximum absolute error 0. Across the eight probability-law arms, the 12-step tridiagonal-versus-dense final-state comparison had maximum absolute error `1.1920928955078125e-7` in FP32 and `5.551115123125783e-17` in FP64. The additional generic_financial arm passed the exact force and feature-identity check. No clipping or state renormalization is used.

The dense check independently assembles and solves the linear system, but shares transition rates, observation maps, and recurrent input logic. It checks final states of a complete short evolution. It is not a separately derived full-model oracle, and does not establish a uniform error bound for long task trajectories. Every task rollout separately enforces finite outputs and the predeclared probability tolerances.

## Reviewed design and implementation

1. **Force and reward attribution.** All four original-financial versus x-force and financial versus polynomial-map combinations are present. Affine and local quadratic force controls are fitted only to fixed financial geometry; they use neither training nor evaluation labels. The quadratic control requires an interior minimum and positive curvature. The observation map affects recurrent feedback as well as final features; the protocol states this limitation. These comparisons cannot be called an isolated final-head ablation.

2. **Probability and event semantics.** Each cell carries all 26 active masses and the full refractory queue. Absorbed mass is the backward-Euler boundary flux, enters the queue, and is eventually reinjected by the reset distribution. Existing survivors are not restarted at their conditional mean. Repeated-event accumulation sums the flux at every step, rather than reusing an initial first-passage CDF. The same update appears in dense and tridiagonal paths. Rate signs and matrix orientation were reviewed against the existing model.

3. **Physical-clock comparison.** Coarse, half, and quarter steps preserve the one-second input horizon and nominal .05 refractory delay. Inputs are repeated piecewise-constantly. HCSN queue lengths are 2, 4, and 8, with 224, 240, and 272 stored state scalars. The tanh control always keeps 28 states per cell, its original time constants/gains/thresholds, and changes only the clock-dependent mixing coefficient. No head is refitted for the finer clocks. End-of-step release still creates an O(dt) event-timing convention, and the backward-Euler resolvent is not exactly invariant to partitioning; the protocol correctly avoids requiring exact invariance.

4. **Train/validation isolation.** Initialization, training, validation, qualification, and fresh-population seeds are distinct. Every arm and initialization uses the same training and validation episodes. The inherited fitter derives center and scale from training features only, solves each of the eight predeclared ridge candidates, casts the candidate head to FP32, and selects by actual FP32 validation prediction. Neither new input perturbations nor test scores influence head selection.

5. **Complete candidate seal.** The 240 FP32 input/bias/recurrent values are serialized once per initialization and shared by its nine arms, preserving their actual equal initializations. All 54 heads and their FP32 center/scale values are serialized. Evaluation loads hidden arrays directly; it does not recreate them from seeds. Geometry-table digests for all nine arms at all three clocks are sealed. Source hashes, all fit evidence hashes, Python/NumPy/SciPy versions, and the four thread settings must match before evaluation. The candidate-set check covers every declared arm and initialization.

6. **Fresh-population handling.** An exclusive EVALUATION_STARTED file is created before either population is generated. The timing condition retrieves the second message from its original marked position, preserving the original target exactly. Amplitude scaling applies consistently to the target. Distractors preserve the latent target, and the protocol labels this as noisy-observation robustness. Timing jointly changes arrival times and query duration; it is not described as a single-factor memory-delay intervention.

7. **Outputs and costs.** Raw predictions for all six conditions and the targets are retained per initialization and population; ID features are retained as well. Paired per-episode error differences can therefore be derived without resampling or rerunning the encoder. Training and evaluation costs are separated into setup, encoder, head, and generation components. Actual inference uses FP32, while diagnostic accumulation and the small ridge solve use higher precision. Reported kernel timings begin after imports and do not describe end-to-end research time or GPU speedups.

## Limits that remain after the experiment

This prefit review does not certify superiority of the financial shape. The original x-force baseline has a severe operating-regime mismatch documented in `baseline_operating_point/`; the added normal-form controls address a specific confound but inherit geometry from the financial model. A strong result against them would still be conditional on these fixed controls and this task.

There are six initializations and two common fresh populations, not 648 independent experimental replicates. The current generator measures synthetic delayed-message recall and the declared perturbations. It does not constitute multimodal training, learned semantic representation, a comparison with an optimized Transformer, an energy benchmark, or a general substitute for hidden-parameter BP. Direct ridge fitting is BP-free head fitting, not a strict no-fitting WeightCode result.

The model retains fixed geometry and trains or fits external weights. This run does not close state remapping for moving boundaries, optimal reset/refractory QVI calibration, or transfer of its discrete law to a production native network. The separate theory and weight-edit studies must keep their own operator and parameter-family identities.

If an evaluation fails, retain the exclusive start marker, failure receipt, and already-written population/prediction artifacts. A changed model cannot reuse this evaluation as an untouched test. All scores, including unfavorable temporal or clock results, should be reported.
