# Native supervisor pair fixture: default-profile qualification

The reviewed v5 fixture passes the original three affected checks in the normal Rust test profile. The five-pair test took **46.094 s**, the two-pair restart test **15.431 s**, and the closed-probe test **0.004 s**. All passed on their first attempt; the existing **60 s watchdog** and retry policy were unchanged. This is a scoped qualification on the recorded host and resource allocation, not a fresh run of all 49 Hepta packages or a statistical performance guarantee.

The commit extends `4ab42519d7161007a097c0a80116c23d36ee40bb` on `fix/native-fixture-short-root-20261208-456586`. That parent already preserves the original 49-package failures, the explicit short writable socket-root fix, and its targeted results. Main is not merged. The new `BUNDLE_MANIFEST.json` identifies every added evidence file and all seven operational source files; historical files retain their original bytes and claims at the time they were written.

## Problem and change

The pair product tests originally copied their entire 318,323,272-byte integration-test executable as each child program. The production release path correctly re-read and hashed the actual child program at multiple stages. The five-pair setup incurred 16 complete executable hashes, approximately 5.093 GB, in addition to the initial copies. Those operations remained inside the original watchdog and contributed substantial work unrelated to the small fixture child handlers.

The final change extracts the existing child handlers into one shared private module and provides a dedicated fixture executable. The full production request/response types, accepted request domain, child behavior, SHA verification, leases and original five-pair assertions remain in use. Cargo and Bazel resolve the compiled fixture through the existing cargo-bin helper. A real nextest group serializes the two pair product tests, including under the normal test runner.

Only this private fixture executable receives Linux linker compression flags. Its Rust debug level and features are unchanged, and no debug information is stripped. Eight explicitly named non-ALLOC debug sections use zlib level 9: `.debug_abbrev`, `.debug_info`, `.debug_ranges`, `.debug_str`, `.debug_line`, `.debug_rnglists`, `.debug_line_str`, and `.debug_macro`. `.debug_aranges` remains uncompressed so its original alignment of 16 is retained. There is no section-name glob that could inadvertently select the ALLOC `.debug_gdb_scripts` section. Production binaries receive no new compression flags.

The actual test-profile fixture is **91,983,544 bytes**, SHA-256 `39ec71daf83111e32f9cf4f022447bb0ed2e86cf529cb3aefac62ce63a638dba`. The previous v4 test fixture was 101,211,992 bytes. One prespecified level-9 measurement and one complete v5 qualification were performed; no further compression-level search is part of this change.

## Validation of debug information and executable contents

Normal Cargo builds captured their real linker response files and all input objects with `LLD_REPRODUCE`. Independent replays of the compressed link were required to match the corresponding Cargo executable **byte for byte**. The same captured objects were then linked without debug compression and compared using the retained `compare_dwarf_elf_v4.py`.

Both the normal development build and the actual default test-profile build passed this comparison. All 45 section identities, all 31 ALLOC sections, four PT_LOAD segments, padding, symbol-bearing data and decompressed debug contents were checked. The eight compressed sections retained their original decompressed content and alignment; `.debug_aranges` retained its original bytes and alignment of 16.

The comparison explicitly permits only the verified ELF section-table pointer at file offsets 40–47 and the automatically generated 20-byte GNU build-ID descriptor at its unchanged note location. The actual section-table pointer changed four of those eight permitted bytes. The exact Rust LLVM implementation computes the build ID from the complete output file, so debug compression legitimately changes that generated descriptor. No output ELF was manually edited and no build ID was forced. Whole-file equality between compressed and uncompressed executables is therefore **not** claimed.

The historical v3 comparator failed when compression changed `.debug_aranges` alignment from 16 to 1. That failure remains in the bundle. The v4/v5 alignment rule was based on the exact compiler's linker sources and the actual ELF compression-header contract; it was not silently relaxed to accept the v3 artifact.

## Actual gates and retained history

