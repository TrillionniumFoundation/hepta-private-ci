# Qualification evidence: bounded-history serialization gate

This source-bound workflow runs the original full codex-hepta-evidence package on Ubuntu 24.04 and the repository's macOS 15 ARM lane, then scoped fix, explicit-base fmt and diff checks. It uses exact PR head checkout, the original workspace and lockfile, pinned existing tool installers, and read-only repository permissions.

The production change preserves every live historical-row decode/canonical/hash/projection check and the original 8192-row bound. It avoids building and hashing the entire reference list only when the original independent-decision validator does not consume that digest. It still scans the history and does not claim O(1) append.

The native boundary test still appends all 513 signed receipts. It now proves exact successful retrieval of the first 512 before requiring the specific over-bound error. A separate warm-history control tampers an older payload, requires a new ordinary append to reject, restores the exact original bytes, and retries the identical signature/sequence successfully.

Original observed failure: Actions run46528128980/job142275791583, ARM Bazel hepta-evidence-unit-tests timed out after300 seconds with the513 test still running. PTY itself passed in that job. No original test timeout changes here.

The workflow's1500-second outer command limit includes compilation. Its just/nextest native result is reported distinctly from the original full Bazel job; passing this gate alone does not assert that unrelated ARM jobs or the complete previous build now pass.

All raw command logs, exact source hashes, before/after source, formatter delta and costs are uploaded for30 days. Compilation time and test time must remain separate in any performance comparison. Source-only preparation does not imply an execution result.
