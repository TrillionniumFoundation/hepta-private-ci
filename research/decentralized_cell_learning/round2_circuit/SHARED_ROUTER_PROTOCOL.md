# Predeclared follow-up: one native router evaluation, four bound decisions

This protocol is fixed after the buffered-journal follow-up and before the
shared-router implementation is built or measured. Models, folds, bias bonus,
development adoption, test queries and sixty-class mappings stay frozen. No
quality parameter is adjusted. Both reference versions and their raw evidence
remain retained. The adopted model remains pooled.

The new production API is
`CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&[Self], &SharedFeatureBatchV1)`.
It must accept a bounded nonempty policy group, verify identical complete
native routers before evaluation, evaluate that router exactly once, and
construct each policy's original candidate/schema/request/feature/roster-bound
decision through a private helper. It must not accept caller-supplied logits
or permit one policy's decision to authorize another policy. Root/native work
owns this production implementation and its independent tests.

The research adapter will compile the exact supplied production source and
compare two builds of the same driver/source: per-policy evaluation and grouped
evaluation. Both use the already-qualified 65,536-byte journal buffer, explicit
flush, file sync and parent-directory sync. One grouped call yields four
decisions and four independently bound selected calls. It saves three router
forwards, not child outputs or binding checks. For the primary model, exact
feature-weight products decline6,048→4,725 per query. The child count stays4.

Retain actual native route API completions and policy-decision completions
separately. A successful per-policy route call contains one router forward;
a successful grouped call also contains one, as required by the inspected
production source. Thus the complete primary panel uses9,272 versus2,318
router forwards, both yielding9,272 policy decisions. Failure API attempts
must not be labeled successful router evaluations.

Run the same six poison/digest/request/feature controls against the grouped
binary. Compare six configurations contemporaneously: per-policy pooled,
grouped pooled, per-policy lazy, grouped lazy, per-policy eager, grouped eager.
Use one warm-up of each, then five cyclic measured repetitions with the same
base order and rotation rule as the buffered follow-up. Keep all observations,
including slow runs; no isolation or universal speedup is presumed.

Require every returned score and selected action digest to equal the frozen,
already integer-verified primary response. Require full journal hashes to be
identical across grouping strategies for each corresponding learned mode and
across lazy/eager. Child and encoder counts must remain unchanged; the explicit
router/API/decision count differences must exactly match the new semantics.
Preserve binary/source/library/compiler hashes and any failed implementation
attempt. Test labels are never sent to the native executable or used to
change this optimization. This establishes no production task-side effects,
online neural organization, rewards or new model-quality improvement.
