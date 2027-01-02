# HIA current binding and shared Rust formatter repair

## Result and source boundary

This repair preserves the original HIA admission and qualification requirements while fixing two concrete failures: stale current source identities and incorrect formatting context for an external Rust module.

The production candidate contains 72 changed files against `142afe5d3e953cdae01d5d0717ed2838a6ac5a1e`: three source/test files and 69 mechanically derived metadata files. It was committed normally as:

- `b25b358fc1579aecad08fea2fded83339c80fbe8`: shared HIA module Cargo owner formatting context and regression tests.
- `1e0ef397a1b089c39c182200e09e898a68336061`: current source contract bindings.

The final source tree is `34f299c978fe29213cab39cd88b903e8ccba02d6`. All 72 committed blobs were compared with the frozen candidate by byte length and SHA256 after both commits. The checkout was clean. The later evidence commit only adds this research directory.

`CANDIDATE_MANIFEST.json` is the frozen source manifest, SHA256 `cad04f3e791bdad2919c602b32a133a2d2082edf0ac33afce872a4068c480765`. Test records accurately identify the working source at the time of execution; they do not claim the later Git commit existed during those runs.

## Why the repair is needed

### Current source bindings

The original matrix rejected `hia/build.py` with `Python manifest source identity differs`. The recorded 54-source Python inventory had four changed inputs: `build.py`, `consumer_manifest.py`, `joint_module_roles.json`, and `toolchain.json`. The build source change is semantic. The actual module inventory has 193 modules.

The existing `tools/refresh_hia_union_current_bindings_v2.py` identified 69 derived files and 1,044 current identity fields requiring updates across the existing contract dependency graph. Its original guarded write/check workflow produced the candidate. No validation assertion or qualification flag was relaxed.

The resulting metadata changes consist of 62 buffer contracts and seven default projection fixtures. Type-aware canonical comparison preserved every non-current contract field. The existing generator reconstructed all affected frozen projections and performed the original four-contract check. Original proposal/test identities, historical qualification boundaries, and native admission obligations remain intact.

### Shared Rust formatting context

`hia/cargo_owned_object.rs` belongs to the real Cargo owner `codex-rs/utils/hia-native`, although it resides outside that crate's directory. The scoped formatter previously found no enclosing manifest and selected its external-file default edition 2021. The actual owner inherits edition 2024 from the workspace. The resulting normal formatting command undid the three required array layouts.

The fix recognizes this one shared module when it has no enclosing manifest, resolves its actual owner manifest, and reuses the formatter's existing edition discovery and cache. It selects rustfmt configuration from that owner's ancestor chain and retains the owner working directory. It rejects a missing owner or an owner/configuration resolving outside the repository. Other external Rust files retain their existing behavior. The Rust source diff only changes three array layouts; all elements and assertions are unchanged.

Three regression tests cover inherited editions 2024 and 2021 in check and write modes, missing owner rejection, and isolation of unrelated external Rust files. The tests were run against the old formatter first and retained their real failures.

## Execution evidence

All local Python qualification used the normal, non-optimized `python3 -B -E -s` invocation. The captured interpreter was Python 3.14.4 with optimization level 0.

| Recorded stage | Observed result | Evidence |
| --- | --- | --- |
| Original current binding check | Exit 1; 69 paths and 1,044 current identity fields stale | `raw_evidence/`: `baseline_001/` |
| Original matrix | 57 tests, three errors: two stale source identity errors and one missing workflow input in the sparse checkout | `logs/baseline_matrix.stderr` |
| Existing guarded derivation | Original `--write` and subsequent `--check` both exit 0 | `raw_evidence/`: `refresh_001/` |
| Matrix after metadata refresh | One remaining failure caused by the absent SDK test directory in the sparse checkout | `logs/after_refresh_matrix.stderr` |
| Matrix after restoring exact tracked inputs | 57 tests passed | `logs/validation_matrix.stderr`, `VALIDATION_RECEIPT.json` |
| Current source protection tests | 8 tests passed | `logs/current_sources.stderr` |
| Original four-contract protection tests | 9 tests passed | `logs/original_four.stderr` |
| New formatter tests against old formatter | 3 tests, five failing subcases/assertions; unrelated-file control passed | `logs/formatter_red.stderr`, `FORMATTER_RED_RECEIPT.json` |
| Complete formatter scope suite after repair | 41 tests passed | `logs/formatter_scope.stderr`, `FORMATTER_PASS_RECEIPT.json` |
| Normal scoped Python fix and `just fmt --base 142afe...` | Both exit 0 | `TOOLING_RECEIPT.json` |
| Original generator after tooling | `--check` exit 0, zero further changes, all original projection checks preserved | `POST_TOOLING_CHECK.json`, raw generator report |

