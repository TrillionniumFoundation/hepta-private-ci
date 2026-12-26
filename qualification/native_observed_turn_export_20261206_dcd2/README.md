# Opt-in export of the real native worker observation

## Product result

The `hepta-infer-worker --profile native-app-server` executable can now opt into its existing live `NativeTurnObservationOwnerV1` with `--observed-turn-output ABSOLUTE_NEW_PATH`. It uses the same agent ID, generation and model as the driver and retains the original captured object with `get`, so a same-process consumer can still access it. The output file contains the exact serialized request, terminal and settled output payloads, their digests, and the original operation/AppServer bindings. This changes six worker files only.

No option means no observation owner or export file. The existing model result remains on stdout. Export status is a separate stderr JSON record; export failure does not retry a successful model call or replace its result. Replayed durable results have no live fresh observation and are explicitly exported as `unavailable`. Existing output paths fail before model dispatch and are never reused. An indeterminate or unsuccessful turn is never promoted into a fresh successful observation.

## Private file boundary

The new path must be absolute, normal-component-only and absent, below an existing private directory owned by the current effective user. Symlink ancestry and unprotected ancestry are refused; a root-owned sticky temporary root is allowed. File creation uses `create_new`, `O_NOFOLLOW` and mode 0600. The original file and directory descriptors are retained, and path/inode, link count and permission checks surround every write. The file and directory are synchronized before successful export status. A crash may leave a pending or partial file; it must not be reused or treated as a completed export. A later invocation must choose a new path.

The capture is descriptive data with `authority: deny_all`. It grants no training consent, final-use authority, observer signature or useful-work proof. The CLI still requires its existing independent final-use authority configuration. This patch does not create an issuer, lease or witness and does not reconstruct an opaque native observation from the exported JSON or journal. The owner limit is one captured record and 2 MiB of serialized payloads. The export is opt-in Unix functionality; the owner remains in memory only for the lifetime of this invocation.

## Exact native verification

The isolated desktop source was copied without hardlinks and verified against 11,434 Git blobs and file modes for upstream product content at `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`. Its local projection commit is explicitly not an upstream commit. The real source-built Codex binary was used through `HEPTA_COGNITIVE_TEST_CODEX_EXE`; the provider and final-use signer in the integration test are test fixtures.

| Attempt | Original job ID | Outcome |
| --- | --- | --- |
| Preparation | `1a24b19696c-e37d-13c06` | Complete baseline verification, six scoped files installed |
| v1 | `1a24b1bdc29-e37d-13c23` | Codex build succeeded; 9/9 worker tests passed, 0 skipped |
| v2 | `1a24b2e5846-e37d-13c9c` | Portable fixture permissions; 9/9 tests passed, 0 skipped; scoped fix and fmt both succeeded |

The v1 native Codex build took 718.544111659 seconds; worker build/tests took 89.086994260 seconds, with the physical CLI test at 13.628 seconds. The v2 worker build/tests took 38.703080270 seconds, with the physical test at 6.138 seconds. These are validation timings, not training speed benchmarks. v2 Nextest run ID is `e7fd54f6-7348-470b-8da2-a753dfeef0af`; v1 is `d25cacea-03e2-452c-a418-fdeabbb733ca`.

The single physical integration scenario makes exactly three mock-provider calls: fresh opt-in success, default invocation, and successful model completion with a replaced export path. Journal replay and refusal of an existing output path each add zero provider calls. It checks exact payload bindings/digests, mode 0600, unavailable capture on replay, unchanged replacement bytes and successful model stdout despite export failure. Unit tests also cover absolute/duplicate flags, symlink/public-parent rejection and failure of a replaced reserved file.

v1 already passed on this host. v2 changes only the test directories to explicitly request mode 0700, because pinned tempfile 3.27.0 otherwise uses the ambient umask. Product logic was unchanged. `just fix` changed no source bytes; final `just fmt` changed only the intended six files. Per repository instructions, tests were not rerun after fix/fmt. `SOURCE_MANIFEST.json` binds the final formatted files, while both receipts bind the exact tested versions.

Commands, from `codex-rs`:

```sh
cargo build --locked --offline -p codex-cli --bin codex
just test --locked --offline -p codex-hepta-infer-worker-host --bin hepta-infer-worker --test native_observed_turn_export --test-threads 2 --retries 0
just fix -p codex-hepta-infer-worker-host --locked --offline --bin hepta-infer-worker --test native_observed_turn_export
just fmt --base HEAD
```

## What this evidence does not establish

The integration runs real native driver/CLI code with synthetic inputs, a mock provider and a test-only signer. It is not a real user turn, production deployment, teacher consent, training admission or measured model improvement. It does not establish that the original typed terminal contains exactly one `final_answer` message, or that all tool/token events are captured. `NativeRunOutput.output` must not be interpreted as a phase-checked single final answer. A downstream action adapter must independently validate the original typed payload and reject absent/ambiguous terminal content. Exported JSON cannot substitute for the live opaque observation in an authority-bearing Observer.

The patch leaves the existing driver's capture invariants unchanged. Its independent failure status covers exporter and file failures; it does not weaken or silently swallow errors from existing runtime owners. Ordinary startup still needs the separate owner/Observer/learning bootstrap work before an admitted training path exists.

## Evidence

Both native job start/status receipts, full command stderr logs, exact runners, before-format input snapshots, final source hashes and final tracked diff are retained here. Empty stdout files are intentionally retained. No real user conversation, credential or private production configuration is included. Raw live captures must remain in local private paths and must not be uploaded with future evidence.
