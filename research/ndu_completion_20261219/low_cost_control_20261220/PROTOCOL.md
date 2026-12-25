# Frozen-generator low-cost feedback control

This is a follow-up development experiment on the retained joint-digits bundle.
Its test set has already been used by earlier work; it is not a new blind holdout.
The three generator checkpoints are frozen seeds 1103, 2207 and 3301, arm `joint`.
Every generator and policy is evaluated in the same NumPy float64 execution profile;
checkpoint float32 values are promoted exactly, but arithmetic differs from Torch float32.

## Fixed hypothesis and training

Can a 288-linear-MAC feedback actor recover enough conditional benefit to pay its fee?
The actor has 96 inputs, three logits and 291 trainable parameters. All three arms
execute the same dense matrix operation: `confidence` observes 93 public state features
plus current-token probability, maximum probability and top-two margin; `state` zeros
the last three inputs; `blind` also zeros content inputs 0:90, retaining used/budget flags.
The probability diagnostics come from generator logits already present at that state.
No actor receives targets, labels, classifier output or target-conditioned maximizers.

All 1,078 training examples are eligible. Each seed/arm uses 600 Adam ascent steps,
batch size 64, replacement sampling, learning rate .03, betas (.9,.999), epsilon 1e-8.
Initialization is Normal(0,.001) with zero bias, RNG(seed+700000); batches use
RNG(seed+800000). Initialization and batches match across arms. Every minibatch sums
the complete 320-terminal law; the occupancy gradient differentiates all policy nodes.
Save initialization, final weights, batch indices and the complete training history.

The affine objective is E[correct_text*(1-weighted_pixel_MSE)] - .05*MACs/10000,
with pixel weights 1+3*clean_target. Budget is 18,000. The base/text/image charges
are 5,792/3,200/4,928; every visited new actor costs 288, original actor costs 1,536.
Static routes STOP,T,TI,I,IT incur no actor fee. MACs exclude nonlinearities,
confidence sorting, bias, sampling and IO: this experiment makes no wall-time speed claim.
The old actor's training budget differs; comparisons identify systems, not architecture alone.

## Ordered gates

1. Publish this source before execution. Run `qualification.py --bundle B --output Q.json`.
   It uses two training cases for 640 independent leaves and all 291 centered differences,
   checks the blind static-mixture identity, then reads old validation traces and quantized
   outputs only. Action probability tolerance is 1e-5; image error is bounded by rounding
   half a uint8 step plus 5e-6. The archive lacks the original float terminal law.
2. Run `run_train.py --bundle B --qualification Q.json --output T`. No evaluation input
   or target is read. Qualification and source hashes must match.
3. Run `run_evaluation.py export --bundle B --training T --split validation --output V`;
   then the separate `score` command with the same arguments. Export writes complete
   laws before score can read targets. Score freezes `V/selection.json` by validation utility.
   Each actor chooses stochastic or greedy action mode; ties choose stochastic. The
   static route is chosen from STOP,T,TI,I,IT in that tie order. The old actor also selects
   its mode. All unselected metrics remain visible; no validation hyperparameter tuning.
4. Publish the validation selection, then export test using `--selection V/selection.json`
   and a fresh output directory. Run test score only after the export manifest exists.
   Export freezes the selection bytes and every input, policy, generator and classifier hash.
   Score verifies those identities and retains paired per-input metrics for all policies.

Report exact expected utility, quality, MACs, route probabilities, text accuracy, external
image accuracy, consistency and joint success (correct text/image and weighted MSE <= .08).
Also report classifier clean/corrupted reference accuracy and paired differences from the
validation-selected static route. Three paired seeds are descriptive, not broad statistical proof.
The blind actor is an input-independent mixture of static routes minus its actor fee;
its numerical identity is a control, not evidence of adaptivity. No post-test tuning or
all-modality/general-NDU/global-optimality claim is authorized by this small experiment.