The missing workflow and SDK test inputs were restored from the same tracked revision through normal sparse checkout. They were not fabricated or replaced with weaker checks. All earlier failures remain in the raw evidence.

The repository requires tests before the final fix/format step. No tests were rerun after normal formatting. The tooling record instead preserves exact before/after source bytes: 70 files remained byte-identical, and the two Python files retained equal complete parsed ASTs. The final Rust bytes matched the previously checked array layout. The subsequent generator invocation is recorded as a metadata consistency check, not a new native or test qualification.

## Independent review and qualification limits

`SOURCE_REVIEW.json` records an independent root-agent read of the complete 6,021-byte three-file diff and the complete `rust_file_command` function. It found no source blocker. That review ran no additional formatter or native commands; it relies on the separately retained derivation/projection evidence for the 69 generated files. `CURRENT_BINDINGS_SOURCE_REVIEW.json` preserves the earlier independent review of the existing refresh workflow and original-boundary protections.

This package provides local source, metadata, orchestration, and formatter evidence for the frozen candidate. It does not establish native ABI qualification, real public-owner execution, whole-product admission, model adoption, or all GitHub checks passing. `native_qualification_executed` remains false throughout the refresh evidence. Actual GitHub workflow results belong to their precise workflow run and tested commit and must be read separately.

`LATEST_MAIN_RELATION.json` is a time-bounded read-only comparison with the then-observed main commit `33b3d2757b91f142b76acc3d07b2e3d780238778`: its 191 changed paths did not intersect this candidate, the 54 Python source paths, or the 2,594 declared current dependency paths. This does not transfer the frozen qualification to an arbitrary later main or to a future integration. Integrations must check the current bindings against their actual tree and preserve all original/native gates.

Before publication, `PUSH_MAIN_RELATION.json` separately records main `4ef693bc37ca94730c9626cc913f6c5f910d0e20`, observed at 2027-01-02 15:46 UTC. Its 32 commits and 651 changed paths relative to the fixed base also have empty intersections with the 72 candidate paths, 54 Python input paths, and 2,594 declared current dependency paths. The source candidate remains on its original base; no new native qualification or qualification transfer is claimed.

## Packaging correction and first GitHub failure

The initial evidence commit used one 4,329,599-byte archive. The unchanged repository blob-size checker rejected it against the 512,000-byte limit. This evidence-only successor organizes the same 646 original members into 80 complete logical bundles by stage, directory, and control-contract family. The largest bundle is 287,038 bytes. Every original member is present exactly once with the same bytes, and RAW_EVIDENCE_MANIFEST.json remains unchanged. The earlier complete archive is retained at the original Git commit and in the durable work directory; its SHA256 is 1b3d3e86c6c30587282cc587058109d775614a1b0e533a67ddbf146879ae1a61. PACKAGING_REVISION.json records the original checker/allowlist identities and the regrouping. No blob policy or allowlist was changed.

The first actual NDU bridge run, 53320363795 at source d0b0554f6cb8c9e02d252aaf1f9772ab20850835, prepared the pinned compiler from cold sources and then failed in the native artifact build with exit 2: the allocator profile v1 requires native-selfhost and explicit GNU postprocessing. The workflow selected incompatible native source/archive/ELF options. Its subsequent Rust protocol and typed transport stages did not execute. FOLLOWUP_EVIDENCE_001.tar.gz retains the complete original job log, job metadata, failure record, and original blob-policy failure output; FOLLOWUP_EVIDENCE_MANIFEST.json binds those files. This packaging change does not fix or requalify that separate build-route failure.

## Evidence layout

- The JSON records and seven selected raw test logs are copied byte-for-byte into this directory for direct review.
- `SOURCE_THREE_FILE_DIFF.patch` is the exact independently reviewed final source diff.
- The 80 bundles under `raw_evidence/` preserve the relevant original observations, red controls, derivation preimages and reports, source snapshots, raw logs, formatting before/after bytes, independent reviews, and ordinary commit records.
- `RAW_EVIDENCE_MANIFEST.json` retains the original inventory of all 646 members by path, byte count, and SHA256. EVIDENCE_ARCHIVES.json maps every member to exactly one of the 80 bundles. Bundles use normalized metadata; all member contents are unchanged.
- `PUBLICATION_MANIFEST.json` identifies all bundles, all reviewable copies, and this README. Raw evidence paths retain their original local paths and original run identities for provenance.

The raw evidence bundles include no checkout authentication or clone command bundle. They exclude unrelated peer reviews. No source test was added solely to validate this evidence packaging.
