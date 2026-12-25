# Shared encoder, generation and control: fixed experiment

2026-12-20, America/New_York. Parent research revision:
`977189be6495ef5b37a38c36f95468c7484183e6`.

## Question and data

Test a working original affine NDU gradient through a shared encoder, two real
output heads and a content-dependent allocation/stopping policy. This is a
small mechanism experiment, not natural-language/speech/video generation or
foundation-model performance. All planned arms and negative results remain.

Use the 1,797 real 8x8 digit images bundled with sklearn.datasets.load_digits.
Stratified image split with random_state=20261220: train=1078, validation=359,
test=360. Writer IDs are unavailable; no writer-independent claim. Record
original arrays, split IDs and exact image duplicates before training.
Each image has fixed corruption seeded by [20261220,image_id]: choose sigma
uniformly from [0.05,0.20,0.40], Gaussian noise then clip to [0,1], mask 30%.
Inputs are 64 observed pixels plus 64 visibility bits. Labels, clean targets,
IDs, sigma, scores and future outputs are not model features. Eval targets
are in separate files; training reads only train.npz.

## Real generation and cost contract

Encoder: 128->32->16 tanh; draft text head: 16->10 logits; draft image head:
16->64 logits with sigmoid pixels, no template renderer. Sample a real text
digit before control. Text/image refiners each use [h16,current_token_onehot10,
current_pixels64] through 32 tanh units, producing residual logits. Text
refinement samples a new token; image refinement preserves the token. Order
can change outputs. Actor uses those 90 features plus used-cell bits and
remaining-budget fraction, through 16 tanh units and STOP/TEXT/IMAGE logits.
Each cell runs at most once. STOP preserves the current token/image; after
two cells STOP is forced, without an additional actor invocation.

    w_j = 1 + 3 target_j
    mse = sum(w_j * (image_j-target_j)^2) / sum(w_j)
    G = 1[token == label] * (1-mse)
    J = E[G - 0.05 * actual_linear_MACs/10000]

This is original affine expected net utility with delta=0, fixed preferences,
and no preference-formation action. It is not entropic NDU or general BSDE
training. Cost is dense-layer MAC only; activations, biases, sampling, memory,
Python and serialization are excluded. Wall time is separate. The fee is
fixed before training and will not be lowered to create refinement.

| Work/route | MACs |
| --- | ---: |
| Encoder + drafts | 5792 |
| Actor call | 1536 |
| Text / image refinement | 3200 / 4928 |
| Dynamic immediate STOP | 7328 |
| Dynamic T then STOP / I then STOP | 12064 / 13792 |
| Dynamic TI or IT, forced STOP | 16992 |

Hard budget=18000 per task; reserve the next required actor before refinement.
Static routes do not execute an actor: costs 5792/8992/10720/13920/13920 for
empty/T/I/TI/IT. Refiners do not read budget, so fixed-route payload laws do
not change when actor calls are removed. This is not a wall-time speed claim.

## Training protocol

Enumerate all 320 terminal outcomes (10 initial tokens, another 10 when text
is refined), summing actual token and actor probabilities. Full differentiation
retains their shared-encoder dependence and the continuous image path. No
critic or score-sampling estimator is needed in this finite experiment.
Enumeration training is much more expensive than deployed single-path work.

Seeds=1103,2207,3301. For each seed, 240 supervised warmup updates, batch64,
Adam lr0.003. Four arms start from identical warmup parameters, fresh Adam,
240 updates, lr0.001, same batch indices seeded by seed+10000. CPU threads2,
float32, deterministic Torch, no clipping or checkpoint selection.

| Arm | Encoder | Generator | Actor |
| --- | --- | --- | --- |
| controller_only | frozen | frozen | J |
| supervised_controller | supervised | supervised | J |
| joint | J | J | J |
| joint_frozen_encoder | frozen | J | J |

Supervision is terminal text CE + 5*mse under uniform legal routes and
detached token visitation probabilities. This is explicitly a supervised
surrogate gradient, not the full derivative of on-policy expected CE.
supervised_controller sends its gradient only to encoder/generator and J
only to actor. Save all step logs, group parameter changes and checkpoints.

## Evaluation fixed before training

Export checkpoint-bound full finite probabilities and actual pixels before
reading eval targets. Primary: exact expected J under stochastic actor/text.
Report payoff G, text accuracy, weighted pixel error, MACs and route frequencies.
Fit an independent image LogisticRegression(C=10,max_iter=1000,seed=20261220)
only on clean training images. It is never an objective, gradient or actor
input. Report generated-image classification, text/image agreement and joint
success requiring correct text, correct image class and mse<=0.08. Also report
the classifier's clean/corrupted evaluation accuracy to expose its limits.

Every checkpoint gets all five static schedules with their real costs. Choose
one best static schedule using validation J only, before test scoring. Preserve
the full quality/cost frontier. Same-checkpoint control benefit and across-arm
training benefit are separate comparisons. Do not charge static policies for
an unused actor. An oracle is diagnostic only, never deployable performance.

Run one stochastic path per input and separately one greedy-actor path; text
is still stochastic in both. Retain actual digit tokens, uint8 images, actions
and MACs. Score serialized images separately from float32-law expectations.
Report per-seed and paired per-image differences, not broad robustness from
three seeds. No hyperparameter changes after test results.

If HIA bridging is completed, it tests greedy actor selection on these learned
states via the existing budgeted integer selector. It is separate from the
stochastic training policy and does not mean HIA executes neural training.

## Sources

- [Dataset documentation](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html)
- [UCI dataset](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
- [Existing affine derivation](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)
- [Existing research status](../CURRENT_RESEARCH_STATUS_20261220_ZH.md)
