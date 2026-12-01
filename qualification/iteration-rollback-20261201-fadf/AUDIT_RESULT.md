# Hepta learning lifecycle audit, fixed main a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4

## Implemented correction

The exported `IterationCandidateV1::transition` checked only the old candidate. A valid Drafted record with no rollback predecessor could enter StaticallyValidated and return success, even though the resulting candidate failed its own `validate` contract. `IterationLedgerV1::transition` bypassed the candidate check entirely, so the same invalid candidate could advance to Released and be accepted again during snapshot reconstruction. The standalone candidate path also accepted a self-referential rollback predecessor, although the ledger rejected it at initial admission.

The correction stages and validates a complete successor before replacing the direct candidate. The ledger invokes that same transition on its private clone before reserving evidence or appending an event. Self rollback validation now resides in the common candidate validator. Snapshot recovery uses the same checked ledger path. The change does not grant evaluation, selection, adoption, promotion or release authority.

Final files are in `prepared/` and correspond to:

- `codex-rs/hepta-learning-artifacts/src/iteration.rs`
- `codex-rs/hepta-learning-artifacts/src/iteration_ledger.rs`
- `codex-rs/hepta-learning-artifacts/src/iteration_invariant_tests.rs`

## Actual validation

- Original implementation, with the five new regression tests and no implementation patch: **1 passed, 4 failed**, 127 unrelated tests filtered, just/nextest exit 100. The failures demonstrate missing rollback, direct self rollback, ledger atomic rejection and malformed recovered history. The full valid lifecycle control passed. Command and source SHA256 records: `evidence/baseline-original-with-regressions.json`; full log SHA256 `24e62394b322392219a49231232e56c23d44bf0d174d39b41f664a3fbe7f9202`.
- Patched original Cargo workspace, `just test -p codex-hepta-learning-artifacts --locked --offline --all-targets --retries 0`: **131 passed, 1 skipped**, exit 0. The skipped item is the existing process-kill worker, explicitly invoked by the passing `owner_host_process_kill_reopen_matrix` test. Full log SHA256 `d1347e76905491f01dd74c70d8aa12f9fe79acef77c922a331a00f2bad662841`.
- `just fix -p codex-hepta-learning-artifacts --locked --offline --all-targets`: exit 0 and no source change. Existing patched `curve25519-dalek` emitted 27 unnecessary-unsafe warnings; this is not a repository-wide strict lint pass.
- `just fmt`: exit 0; only formatting changed. `git diff --check`: clean. Per AGENTS, tests were not repeated after formatting.
- No Cargo manifests, lockfiles, dependency versions or test harnesses were modified.

The baseline and patched commands ran on the original full Cargo workspace, not an extracted miniature workspace. Cargo target and selected debug settings are recorded in the JSON receipts. Scope is Linux x86-64; no ARM/Windows/macOS result is claimed.

## Environment history

The first checkout failed because `/workspace` was full. The first offline baseline then failed because the available Cargo index lacked `tonic-types`; an isolated Cargo metadata cache resolved that dependency. Two pre-recovery test attempts were interrupted without a Rust source diagnostic, after which the execution environment became unavailable. Their temporary `/home` logs and clone were lost during recovery. The tool transcript preserves the observed failures but those first complete logs are not available. After the environment recovered with 8.8 GiB memory available, the repository was reacquired at the same exact SHA and the successful baseline/candidate runs above were written directly to persistent workspace evidence.

One read-only ROG inventory request returned `MCP request timed out` with no job identity under the original stable key `hepta-learning-audit-fadf-rog-inventory-v1`. Its execution outcome remains UNKNOWN and it was not repeated. No agent work, training or unknown mutation was restarted.

## Remaining findings relevant to the original objective

1. The main branch's `CellSplitExecutionPortsV1` has one implementation in the checked Rust source: `MockOwners` in `hepta-agentd/src/cell_split_owner_tests.rs`. `hepta-agentd/CELL_SPLIT_OWNER.md` explicitly lists live artifact, migration, Supervisor, CNS, FinalUse and independent observer adapters as still required. Passing the learning-artifact tests does not provide those live adapters.
2. Main contains the fixed Q24 Neuron kernel and bounded three-factor eligibility accumulation. `hepta-learning-artifacts/src/hcsn_candidate.rs` explicitly accepts the `TaskLossBackpropagation` result rule, rejects other rules for that handoff, and verifies exact training/data/runtime/graph/lineage bindings. It does not demonstrate full replacement of backpropagation.
3. The whole Git tree at this main SHA has no `paired_cold.py`, `cell_experiments`, `cross_user`, RLS or ridge research file by those names. Rust searches of hepta-neuron/plasticity/runtime/intelligence did not reveal an RLS implementation. Relevant candidate research branches must be reviewed at their own exact SHA and must not be reported as already integrated main functionality.
4. The self-iteration envelope's `expiry_unix_seconds` is checked only for nonzero shape. `IterationLedgerV1` does not compare receipt time to it. The intended distinction between advancement authorization and post-expiry rejection/quarantine is not specified by this interface; this patch leaves that semantics question open instead of inventing authority rules.
5. No actual authorized user-A trajectory, independent frozen user-B task, whole-model improvement or end-to-end Adopt/FinalUse execution was performed by this audit subtask. These remain separate acceptance requirements.

## Sources

- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-learning-artifacts/src/iteration.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-learning-artifacts/src/iteration_ledger.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-neuron/src/plasticity.rs
