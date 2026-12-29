# Execute the first Rust/HIA Floor400 qualification

This source is a candidate until the complete source manifest has been reviewed
and published. Preparation, compilation, tests and the finite model matrix have
not been executed while writing this file. Do not invoke the commands until the
parent supplies the matching immutable publication receipt.

## Required original input

Use the previously retained original integration ZIP, 9,333,424 bytes, SHA256
`e46696a223d6c1717896656e4bca4a7c2021771a812f813af124e65407b6b631`.
Its retained Library ID is
`libfile_fde3_f-e9dc832312388191af359c67de1a3281_8da960a3c0b48191a74898256d846263`.
It contains the original synthetic parameters, two observations, qualified ELF,
172-case table and previous actual arrays. No external model or data download is
necessary. Only the explicitly named members are read; no archive extract-all or
original scientific-module import is used by preparation.

## Source and native build gate

Materialize the exact original native workspace and dependencies, recording its
full actual file manifest and provenance. Apply only this publication's native
overlay. The pinned base and required unchanged interfaces are in the source
manifest; a copied partial workspace is not automatically the named Git tree.
Any necessary missing source must be obtained at its exact pin, never guessed.
No Cargo dependency or lock change is intended.

Use the retained Rust1.96.0 toolchain identities in
`BUILD_TOOLCHAIN_IDENTITIES.json`, without new installation or added Rust flags.
The retained dependency snapshot is identified separately; its existence is not
a claim that the entire workspace equals a Git tree. Before compile, retain a
complete actual workspace manifest and resolve every required local Cargo path.
Missing required sources stop the gate. The original authorized Linux build
host can reuse its normal cached Cargo dependencies, with network resolution
disabled; no model state or execution result is taken from a compiler cache.

In the workspace's `codex-rs` directory, execute the new gate once:

```text
just test --locked -p codex-hepta-neuron -E 'test(floor400_)'
cargo build --locked --release -p codex-hepta-neuron --example hcsn_qvi_floor400_probe
```

Retain the original stdout/stderr/exit records, actual tools, environment, all
native source identities and the release binary. Do not rerun the previous
350/1024/Tree400 matrices. Prepare a machine-readable gate receipt containing:

```json
{
  "schema": "hepta.rust-floor400.native-gate.v1",
  "git_commit": "ACTUAL_COMPLETE_PUBLICATION_COMMIT",
  "source_manifest_sha256": "ACTUAL_COMPLETE_SOURCE_MANIFEST_SHA256",
  "test_exit_code": 0,
  "build_exit_code": 0,
  "test_selector": "test(floor400_)",
  "build_profile": "release",
  "new_tests_passed": 9,
  "new_tests_failed": 0,
  "new_tests_skipped": 0,
  "binary_sha256": "ACTUAL_NEW_RELEASE_BINARY_SHA256",
  "binary_bytes": 0
}
```

The displayed placeholders are documentation, not a valid receipt. Populate them
only from the actual single gate. `binary_bytes` must be the measured nonzero
length. Bind the original test and build logs and full source/dependency manifest
in additional receipt fields. No source finalization precedes this first matrix.

## Mechanical package and single execution

Use an unused output directory for each phase. The publication receipt must name
the same complete source hash and Git commit as the actual build receipt, with
`publication_verified: true` recorded by the parent after Git readback.

```text
python3 -B prepare_floor400.py --integration-zip ORIGINAL_ZIP --source-manifest-sha256 SOURCE_SHA --output FRESH_PACKAGE
python3 -B launch_floor400.py --control-output FRESH_CONTROL --cpu PERMITTED_CPU -- --package FRESH_PACKAGE --payload-manifest-sha256 PAYLOAD_SHA --source-manifest-sha256 SOURCE_SHA --publication-receipt PUBLICATION_RECEIPT --binary NEW_RELEASE_BINARY --binary-receipt ACTUAL_GATE_RECEIPT --output FRESH_SCIENCE
```

The launcher fixes four thread variables to1 and disables bytecode writes. It
uses one permitted CPU affinity, a new owned process group and a570-second child
deadline. The bridge has a540-second matrix loop and a10-second limit per Rust
request. CPU limits are per process; the global wall deadline bounds the group.
No cloud allocation, authentication query, package install or credential access
occurs. Actual environment and costs remain explicit local/native CPU evidence.

Nine Rust tests and this new full matrix are both required. A failed first run
retains its full prefix and original request; no new key, shortened matrix,
tolerance change, reset or automatic retry is permitted. Expected negative
controls remain labeled as host-delivered corruptions or admission failures.
They are not reported as defects of the original HIA ELF.

## Collection and finalization

After the owned group has stopped, collect complete original directories and the
actual gate archive with `collect_floor400.py`. Raw originals can contain private
host paths and belong in Library; derived public receipts must state their exact
redactions and original hashes. Do not omit a failed case or a partial stream.

```text
python3 -B collect_floor400.py --source COMPLETE_SOURCE_OVERLAY --package FRESH_PACKAGE --control-output FRESH_CONTROL --science-output FRESH_SCIENCE --native-gate-archive ORIGINAL_GATE_ZIP --output NEW_ORIGINAL_ZIP
```

Finally follow the repository's scoped `just fix -p codex-hepta-neuron` and
`just fmt` workflow, preserving the tested sources separately from final sources
and independently reviewing their difference. No tests or probes are rerun after
fix/fmt. A substantive fix requires a separately published revision and explicit
continuation decision, with the first failed originals retained.
