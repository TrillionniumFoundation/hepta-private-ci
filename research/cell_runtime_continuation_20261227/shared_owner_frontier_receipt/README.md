# Shared plasticity learning owner: validation receipt

The four source commits connect governed parameter/topology admission to the existing production learning sink. The shared constructor accepts the actual Arc-owned sink instead of opening another DurableLedger or retaining a copied verifier. It samples the native clock, checks full witnessed frontier equality and rechecks live admission after obtaining that same writer. The writer remains borrowed through proposal-registry and independent-anchor commit.

## Verification

The final standard command was `just test -p codex-hepta-learning-ledger -p codex-hepta-agentd`: **463 passed, 7 skipped**, exit 0, 100.800 seconds. The seven skipped cases are never counted as passes. Their exact prior nextest inventory and unchanged source hashes are supplied with the final raw seven-skipped report. JUnit lists the 463 executed cases only.

The first attempt failed to compile because the new agentd test imported a crate it does not depend on. The import was removed without adding a dependency or weakening equality assertions. The next complete gate passed 460 tests. Three further real shared-mutex contention cases were then added and the final complete gate passed 463 tests. All failed and successful process logs are included byte-for-byte as deterministic gzip files, including empty output streams.

Scoped `just fix` and `just fmt` exited 0. The two unrelated compaction-host autochanges were restored. Final source edits after the successful gate are the reviewed formatting and exact argument-name comments in `post-test-style.patch.gz`. Tests were not rerun after these repository-required finishing steps.

## Evidence layout

- `FINAL_RECEIPT.json` binds source commits, native process job IDs, command/environment, raw results and every artifact SHA-256.
- `attempt-*.sources.json.gz` records actual source bytes before each gate, including Git blob IDs and SHA-256 values. The matching patches preserve each tested delta.
- `formatted-source-manifest.json.gz` binds all 14 final Rust source files. Splitting four commits did not change those final bytes.
- `process-receipts.json.gz` contains durable process exits and raw-log paths/hashes.
- `standard-tests.junit.xml.gz` was copied before further builds could replace the shared target report.
- `ignored-test-provenance.json.gz` and `prior-abc-nextest-list.json.gz` identify the seven excluded cases and their actual reason.
- Full `git show --format=fuller --binary --find-renames` patches are also exported outside the worktree at the absolute paths in the receipt for independent review.

## Bounds

The real fixture tests one held learning writer, old-head rejection, exact concurrent topology retry, native-time expiry after waiting, generation fencing and cancellation. Actual ledger/witness/registry/anchor bytes are checked on refused cases.

These changes do not install a production invocation provider, switch the ordinary process descriptor to shared mode, authenticate positive parameter-update owner evidence, adopt a model, issue FinalUse authority or establish subsequent task improvement. They do not confer live usefulness or establish a global cross-owner transaction.
