# Cell edge selection: reject invalid input before encoder work

Source fix: `1fc23f133b98b04462188fdf6b021fe86ac16fec`.
Audited base: PR #7972, `976a066054d7ced46319d8a3d60373b250a46859`.
The source commit changes three files (109 insertions, 11 deletions). This
qualification records a bounded library-entry resource defect and its native
reproduction. It does not establish a reachable production network attack,
held-out learning improvement, deployed agent training, or cross-user utility.

## Defect and correction

`select_cell_edge` previously checked the training row count, then constructed
an encoder and encoded the rows before validating their provenance, target
shape, target range, and duplicate IDs in the ridge learner. Invalid input in
the last row also permitted preceding rows to consume base encoder work. A
borrowed oversized upstream artifact was copied before the artifact decoder
enforced its existing one-MiB bound.

The fix validates the borrowed rows before factory creation, copying, or
forward execution. Shared encoder input validation is extracted and reused, so
the selector and original owner enforce the same existing vector bounds. The
ReLU attempt checks the existing artifact length cap before copying it. Direct
and ReLU retain separate attempt results; neither selection nor authority is
granted when a required attempt fails.

## Native red, green, and full package results

Tests ran on the Linux `desktop` host with Rust 1.96.0, just 1.51.0, and
cargo-nextest 0.9.137. All commands used two build jobs, two test threads, offline
resolution, no incremental compilation, and no dev debug info. The exact
commands, tool versions, source hashes, elapsed command time, and exit status
are recorded in the receipts and metadata.

| Stage | Native result | Meaning |
| --- | --- | --- |
| Base plus new regression tests | 2 failed; exit 100 | Both preflight requirements fail in the audited source |
| Base plus complete fix | 2 passed; exit 0 | The malformed-input cases fail before physical work |
| Complete changed package | 289 passed, 0 skipped; exit 0 | Existing Neuron package tests and both regressions pass |
| Final scoped lint fix | exit 0 | `just fix -p codex-hepta-neuron --offline` |
| Final formatting | exit 0 | `just fmt --base 976a066054d7ced46319d8a3d60373b250a46859` |

The first regression places each defect in the last of three rows. Before the
fix, six malformed provenance/target cases each create two factories, execute
six physical base forwards, and attempt two fits. Three malformed input-vector
cases each create two factories and execute four preceding-row forwards.
After the fix, every case creates zero factories and performs zero forwards or
fits. The second regression supplies an upstream artifact of 1,048,577 bytes:
before the fix it creates two factories; after the fix the ReLU attempt creates
none, while the independently valid Direct attempt still creates one factory
and performs its original six forwards.

The red log includes the repository's configured nextest retries. Those retries
are not independent experiments. The tests use an instrumented identity base
driver to measure actual driver calls; they do not measure large-model latency.

The runner hashes 10,317 materialized tracked source/configuration files before
and after each test command. Every captured source file is unchanged during
each command. `native_manifest.json` records manifest hashes and the affected
source hashes. Full manifests remain in the indicated remote evidence directory;
the base commit and retained source diffs reconstruct the tested changes.

Per repository instructions, no tests ran after the final fix/format commands.
Comparing `full/source.diff` with `finish/final.patch` shows that the only change
after the passing tests is rustfmt expanding one `return Err(...)` across three
lines. Final source hashes are in `finish/source_sha256.json` and the native
manifest. The test result therefore identifies the pre-format bytes explicitly.

## Evidence and reproduction

`red/source.diff` contains the added tests alone. `full/source.diff` contains
the tested fix and tests. `finish/final.patch` is the final formatted patch.
Apply each to a clean checkout of the audited base and use the corresponding
receipt command from `codex-rs`. `run_gate.py` is the exact native runner; its
host-specific source, evidence, and target paths are explicit constants.

Raw stderr logs are retained as deterministic gzip files, with uncompressed
hashes in the receipts. Stdout logs were empty and are omitted. Green and full
source diffs were identical, so the duplicate green diff is omitted. The final
format command emitted no output. `bundle_sha256.json` binds the transferred
source and evidence files; this README was added after that transfer.

Source preparation first encountered incomplete objects in an older local
clone. A separate exact shallow checkout then succeeded using the existing
object store as a read-only alternate. No other worker's source or build target
was changed. These preparation failures are not test results.

This patch is based on the candidate stack, not on main. At audit time main was
`5cc8d01c1dd5f5db0b0672222de42b30f725a972`; the candidate lacks main's #7937
worker unknown-outcome fence. Integrate the patch with the candidate changes
and preserve that main fix. Replacing main with the candidate tree is unsafe.
