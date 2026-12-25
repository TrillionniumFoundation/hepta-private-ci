# Failure-directed robustness recovery, frozen before new fitting

This is a new follow-up to the complete 648-row attribution evaluation committed
at 2a80b54cd938df88724ed8fc17707f06e1d86de2. That evaluation found strong narrow
task accuracy but severe timing, distractor and internal-clock failures. Those
results remain unchanged. This protocol does not make a success prediction.

## Fixed candidates, observations and selection

Use all nine existing arms and six initialization seeds without selecting the
best seed or arm. Load the already serialized 240 hidden scalars per seed from
the previous candidates.npz (SHA256
e74efef58e73601f8ca6f4b683f33230547539faccff448070cf45a9f371c9ed).
No hidden optimizer, changed force, masking rule or newly learned feature map.

Generate 256 latent training examples with seed 860601, and 128 independent
latent validation examples with seed 860603. For each latent example use six
views: original, 1.5 amplitude, randomized message/query timing, value-channel
Gaussian distractors with standard deviation .03, half internal step and quarter
internal step. The transformations match the previous protocol. This is 1,536
training trajectories and 768 validation trajectories, but only 256 and 128
independent latent examples. All arms receive identical observations. Timing,
amplitude and noise conditions are now represented in training and are not new
unseen-nuisance tests in this study.

Compute the 24 feature means and standard deviations using training views only.
Hidden inference, serialized normalizers, heads and predictions are FP32. Fit
the same eight ridge penalties 0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2 and 1,
using FP64 least squares on the actual FP32 normalized features. The training
objective is the mean squared error over all 1,536 observations plus lambda
times squared head norm (intercept unpenalized). This is not an exact minimax
training solver. Select the first strict minimum of the worst validation
condition NMSE among the eight candidates. Each NMSE denominator is that
condition's validation zero-predictor MSE, computed before fresh evaluation.

Retain all 432 heads, validation predictions, actual feature matrices, selected
heads, complete frozen hidden arrays, source hashes, table hashes and library /
thread settings. Seal and commit before generating fresh evaluation data.

## New evaluation

After the seal, generate two fresh populations, seeds 860701 and 860703, each
with 512 latent examples. Evaluate the six seen conditions plus an unseen
internal step .003125 (eight repetitions of each original input segment).
Delay remains physical .05 and horizon remains 1. All 54 selected candidates
are evaluated: 756 rows, not 756 independent replications. Six initializations
share the two populations. No post-evaluation reselection or refit.

Report per-condition raw and zero-normalized MSE, original-fit versus follow-up
differences with the changed data and selection budget explicit, per-seed paired
contrasts, output clock differences, probability invariants, head coefficient
norms and all measured fitting and inference costs. An NMSE below 1 beats the
zero predictor on this task; it is not evidence of general multimodal ability.
Refining an internal step increases HCSN refractory state size; tanh retains 28
states per unit, so refined runs are not equal-state-memory comparisons.

## Separate external packetization contract

CanonicalClockNetwork always integrates with internal step .00625 and the
corresponding eight-slot refractory queue. An external constant input interval
must have duration equal to a positive integer multiple of the internal step.
Repeat its value for every enclosed internal interval. Finer or noncommensurate
external intervals are explicitly rejected; no signal turn is silently dropped.
Equivalent .025, .0125 and .00625 packetizations must produce bitwise-identical
internal inputs and final features. This proves a fixed-model packetization
contract, not exact continuous dynamics, arbitrary-time interpolation, or
transfer of a learned head to a different internal numerical mesh.
Each forward call begins a new episode. This batch representation contract does
not claim state persistence across separate streaming calls or arbitrary chunks.

## Qualification and review

Before fitting: independently inspect this protocol and source; check the
canonical input sequences and resulting features on label-free inputs; reject
unsupported durations; reuse prior dense-solver qualification without claiming
an independently derived PDE. After fitting and evaluation: audit saved heads,
selection, hashes and predictions without rerunning fresh-data selection.

All times refer to this executor's CPU and include each condition's forward
evaluation. No Colab/Kaggle or accelerator performance claim is made.
