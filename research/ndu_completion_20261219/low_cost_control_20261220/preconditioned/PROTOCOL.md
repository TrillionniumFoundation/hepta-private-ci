# Train-only coordinate preconditioning of the same deployed actor

This follow-up was specified after the original low-cost validation run collapsed
to greedy T→STOP. It is a new optimization experiment, not an untouched-validation
confirmation. No hyperparameter search is authorized. The previously reused test
set remains a development test; this stage neither reads nor evaluates it.

## Fixed transformation

Keep the same frozen joint generators, seeds 1103/2207/3301, three arms, 96×3 affine
actor, 291 parameters and 288 linear MACs. For each seed/arm, apply the original
public feature mask first. Compute column means and population standard deviations
over exactly 120 equally weighted public decision states per training example:
10 initial-token states, 100 after-T states and 10 after-I states. No targets,
validation data, fitted policy occupancy or importance weights enter these statistics.
This counting measure defines the preconditioner only; the objective retains the
original generator probabilities and actual policy visitation weights.

Set s=max(population_std, .001) elementwise, z=(x−μ)/s. Load the exact saved original
raw initialization, then use Wstd=s[:,None]*Wraw and bstd=braw+μ@Wraw. Do not draw
a fresh standardized initialization. Use the exact saved 600×64 batch indices;
Adam ascent remains lr=.03, betas=(.9,.999), eps=1e-8, with fresh zero moments.
The objective, action masks, all 320 leaves, target access and fees are unchanged.

Deployment folds the transformation into Wraw=Wstd/s[:,None] and
braw=bstd−μ@Wraw. It adds no normalization layer. Runtime still applies the same
arm mask and dense 96→3 operation. The same raw function is represented up to F64
roundoff. Adam is not invariant to this reparameterization: changed optimization
geometry is the intervention. Standardization alone guarantees neither reduced
softmax saturation nor a useful conditional policy nor improvement over static_T.

The gradient qualification includes the bias coupling:
∂J/∂Wstd=(∂J/∂Wraw−μ[:,None]*(∂J/∂braw)[None,:])/s[:,None],
∂J/∂bstd=∂J/∂braw. It also checks all 291 centered-difference coordinates for each
seed/arm on two training examples. Full-training initial and final checks compare
raw/std logits, probabilities, terminal law, objective and greedy decisions.
Report numerical errors rather than claiming bitwise equality.

## Freeze, run and retain

`SOURCE_FREEZE.json` identifies all four new source files, all six unchanged parent
sources, the original training manifest, training archive and generator checkpoints.
Publish these bytes before running qualification. Run from this directory:

```bash
python qualify_preconditioner.py --bundle B --prior-training P --output Q.json
python train_preconditioned.py --bundle B --prior-training P --qualification Q.json --output T
python ../run_evaluation.py export --bundle B --training T --split validation --output V
python ../run_evaluation.py score --bundle B --training T --split validation --output V
```

Qualification reads training data only. Training also reads training data only.
The two validation commands retain the parent's target-blind export-then-score
ordering. Their original selection rule chooses modes/static routes on validation;
save every route distribution, including unselected policies. There is no test
command in this stage. Further test work requires a separately fixed decision.

Retain train-only μ/std/s, both coordinate initial/final weights, exact batches,
per-step observed minibatch utility before/after update, gradient norms, visited
policy entropy/saturation, parameter digests and duration. Save initial/final
full-training stochastic and greedy per-input route probabilities and summaries.
New manifests identify the actual preconditioned driver separately from the fixed
parent execution dependencies, so the existing exporter can read raw weights.
Compare all nine runs against their matched original run, including failures;
do not change scaling, learning rate, step count or seed set after validation.