| Stage | Actual result and scope |
|---|---|
| Original main default run | 3,572 passed, 5 failed, 28 skipped across the recorded 49-package run; preserved in the parent and root receipts |
| Dedicated fixture v1 | Two-pair and closed-probe passed; five-pair timed out twice near 60 s |
| Custom response experiment v2 | Compatibility/closed/two-pair passed; five-pair still timed out; custom response implementation was discarded |
| All-debug compression v3 | Strict ELF comparison failed on real alignment and layout/build-ID differences; no qualification claimed |
| v4 default checks | All three passed on their first attempt; five-pair 59.480 s left only 0.520 s of margin |
| v5 source formatting | Actual `just fmt` passed; no unapproved source or Cargo lock drift |
| v5 Bazel metadata | Normal `just bazel-lock-update` and target queries passed; source and lock changes were empty |
| v5 development link | Normal build plus whole-file compressed replay and same-object debug/content comparison passed |
| v5 test-profile link | Normal nextest build plus exact compressed replay and same-object comparison passed |
| v5 original checks | Five-pair 46.094 s, two-pair 15.431 s, closed-probe 0.004 s; 3/3 first-attempt passes |

The first v5 test-profile capture correctly rejected a linker response file overwritten by a later integration-test binary link. The normal build itself had succeeded, but zero test bodies were run under that rejected capture. Its receipt and original archive identity remain retained. The subsequent narrowly scoped recapture preserved and relinked only the already isolated fixture artifact, kept the exact real test profile, and proved that its before/after executable bytes were identical before the content gate and original tests proceeded.

The test run used 2 CPU quota, 8 GiB memory, nice 15, the existing `local` nextest profile, a private `TMPDIR`, and the explicit short writable socket root `/home/qian-qi/ha456586`. Scientific jobs and heavy raw scans were held outside the timing window. These are recorded execution conditions, not assumptions about every future machine. The five-pair margin in this run was 13.906 s; one run does not establish a distribution of timing margins.

## Reproduction

Use the repository toolchain and normal `just` entry points. The change is in `codex-rs/.config/nextest.toml` and six files under `codex-rs/hepta-supervisor`. Cargo target-specific link arguments and the corresponding Bazel select are part of the checked source, so no global `RUSTFLAGS`, profile override, binary postprocessing or manual stripping is needed.

From `codex-rs`, with a private writable temporary directory and a writable short absolute socket root, the qualified targeted command was:

```sh
just test -p codex-hepta-supervisor --test paired_process_product --locked --test-threads 1 -E 'test(=five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash) | test(=two_real_pairs_restart_one_without_peer_pid_churn) | test(=paired_fixture_survives_a_closed_probe)'
```

`HEPTA_TEST_SOCKET_TMPDIR` is the explicit socket-root override from the parent change; its absolute-path, ancestry and socket-length validation remains active. The default short `/tmp` behavior is also preserved. The original watchdog and default retry configuration are unchanged.

The `evidence/` directory contains the exact candidate source snapshots, format/build/test receipts, JUnit results, production-source diagnosis, all failed gates, original wrappers, strict ELF comparison code and complete paired-link input manifests. The large retained executables and linker reproduction archives remain at the original host paths recorded by those receipts; this Git bundle does not pretend to contain them. Historical helper scripts are preserved as execution provenance, rather than reformatted and relabeled as their original identities.

The decisive receipts are `evidence/DEFAULT_TEST_RESULT_V5.json`, `evidence/DEFAULT_TESTS_V5.junit.xml`, `evidence/DWARF_TEST_PAIRED_LINK_RESULT_V5.json`, `evidence/DWARF_TEST_ELF_COMPARISON_V5.json`, `evidence/DWARF_FORMAT_RESULT_V5.json`, `evidence/BAZEL_METADATA_RESULT_V5.json`, and `root_reviews/NATIVE_DWARF_V5_ROOT_ACTUAL_ACCEPTANCE.json`. The independent root review accepted this precise source, the original three tests, and the narrow ELF layout/build-ID exceptions. No neural training or evaluation result is changed by this fixture fix.
