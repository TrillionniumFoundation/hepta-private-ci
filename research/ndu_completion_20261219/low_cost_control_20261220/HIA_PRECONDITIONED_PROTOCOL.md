# Native selector profile for the preconditioned policies

Publish this source and protocol before executing the profile. Keep all frozen
training, generation, signed-F32 adapter, prior export and scoring sources
unchanged. Use the three trained preconditioned confidence/state/blind arms
for seeds 1103, 2207 and 3301. Their validation-selected policies are greedy.
Run each on the same 360 observed test inputs: **3,240 actual paths**. Read no
targets, perform no training and do not reselect a policy using these results.

## Execution semantics

The existing single-path generator and checked executor remain the inference
path. A private proxy temporarily replaces only the `single_path` module's
NumPy namespace during one serial call, restoring it in `finally`. It leaves
the actual global NumPy module and all other modules unchanged. The proxy
observes the original unmasked F64 actor logits at `where`, and replaces the
actor's `argmax` result with the return value of the retained HIA selector.
The source-defined F64 feature construction, actor forward, refiners, text
sampling and MAC ledger remain unchanged. The native action is checked against
the action actually recorded by the generator. Python reference argmax values
are diagnostic only and never control the generated branch.

Explicitly round each finite F64 actor logit to IEEE binary32, then convert its
exact F32 value to a Python scalar accepted by `NativeF32Selector`. Preserve the
three-action legal mask, 18,000-MAC budget and reservation for a following
decision. Actor calls still cost 288 MAC. The existing signed-score adapter
validates scores and packing and executes the unchanged retained ELF:

`31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206`.

Overflow/nonfinite conversions, loader problems, budget mismatches, illegal
native actions, or disagreement with the independent F32 reference fail the
case. Preserve every failed attempt and its observed/pending decision records;
never fall back to another selector. Initialization failure is retained in
`failure.json`. All cases that can be attempted remain in the denominator.

For every decision retain F64 logits, rounded F32 scores, legal mask, budget,
costs, native action, direct F32 numeric argmax, F64 probability argmax, F64
logit argmax, score margin and maximum rounding error. The gap-versus-error
comparison is a numeric diagnostic on observed states. Correct F32 selection
and equivalence to the original F64 policy are separate outcomes: rounding may
change a near tie. Actor logits are policy scores, not optimal Bellman values.

## Payload and cost checks

Use the exact same per-input RNG recipe as the frozen F64 single-path export:
`SeedSequence([20261220, training_seed, input_id]).generate_state(1, uint64)`.
Greedy actor choices consume no RNG. Compare every generated token, float64
image pixel, route, forced-stop flag and measured MAC count to that already
frozen F64 export. Reuse the checked executor's actual layer-shape/MAC inventory
and STOP-candidate preservation checks. No terminal tree is enumerated.

Report F32-reference disagreements, F64 local-action differences, payload
differences, all attempted/completed/failed denominators and actual STOP/T/I/
TI/IT route coverage. Observing additional routes strengthens execution
coverage; it does not establish unobserved-route or all-input F64 equivalence.

Conversion wall time and adapter/FFI/selector wall time are recorded separately
from neural Linear MACs. `control_bridge_ns` includes those two components;
`path_wall_ns` includes all control and checking work, so do not add overlapping
timings. These are instrumentation observations, not a throughput or speedup
comparison. The generator and neural actor remain NumPy F64; no native HIA
neural computation, training acceleration or model-quality gain is claimed.
