# Signed Replay relations in fixed terminal training

## Result

This stage makes the original production Decision usable by the existing terminal learner without rewriting its signed support commitment. It calls the relation verifier from the preceding PR, retains the complete original signed relation set in the candidate, and binds its digest together with the exact Replay use into the artifact lineage.

Training, publication, loading, and prediction revalidate the current source and the original ledger evidence. A changed or expired relation rejects current use. If publication was already acknowledged before a reply was lost, the existing read-only artifact-owner query returns that historical ACK inside an error; it does not issue a usable model handle or publish an unknown operation.

The old direct-support training path preserves its original equality requirement. This stage preserves its fixed-time library calling convention. The actual native owner and its fresh millisecond clock are the following stage.

## Independent validation

The exact canonical parent is `200d239bbf91900ac43900d0394de6c1fc1a15aa` (Ledger historical receipts, stacked on the signed relation helper and the durable artifact bridge).

The complete repository Cargo workspace, with its original lockfile and actual Memory, LedgerWriter and artifact-owner crates, ran:

```text
just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline
just fix -p codex-hepta-agentd --locked --offline
just fmt --base 200d239bbf91900ac43900d0394de6c1fc1a15aa
git diff --check
```

The integration target ran **7 tests: 7 passed, 0 skipped**. Six exercise the independently signed relation verifier. The additional real-owner test verifies that distinct original Decision and Replay commitments can train and publish; another valid relation-signature set cannot inherit the old lineage; invalid candidate lineage is rejected; signature expiry closes the loaded cache; old times do not reopen that cache; a retry preserves an already acknowledged publication after relation expiry; and an unknown operation is not published.

All four stage source files stayed byte-identical during the test, scoped Clippy, and final formatter. The formatter and diff check passed. Clippy proposed only two pre-existing unrelated cleanups in `cell_split_owner_tests.rs` and `cognitive_context.rs`; the complete proposal is retained in `bound-stage-fix.patch`, and those two files were restored to their exact tested checkpoint bytes. No new test was ignored, and tests were not rerun after fix/fmt.

An earlier preparation attempt stopped before invoking Rust because depth-one Git metadata prevented a fast-forward between the two canonical stacked commits. Materializing the exact parent at depth two resolved the checkout relationship. It did not change the source or weaken an authorization check.

The attached raw logs, result JSON and source identity manifest retain the exact commands, working directory, environment, source hashes, process exit codes and log digests. The shared Linux host used Rust 1.96.0, Cargo 1.96.0, just 1.58.0 and nextest 0.9.103, with two build jobs and a 20 GiB job memory limit. These runs demonstrate functionality, not a latency SLO.

## Scope

This is a real component integration using temporary SQLite Memory, durable ledger/witness files, the actual artifact owner, and explicitly synthetic qualification keys and observations. It is the existing bounded constant-state terminal-value learner. It does not demonstrate an external user's consent, a live independent Observer, a complete external-agent trajectory, text SFT, frozen cross-user improvement, selection, effect FinalUse, or useful-work rewards.

The signed source relation proves who attested the relation; it does not prove its empirical truth. Candidate source-use identity still includes the original consumer/workspace. This stage does not relax that equality to permit cross-owner transfer. All predictions remain DENY_ALL.
