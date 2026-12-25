# Selected-policy single-path execution supplement

This protocol supplements the frozen full-law evaluation without changing its
source hashes, trained actors, validation decisions, checkpoints or 320-leaf
expectation results. Publish this protocol and `run_single_path.py` before
exporting test trajectories. The existing `single_path.py` and its qualification
remain unchanged.

The complete qualification record is retained losslessly as
`single_path_qualification.json.gz`; the runner reads that published compressed
original and records its compressed-file SHA-256. No unavailable local raw JSON
is required to reproduce export.

## Fixed inputs and execution

Use seeds 1103, 2207 and 3301, their retained joint generator checkpoints and
trained confidence/state/blind actors. Read the previously frozen validation
selection for all five policy families: confidence, state, blind, original,
static. The currently frozen selection is greedy actor for the four dynamic
families and static T for every seed. This supplement makes no new selection.

The export command accepts only `test_inputs.npz`, the trained artifacts,
checkpoints and selection. It verifies their identities and never opens target
archives or computes quality. Each seed/family executes all 360 observed test
inputs once through the existing single-path runner: 5,400 actual paths.
No terminal tree is enumerated. For each `(training_seed, input_id)`, every
family starts an independent NumPy generator with the same uint64 seed from
`SeedSequence([20261220, training_seed, input_id]).generate_state(1, uint64)`.
Text remains stochastic; a greedy actor and static schedule consume no actor
sampling draw. This common randomness is fixed before execution.

Preserve float64 image pixels, sampled token, actual route, MACs, forced-stop
state, every decision, categorical draw and every Linear input/weight/output
shape. Independently recompute shape MACs, layer inventory and path costs;
require total at most 18,000. Low-cost actor calls cost 288 MAC; original calls
cost 1,536 MAC; static schedules make no actor call. MACs exclude activations,
feature construction, sampling, verification and IO.

A passive tap on actual image-head/refiner outputs reconstructs the last
image candidate without another neural forward. Returned pixels must equal
that candidate's sigmoid, and returned token must equal the last actual text
draw. STOP must preserve the current token, and text-draw count must be one
plus the number of executed text refinements. These are functional checks,
not performance measurements. No HIA execution is performed or inferred.

## Separate scoring

Only a later, independent `score` invocation opens test targets and the
previously fitted external evaluator. It verifies export file identities and
scores the saved single-path payloads. Report sampled utility, terminal reward,
weighted pixel error, text accuracy, image-classifier accuracy, consistency,
joint success, measured MACs and route counts, with paired differences against
the already selected static policy. Use the existing definitions and fee
`0.05 / 10000 MAC`.

These are single-path sample metrics. Keep the full 320-leaf expectation
evaluation as the separate primary exact-law result; the sampled outputs
cannot replace it or select a new policy. The reused test split is not a new
unseen benchmark. All raw outputs, execution traces and scoring results are
retained, including unfavorable comparisons.
