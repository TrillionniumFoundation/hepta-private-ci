# Terminal observation: real owner counterexample and native controls

## Result and limits

The original wrapper is falsified by the expected real SQLite control. The
atomic insertion-witness implementation passes **all five selected Governance
controls**, and the actual Core handler-to-terminal control passes. Final
`just fmt` passes. **Required scoped Clippy remains OPEN** after the confirmed
1,800-second job timeout and one confirmed 600-second continuation timeout.
This is not a whole-package or whole-workspace pass. The explicit nextest
filters leave 23 Governance and 2,435 Core tests unrun in the green phases.

These are synthetic outputs through actual SQLite, governance and Core dispatch
owners. The profile retains only bounded output commitments in memory and
always has DENY_ALL authority. It does not establish data-use grants, capture
consent, provider quality, training labels, task utility or useful-work credit.
The actual Core callback precedes PostToolUse feedback; the commitment is not
to a later hook-modified model-visible result.

## Exact tested and final source identities

The native source is seed `976a066054d7ced46319d8a3d60373b250a46859`
plus the exact frozen source overlay represented by published checkpoint
`ffe0c1ba74627e4c1ea4c12c60a563fc68d8976f`. The archive contains the
complete **10,543-entry** prior/red/green/final source inventories and snapshots.
This does not claim the full `5cc8d01...` checkout was built.

The old-wrapper red control is original local source
`23793a0c3336e24e24b6b3e944fa0a01d5e3a7b1`, published as
`c6558f2f473de29365df7318b44e230438e8f800`. The green source is
original `7d6ab95ccf1dad3a06d29da757b4e48e8a0d7762`, published as
`8ee032ee9e82811a298c42f0f1c9efa0e45c6754`. Existing publication records
preserve the exact tree equality and original commit bodies.

Green input inventory SHA256:
`f5e2d0e071c6d9ccdb42fb2d63f3c8d8d50ef2e1f1bf9452b37138ad89f20c33`.
Final input inventory SHA256:
`4a8eb870393e9259310f690ba77491f8b6c645cf7a0303eac48e18b48fd062ab`.

The final source differs from the green source at exactly three paths:

| Path | Reviewed change |
| --- | --- |
| `codex-rs/ext/hepta-governance/src/terminal.rs` | rustfmt wrapping of existing method chains |
| `codex-rs/ext/hepta-governance/src/terminal_observation_tests.rs` | rustfmt layout and import order |
| `codex-rs/core/src/unified_exec/async_watcher_tests.rs` | Clippy's equivalent nested-if to short-circuit let-chain in one existing test, then rustfmt |

The exact patch is `reviewed_after_green.patch.gz` (gzip, exact original patch bytes). Both complete source snapshots
and file hashes are retained. Native green qualification binds the pre-fix
snapshot. Final formatting binds the final snapshot. **No tests were rerun after
fix or fmt**, and no claim of byte-identical pre/post source is made.
The final three-file source commit is original local
`a6ebe842555006166be3c2fa977067fd461b5c16`; the later publication map provides
its remotely readable identity. The source commit contains no semantic
production change.

## Executed controls, costs and filters

All commands ran from `codex-rs` with `CARGO_BUILD_JOBS=2`,
`CARGO_INCREMENTAL=0`, `CARGO_PROFILE_DEV_DEBUG=0`; `CARGO_PROFILE_TEST_DEBUG`
was not explicitly set. The driver applied the complete verified V8 environment
JSON. It did not explicitly set RUSTFLAGS; inherited variables not captured by
the receipt are not asserted absent. This was not a zero-cost warm-cache run.

| Phase | Actual result | Compile time | Nextest time | Command wall time |
| --- | --- | --- | --- | --- |
| Old-wrapper retained-claim counterexample | Expected assertion failure; exit 100; 1 failed, 26 filtered | 10m32s | 2.439s | 635.2204s |
| Atomic Governance observation | 5 passed, 23 filtered; exit 0 | 7.17s | 1.941s | 9.8137s |
| Actual Core terminal material | 1 passed, 2,435 filtered; exit 0 | 9m30s | 0.115s | 571.5161s |

