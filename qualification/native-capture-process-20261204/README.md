# Native capture process qualification — 2026-12-04

This file preserves the earlier stage failures and successes. The final combined
source identities, actual Decision/incarnation qualifications, dense loader checks,
and complete evidence archive are recorded in [FINAL_QUALIFICATION.md](FINAL_QUALIFICATION.md).

This qualification launches the actual Agentd and Worker executables with a
Responses-protocol fixture provider and explicitly generated fixture authorities.
It establishes a reachable, opt-in terminal capture path. It does not establish
real-user authorization, production deployment, dense teacher supervision,
Cell training, measured model improvement, or proof of useful work.

## Source identity

- Base: `494689d10dde0883f9140b9ed6c42f1c97833fac` (Hepta main).
- Tested stage 5: `5877fa1`.
- Exact tested Git tree: `e650077080dd8bf19a489bb395c1c520261fdb49`.
- Earlier failing stage: `6bb93eb`, tree
  `9a8040edd55af5f6f0871923bb7bbea80832b8d5`.
- The final formatting commit and its identity are recorded separately; tests
  are not represented as having executed a later source revision.

The source was reconstructed from the full base tree on the native Linux host;
its Git index was checked against base tree
`33e293f02f9cceb339ffeb8aea77832d1cd924f5` before applying source deltas. The
native compiler was Rust 1.96.0. Builds used an independent target directory,
`CARGO_BUILD_JOBS=2`, disabled incremental and dev debug information, a 100%
CPU quota, and a 4 GiB memory limit. There was one capture build job at a time.
No long-duration learning experiment was started.

## Executed checks

The repository's `just test` recipe was used throughout. Its local nextest
profile retries failures; repeated failures are not counted as distinct cases.

| Check | Observed result |
| --- | --- |
| Initial owner/preflight/read-only Memory lib selection | 12 passed: nine native capture checks and three existing-read-only Memory checks; unrelated tests filtered |
| Stage 5 native capture lib selection | 10 passed in 17.451 s, including the new Replay expiry during writer-lock wait regression |
| Stage 5 actual Agentd + Worker process test | Passed in 8.202 s |
| Stage 5 first local-driver compatibility selection | Failed before entering capture logic: this independent target lacked the required `codex` binary |
| Stage 5 compatibility rerun after building the correct source's `codex` executable | 2 passed in 10.496 s (5.597 s / 4.898 s); separate `codex-cli` feature graph build took 20m43s |

Stage 5 command:

```sh
cargo build -p codex-hepta-infer-worker-host --bin hepta-infer-worker --offline
just test -p codex-hepta-agentd --lib -E 'test(native_capture)' --offline
just test -p codex-hepta-agentd \
  --test native_terminal_capture_process \
  --test native_terminal_capture_durable_driver \
  --test native_terminal_capture_durable_history --offline
```

The complete stage 5 job exited 100 because the two compatibility tests could
not find `target/debug/codex`. The actual process test and all ten selected lib
checks passed. This is not a claim that the whole three-binary selection passed.
The separate build of the correct source's `codex-cli --bin codex` succeeded,
and only the two affected cases were rerun: both passed. That job exited 0
without timing out. The initial missing-binary failure is retained above.

## Actual-process assertions

The process test `native_terminal_capture_process.rs` verifies:

- The ordinary unselected Worker dispatches once, reports its original output
  shape, and produces no capture field.
- A preflight beyond the frozen trust lifetime, a modified original Generator
  signature, and an ungranted Replay policy cause zero provider requests.
  Signature/source refusals also cause zero Observer submissions.
- A lawful capture dispatches exactly one provider request, receives one
  independent Observer signature, and obtains a witnessed Outcome. Reopening
  its original journal with the Observer stopped reads the same event and
  attempt identity without another provider request.
- A fixture proxy drops exactly one reply after the actual sole owner committed.
  The Worker retains its original signed intent. Reopening reads its historical
  receipt: exactly one Commit, one provider request, no fresh Prepare/Observer
  submission, and byte-equivalent durable capture records.
