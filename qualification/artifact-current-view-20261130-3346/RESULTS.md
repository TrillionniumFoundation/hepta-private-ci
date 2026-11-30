# Artifact CURRENT view at-use revalidation

## Scope and result

This is an independently reviewable Artifact layer on canonical parent `a0b3b0999c669b7dbd745cba918e9e6765431b23` (#7526), whose native source parent is `f01e71275f83d212a88b37a416850e1d41435db0` (#7519). It does not publish the cross-owner bridge.

The existing opaque CURRENT view retained a registry and trust/witness digests but discarded the authenticated signed head. A trusted caller performing file reads or model decoding could therefore retain an opaque view without a narrow owner-backed way to recheck the original head's expiry and current signer window at the eventual read-only use boundary.

The layer retains that signed head privately and adds `LearningArtifactOwnerService::revalidate_current_registry_view(&view, now)`. The method accepts no caller-selected trust, key, registry, or recovery state. Its live sole owner supplies those values. The owner-local registry comparison uses the last record and record count rather than cloning the complete snapshot.

## Exact boundary

- The signed head is private. Production constructors still require the original authenticated head verification or the existing owner CURRENT reader. No public constructor or raw-head admission was added.
- The service rejects a pending publication recovery fence, time older than its last observed writer time, a different storage binding, or a different in-memory registry head/count.
- The owner host pins its immutable trust digest and withdrawal scope, selects its own head signer, and checks original signing-key identity, authority epoch, issue time, current credential expiry, scheduled revocation, and original head expiry.
- This is read-only. It does not append, acknowledge, repair, renew a signature, advance a sequence, install a trust configuration, or acquire a new writer.
- The existing service shared borrow prevents mutation through that service during the check. The trusted host must sample its actual clock after waits and expensive I/O, and place the check immediately before a bounded read-only consumer. The integer parameter is not proof of a fresh clock.
- No distributed transaction, Memory lease, or cross-database revocation fence is introduced. Instantaneous Memory revocation between its owner-backed read and another owner's use remains an explicit open boundary. The later bridge must still perform its current source and dataset-withdrawal checks.
- A current-registry check is not model utility, independent-user adoption, FinalUse authority, or chain settlement.

## Files

Four production files retain the signed head and implement the two owner checks: `pinned.rs`, `owner_host.rs`, `owner_current_reader.rs`, and `owner_service.rs`. Three test-related files add the real-owner regression module and adapt the existing selection fixture.

The existing selection fixture previously constructed the opaque view directly. Its three original tests now write an actual registry snapshot and use their existing test owner key and the public verifier to obtain the view. This is fixture repair required by the retained proof field, with no weakened production constructor.

The existing `owner_host.rs`, `owner_service.rs`, `owner_service_tests.rs`, and `selection.rs` already exceed the preferred small-module size. This change keeps their small owning-boundary edits together; the new 248-line regression module is separate. No dependency or lockfile changes were needed.

## Validation and retained failures

1. The first launcher failed before Python ran with `[Errno 7] Argument list too long`, exit 127. No source was applied. Its acknowledgement and exact output are retained.
2. The first actual full-library compilation failed because the old selection test helper supplied four constructor arguments after the opaque view gained its retained proof. No tests executed in that attempt. The complete source identities, result, and log are retained.
3. After adapting only that fixture, the actual command was:

```text
just test -p codex-hepta-learning-artifacts --lib --locked --offline
```

The terminal's authoritative exit code is 0. Nextest reported **126 tests run: 126 passed, 1 existing skipped**. Total command time was 3.174 seconds; the test execution summary itself was 0.776 seconds. All seven scoped source hashes, plus the two published Ledger revalidation source hashes in the execution context, were unchanged throughout the gate. This is a correctness run, not a latency or training-speed benchmark.

The three new regressions use actual file-backed owners, publication/reopen paths and Ed25519 test signatures:

- Original head expiry, exact endpoint behavior, and scheduled current signer revocation.
- Independently constructed valid owner configurations with changed storage binding, trust, signing key, or authority epoch; old-view rejection and new-owner positive controls.
- An actual next publication, rejection of the old registry view, then a real durable PREPARED operation and reopen/recovery-fence rejection.

Each read-only query is checked against unchanged owner-store bytes and status. These deterministic time values qualify the API's checks; they are not a claim that the API itself acquires a host clock.

The existing full suite also exercises owner locks, process-kill/reopen behavior, immutable payload pinning, and historical ACK behavior.

`just fix -p codex-hepta-learning-artifacts --locked --offline` exited 0, changed none of the seven source files, and changed no other Artifact Rust file. The canonical `just fmt` then exited 0 in an isolated projection of exactly the seven changed sources and their original formatter/configuration. It made formatting-only changes in four files. Tests were not rerun after fix/format; tested and final hashes are both explicit in the records, and all seven tested pre-format sources are retained losslessly.

## Evidence

`FINAL_SOURCE_IDENTITY.json` maps canonical preimages, tested bytes, and final bytes to SHA-256 and Git blob identities. `test-start.json`, `test-result.json`, `fix-result.json`, and `fmt-result.json` record the actual commands and boundaries. `RAW_LOGS.json` contains lossless gzip/base64 members with independent raw byte counts and SHA-256 digests for all failures, successful logs, formatter inputs, and tested source bytes. `implementation.patch` is the exact final source diff.

The execution checkout remains the isolated hydrated `a5a844ec892cd5ca46e3164feeb5a3e09f4c442e` projection, whose native production sources match #7519, with #7526's exact two Ledger files overlaid. The Artifact package was selected; unfinished Agentd cross-owner drafts were not selected or qualified by this run.
