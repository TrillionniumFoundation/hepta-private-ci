# Shared-query native ridge qualification

`head_ridge_batch` groups independent action heads around one supplied query
batch. It addresses repeated input serialization, parsing and feature wrapping
observed in the four-process qualification experiment. It retains the same
per-head objective, numerical solver, native capacity and parameter digest.

```sh
cargo run --release -p codex-hepta-neuron --example head_ridge_batch < batch.json
```

The strict JSON request contains `heads` and optional `query_features_q24`.
Every entry in `heads` has the existing `head_ridge_fit` request fields, with
per-head queries omitted or empty. There is one common query array:

```json
{
  "heads": ["one complete single-head request per Cell, excluding queries"],
  "query_features_q24": [[0, 16777216]]
}
```

The string above illustrates the location of the complete request objects; it
is not a runnable request. The existing single-head schema remains accepted by
`head_ridge_fit`, which uses the same qualification implementation.

Admission requires 1–16 heads, at most 4096 shared queries and at most 16 MiB
of stdin. Each head still has at most 16 actions, at most 64 training features,
1–256 shards and the existing checked sample bound. All heads must have equal
encoder, feature-schema, normalization and target-unit digests, generation and
feature width. Digest equality is checked after parsing. Cell IDs must be
distinct. Incompatible contracts, duplicate Cell IDs, nonempty per-head queries,
invalid query dimensions/ranges and unknown fields fail explicitly.

The implementation solves each head independently. For every query it calls
`SharedEncoderOwnerV1::encode_for_cells` once, addressing the resulting immutable
feature artifact to all requested Cells. Every native head evaluates that same
artifact. The supplied-feature driver passes through fixed features; the
experiment does not execute a learned encoder or claim an embedding speedup.

The response profile is `hepta.head-ridge.batch-qualification.v1`. Its `heads`
array preserves request order and includes every head's identity, coefficients,
compiled Q24 parameters, residual, quantization bound, aggregation/fit timings
and `query_action_scores_q24`. It adds `cell_id` to each head result. Query
timing is reported once at the top level, with `encoder_invocations` counted
inside the actual driver and `head_evaluations` counted after successful native
evaluations. These counters are local observations, not network attestations.

Performance comparison must include payload construction, input/output bytes,
process startup, native parsing, response parsing and serialization. Native
phase timings alone omit these costs. Numerical and prediction outputs must
match the retained single-head qualification. The solver and production
`CellHeadV1` action capacity are unchanged; no shared factorization, secure
aggregation, publication or new circuit-learning behavior is introduced.
