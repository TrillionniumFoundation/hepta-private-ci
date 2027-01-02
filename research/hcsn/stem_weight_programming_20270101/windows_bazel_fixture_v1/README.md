# Windows Bazel Gaussian fixture admission and original failure

## Fixed source candidate

Repository: TrillionniumFoundation/hepta-private-ci.
Source parent: 7516ab2b0caf42b53957974556ba3da2b27caab9.
Parent tree: 70ed65fd6e4a87a13649cc39f4834acd4ccf419d.
The prior codex-rs/hepta-neuron/BUILD.bazel blob is d7331578c19b4d3ab8a5d646b5a4309987f256ed.

The candidate exports exactly these existing fixture files to the existing hepta-infer-worker-host package:

- fixtures/gaussian_pairwise_v1/model.bin
- fixtures/gaussian_pairwise_v1/native_seed.bin
- fixtures/gaussian_pairwise_v1/native_t1.bin

The worker already declares all three as compile_data. The original Bazel job rejected each dependency because the neuron source-file target had no matching exports_files visibility. The candidate adds one package-scoped exports_files declaration. It changes no fixture bytes, Rust source, compiler, operator, model weight, dependency version, feature selection, or public visibility. Source registration locks must incorporate this reviewed BUILD.bazel revision before integration.

## Original failed execution

- PR: 8950; run: 53259156778; job: 164935142179; attempt: 1.
- PR head: 23cdc787b1e17e3c3566d6f343c2692159392406.
- Actual checkout: 3029d2f33e1c0ccf78016b3b1c409d6d0b287a35, refs/pull/8950/merge.
- Runner: Windows Server 2025, image windows-2025-vs2026 / 20261213.340.1.
- Job: native Windows MSVC Bazel shard 2/4.
- First fixture visibility error: 2027-01-02T06:33:12.8356207Z.
- Final process exit: 1, recorded at 2027-01-02T07:09:13.3081843Z.

All timestamps are the original UTC log timestamps. The original decoded log is retained losslessly as UTF-8 with its BOM and CRLF. Its 7,712,812 bytes and 59,390 split lines are compressed to 431,376 bytes in job_164935142179.log.xz; LOG_MANIFEST.json records full-file digests. No old job was rerun to collect this evidence.

## Independent remaining Windows failure

The same execution also reports failure of //codex-rs/hepta-memory:hepta-memory-unit-tests. The six emitted Rust test partitions sum to 140 passed, 254 failed and 8 ignored. The later repeated tail is not added again. Many failures report the existing sqlite_windows_security.rs:357 refusal of an allow ACE for a principal other than the current user, SYSTEM or Administrators. The displayed affected objects are fleet directories under the job's temporary parent.

The job had already created and read back a protected one-ACE private temporary parent (ACE flags 3; mask 2032127; same token-user and owner SID). Therefore the log does not establish that the initial temporary-parent preparation was absent, nor does it identify the unexpected descendant ACE. The product's DACL/owner/object-identity checks remain unchanged. A concrete descendant-creation diagnosis is still required; the Bazel export change does not close this separate failure.

## Verification boundary

The source fix follows the concrete source-target visibility diagnostic and the existing worker compile_data entries. No new Bazel build, Windows run, Rust test, native qualification or model inference was performed for this source-only candidate. An appropriate required CI execution after source-lock coordination must establish the actual result. Existing successful HCSN tests do not imply a pass of this candidate's Windows gate.
