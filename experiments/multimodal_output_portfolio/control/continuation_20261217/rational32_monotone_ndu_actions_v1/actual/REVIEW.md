# Rational32 whole-NDU actual saved-data review

The observed engineering run passed. This review independently checked the saved output of GitHub Actions run **50561642895**, job **156013341548**, attempt **1**, at engineering event **ad814ad712698feffc099425c1bbc8e79be32475**. The tested product checkout was **230a08cd239560cfb8340f0e3c2912bb8752e0aa**, tree **3d38f24f7ee38a79e86665a36e1d6890e72959b0**.

## Actual tests and source binding

The original 39,512-byte JUnit contains **204 unique test identities: 198 library tests and 6 binary tests**, with zero failures, errors, or skipped tests. The saved nextest stderr independently contains all 204 ordered PASS records and the same complete `(classname, name)` set. All **65 required leaves** match exactly once and have successful original testcase records. Each leaf is bound to one definition in its pinned source file; each definition is retained in the formatter postimage. The 55 names from the previously saved engineering receipt are a subset of the current 65, with exactly 10 Rational32 additions. No old pass or old 194-case count is used to establish this run's result.

All **80 source pins**, totaling **1,177,055 bytes**, match the initial source originals. The saved 10,828-entry scoped Git tree was reconstructed into the `.cargo`, `codex-rs`, `docs`, and `scripts` subtree object IDs and checked against a normal read of the fixed source root tree; `AGENTS.md` and `justfile` were checked directly. The root-tree hash was independently reconstructed and its fixed commit and direct parent were read through normal Git. The two engineering source pins and the original RUN_ACTIONS file match their immutable event identities; the workflow and RUN_ACTIONS also match direct normal Git reads.

## Lifecycle and formatter result

The saved commands show exactly one `just test --locked -p codex-hepta-ndu`, then one `just fix -p codex-hepta-ndu`, then one `just fmt --base b6178b6a7310b0b705a25d91adfe8a95ff7c997c`. All three exited zero; all 50 recorded commands have completed/stopped-group records and complete stdout/stderr. No gate command replay is reported. Reported prepublication elapsed time is **71.376921675 seconds** and self plus reaped-child CPU is **67.613211 seconds**. RSS observations are separate and are not added or represented as an enforced aggregate cgroup limit.

The before-test, after-test, and after-fix snapshots are byte-identical to all 80 originals. Formatting changed only:

- `codex-rs/hepta-ndu/src/rational32_monotone_step_shadow.rs`: `3710af4a00da94ec6e82fb9f435cf82a7f3f44fc` to `7d0fd8b1f9897d6196308f96602d0fb0754d8ff0`.
- `codex-rs/hepta-ndu/src/rational32_monotone_step_shadow_tests.rs`: `a4bb1d4f36a354197a411caf0ece7c8022fd5c4e` to `74d2c46473aebd96046bab5fcd437a263beefe34`.

The complete **15,817-byte patch** was independently replayed both forward and backward against saved original/final bytes, across 15 hunks. All 77 files outside the three-path formatter allowlist remained unchanged; the allowlisted `lib.rs` also remained unchanged. The declared `DENY_ALL`, `grants_any`, `#[cfg(...)]`, and `#[cfg_attr(...)]` protected-line sequences are unchanged. Final bytes match the after-fmt snapshot exactly. These checks establish the exact postimage, not a new test execution or a general proof of Rust semantic equivalence. In particular, the receipt correctly says **`postprocessed_content_tested=false`**; the final worktree is not clean and the patch still requires review.

## Complete preservation

Normal artifact **17343928367** supplied a **2,379,069-byte ZIP**, SHA-256 **3b4ac5e386e195376260da06eed63098d07670c9c64def4a8a3f3340c0ad5ccf**. All **657 regular, unique, safe-path members**, totaling **9,341,222 bytes**, were read completely, checked against their ZIP CRC, and compared to the local saved bytes. The gate manifest covers exactly **650 entries plus itself**; the other six files are explicitly inventoried outer workflow/setup metadata. Every manifest byte count, SHA-256, and computed Git blob identity matches.

The normal full job log was preserved. Its 67 base64 chunks reconstruct all five advertised originals—receipt, artifact manifest, final patch, JUnit, and after-fmt patch—exactly as in the ZIP. File headers, completion markers, whole identities, the final index, and its **735,564-byte** pre-footer log budget agree. The ZIP was actually created as Git blob **25c87fef7fab653c34fc5d5d56b13369cb8168c8**. A subsequent normal binary full-readback was refused because GitHub Fetch accepts UTF-8 text only; that refusal is retained. We do not claim that unsupported read succeeded. The normal create response returned the independently computed expected Git object ID, and full local SHA/CRC checks remain available.

## Audit scope and negative history

The final full-byte audit has **26,842 passing checks**. It executes only a local stdlib saved-data reader: no product import, AST execution, solver, model, test, workflow dispatch, production source edit, deployment, or ref update.

The negative ledger retains the absent local prepared-directory read, display/output truncation, the rejected binary Git readback, and one mistaken attempt to fetch the previous source *commit* as a blob. The audit reader's first nextest regex omitted numeric left-padding spaces and matched only cases 100–204; it was corrected to accept the actual padding and then required the exact ordered sequence 1–204 and matching JUnit identities. The failed reader source is retained. These are acquisition/reader events, not failures of this engineering run; no test or workflow was repeated to resolve them.

Individual ZIP-member `git_blob` fields are computed content identities unless a delivery entry explicitly records their normal creation/readback. The complete original bytes remain in the published ZIP, so no uncreated member object is presented as an independently available Git blob.
