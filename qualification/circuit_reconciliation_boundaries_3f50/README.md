# Circuit lease boundary and competing reconciliation

## Scope and source

This is an incremental change on
`fix/circuit-claimed-reconciliation-20261202-17dd` at
`b71282e5332e9183c1b87fdaca81d53bf057d581`. It preserves the existing public
`claim_circuit_reconciliation_v2` method and `CircuitReconciliationV2` type.
That parent already implements claimed-work recovery without redispatch and
already has native verification in `qualification/circuit_claim_recovery_17dd`.
This change does not count that earlier repair as new work.

The parent predates several main/integration Circuit repairs. This branch is
stacked on the existing candidate for review; it must not replace main's tree.
The newer shared-head and recovered integration snapshots
`5051a3716bc002dd69b56b759c588c859af1b84d` and
`768ab40a8d7df4b41b54ac8a8c17731006d51171` also retain the uncapped expiry.

## Observed defect and change

Both initial activation claiming and claimed-activation reconciliation persist
`now_ms + lease_duration_ms` as the run lease, even if the immutable Fleet lease
expires earlier. For example, a request at 108 for 1,000 ms can return a run
lease through 1,108 while its Fleet authority ends at 120. Completion already
revalidates Fleet authority; this discrepancy is a reported lease/resource-time
boundary inconsistency, not a demonstrated authorization bypass.

Both entry points now grant at most
`min(requested_expiry, run.fleet_lease.expires_at_ms)`. A matching live recovery
fence remains read-only and does not extend the current lease. Invalid or expired
Fleet references still fail. This change does not alter activation identity,
input, original claim time, generation fencing, or the rule that unknown work
remains claimed and requires its original owner's readback.

This does not migrate previously persisted live leases. Such old rows can still
report their earlier expiry, while Fleet validation continues to limit valid
operations. The ceiling applies when either API grants a new lease.

## Regression controls

The new tests use real SQLite stores through the existing public API:

- The initial and recovery paths both hit the Fleet ceiling. Readback succeeds
  at the final valid millisecond, does not renew, and refuses at expiry without
  changing the persisted run or activation.
- Two independently opened stores, each with its own connection pool, compete
  for the same expired claimed activation with the same successor generation
  and different fencing tokens. Exactly one succeeds; the other receives
  `StaleFence`. Both read the same unchanged original activation and winning
  run. Neither sees ready work for redispatch. The loser cannot complete; the
  winner completes the retained result and creates exactly the next activation.

The complete run and activation objects are compared around the race, including
their counters and timestamps. No database rows are fabricated or manually
altered to create this race.

The two-writer test exercises one actual concurrent schedule, not every possible
schedule or a process-crash simulation. The invariant relies on the existing
`BEGIN IMMEDIATE` transaction acquiring the single-database writer lock before
reading and changing the lease. The second writer observes the first writer's
committed live fence and refuses a different token.

## Native qualification

The actual Linux native results, using Rust 1.96.0 and the repository's `just`
wrapper, are:

| Stage | Observed result | Runner-recorded seconds |
| --- | --- | ---: |
| First compile attempt | 600-second compilation deadline; no tests executed | 641.114 |
| Parent production plus new controls | 2 tests: 1 passed, 1 failed as expected | 447.184 |
| Changed production, complete Automation package | **124 passed, 0 skipped** | 210.050 |
| Required format and diff check | exit 0; diff check exit 0 | 0.415 |

The complete passing command was:

```text
just test -p codex-hepta-automation --offline --test-threads 2
Summary [130.527s] 124 tests run: 124 passed, 0 skipped
```

The negative control failed on the initial-claim branch: the parent persisted
1,102 while the Fleet expiry was 120. The local Nextest profile retried that
failure once and retained the same counterexample. That assertion stops the
combined boundary test, so the recovery branch is not claimed as a separately
executed negative control. The competing-connection control already passed on
the parent. With the repair, both lease paths and the race pass in the full
package. This adds regression coverage of the existing transaction semantics;
it does not claim a new concurrency algorithm.

The first attempt's copied prior target contained final executables but no
`.fingerprint`, `deps`, or `build` directories. It was not a reusable Cargo
build cache. After confirming the timeout and inspecting that cause, one bounded
continuation reused the new independent target's actual intermediate artifacts.
It kept the same code, flags, package and controls. The original timeout, compiler
output and manifest are preserved under `first_compile_timeout/` in the archive.
There was no unbounded retry or expanded workspace build.

Each test command was limited to 600 seconds, with two Cargo workers, one CPU
of quota, a 4 GiB memory limit, no incremental compilation and no debug symbols.
Runner-recorded time includes the command and its following input-manifest
verification; it is not a training-performance benchmark. The 10,480 actual
source inputs were unchanged across each test command. No source gate,
assertion or test was removed for a pass.

`native_runner.py test` produced the original test records. After the full
package passed, `native_finish.py` ran `just fmt --base b71282e...` and the diff
check. Both production files remain byte-identical to the tested versions.
Formatting changed only test-module ordering and line wrapping in the two test
files; `format-only.patch.gz` and `SOURCE_IDENTITY.json` record the exact mapping.
Tests were not rerun after formatting, as required by AGENTS.md.

Clippy is **NOT_RUN**. AGENTS.md requires `just fix` for a large change; this
narrow expiry repair does not trigger that condition. The full native package,
two independent source reviews, required formatting and exact source readback
cover this repair's concrete risks without another cold Clippy build.

`VALIDATION.json` contains the complete receipts and job identities. The native
archive retains full original outputs, the three full source manifests, the
input packet, actual runners and final source. Its original 1,585,524-byte gzip
transfer was SHA-256 checked locally, then the identical uncompressed tar byte
stream was compressed with xz. No member or original byte was discarded.

The complete 837,580-byte `NATIVE_EVIDENCE.tar.xz` is one ordinary Git blob. Its
exact path is added to `.github/blob-size-allowlist.txt`, using the repository's
existing mechanism for intentional checked-in assets. The 512,000-byte default
limit and checker are unchanged. The original checker is run against this
branch, with that precise allowlist; the archive is not split or replaced by an
LFS pointer. Inspect its digest from this directory with:

```sh
sha256sum NATIVE_EVIDENCE.tar.xz
```

The resulting SHA-256 must be
`31b771893f9254d391998edcd8344ce620b5a37d5731dd7793c33d6f1df00818`.
The independently checked original gzip transfer hash is
`5349d18ed0e605b50aa314f16a6bba886033c6a0251ca0ff57d4a77fc0d350f1`.

## Claim boundary

This is lifecycle verification for one Automation database, with independent
connections to that database. It is not a distributed database consensus proof,
disk-clone/rollback defense, caller enrollment proof, external receipt store,
cross-user training result, learned Circuit benchmark, or useful-work reward
qualification. Real model/effect operations still need the original owner to
retain their results durably; absence or ambiguity never authorizes replay.
