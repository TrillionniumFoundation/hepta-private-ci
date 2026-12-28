# Complete immutable caller-boundary diagnostic

## Scope and result

The complete diagnostic used commit
`0a5496dfed0ce22b8c77bbb53c614002dfc4e9db`, tree
`eb6173642339682a05423a92725429d969467b37`, in the immutable native
checkout `/home/alex/hepta-rust-consolidation-9d500bb94167/qa-full-0a549`.
The parent separately checked that this checkout contains all 68,250 tracked
files, has the exact Git index tree, and has no sparse or hidden-index entries.

The diagnostic read all 12,858 tracked Rust files under the original manifest's
source roots from Git, verified every blob identity, and invoked the snapshot's
unchanged verifier separately for every declared boundary. It did not edit the
checkout, index, refs, target directory, scanner, source patterns, or caller sets.
Python bytecode writes and Git lazy fetching were disabled.

All 93 boundaries were evaluated: **86 passed and 7 failed**, with no typed
boundaries skipped. All failures are unexpected callers; none are missing
declared callers. The original privileged inventory contains all 93 boundaries.
The independent kernel inventory has 41 rows and differs on the two Fleet rows
below. The original protected-source check fails on the already-diagnosed
canonical-entry extraction. This remains a failing baseline, not a successful
whole-repository gate.

Native process `1a2bad32143-49c7-391e` completed with exit status 1. It did not time
out and was not cancelled. Its 19,059-byte stdout and empty stderr were reported
complete and durable. The complete events and final result are retained in
`callers-snapshot-0a549-validation.json`; the reproducer is
`diagnose_callers_snapshot.py` in this directory.

## Every observed caller-set difference

| Boundary | Unexpected exact source paths | Current review status |
| --- | --- | --- |
| `memory_production_writer_open` | `codex-rs/hepta-memory/src/cognitive_legacy_transition.rs` | Retained, unregistered historical transition; active schema-upgrade host exists, but lineage and schema-target composition is still required. |
| `learning_artifact_verified_current_view` | `codex-rs/hepta-intelligence/src/cell_ridge_artifact_owner.rs`; `codex-rs/hepta-intelligence/src/cell_ridge_readout_artifact_owner_v3.rs` | Retained, unregistered artifact owners. Four stale current-view calls were fixed separately; their producer and current-owner integration remains open. |
| `http_provider_effect_adapter` | `codex-rs/hepta-agentd/src/automation_effect_host_pq.rs` | Retained PQ HTTP/PoN host with incompatible current provider/key/receipt interfaces; assigned a separate integration review. |
| `authority_lease_verify_use` | `codex-rs/hepta-fleet/src/durable_authority_port_v2.rs` | Retained six-axis port; its durable path currently returns a witness before asynchronous SQL mutation. Actual commit must stay inside the original authority boundary. |
| `authority_lease_dispatch_witness` | `codex-rs/hepta-fleet/src/durable_authority_port_v2.rs` | Same retained Fleet port. This row and the previous row also differ in the independent kernel inventory. |
| `learning_original_ledger_dataset_freeze` | `codex-rs/hepta-bellman-operator/src/authoritative/dataset_bound.rs`; `codex-rs/hepta-bellman-operator/src/authoritative/terminal_v3.rs`; `codex-rs/hepta-learning-ledger/src/review_host/mod.rs` | Newly exposed by completing all typed checks. Each current module root, owner binding, freeze scope, and original-ledger gate still needs an explicit callsite review before registration. |
| `learning_original_ledger_dataset_records` | `codex-rs/hepta-agentd/src/shared_ridge_descendant_sources.rs`; `codex-rs/hepta-agentd/src/shared_ridge_g4_sources.rs`; `codex-rs/hepta-agentd/src/shared_ridge_source.rs`; `codex-rs/hepta-bellman-operator/src/authoritative/dataset_bound.rs`; `codex-rs/hepta-bellman-operator/src/authoritative/owner_terminal.rs` | Newly exposed by the typed checks. These must be classified by actual module registration and owner-consumption contracts, not by a blanket allowlist update. |

The already-applied `#![cfg(test)]` correction for the actual prompt test fixture
removed that false product caller from this baseline. No product implementation
was test-fenced or removed. No new caller was registered by this diagnostic.

## Canonical-entry proof result is a separate candidate

The baseline's `state.rs` protected row expects the original six custody,
deadline, owner-finish, and drop markers in `start_canonical_intelligence`.
Those operations are now in `start_canonical_intelligence_source`; the outer
function checks the published identity and delegates the typed value exactly
once. The separate commit `8ee746010fbcf5d63ce47eda14e4cd943833b955` protects
both parts without changing runtime code or scanner behavior.

That candidate was evaluated separately against the same immutable source:
174/174 protected rows passed, and 55 Python tests passed, including all 46
original verifier tests and 9 new source-closure tests with 16 substantive
negative cases. Its complete evidence is in
`canonical-custody-proof-validation.json`. Those results do not erase the seven
caller-set failures recorded here.

## Reproduction and limits

Run the diagnostic against a complete repository with the exact objects:

```sh
PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1 \
  python3 qa/rust-consolidation/diagnose_callers_snapshot.py \
  --repository /path/to/complete/repository \
  --revision 0a5496dfed0ce22b8c77bbb53c614002dfc4e9db
```

This invokes the original check functions on an immutable Git-backed read
surface to obtain all differences in one run. It is not the normal filesystem
CI proof receipt. The unchanged verifier, independent QA suite, and native Rust
validation still have to run against the final candidate after actual authority
and module-integration work. The sparse cloud checkout is not evidence of a
complete filesystem pass.