- Two genuine concurrent Worker processes use distinct fixture effect issuers,
  signing keys, signer identities, and nonce-owner directories, while sharing
  the learning owner. The first Observer response waits until both original
  Prepare frames have arrived. Both runs append exactly once with distinct
  event and predecessor identities. They do not split one signer's nonce state
  into multiple directories.
- Revoking the real Memory Replay grant while the Observer waits preserves the
  observed physical success and signed intent but appends no Outcome. A new
  preflight after withdrawal makes zero provider requests. Already witnessed
  history remains a historical fact after withdrawal.
- After owner shutdown, the original ledger and independent witness read back
  exactly 11 rows: seven pre-provisioned Decisions and four Outcomes. The
  censored usefulness value remains `None`; provider completion is not promoted
  to a useful-work label. The independent fixture Observer was called five times.

The Replay expiry regression holds the real writer lock until an already read
source receipt expires. Its exact expected refusal is `shared use time window
ended`, and it verifies zero new ledger rows. This distinguishes the protected
writer-wait interval from an unrelated early Memory failure.

## Retained failure and logs

The first actual-binary attempt exposed a real Fleet path mismatch: per-agent
run roots and Fleet's compact control-socket directory are different. The
initial capture configuration was rejected before provider dispatch. The fix
uses one shared pure path function deriving `.cap` from the exact compact
control-socket path at both executable endpoints. No socket scanning or fallback
was added. The complete original failure remains archived.

| File | Uncompressed bytes / SHA-256 | Gzip bytes / SHA-256 |
| --- | --- | --- |
| `initial-two-binaries.stderr.log.gz` | 110735 / `f6e6ea96f6f39d52ba4884eba244534427a423e544f2eeae2ce31b8e31774a53` | 13078 / `827bf8622d2d0337c6e403614af7be7dd5d76fce9c5f043af0e4e0b372f1df31` |
| `stage5-binaries-and-expiry.stderr.log.gz` | 161063 / `51f09080881ba74c313ba045b0f19f4d28db98eea2bddc2416fe2f84abcce98d` | 18630 / `e31d26eaed7d2ac1505b343627f3eeca0b5089e4af0da1086fefea6cf44e94db` |
| `stage5-local-compatibility.stderr.log.gz` | 119654 / `aff5e1c25188ff22bb7085f45347b6dde3c0f95aa218dbb531b51b1dc56b1c68` | 15028 / `630577ad662b3a05ffe2b222602f034af4b6292ace81b7acb95cdbffa7e4e784` |

## Later audit finding: immutable run / incarnation binding

After this stage passed, review found that its preflight compared run ID,
context, envelope, revision and generation but did not compare the original
Decision snapshot commitment with the actual owner-retained RunSnapshot.
Releasing and recreating a run could also reproduce the exported facts while
changing the owner instance. This stage therefore is not a closed capture
safety qualification. A subsequent source slice adds the actual immutable
snapshot plus a private owner-local Arc incarnation pin, retains process run
locks through append, and adds wrong-snapshot and exact release/recreate
controls. Final publication is deferred until that combined source passes.

## Remaining scope

The initial capture-only IPC supports preflight, terminal preparation/commit,
and exact historical Outcome readback. It requires pre-provisioned witnessed
Decisions, so it does not yet admit an indefinitely growing stream of new runs.
A separate `AdmitDecision`/`HistoricalDecision` slice is required to pass through
existing legitimate Generator evidence to the same sole writer, bound to the
actual live run snapshot. This limitation is not hidden by the fixture's seven
pre-seeded Decisions.

This profile freezes startup trust and requires a currently permitted bootstrap.
Worker restart against the live owner is qualified; cold Agentd restart after
trust or Replay withdrawal is not claimed. A future readonly recovery owner
must be qualified separately. Observer waiting is serialized per learning
owner, and the existing independent FinalUse owner may independently limit
Worker process concurrency. See `OPERATIONS.md` for the explicit boundaries.
