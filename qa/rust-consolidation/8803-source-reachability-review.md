# #8803 introduced Rust source reachability review

Snapshot: `01bb2e01a01244166baf5cdd86864d0043061693`.
Introduced-file comparison: `651d4f14b456de6fad7a12f8cef55c2d0bcda503` to
`0fc372b25f383d25154414779d0cb57e5d0159d9`.

## Result and scope

The adjacent JSON contains **all 775 introduced Rust paths**, snapshot Git blob
identities, incoming literal module/include references, and a root-to-file
witness when one exists. It also records canonical rescue counterparts and exact
copies of already reachable files.

The scan covers 8,048 Rust files in 46 affected crates, with 355 declared Cargo or
Bazel roots and 7,249 files reachable in a conservative literal graph. Among the
775 introduced files, **31 have a root witness and 744 do not**. The latter group
contains **637 ordinary source files and 107 rescue files**. These inventory
counts are not compilation, call coverage, behavioral equivalence or product
qualification results. They do not imply 744 independent defects: some files
duplicate or extract existing implementations.

Of the rescue files, 14 have the same Git blob as their canonical counterpart,
28 have a different counterpart, and 65 have no corresponding canonical path.
None has a root witness here. Five non-rescue unrooted files have an exact
already-reachable copy elsewhere, listed below.

## Method and limitations

`audit_8803_source_reachability.py` reads immutable Git blobs. It identifies Cargo
library, binary, test, example, bench and build roots, plus explicit Bazel
`crate_root` values. It excludes comment/string contents from declaration
matching and follows literal `mod`, `#[path]`, and supported `include!` edges.
All cfg alternatives are retained; a witness means potentially selected source,
not default-product reachability. Non-mod-rs directory candidates are considered
conservatively rather than treated as compiler-resolved module paths.

The JSON retains all 16 unresolved literal module declarations. Macro expansion,
generated code, inline-module directory semantics and modules imported from a
crate outside this 46-crate inventory require manual follow-up. These limitations
must not be hidden or interpreted as actual compiler failures.

Reproduce from the repository root:

```sh
python3 qa/rust-consolidation/audit_8803_source_reachability.py --snapshot 01bb2e01a01244166baf5cdd86864d0043061693 --output qa/rust-consolidation/8803-source-reachability.json
```

## Manually verified remaining blockers

### App Server outbound completion

`app-server/src/outbound_router.rs` and its tests are unregistered. Active
`app-server/src/lib.rs` still defines its own control event and inline router;
control-channel closure breaks that loop without calling the introduced bounded
final drain. `clean_outbound` checks task-join success. The introduced router
instead drains queued envelopes, waits for actual writer completion and returns
a boolean under a five-second cutoff. Its `wait_for_last_write` dependency is
absent from active transport. Router, transport acknowledgement and graceful
completion therefore require one composed change with real drain regressions;
adding only a module declaration is insufficient.

### Bellman authoritative surface

All 46 introduced `hepta-bellman-operator/src/authoritative/` files lack a root
witness. The active root retains the flat implementation. The new wrapper's
reviewed default allowlist and `qualification-unverified-input` separation are
not selected by the current manifest/root. Implementations overlap active flat
modules; `authoritative/reference.rs` is an exact copy. This needs an explicit
API/feature compatibility composition and owner/final-use tests, not wholesale
registration. The independent NDU/core decomposition is not modified here.

### Federation durable host/client/product adapter

Active `hepta-memory-federation-wire/src/lib.rs` registers the existing attempt,
codec, credential, protocol and replay components. The 38 ordinary introduced
host/client/recovery/file-store/product source files lack root witnesses. Their
durable outbound correlation and product adapters require actual module/public
API and current protocol compatibility review. Source presence does not provide
a selected product transport or host qualification.

### Learning acknowledgement recovery

Unregistered `owner_acknowledgement.rs` opens the existing ACK, compares exact
encoded bytes, syncs that retained file and its directory, and verifies file
identity. Active `owner_checkpoint_durability.rs` instead implements
`reconcile_acknowledged_publication` by calling the create-or-exact checkpoint
writer. The missing-file contracts materially differ. Compose the existing-file
readback protection into the active helper and test that it cannot create missing
ACKs. Registering the entire donor inventory helper would duplicate methods and
import namespace assumptions incompatible with current publication and dataset
revocation protocols. This isolated ACK repair is the next assigned work.

### Agentd source islands

There are 122 ordinary unrooted Agentd files. Examples with no incoming literal
module reference are `retrieval_executor.rs`, `shared_ridge_circuit.rs` and
`root_issuer_client.rs`. The retrieval executor contains delivery/shadow/auxiliary
capacity and original-work lifetime behavior that active Agentd does not select.
Review each island's dependencies and current-owner API before wiring it. The
JSON lists individual paths and internal references rather than treating every
preserved source file as a completed feature.

### SQLite owner pools

`state/src/sqlite_owner_pool.rs` is unregistered. Coordinated durable pools and
durable observation pools already have active methods in `state/src/sqlite.rs`,
while the introduced owner-specific helpers and tests are absent there. Whole
module registration would duplicate inherent methods. Compose individual helpers
and connection policies while preserving commit guards, checkout coordination,
read-only behavior and pool bounds.

### Supervisor lineage

