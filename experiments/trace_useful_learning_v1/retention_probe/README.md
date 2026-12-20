# Explicit context and frozen-branch retention

This small probe addresses the forgetting measured by `circuit_growth` without
changing that experiment or its failed-retention evidence. It reuses each
actual saved round-4 adaptive tree, freezes its routes and head arrays, adds
one newly fitted cell, and supplies an explicit observed old/new task label
to a fixed two-way router.

```sh
python3 experiments/trace_useful_learning_v1/retention_probe/run_probe.py \
  --output experiments/trace_useful_learning_v1/retention_probe/evidence
```

Use a fresh output path for reproduction. The source imports the pinned
`circuit_growth` generator and evaluator and refuses a changed source hash.
Only original training-role observations are fitted. New test roles 101/102
are generated after all fitting. Twenty fixed seeds, per-seed metrics, source
fingerprints and the small new heads are recorded; large original trajectories
and old model archives are not duplicated.

## Exact conditional noninterference

Let `E` be the unchanged six-coordinate encoder and `F_old` the saved stateless
tree, including its route thresholds and every head. Define the extended
model by

\[
F(x,c)=
\begin{cases}
F_{\mathrm{old}}(E(x)), & c=\mathrm{old},\\
F_{\mathrm{new}}(E(x)), & c=\mathrm{new}.
\end{cases}
\]

Training modifies only the newly allocated head. The old branch is represented
by recursively frozen nodes and read-only weight arrays. Consequently,
`F(x, old)` invokes exactly the original function of the original encoded
features. Under deterministic evaluation, this is equality for every
admissible old-context input, including preservation of the old model's
existing errors. It relies on the same encoder, feature order, old routing,
parameters, input and task label. It does not cover a changed shared backbone
or shared mutable recurrent state.

The final experiment checks both unchanged model digests and exact output
bytes in interleaved old/new batches, against an independently decoded saved
old branch. The initial value-equality-only run is preserved separately in
`initial_value_equality_check/`; the final `evidence/` run adds an explicit
byte comparison. No fitting rule, seed, hyperparameter or numerical metric
was selected or changed between those checks.

## Why the added label matters

This generator deliberately gives the two modes the same input distribution
but different targets. With an equally likely unobserved mode, any
context-blind predictor has minimum conditional **unclipped MSE**

\[
\frac14\lVert f_{\mathrm{old}}(x)-f_{\mathrm{new}}(x)\rVert^2
+\sigma^2,
\]

where the norm is averaged across output coordinates. Here each mode changes
an output by magnitude 1.5 and the observation-noise standard deviation is
0.08, giving population MSE `1.5²/4 + 0.08² = 0.5689`. This is an information
limit for this constructed equal-mode distribution, not a claim about all
agent tasks. It does not give the optimum for clipped loss. A supplied
context label removes the ambiguity; learning an unknown task label is a
separate unsolved part of the original goal.

## Costs and scope

The extension increases head parameters from 56 to 70, nodes from seven to
nine, and edges from six to eight. It also requires the observed task label
and fixed routing prior. Comparators fit the old/new training mixture either
as one affine head or with the old tree's fixed topology. The retained old
model has historical training and structure-selection costs; this is not an
equal-information or equal-total-cost comparison.

Results and wrong-label stress tests are in `evidence/RESULTS.md`. Unknown
labels are rejected, rather than inferred. The successful conditional
retention check establishes neither automatic task recognition nor autonomous
organization, native adoption, global capability synthesis or a foundation
model. No further experimental extension is performed in this probe.
