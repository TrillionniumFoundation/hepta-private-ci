# Neuron test snapshots respect the owning file lock

The original Windows Bazel job retained here passed 71 tests and failed 11,
with 81 filtered out. The failures occurred when test assertions opened a new
read handle while a runtime, binding record, or witness still held the exclusive
byte-range lock. Windows rejects that read with ERROR_LOCK_VIOLATION (33).

## Change

The existing journal test helper already reads through the actual lock owner
and restores its append cursor. A test-only method makes that helper available
to runtime tests that must compare journal bytes while the runtime remains
active. Assertions about closed/reopened binding records and completed runtime
lifecycles read the path after the owner is dropped. The partial cold-chain
test snapshots the independent witness before acquisition and after release.

All original assertions remain. Tests still require byte equality, the expected
busy lock, no repeated model execution, unchanged witness state on rejection,
and successful reconciliation or cold recovery. There are no platform skips,
relaxed locks, cloned lock handles, timing changes, or production source edits.
The helper is defined within the existing cfg(test) journal test module.

## Validation and original failures

- Original Windows failure: the complete decoded job log is retained as
  original-windows-job-143243009657.log.gz, including the 11 failing assertions.
- Initial local command: exit 101 because the directory name hepta-neuron was
  used instead of the actual Cargo package codex-hepta-neuron. It ran no package
  tests; its original log is retained separately as a setup failure.
- Corrected package command, unchanged candidate: 166 passed, 0 skipped on
  Linux, with a 9.763-second test execution summary. This is not a training metric.
- Required scoped just fix, just fmt, and git diff --check all exited zero.
  The existing type-complexity warning remains. No strict warning-free claim
  is made, and no tests were rerun after the final fix/fmt sequence.
- All 50 tracked Neuron source entries have identical hashes before testing,
  after testing, and after final fix/fmt. Toolchain identity was captured from
  the actual codex-rs working directory and the dedicated target metadata.

The new Windows run remains a separate required check. A Linux pass does not
establish Windows acceptance, main-branch integration, or learning utility.
Production locks and authority behavior have not changed.

raw-log-manifest.json records original and compressed sizes and SHA-256 values.
SHA256SUMS covers this complete evidence directory.
