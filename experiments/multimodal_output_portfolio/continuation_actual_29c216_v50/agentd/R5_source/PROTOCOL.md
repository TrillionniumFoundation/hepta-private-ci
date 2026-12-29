# R5 application and remaining gates — frozen source-only controller

This controller has not been run. It is now bound to the complete real R4 result (32,622 B / `805b9dbeb140aa25e5cda61725b9875d19e86a6a85675b984e97a5f2a3f22b15`) and final source closure (2,948,627 B / `3578981be64e3399a0a26928ee9c04e37ed42384224062a4ac89d74c089067b3`). The full 960,606-byte stderr and all 334 terminal records were read as saved data; its 326 PASS, 3 FAIL and 5 timeout outcomes are unchanged. Root alone may execute the separately pinned delivery normal. The original draft, R4 and all failures remain unchanged.

## Source and actual provenance

The fixed source is `/home/qian-qi/HeptaRuntimeTasks/ndu-agentd-four-gate-source-29c21622-v1/source`. It has 10,476 research closure entries, three earlier lifecycle additions and the restored original `docs/modules/MODULES.json`: 10,480 declared entries in total. R5 adds and removes no source path. The old 14 modified tracked paths remain, and three existing files become modified, giving 17 tracked changed paths. The original MODULES file remains the only declared untracked source file.

The new controller reads the genuine R4 `RESULT.json` and `FINAL_SOURCE_CLOSURE.json` under fixed whole-file pins. It requires the actual R4 pattern: owner PASS, full Agentd FAIL exit100, both fixes not run; original fmt/prepared PASS remains separate. It copies every original command request/start/result and both complete streams, all executed gate source snapshots, the original final diff and the full source closure. Those originals retain their original `passed` and error fields.

Before mutation, every current source entry is independently compared with the genuine R4 final closure. Every unchanged research member must also agree with its original research Git blob, mode and size. The three R5 preimages must be existing unchanged research members and agree with the frozen candidate's whole-byte originals. Git HEAD, remote absence, original complete status/diff and tracked/untracked path sets are separately checked using the original pinned supervisor. No Git object, index, reference or baseline is rewritten.

Both old and new bytes and the exact R5 patch are fsynced before the first replacement. Each of the three replacements is staged create-only, verified before replacement, and atomically moved through owned directory descriptors. All 10,480 source entries are verified again afterward. A partial failed application is preserved, never rolled back or silently resumed.

## Remaining execution order

| Stage | Exact suffix after the observed pinned tool | Wall / child CPU soft | Per-process AS |
|---|---|---:|---:|
| Real Codex prerequisite | `cargo build --locked -p codex-cli --bin codex` | 7,200 s | 16 GiB |
| Full Agentd | `just test -p codex-hepta-agentd` | 7,200 s | 16 GiB |
| Original scoped fix | `just fix -p codex-hepta-neuron` | 3,600 s | 16 GiB |
| Original scoped fix | `just fix -p codex-hepta-agentd` | 3,600 s | 16 GiB |

Each child retains the original CPU hard limit of soft+30 seconds and 256 MiB combined output cap, including the original one-read 65,536-byte overshoot rule. The Codex prerequisite occupies the former owner-only stage budget; owner-only 12/12 is retained instead of rerun separately. Its cases remain included in the unchanged full-Agentd package selection. Format, prepared7, prior patch application and source reconstruction are not repeated. The normal remains 36,000 seconds / 32 GiB / quota200 / nice15; the controller keeps the original 35,500-second alarm and CPU 33,000/34,500. These do not become a claim about aggregate per-descendant RLIMIT usage; the original normal supervises the job envelope.

All gates use the original Cargo/just/toolchain pins and unchanged Rust1.96 selection, with `CARGO_BUILD_JOBS=2`. No source or cache reset, alternate test binary, stub or production helper change is allowed. The existing Cargo cache may be reused. The original locked dependency resolution is kept; no claim is made that every dependency was freshly recompiled or that Cargo needed no network I/O.

## Actual binary binding

The source's CLI manifest, main include, build script, library and 49 direct path-dependency manifests are present in the original declared research closure. This is a source-membership fact, not an actual CLI build result. The two excluded age integration fixtures are not selected by this `--bin codex` build; no substitute bytes are supplied.

Only a successful real build may proceed. The controller streams the full regular executable at `source/codex-rs/target/debug/codex`, checking EOF and stable descriptor/path identity. Hard links created normally by Cargo are allowed for this executable; source files retain the original stricter single-link rules. The executable is not invoked merely to obtain its identity. The entire declared source is rechecked after the build.

The original test helper already supports `HEPTA_COGNITIVE_TEST_CODEX_EXE`. Only the full-Agentd gate receives this explicit absolute path to the just-observed source-built binary, with the original inherited value separately recorded. Before and after the full test its identity is compared again. The fix stages do not receive this test-scoped override. Original `CODEX_SANDBOX*` values are untouched. Explicit build-identity environment values are observed without inventing an exact clean release identity or relabelling the private derived Git HEAD as the research commit.

## Test scheduling delta

The three source replacements preserve every original scenario and assertion. Two compound objective-input tests are split into six independent scenarios, retaining both old entry names and adding four. This increases source-level expected full-package count by four, subject to the actual nextest inventory. It does not reduce the package selection or mark any test ignored.

Each individual scenario still has the original nextest 60-second termination and one retry. The old six scenarios shared two test-process windows; the new six entry points each receive one such window. This changes the sum of scenario scheduling windows and must not be described as identical to the old two functions' aggregate time allowance. The full Agentd stage remains capped at 7,200 seconds.

The new nextest group matches exactly three named fleet tests and permits one member at a time. It addresses cross-process scheduling; the original process-local static semaphore could not coordinate nextest workers. Internal fleet waits, production lifecycle logic and assertions stay unchanged. The source and actual logs support these bounded changes but do not prove that scheduling was the only cause of every observed timeout. The next real gate must establish the result.

## Failure and final evidence

An ordinary source/build/test/output mismatch records failure and prevents later stages. Genuine old failures and any new partial application remain in distinct namespaces. Source snapshots are saved before every stage. Final status, diff, tracked/untracked sets, complete source closure and all scoped-fix changes are retained even after a stage fails when the existing normal budget permits. A mismatch outside the 17 declared changed paths prevents success. `publication_ready` remains false; root alone reviews and applies any publication.

The controller does not add an independent successful receipt around a failed normal. Whole success still requires every new stage, final source collection and the genuine formal normal to succeed with complete output. External hard termination may leave only a durable prefix, which is not success.

Author activity: source reads, standard-library metadata/hash/ZIP/TOML and Python AST/compile only. Zero H calls, Cargo invocations, Rust tests, numerical or model calls.
