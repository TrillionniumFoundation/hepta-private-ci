# Prepare the expiry fixture before starting its real lease

## Observed failure and change

The original macOS ARM job for #7546 reached the successful-intent control after
the fixture's one-second lease had already expired. Its final Memory result was
100 passed and one failed, with `Lease(StaleFence("local lease has expired"))`.
The complete decoded job log, including earlier retries and unrelated output,
is retained in the raw archive.

The original setup computed `floor(now) + 1` before preparing the remaining
store/executor state, which can leave substantially less than one second.
This test-only change prepares both SQLite stores and the checkpoint first,
then gives lease/executor/intent setup five seconds rounded up to a whole Unix
second. A setup that exceeds that declared lease still fails the original
successful-intent assertion.

The fixture then waits until the persisted wall-clock expiry. Its monotonic
timeout is derived from the actual remaining time plus a three-second scheduling
allowance. It polls the real wall clock every 25 ms. No production clock hook,
lease lifetime, authority check, or executor behavior changes.

The original wrong-store rejection, real expiry assertion, RolledBack state,
exact terminal replay, stale executor/witness rejection, rejected post-expiry
admission, and generation-two acquisition assertions remain.

## Actual verification and limits

| Observation | Result |
| --- | --- |
| Original macOS ARM CI | 100 passed, one failed |
| Candidate complete Memory extension library on Linux | 101 passed, zero skipped |
| Original test command wrapper | exit zero; 188.754 seconds including build |
| Candidate test phase | 5.751 seconds |
| Scoped `just fix` | exit zero; tested source unchanged |
| Explicit `just fmt --base 7e1bba0` | exit zero; only the new `let now` method chain was collapsed onto one line |
| Source monitor | all 12 inputs unchanged during tests; the other 11 remained unchanged after formatting |

No test was rerun after final fix/format. The final source was fetched from the
native host and from the remote source commit and matched by complete byte hash.
The timing observations above are fixture execution costs, not training speed
measurements. A successful Linux gate does not replace the original macOS CI
requirement for the final published source.

The native test used an isolated source snapshot equivalent to the unpublished
intermediate Control tree `82719caa0afd448e72dca3f316628cf54fd425fd`.
That snapshot still had the intermediate Unix-only Control helper module
declaration. The final stacked parent #7584 restores the portable module
declaration previously exercised in native Control v1. The Memory parent source
is identical in both contexts. This record does not claim a complete test of the
final combined parent or a Windows build from the Linux-only snapshot.

## Evidence

- [Original failing macOS ARM job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46356157903/job/141641664450)
- Original CI head: `2893d8ddb6c34a3a279df7338b0181173ddc970a`.
- Source-only commit: `d54f474bff63e6c83adfe0720fb2cd143de220a3`.
- Source tree: `f9d09f6f765bb2cf104587824474998e9746f2e0`.
- Sole parent: `785ba446e04cabdaf42afe51bf0005714bc9351c` (#7584).
- Scope: one test file, 34 additions and 22 deletions.

`NATIVE_RESULTS.json` retains the actual command metadata and full source
monitors. `SOURCE_MANIFEST.json` separates original, tested, formatted, and
published identities. `RAW_EVIDENCE_INDEX.json` identifies every full raw
archive member, including the 1,104,697-byte decoded original CI log.
The packer checks the supplied pieces, rejoins them exactly, and reopens the
archive to compare every member byte. No raw log wording or test expectation
was rewritten to obtain a passing result.

## Restoring the original evidence file

The complete `raw-evidence.tar.xz` is retained byte for byte in Git commit
`026777d3aad11328f6f952fdfa2b46a72806befa`. The current checkout stores
`retained_file.json`, which pins its original path, mode, Git blob, byte length
and SHA-256. Original README bytes remain the prefix above this addendum;
historical metadata and its original success and failure observations are
unchanged. Historical README hashes refer to that original prefix.

From the repository root, restore the original path with:

```sh
python3 scripts/restore_retained_file.py \
  --pin qualification/memory-real-expiry-fixture-20261130/retained_file.json \
  --output qualification/memory-real-expiry-fixture-20261130/raw-evidence.tar.xz
```

This command reads only local inputs and validates the complete file before
creating the output exclusively. It does not extract or execute the archive.
For a shallow checkout or source ZIP without the pinned objects, append either
`--source-repository /path/to/complete/local/repository` or
`--artifact-file /path/to/the/original/raw-evidence.tar.xz` to the command. Missing
objects cause an explicit refusal; no network fetch is attempted. Existing
corrupt local files are refused instead of falling back to another source, and
an existing output is never overwritten. A restored historical archive does
not establish qualification for a later source revision.
