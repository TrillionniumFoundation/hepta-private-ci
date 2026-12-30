# Frozen protocol: actual static readout installation

This follow-up protocol is written before the root researcher inspected the
first cloud scientific result and before any observation on the new templates.
It tests a different, restricted claim from the conditional logit field:
whether a *single fixed* output matrix, computed from frozen training states,
can improve free-running answers under new wording. No whole-model parameter
recovery or optimizer-time PFT solution is asserted.

## Frozen inputs and fitting

Use the same byte-verified public Pythia-70M, tokenizer, FP32 eager backend,
16 key/code pairs, four training templates and 24 training negative anchors
as `PROTOCOL.md`. The correct answer prefixes are used only for training.
Use all 244 training prefix states and their positive gap-3 targets. Negative
anchors receive zero target correction. Reuse only training observations from
the first cloud run; never import its calibration or test observations to fit.

For each nuisance rank `r in {0,4,16}`, construct the frozen training projector
`Q_r`. Let the rows of `X` be projected positive and negative states, and let
the columns of `S` correspond to the union of observed target token IDs.
For a positive training row, `S[i,y_i] = g_i`, all other entries zero; all
negative rows are zero. Fit

`min_B 0.5 * ||X B - S||_F^2 + 0.5 * alpha * ||B||_F^2`.

For each rank, freeze `alpha = rho * trace(X X^T) / len(X)` for
`rho in {1e-6,1e-3,1e-1}`. Use a dual Cholesky solve, not an explicit inverse.
The full-space correction is `Delta = (Q_r B).T`, occupying only the target
rows of the model output matrix. The worker will actually install the rounded
FP32 `parent_rows + Delta`, execute the output layer, and restore the exact
parent rows between candidates. Other parameters remain unchanged. A correction
applied directly to logits is insufficient for this experiment.

## Calibration and selection

Use the two calibration templates and 64 calibration negative first states
already declared in `PROTOCOL.md`. This is explicitly reused calibration.
Evaluate parent exact-to-EOS first. A candidate is eligible only if it improves
calibration exact-to-EOS strictly over parent and changes zero negative top-1
tokens. Among eligible candidates maximize exact answers, then minimize the
Frobenius norm of the *actual installed FP32 difference*, then lower rank, then
larger rho. If none qualifies, choose parent. Calibration is never success
evidence. Save selection and all fit/candidate hashes before new test forwards.

No claim of deployment safety follows from unchanged negative top-1: non-top
logits and probabilities may change. Report maximum logit change and KL.

## New test templates (16 known facts each)

1. `Fill the registry value for identifier {key}. The stored pair of words is`
2. `Which two words are linked to the archive entry named {key}? Code:`
3. `Retrieve the registered phrase for {key}, with no explanation:`
4. `Archive lookup request: {key}. Registered two-word response:`

These are a new wording panel of the same facts, not new factual knowledge or
an IID natural-language population. Report all nine predeclared candidates
as diagnostic arms; only the frozen selected arm is primary. Never choose on
these test outcomes. All generation is greedy from the model's own tokens,
through EOS or the same frozen length cap as the first experiment.

## Full negative generation and physical single-input check

For the frozen selected arm and parent, run the original 128 test negative
prompts for up to 12 generated tokens including EOS. Their reuse makes this
an execution-depth diagnostic, not an independent population confirmation.
Report sequence changes, first differing step, all-vocabulary maximum delta,
top-1 changes and generated IDs. Do not infer sequence preservation from only
the first state. Run the selected arm and parent on all 64 new positive prompts
with physical model batch size 1; compare sequences to the batched run and
report actual elapsed time. Byte equality across GPU batch shapes is not
assumed.

## Matched numerical solver control

For the selected static candidate, or the rank-0/rho-1e-3 candidate if parent
is selected, compare the direct solve to a matrix-free conjugate-gradient
solver for exactly the same strictly convex quadratic. Stop only at declared
relative residual 1e-8 or 4096 iterations. Report residual, objective, parameter
error, FP32 installed differences and prediction agreement. If the iterative
solver does not meet the common tolerance, the timings are not a same-quality
comparison. Randomize order across 15 paired CPU measurements, with BLAS
threads fixed to one. Report shared feature/projector construction separately.
This compares readout solvers, not full-model BP training.

## Evidence and acceptance

Bind code, training NPZ, model, selected matrix, provider execution and result
artifacts by hash. Retain negative results and all candidate outcomes. A
successful cloud exit only establishes execution. Scientific success requires
an observed gain on the frozen new panel; production adoption remains false.
Costs must distinguish model download/load, feature acquisition, projection,
fitting, calibration, generation and numerical checks. No failed candidate is
automatically promoted or used as a new target answer.

## Execution-depth addendum, before the second cloud submission

After verifying the first cloud result, also replay its frozen selected rank-0
field on its original four test templates with physical batch size 1, and on
the original 128 negatives for up to 12 generated tokens. Reconstruct exactly
its rank-zero anchors/targets from the verified training NPZ and its recorded
Lipschitz constant; verify the original anchor and target hashes. Do not refit
this field or change its route. This is repeated execution validation of that
same failed field, not an independent generalization claim. It does not change
any static-head fit, hyperparameter, calibration or new test template above.

The pre-result body was frozen at Unix time 1797224344.6477916 with SHA-256
`2e9a5725651849c849b7e813ead6339aa5fbcd8bae5ecda0a6f6e77f1c7d7a6a`.
The addendum and source hashes will be bound in the second submission.
