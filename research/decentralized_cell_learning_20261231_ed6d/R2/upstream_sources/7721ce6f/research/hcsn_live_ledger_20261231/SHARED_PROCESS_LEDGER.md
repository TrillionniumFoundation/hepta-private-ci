# Shared process ledger recovery

This stage supplies the missing process recovery prerequisite for a colocated ordinary-learning host. `load_shared_terminal_learning_owner_v1` opens existing ledger and independent witness files and returns one `IntuitionPolicyLearningSink` plus the exact activated verifier. A host must pass the same sink to product intuition and shared terminal runtime. This patch does not yet select that composition in Agentd main or the ordinary worker CLI.

## Recovery contract

The caller pins the complete descriptor bytes. Its strict schema binds agent, generation, workspace, canonical existing file paths, ledger binding, capacity, independently retained acknowledged sequence/chain, exact trust generation, root and the original signed trust distribution. Unknown fields and roles are rejected. Trust verification samples the native Unix millisecond clock and uses the original `activate_learning_trust`; the loader creates no signer or distribution.

The witness is recovered first and must match the supplied independent frontier exactly. This version supports only nonsegmented, unsealed history. `DurableLedger::recover(Acknowledged(...))` and `LedgerWriter::from_durable` retain their original chain, witness and exclusive-writer checks. Missing files, a stale frontier, a held owner or bad trust fail; none retries as a fresh store. Native recovery can repair an unacknowledged partial tail under the existing storage contract. It is not a read-only inspection command.

The descriptor is at most 1 MiB. Paths must be absolute and canonical; existing regular files are required. Unix opens refuse final-component symlinks and hard-linked files. The host remains responsible for choosing the current external descriptor/trust/frontier, protected storage and lifecycle. A content hash does not independently discover freshness or perform a trust rotation ceremony.

## Evidence

The original workspace and Cargo dependency graph were used, with Rust 1.96.0 and existing published Credit, LedgerSnapshot and shared parameter layers. Scoped `just test -p codex-hepta-agentd --lib --offline --locked --test-threads=1` selected the owner/plasticity and new process-ledger tests: **47 passed, 246 skipped, one library test binary**. `just fmt` and scoped `just fix` completed. Candidate sources, original manifests and prior qualified source layers were unchanged after the successful test/fix sequence. The unrelated existing compaction Clippy edit was recorded separately and restored.

The three new tests recover actual disk history and its exact original signed Decision, enforce the single writer, reject rollback to a stale acknowledged frontier, reject altered signature/identity/digest/unknown fields without rewriting history, and reject missing or aliased witness paths without creating a replacement. The first run retained the old fixture owner and correctly received `Busy`; its 46/47 result and logs are retained. Releasing the fixture's original owner fixed the test without relaxing production checks.

Exact source and public log hashes are recorded in `SHARED_PROCESS_LEDGER_QUALIFICATION.json`. All credentials and activity in these tests are explicitly synthetic qualification inputs.

## Still required

Artifact owner/CURRENT and withdrawal recovery, Memory Replay composition, a lifecycle-supervised colocated worker entry, original Decision handoff, independent live Observer/CreditAllocator inputs and native parameter artifact admission remain separate steps. This recovery function does not dispatch a model, accept a new proposal, select a payload or prove adoption or RSI.
