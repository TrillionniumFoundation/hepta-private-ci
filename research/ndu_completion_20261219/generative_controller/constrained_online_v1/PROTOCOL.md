# Online evidence and replay contract

## Identities and ordering

Packet indices are 64 through 95. The ordered policies are primary
`ndu/uncertainty10/eta_1_256`, `always_initial/raw`, `always_refine/raw`, rotated
left by `packet_index % 3`. The actual order position determines the slot.
`slot = 3*(packet_index-64)+order_position`; `record_ordinal = 2*slot + refine`.
Every index and full gzip record must agree on packet_index,
experimental_split=`sealed_test`, policy, slot, record_ordinal and action.
Full raw rows also retain order_position, seed and decision_ticket. Initial
tickets are null. The initial/refine seed bases remain 2026122900/2026123900.

## Decision and ticket

DECISIONS.json has schema `hepta.ndu.constrained-online-decisions.v1`, an ordered
`decisions` list, and `complete`. Each decision uses schema
`hepta.ndu.constrained-online-decision.v1` and contains slot, packet_index, policy,
order_position, chosen_before_refine_dispatch, initial_record_ordinal,
initial_record_decoded_sha256, initial_raw_text_sha256, initial_output_token_count,
online_gate_sha256, inference_source_sha256, uncertainty_source_sha256,
control_compute_wall_seconds, features and the actual `choose` result.

Primary results include action, refinement_admissible, reserved_output_tokens,
stop_value, refine_value, refine_advantage, quantity, feature_family and tie_rule.
Baseline results have features=null, fixed_baseline=true, action and the same
budget fields. All three decisions are retained even if no refinement follows.

The ticket fields are slot, policy, packet_index, decision_index, decision_sha256,
decisions_prefix_sha256 and durable_checkpoint_elapsed_task_seconds. Decision
identity uses Python JSON with sorted keys, compact comma/colon separators,
allow_nan=false, UTF-8 and one trailing LF. The prefix identity is the exact
DECISIONS file at that point: schema, all decisions through decision_index
inclusive, and complete=false. The completed file has complete=true; a reader
must reconstruct the historical prefix to verify the ticket, not hash the final
file as though it were that earlier prefix. These digests bind byte identity;
they are not claims of an independently authenticated execution.

## Selected output and cost

POLICY_RUNS.json has schema `hepta.ndu.constrained-online-policy-runs.v1`, ordered
policy_runs and complete. Its per-slot receipt has schema
`hepta.ndu.constrained-online-policy-run.v1`. It binds the chosen raw record's
ordinal, decoded-record SHA and raw-output SHA, the decision ticket, policy role
and selected action. It reports actual_model_calls, input_tokens, output_tokens,
generation_call_wall_seconds, cuda_event_span_milliseconds,
score_reduction_wall_seconds, whole_output_validation_wall_seconds,
control_compute_wall_seconds and policy_elapsed_before_receipt_write_seconds.

Generation wall covers prompt preparation through returned score reduction and
whole decode, including intent/synchronization checkpoints. Persistence begins
after the row is constructed and includes the known-output checkpoint, gzip,
record archive refresh and output-index write. These observations have different
boundaries and are not blindly added together. CUDA event span includes device
and host gaps, rather than only active kernels. The policy interval includes its
initial, decision durability and optional refinement, and is sampled before its
own receipt is written. Task wall includes later receipt/finalization work.
Attempt-ledger persistence durations and failure wall observations remain in
RUN_MANIFEST. Unknown physical completion is never assigned zero cost.

## Final binding and pending stages

PREDICTIONS_FIXED_BEFORE_SCORING binds final OUTPUTS, DECISIONS, POLICY_RUNS, the
token table, live tokenizer admission, CPU preflight, module-source manifest,
INPUTS, PLAN, ONLINE_GATE and the fitted-critic marker. Raw records use the same
bounded lossless gzip-parts schema as the 96-input actor. The fourteen provider
paths are fixed in PLAN_TEMPLATE.runtime.provider_artifacts; eight archives
include explicit empty archives. The independent parser must verify original
manifests, every selected/attempted role, complete supports and all byte identities
before any sealed-label scoring. No such scoring or cloud execution occurs when
this source is bundled or locally tested.
