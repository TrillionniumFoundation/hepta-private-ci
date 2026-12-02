# Actual Windows qualification for the Neuron owner-handle fixture fix

This evidence-only stage records the real Windows package result for
[#7952](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7952).
It changes no production source, fixture, lock, assertion, platform condition,
timeout or workflow. The separate main fixture port is
[#7964](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7964);
this record does not replace that PR's own CI.

## Source and result

| Identity or measurement | Recorded value |
| --- | --- |
| #7952 source head | `66fc246b774c2caf1c120c1f5757eb42b1274b32` |
| CI checkout merge commit | `840b4cef9345fbd3d403098b4a6e59abd51368f8` |
| Both complete Git trees | `185012ef047ec2f9d2c59f3ac6ee4102d3501bd5` |
| Workflow / Windows shard 3 job | `46825284448` / `143293088545` |
| Bazel target | `//codex-rs/hepta-neuron:hepta-neuron-unit-tests` |
| Actual Windows Rust cases | **163 passed / 163 unique; 0 failed, 0 ignored** |
| Original failing cases found in the passing Windows log | **11 of 11** |
| Recorded Linux package at the same source | 166 passed |
| Bazel target elapsed time from the GitHub log | 91.4 s |

The native Windows log contains disjoint groups of 81 and 82 cases. Their
82/81 filtered counts describe the other group, not skipped tests. The outer
Bazel JUnit XML contains **one wrapper case** and must not be counted as either
one native unit test or an additional test.

The Linux/Windows difference is exactly the existing source guards below.

| Linux-only case in this comparison | Exact source guard |
| --- | --- |
| `failed_recovery_releases_acquired_lock_before_journal_exists` | `#[cfg(target_os = "linux")]` |
| `owner_drop_releases_lock_with_a_transient_duplicate_alive` | `#[cfg(target_os = "linux")]` |
| `write_error_requires_reopen_and_reconciliation` | `#[cfg(unix)]` |

The full original eleven-failure Windows log, new 163-case log, prior Linux
166-case log and exact source file are retained. The comparison reads original
failure names directly, including the long first-commit reconciliation name
that was truncated in a Git diff hunk heading. The earlier ten-name hunk
inspection remains in the detailed summary but is not the failure denominator.

## Workflow limitation and normal rerun

Attempt 1 of the overall workflow ended in failure. Windows shard 1 failed
during setup with curl 35 / `CRYPT_E_REVOCATION_OFFLINE`, before compilation or
tests. Four macOS jobs were cancelled. The successful shard 3 package result
remains useful evidence, but does not mean the whole workflow passed.

After terminal-state inspection, the ordinary `gh run rerun 46825284448 --failed`
request returned exit 0 against the same source head. The immediate readback
was queued; the request record is not a claim that the rerun passed. Original
logs, terminal job states and request/readback records are retained. No TLS or
certificate revocation setting was changed.

## Evidence verification

The GitHub job log links the public BuildBuddy invocation
`a996cded-6702-46e5-84a7-fc69c8c3009c`. Its normal target response supplies the
content-addressed test log/XML URLs. Downloads match each URL's SHA-256 and
byte count; the target response and exact download provenance are included.
Full commit metadata verifies that the source and CI merge have identical
trees. Original raw bytes are losslessly compressed, with raw/stored hashes
in `artifact-metadata.json.gz` and stored hashes in `SHA256SUMS`.

Run `python3 verify_windows_evidence.py` in this directory. It verifies hashes,
163 unique passes, all 11 recovered failures, the 166-case Linux comparison,
actual source guards, source/tree identities and artifact content addresses.
It performs no network requests and does not rerun any product test.

An initial metadata helper incorrectly expected every platform guard to be
`cfg(unix)` and failed its own assertion. Its error and correction are retained;
no Rust source or test result was changed to make that metadata check pass.
