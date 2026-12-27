# Evaluate an immutable native Cell head

`head_snapshot_eval` accepts either one positional JSON request-file path or a
JSON request on standard input. It validates one complete `CellHeadV1`, runs the
existing shared-feature owner and native head evaluator, and writes one JSON
result on success. There is no fitting, training, snapshot mutation or adoption
inside this program. It is a qualification adapter, not a serving permission.

The file path must initially name a regular file, with symlinks rejected. Input
is bounded to 16 MiB and 1–4096 queries. All records reject unknown JSON fields.
The collector must retain and freeze the original request bytes; this adapter
does not lock a file against a concurrent writer. The response binds the exact
bytes it actually read with `request_digest` (SHA256).

## Request schema

```text
profile: "hepta.cell-head.snapshot-evaluation.request.v1"
feature_schema_digest, normalization_digest, target_units_digest: Digest32
head:
  cell_id: StableId
  generation: positive u64
  encoder_digest, head_digest: Digest32
  input_width, action_width: bounded native dimensions
  action_ids: unique StableIds in exact coefficient-row order
  weights_q24: all (action_width + 2) * input_width coefficients
  bias_q24: all action_width + 2 intercepts
  abstain_threshold_q24: native nonnegative Q24 threshold
queries:
  - task_id: unique StableId, preserved in input order
    feature_digest: canonical_shared_encoder_feature_digest_v1(features_q24)
    features_q24: exactly input_width bounded Q24 integers
```

Every digest is exactly 64 lowercase hexadecimal characters; semantic digests
must be nonzero. The native head constructor verifies `head_digest` against the
complete parameters and native identity. The first coefficient rows are action
logits, followed by value and uncertainty. The original request retains every
coefficient; action labels and extra semantic labels are additionally bound by
the raw request digest because they are not fields of `CellHeadV1` itself.

The encoder driver is explicitly `supplied_q24_features`: it passes frozen,
already supplied features through the real `SharedEncoderOwnerV1`. This is not
evidence of running or learning a foundation-model encoder. Inputs use the
native canonical input digest; features use the native canonical feature digest.

## Response schema

```text
profile: "hepta.cell-head.snapshot-evaluation.v1"
request_digest, cell_id, generation, encoder_digest, head_digest
input_width, action_width, action_ids
feature_schema_digest, normalization_digest, target_units_digest
feature_driver: "supplied_q24_features"
encoder_invocations, head_evaluations, evaluation_elapsed_nanos
queries:
  - task_id, input_digest, feature_digest, action_digest
    action_logits_q24, value_q24, uncertainty_q24, abstain
```

Counts come from actual driver invocations and successful evaluations. The
internal elapsed time covers the evaluation loop and output-record construction;
an independent collector must measure the complete child process for cost claims.
An invalid native output causes the entire request to fail with no success JSON.
Integer evaluation includes the bias in the Q48 accumulator before a single
division that truncates toward zero. An independent reader must preserve that
order, including negative fractional cases.

Tests cover full response identities and independently calculated integer/hash
fixtures, all native output channels, malformed bindings, duplicate IDs, request
limits, regular-file byte identity, and non-regular path rejection. Production
source authentication, owner-currentness, generation adoption, payment and
FinalUse checks remain external and unchanged.
