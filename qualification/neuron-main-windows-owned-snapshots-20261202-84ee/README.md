# Main Neuron journal snapshot fixtures on Windows

This candidate is based on `5cc8d01c1dd5f5db0b0672222de42b30f725a972`.
It ports the existing fixture correction from
`66fc246b774c2caf1c120c1f5757eb42b1274b32` to the three runtime tests already
present on main. Only `journal_tests.rs` and `runtime_tests.rs` change; the
production runtime, journal locking, witness implementation, and public API are
unchanged.

## Observed failure and source identity

Windows job [143268980410](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46821666329/job/143268980410),
from candidate `f0246998e485ee9afb89f0e5c3c580901e7dca96`, reports these
three failures at `runtime_tests.rs:27`:

- `witness_preflight_drift_never_invokes_model_or_writes_journal`
- `witness_preflight_unavailable_never_invokes_model_or_writes_journal`
- `witness_preflight_partial_cold_chain_never_reexecutes_an_acknowledged_tick`

Each fails while the fixture opens a second reader for an exclusively locked
file, with Windows error 33. The log records 81 tests passing in one test shard
and 60 passing with these three failures in the other. Both affected test files
in that failed candidate are exactly the same Git blobs as this main baseline;
`original-failure-provenance.json` records the comparison. The complete original
419,934-byte job log is preserved as gzip, with decompressed SHA-256
`6aa2fd1f0d044532d09654383c5e9a749b07c1889bb538226aad025d7c50fec5`.

## Fixture correction

A helper in the existing test module reads through the journal's actual owning
handle. It uses the existing byte snapshot helper, which saves and restores the
append cursor. Runtime tests use this access while retaining journal ownership.
For the durable witness in the cold recovery test, the baseline snapshot is
read before reopening its owner; the final byte comparison follows owner drop.

All original assertions remain, including unchanged journal bytes, unchanged
witness bytes, model invocation counts, expected witness errors, current anchor,
and successful recovery of the real chain. The patch adds no test exclusions,
platform conditions, timeout changes, lock changes, or production accessors.

## Native validation

The isolated native environment is Linux x86-64 with Rust/Cargo 1.96.0, queried
from `codex-rs`. The original `just test` entry point selects the original local
nextest profile. Its default 60-second test watchdog and one retry remain
unchanged. Four test threads limit concurrent disk activity.

| Gate | Result | Process wall time |
| --- | --- | --- |
| Original three witness preflight tests | 3 passed; 144 filtered out | 20.712 s, including compilation |
| Complete original Neuron package | 147 passed; 0 skipped | 14.468 s |
| Scoped `just fix` | exit 0 | 14.276 s |
| Required `just fmt` | exit 0 | 2.717 s |
| `git diff --check` | exit 0 | 0.587 s |

The focused nextest execution itself took 1.710 seconds; full package execution
took 13.189 seconds. The full package includes the durability and lock-ownership
checks. All 105 recorded source/configuration input hashes were identical before
and after both test commands and after fix/fmt. No tests were rerun after
fix/fmt.

Reproduction, from `codex-rs`:

```sh
just test -p codex-hepta-neuron --test-threads 4 -E 'test(witness_preflight_)'
just test -p codex-hepta-neuron --test-threads 4
just fix -p codex-hepta-neuron
just fmt
```

These local results are Linux results. The new main candidate's Windows CI and
the repository's required aggregate checks remain separate gates. The source
correction was ported without the stacked Neuron V2 changes; this qualification
does not authorize a new runtime or learning capability.

`SHA256SUMS` covers every artifact in this directory except itself. Raw logs and
patches are compressed without modifying their decompressed bytes. The artifact
manifest records original and stored hashes; source and command records bind the
native results to the exact candidate inputs.