`legacy_exit_bridge_recovery.rs`, its tests and `process_exit_bridge.rs` have
real root witnesses. The broader `restart_lineage*` tree and the duplicate
`observed_exit_witness.rs` do not. As the earlier merge audit records, the old
lineage runtime expects fields absent from the current runtime. The reviewed
bridge was composed into the active modern codec; that does not close the entire
lineage tree or its tests.

## Validation status

The inventory command completed. Its 775 unique rows have existing snapshot
blobs and consistent incoming-edge targets. `git diff --check` passes. This audit
does not register sources, change dependencies, alter HIA refs or mutate remote
branches. Rust, formatting and Bazel runs remain independent evidence. Every
unresolved source family remains an open integration item.

## Crate inventory

| Crate | Introduced | Root witness | Ordinary unrooted | Rescue |
|---|---:|---:|---:|---:|
| `codex-rs/app-server` | 9 | 0 | 7 | 2 |
| `codex-rs/app-server-client` | 1 | 1 | 0 | 0 |
| `codex-rs/app-server-test-client` | 2 | 0 | 2 | 0 |
| `codex-rs/app-server-transport` | 1 | 0 | 1 | 0 |
| `codex-rs/core` | 6 | 0 | 2 | 4 |
| `codex-rs/exec-server` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-agent-components` | 8 | 6 | 0 | 2 |
| `codex-rs/hepta-agent-protocol` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-agentd` | 179 | 5 | 122 | 52 |
| `codex-rs/hepta-authbus` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-automation` | 19 | 0 | 10 | 9 |
| `codex-rs/hepta-bao-adapter` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-bellman-operator` | 46 | 0 | 46 | 0 |
| `codex-rs/hepta-cell-roles` | 4 | 0 | 4 | 0 |
| `codex-rs/hepta-codex-adapter` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-cognitive-types` | 2 | 0 | 2 | 0 |
| `codex-rs/hepta-compact-engine` | 1 | 0 | 0 | 1 |
| `codex-rs/hepta-context-compiler` | 2 | 0 | 2 | 0 |
| `codex-rs/hepta-contracts` | 10 | 0 | 10 | 0 |
| `codex-rs/hepta-control-plane` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-evidence` | 8 | 0 | 8 | 0 |
| `codex-rs/hepta-fleet` | 44 | 0 | 44 | 0 |
| `codex-rs/hepta-infer-core` | 20 | 0 | 20 | 0 |
| `codex-rs/hepta-infer-worker-host` | 15 | 0 | 6 | 9 |
| `codex-rs/hepta-intelligence` | 8 | 0 | 7 | 1 |
| `codex-rs/hepta-intelligence-eval` | 92 | 4 | 83 | 5 |
| `codex-rs/hepta-learning-artifacts` | 18 | 2 | 16 | 0 |
| `codex-rs/hepta-learning-ledger` | 42 | 0 | 39 | 3 |
| `codex-rs/hepta-matrix-sdk` | 2 | 0 | 1 | 1 |
| `codex-rs/hepta-matrix-store` | 5 | 0 | 3 | 2 |
| `codex-rs/hepta-matrixd` | 2 | 0 | 2 | 0 |
| `codex-rs/hepta-memory` | 36 | 0 | 36 | 0 |
| `codex-rs/hepta-memory-federation-wire` | 39 | 0 | 38 | 1 |
| `codex-rs/hepta-memory-retrieval` | 5 | 0 | 2 | 3 |
| `codex-rs/hepta-native-gateway` | 1 | 0 | 1 | 0 |
| `codex-rs/hepta-ndu` | 33 | 0 | 29 | 4 |
| `codex-rs/hepta-neuron` | 40 | 9 | 27 | 4 |
| `codex-rs/hepta-operations` | 2 | 0 | 2 | 0 |
| `codex-rs/hepta-operator-acceptance` | 10 | 0 | 9 | 1 |
| `codex-rs/hepta-plasticity` | 6 | 1 | 5 | 0 |
| `codex-rs/hepta-prompt-optimizer` | 11 | 0 | 11 | 0 |
| `codex-rs/hepta-runtime` | 9 | 0 | 8 | 1 |
| `codex-rs/hepta-supervisor` | 21 | 3 | 16 | 2 |
| `codex-rs/model-provider` | 2 | 0 | 2 | 0 |
| `codex-rs/state` | 6 | 0 | 6 | 0 |
| `codex-rs/utils/path-utils` | 2 | 0 | 2 | 0 |

## Exact non-rescue copies already reachable elsewhere

File equality does not establish equivalence of neighboring modules.

| Unrooted introduced file | Exact reachable copy |
|---|---|
| `codex-rs/hepta-agentd/src/cell_q24_training_source_operation_tests.rs` | `codex-rs/hepta-agentd/src/cell_q24_prepared_training_source_operation_tests.rs` |
| `codex-rs/hepta-bellman-operator/src/authoritative/reference.rs` | `codex-rs/hepta-bellman-operator/src/reference.rs` |
| `codex-rs/hepta-infer-core/src/neuron_feature_request_journal_codec.rs` | `codex-rs/hepta-infer-core/src/neuron_feature_journal_codec.rs` |
| `codex-rs/hepta-neuron/src/cell_head_training_boundary_tests.rs` | `codex-rs/hepta-neuron/src/cell_head_training_budgeted_boundary_tests.rs` |
| `codex-rs/hepta-neuron/src/cell_head_training_budget.rs` | `codex-rs/hepta-neuron/src/cell_head_training_budgeted_budget.rs` |
