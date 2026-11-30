# Memory observed-use time-window revalidation

## Scope

This independent Memory layer follows Artifact #7538 at `689777510d2f265a833d99df9f53e3a8619de1d5`. It changes the owner-produced in-process `SharedExperienceUseV1` receipt and its existing tests. It adds no remote authorization, signing key, grant issuer, database schema, dependency or model-effect permission.

The existing owner read checked grant expiry before further database awaits, then returned a receipt that discarded that expiry. A later consumer lacked the observed grant window needed to reject an expiry reached while waiting for I/O or an owner lock.

## Change and authority boundary

The opaque receipt privately retains the exact policy revision's `expires_at_unix_seconds`. All three existing construction paths use the owner-authenticated database value or the exact expiry already matched/persisted by the owner grant operation.

`expires_at_unix_seconds()` exposes that existing bound. `revalidate_time_window(now_unix_seconds)` checks the observed policy expiry and the captured Memory revision's active/verified/valid-from/valid-to window. It cannot renew or write anything.

The existing `read_shared_experience` now invokes this check with the actual local Unix-seconds clock after its final `tx.commit().await`, immediately before returning. A later consumer must obtain its current owner-backed source read and sample its actual clock after its own waits.

The time-only check cannot discover a later policy revocation or source revision. Owner-backed revalidation remains required at every use boundary. The new negative control demonstrates that after actual revocation the retained receipt's time window can still pass while the owner-backed read rejects it.

A concurrent revocation between a database snapshot and another subsystem's use is not made atomic. A future owner lease/version/commit fence is required for stronger guarantees. No mutex is held across awaits and no distributed transaction is introduced.

Grant-writing commit/retry semantics are unchanged: no post-commit error is added to pretend that an already committed grant was undone.

## Actual validation

Command:

```text
just test -p codex-hepta-memory --lib shared_experience --locked --offline
```

Actual nextest output:

```text
    Starting 5 tests across 1 binary (285 tests skipped)
     Summary [   5.228s] 5 tests run: 5 passed, 285 skipped
```

The subprocess exit code is 0. The command took 162.068 seconds including dependency compilation; this is not a latency benchmark. Both scoped source files and the recorded published Ledger context remained byte-identical during the test.

Three original tests retain purpose/workspace isolation, source revision and withdrawal, durable policy reconstruction and final-revision revocation behavior. Two new real-component controls cover:

1. A real SQLite owner grant with a four-second expiry; exact receipt retention; rejection at the expiry endpoint; a real sleep past expiry; unchanged policy rows and receipt; then owner close/reopen and refusal to revalidate the expired receipt.
2. A Memory validity end earlier than the grant expiry, followed by actual owner revocation that remains rejected even though the old receipt's time-only check still succeeds.

Observations and grants are explicit qualification fixtures, not external user permissions or useful-learning evidence.

Scoped `just fix -p codex-hepta-memory --locked --offline` exited 0 with no source or collateral Memory Rust changes. Canonical `just fmt` exited 0 in an exact two-source/configuration projection and made only formatting changes. Tested and final hashes are separately recorded; tests were not rerun after formatting.

The production file has 430 lines. The existing test file grows to 512 lines, 12 over the soft 500-line guide, to reuse its private real-store fixtures and keep linked expiry/revocation controls together. No new API or dependency was introduced merely to split the test helper.

## Evidence and open boundaries

Eight evidence files preserve command records, exact canonical/tested/final source identities, the final patch and lossless compressed logs/tested sources with independent byte counts and SHA-256 digests.

This layer closes an elapsed-time check gap. Cross-owner bridge qualification, caller deployment, instantaneous cross-store revocation, independent external-user evaluation, FinalUse and chain settlement remain separate work.
