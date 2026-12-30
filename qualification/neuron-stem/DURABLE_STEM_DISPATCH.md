# Shared Stem: durable dispatch on the current owner

This is the current API adaptation of the single-owner pre-effect obligations
from `experiment/neuron-stem-durable-dispatch-v1`, whose reviewed tip is
`ecbe0805ab73bd9650a3297cb73f3ea4cc6f554b`. It is a source and qualification
description, not evidence that a native test, independent host, model load,
Artifact CAS, checkpoint commit or NDU admission has passed. Returned authority
remains `DENY_ALL`.

## Existing owner and typed journals

The public `NeuronMicrobatchWorkerV1::dispatch_authorized_stem_durable_v2`
accepts the existing `DurableInferenceControl`, its exact reserved revision,
a frozen `NeuronFeaturePlanV2`, an independently signed grant, a metered
backend and the current resource sample. Submit and Reserve belong to the
independent owner and must already exist.

The adapter requires the current record to be Reserved. It checks the revision,
principal, canonical feature request, model, semantic plan digest, reservation,
authority epoch and deadlines before Assign. Assign is appended and synced by
the existing control writer before entering the signed Worker path. The feature
bridge then persists the complete request and selected runtime in the existing
`neuron-feature-v1` journal before calling the backend. It rechecks expiry after
that sync while retaining the FinalUse effect fence.

The old `effect-v1` string marker and `effect_binding_digest` field are not the
current format. Complete typed feature facts, worker metrics and the existing
Assigned owner liability replace their one-attempt role. No old format is
silently reintroduced, and the legacy request revision is not incremented by
the separate typed feature fact. A repeated feature begin conflicts; an
Assigned or terminal owner is reconciliation-only, including after reopen and
when presented with a fresh signed grant.

The backend must report measurements from the same invocation and obey both
the request and reservation ceilings. Settle requires the actual usage and a
matching completed feature receipt in both existing journals. A missing
terminal metric, unknown physical result, invalid numeric/runtime output or
over-budget observation leaves the liability Assigned. The owner does not
invent zero usage, release the reservation or replay the computation. Complete
successful observations may settle to Completed; that differs deliberately
from the historical marker-only adapter, which always left settlement external.

## Non-WAL legacy execution surface

`run_bound_stem_feature_receipt_v1` and
`run_verified_stem_feature_receipt_v1` remain crate-private test implementations
under `cfg(test)`. Their scope, lease, signed-token, revocation, expiry, memory
and lifecycle checks remain intact. They do not become public execution routes
that can bypass the current durable owner.

The public evidence structs, `validate_stem_final_use_entry_evidence_v1` and
`expected_stem_final_use_binding_v1` remain available. They preserve the content
witness contract described in `FINAL_USE_RECEIPT_LINK.md`; a digest join or a
proposal grants no execution authority. This visibility change is not a claim
that the old and current public APIs are identical.

The generic managed-worker execution methods also retain the original crate
boundary: `run_neuron_features_receipt` is crate-private and
`run_neuron_features` is a crate-private unit-test entry. The public driver
traits and request/receipt types remain implementation contracts. They are not
a new public managed-worker execution route.

The existing authenticated microbatch owner remains the production caller of
the generic receipt method: it verifies the exact signed binding, durably
claims the one-use nonce and retains the FinalUse effect fence across the
backend call. The calibration integration test now uses that same public
owner, with an explicitly local qualification issuer. Its original control
journal, measured generation output, calibration rejection, cached exact retry
and changed-input rejection remain; its ignored model/fixture prerequisite is
unchanged. This adaptation does not equate that test issuer with a protected
production trust root or the separate Shared-Stem V2 durable owner.

## Historical regression obligations

The original six new cases are covered by current typed-journal and durable
owner cases, with the format and timing differences recorded explicitly:

- Exact cold replay, single-writer exclusion and repeat refusal are exercised
  by `pending_reopen_and_changed_identity_cannot_create_a_second_intent` and
  `signed_stem_writes_a_real_control_wal_before_effect_and_reopen_never_replays`.
- Pending admission, a zero typed request digest field and late cancellation
  must leave journal bytes unchanged; the added
  `feature_intent_rejections_preserve_pending_cancelled_and_invalid_binding_bytes`
  exercises those actual current gates and cold readback.
- A wrong principal or stale reserved revision must fail before assignment or
  backend entry. The current adapter regression retains the historical name
  `durable_stem_worker_rejects_mismatched_assignment_before_wal_append` and
  checks both variants, whole owner equality, empty feature facts and exact WAL
  bytes across reopen.
- Missing observation never becomes a successful feature receipt. The added
  `unresolved_feature_intent_preserves_legacy_indeterminate_settlement_on_reopen`
  checks that legacy settlement and its unresolved typed feature fact survive
  cold reopen exactly. The V2 owner separately retains Assigned when actual
  usage or a terminal metric is missing.
- The legacy signed test preserves claim-then-revoke-before-effect rejection.
  The V2 owner test revokes before its internal claim and proves that its already
  persisted assignment remains reconciliation-only. These are distinct timing
  cases; neither is described as byte-for-byte preservation of the other.

All current tests and their prior assertions remain. The original successful
receipt, payload, lease, principal/scope, memory and revocation tests stay in
their registered current modules, including the signed content-witness tests.

## Qualification still required

Use the current pinned workspace toolchain and original repository entrypoints.
After `just fmt`, run the complete Core library and the Worker library with
the original locked test discipline, followed by strict all-target Clippy:

```sh
cd codex-rs
just fmt
just test --locked -p codex-hepta-infer-core --lib
just test --locked -p codex-hepta-infer-worker-host --lib
cargo clippy --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host --all-targets -- -D warnings
cargo check --locked -p codex-hepta-agentd --test generation_neuron_calibration
```

The historical Rust 1.95 invocation and `model_worker::tests::` selector do not
describe the current module split. The full existing Worker/App Server E2E and
global Blocking CI still have to qualify the exact combined source, with their
actual runtime-helper requirements. A focused test or static caller inventory
does not replace those gates, target-platform execution or authenticated host
and recovery evidence. This change supplies no execution result.