Commands:

```sh
just test -p codex-hepta-governance --lib --offline -E 'test(preexisting_receipt_cannot_acquire_later_material_from_a_retained_claim)'
just test -p codex-hepta-governance --lib --offline -E 'test(terminal_observation_)'
just test -p codex-core --lib --offline -E 'test(actual_handler_material_preserves_attempts_failed_results_and_legacy_callbacks)'
```

The old wrapper pairs an already durable V1 receipt with later material when its
original in-memory owner claim remains. The named assertion fails exactly for
that mispairing. The fix returns an observation only for a confirmed new
`AppendDisposition::Inserted`, followed by complete receipt readback equality.
A second concurrent writer, replay, uncertain write, or readback of an old
receipt cannot mint this witness. The SQLite fault control models the durable
prefix of a lost acknowledgement; it does not claim to reproduce physical
storage acknowledgement loss.

The Core control invokes the real handler twice under the same call ID with
different actual outputs, checks fresh dispatch attempt IDs, failed-returned
material versus NoMaterial/Unsupported, and the unchanged legacy callback path.

## Every job outcome is retained

| Job | Scope | Authoritative result |
| --- | --- | --- |
| `1a237808042-e37d-929` | Red, five green Governance controls, one Core control, then scoped fix | Tests above completed; whole job timed out 124 at 1,800s during fix |
| `1a237aca52f-e37d-bb9` | Strict finalization preflight | Failed 1 before Cargo; full inventory detected the one existing-test Clippy change |
| `1a237b0a7f9-e37d-bf1` | One reviewed-drift scoped fix continuation | Timed out 124 at 600s; no tests rerun, no further source drift |
| `1a237bdec83-e37d-cdd` | Format only | Failed 1 because generated historical `.rs` snapshots outside crates were treated as edition 2021 |
| `1a237c4725b-e37d-d3f` | Pack historical source snapshots, format only | Succeeded 0; fmt 1.2766s; no source change during this final format |

The original launcher receipt remains `RUNNING` for its interrupted fix step;
the first failed format receipt also retained `RUNNING` due a driver exception
path. They are preserved verbatim. `authoritative_job_statuses.json` supplies
the durable terminal state and exit code for each. Neither stale field is
interpreted as an active process or as success.

The first launcher queried `rustc --version` from the repository root and
reported 1.95.0. The actual Cargo/just working directory was `codex-rs`, whose
pinned toolchain was **Rust 1.96.0**. The later independent readback and
continuation record this cwd/toolchain correction; the original receipt was not
rewritten.

Clippy is not retried again under this qualification. The required gate is
explicitly OPEN. No workspace-wide suite, live provider call, CLI rebuild or
private trace capture is covered by these results.

## Complete evidence and packaging

`hepta-terminal-atomic-evidence-17dd-v4.tar.xz` contains the original phase logs,
all receipts/runners, complete source inventories, red/green/final snapshots,
known-drift patch and failed/successful finalization evidence. Its exact
compressed size is 934,320 bytes, SHA256:
`85d451e442103a9b35b3e9303e0fbb44d489c0a5469df46c138d9e309b6e867e`.
The uncompressed 33,781,760-byte tar SHA256 is
`02254e13da6ff392088d5466f1ad09f49b2fe6a45391241ad5a2bc7b2376ca56`.
The independent Mac write/readback has the same complete compressed hash.

To prevent rustfmt from treating historical evidence as live Rust modules, 80
snapshot paths were packaged as `.rs.gz`. Ten historical copies modified by
the first failed format were restored byte-for-byte from the immutable pre-fmt
archive. Their observed formatted forms were also preserved separately.
`snapshot_packaging.json` records every original and compressed hash. This
packaging did not exempt actual crate sources from formatting and did not alter
any original immutable archive. The xz archive is a lossless repack of the final
gzip archive, with the uncompressed tar digest independently checked.

`qualification_manifest.json` records the boundaries, source changes, archive
commitments and toolchain erratum. The adjacent three raw test logs and original
native receipt are also directly readable without extracting the archive.
