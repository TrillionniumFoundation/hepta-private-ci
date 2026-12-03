# Memory recovered-generation publication fence

## Source and problem

The reviewed local baseline `f9badfbb39878ba16c9364b96363da2fe2774092` was not present on GitHub. Source anchor `2a6bbca9876835fe395aef4f51b480aebf2a023e` now publishes its **exact codex-rs subtree**, `a6c784cfdd851096a1eba355be5000b3906dbd97`, on public ActionOnly commit `490a882379046996601a99d3c3b807f75becd921`, while preserving that public base's qualification records. This mapping is source equality, not a claim that the original local commit ID was uploaded.

A verifier call immediately before pointer publication cannot serialize revocation that occurs after the call. Error reconciliation also previously lost the exclusive recovery-root guard when the candidate future returned early. These are separate ordering boundaries.

## Change

- Add explicit `CognitiveStore::open_with_recovery_guarded`, requiring an existing `FinalUseAuthority` and an external signed-grant provider. Derive the grant binding from the actual fresh candidate, exact cut, private root, owner and lease fence; do not accept a caller-provided replacement digest.
- Prepare and fsync the temporary pointer, then enter the existing single-use effect fence. Keep final lease verification, actual pointer rename and directory fsync inside the effect. Missing, revoked, replayed or wrong-binding grants fail without falling back to verifier-only recovery.
- Keep an outer `Arc<CognitiveStoreOpenGuard>` alive through both success and error reconciliation. Preserve the potentially active candidate after an uncertain post-rename failure; do not refund a consumed nonce.
- Expose an explicit Agentd guarded entry through its existing grant-provider interface. Existing compatibility entry points retain documented verifier-only semantics.
- Correct the migration fixture to exactly 1..16 and check real migration-16 foreign-key enforcement. Strengthen the existing final-verification timing control against the actual materialized candidate.

The changes are separable: migration/final-check tests; Memory effect publication; root-lock lifecycle; thin Agentd adapter. The parent source anchor is a prerequisite, not an upstream merge or a deployment.

## Actual native qualification

On Linux x86-64, job `1a239995e78-e37d-21b9` ran the actual repository command:

```text
just test -p codex-hepta-memory --offline --test-threads 2
```

303 tests executed and passed; 7 existing tests skipped. Command wall time was 182.329 seconds, including 40.35 seconds of build and 140.351 seconds of tests. `just fix -p codex-hepta-memory --offline` and final `just fmt` exited 0. The full source inventory was identical before tests, after tests and after finalization. Cargo build jobs were limited to two; this is not an OS CPU quota. The job had a 600-second cap. No whole-workspace tests, model training or provider invocation ran.

Six new Memory tests exercise actual rename, same-owner concurrent revocation, wrong/revoked binding, nonce reuse, post-rename fsync uncertainty and another thread attempting the actual recovery-root OS lock during reconciliation. Fixed signing keys exist only in qualification fixtures. The Agentd adapter is included in the frozen source but **this Memory command does not compile or test Agentd**.

`NATIVE_RECEIPT.json` is the unchanged original receipt. `SOURCE_EQUALITY.json` verifies all 201 files in Memory, cognitive-store, contracts, paths and types against the actual test inventory; it is not a whole-workspace qualification.

## Immutable evidence caveat and recovery

The repository's changed-file formatter also visits untracked `.rs` files. Its default edition for archived files without Cargo metadata is 2021. It subsequently reformatted nine of the thirteen `.rs` copies stored by the runner under `tested/`; the real package source and test/final inventories stayed identical. The original archive is preserved, and those names alone must not be used as proof of tested bytes.

`native_v5_exact_source.tar.gz` recovers the actual thirteen source files as `.rs.txt`, read-only, each verified against its original pre-test SHA256. `EXACT_SOURCE_RECOVERY.json` records both the altered archival-copy hashes and recovered exact hashes. No tests were rerun to repair the evidence, and no old result was overwritten.

`native_evidence_v5.tar.gz` contains the original runner, packet, logs, source inventory, and source copies. Its `EXPORT_MANIFEST.json` references content-identical inventory files to avoid duplicates. `PREVIOUS_FINAL_SOURCE.json.gz` supplies the omitted `before_source.json.gz` (also the original v4 final inventory). The two omitted post-test/final inventories are byte-identical to the included `test_source.json.gz`.

## Trust and deployment boundary

The fence orders effects against revocations committed through the same FinalUse owner. Its persistent OS lock rejects another owner opening the same state directory; copied state in a different directory is a different owner. The host must supply the real verifier/issuer, unique protected owner root, fresh revocation feed, and the mapping from a revoked parent lease to FinalUse grants or epochs. Independent external verifier state is not locked by this API. Admission checks expiry; it cannot freeze time while filesystem work completes. Error and unwind release the active-effect guard; arbitrary cancellation/crash windows are not all covered by these six tests.

This closes the tested local publication and cleanup ordering paths. It does not establish production training consent, independent useful work, reward eligibility or main-branch deployment.
