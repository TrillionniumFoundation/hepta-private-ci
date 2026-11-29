# Runtime test binary prerequisites: candidate and evidence

## Candidate identity and scope

Baseline: `TrillionniumFoundation/hepta-private-ci`, exact PR #7396 head `d2728b75c8ecf0285f9876748ab8d622ccc2d151`.

The candidate changes three Python files: the planner entry point, a new focused runtime-binary helper, and additional tests in the existing dependency test entry point. The complete diff is 580 insertions and 4 deletions (584 changed lines). No Rust code, test assertions, selected package sets, workflow, threshold, retry, ignore, or branch protection setting is changed.

This addresses the four binary types supported by the observed failures and source calls. It does not claim that all 173 failing core cases have one cause or that any original Rust failure has already passed on the candidate.

## Explicit dependency table

| Selected test consumer | Cross-package binaries built before its tests | Source evidence at the exact baseline |
| --- | --- | --- |
| codex-core | codex; codex-code-mode-host; test_stdio_server; test_streamable_http_server | core/tests/common/test_codex.rs:752,900; core/tests/common/lib.rs:402; core/tests/suite/rmcp_client.rs:3749 |
| codex-app-server | codex; codex-code-mode-host; test_stdio_server | app-server/tests/suite/v2/executor_mcp.rs:145,288,431,671; code_mode_host.rs:38; the seven stdio callers classified independently for shard 2 |
| codex-rmcp-client | codex | rmcp-client/tests/streamable_http_test_support.rs:338 |
| codex-tui | codex | tui/tests/suite/focus_palette.rs:92; tui/tests/suite/resize_reflow.rs:589 |
| codex-hepta-infer-worker-host | codex | hepta-infer-worker-host/src/native_app_server_tests.rs:479-491 |

| Binary | Declared owner | Manifest and source |
| --- | --- | --- |
| codex | codex-cli | cli/Cargo.toml:9-11; cli/src/main.rs |
| codex-code-mode-host | codex-code-mode-host | code-mode-host/Cargo.toml:7-9; code-mode-host/src/main.rs |
| test_stdio_server | codex-rmcp-client | rmcp-client/Cargo.toml; rmcp-client/src/bin/test_stdio_server.rs (Cargo automatic binary discovery) |
| test_streamable_http_server | codex-rmcp-client | rmcp-client/Cargo.toml; rmcp-client/src/bin/test_streamable_http_server.rs (Cargo automatic binary discovery) |

All paths above are beneath codex-rs. The RMCP package's own integration tests already cause Cargo to build its own binary targets; only cross-package prerequisite edges are added.

The checked source blob identities are retained in the review session. Notable exact blobs: CLI manifest d45ac40321acadbd50dd402641ad94e34fa5fc3f; host manifest 685397aadfa0a681dcad1b2f84f3b9ae8964186a; RMCP manifest 6772ebe10fb650cb35e5706b59360aeba92aba58; stdio source 5ebd161921b9064444841d631835d4f51f78813e; HTTP source a0fc7b4f7cbbd0443a1df12a91fa7c8edc341a2e.

## Build and binding behavior

1. Only a nonempty actual test action creates a prerequisite plan. Plan-only, fmt, clippy, and empty shards do not run metadata or builds.
2. Commands select each declared owner with explicit `--bin` arguments, deduplicated across consumers. No owner is added to the test package set.
3. `cargo metadata --no-deps --format-version=1 --locked` supplies the actual target directory, owner identity, manifest, and target information from the same workspace.
4. Each required successful-build `compiler-artifact` must match the owner package ID, target name/kind/source path, and non-test profile. Its executable must be a real absolute file inside metadata's resolved target directory.
5. The audit payload records owner, opaque Cargo package ID, target, source path, actual executable path, target directory, and file SHA256. Duplicate contradictory artifacts, missing targets, wrong sources/owners, test harnesses, and outside-target paths fail before test dispatch.
6. Immediately before the original test command is started, the helper checks the path and SHA256 again. It passes verified paths in both supported CARGO_BIN_EXE spellings, and sets HEPTA_COGNITIVE_TEST_CODEX_EXE when infer-worker-host is selected. Arbitrary inherited values of these relevant variables are replaced; unrelated environment values are preserved and the complete environment is never printed.
7. A Cargo `fresh=true` artifact is acceptable: Cargo has recognized it as current for this invocation. The candidate does not claim every prerequisite was rebuilt from scratch, nor that a pre-dispatch hash prevents all possible later file changes.
8. Positive and signal build failures propagate and prevent test execution. Optional inner execution records remain separate per build. The official workflow's existing outer hepta_ci_exec invocation, limits, and artifact upload pattern remain unchanged.

## Selection and command preservation

The official 143-package plan was passed through the original and candidate algorithms. They returned equal shard payloads and equal original just test command arrays for every shard:

| Shard | Original and candidate package count | Runtime binary targets |
| --- | ---: | --- |
| 0 | 36 | codex; codex-code-mode-host; test_stdio_server; test_streamable_http_server |
| 1 | 36 | codex |
| 2 | 36 | codex; codex-code-mode-host; test_stdio_server |
| 3 | 35 | codex |

All four preserve coverage_digest `35d336a5ecce70c83426b2ef7cf824a8255b45b362dcc5bb24a6ebc434aaf003`. Full-workspace mode retains `just test --locked --workspace` and its existing empty-shard behavior.

AST comparison confirms that all 12 original planner definitions other than main are unchanged, as are all original dependency-test classes and their 33 test methods. The scope planner and its tests, execution recorder, run-nextest wrapper, justfile, and nextest configuration are byte-for-byte unchanged. Full command arrays, package names, and hashes are in preservation.json.

## Actual validation

- Original official Python entry point: `GIT_NO_LAZY_FETCH=1 python3 -m unittest -v scripts.tests.test_hepta_ci_scope scripts.tests.test_hepta_ci_dependencies`.
- Final semantic candidate result: **62 passed in 2.310 seconds**, comprising all 53 original tests and 9 new orchestration tests.
- Added coverage: actual action gating; unchanged four-shard selection and digest; target deduplication without owner tests; full-workspace behavior; build failure and signal propagation; separate optional execution records; artifact owner/source/profile/path rejection; declared owner manifest binding; verified environment overrides and mutation rejection.
- The tests mock Cargo metadata/build/test subprocesses and use real temporary Git repositories and files. They are orchestration regression tests, not a substitute for the original Rust integration tests.
- Pinned Ruff 0.15.13 formatted the files. Then the original `just fmt` recipe ran successfully from codex-rs using just 1.51.0 and the unchanged formatter support files. It exited 0. The three source hashes remained identical to the saved candidate blobs.
- `git diff --check` passed.
- An independent read-only review by chain_audit found no source-binding or Cargo schema blocker; no native build was performed during that review.

## Original Rust CI remains pending

| Official job | Original result | Relevant evidence |
| --- | --- | --- |
| 141374820388 (shard 1) | 2761 run: 2758 passed, 3 failed, 11 skipped | Three remote RMCP tests require codex; one direct missing-file failure, two mock-count secondary panics after the missing prerequisite |
| 141374820431 (shard 0) | 5839 run: 5662 passed, 177 failed, 14 skipped | Missing runtime binaries affect many core cases; infer-worker-host explicitly lacks its source-built codex path. The three exec-server failures and core large-output case have separate investigations |
| 141374820436 (shard 2) | 4700 run: 4689 passed, 11 failed, 16 skipped | Independent review classifies two direct code-mode-host failures, seven stdio failures, and two downstream host-start failures |

These results are official pre-candidate failures, not candidate successes. The original Rust suites and parameters must pass on the exact candidate in the original CI before these failures can be marked closed. No tests were canceled or rerun remotely and no remote gate was changed by this subagent.

Official run: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46271777565

## Saved artifacts

| Artifact | Git blob SHA |
| --- | --- |
| scripts/hepta_ci_dependencies.py | 9e8c66ebdfa8cb76497a1e53ef42c2885ec81a69 |
| scripts/hepta_ci_runtime_binaries.py | 96ddaaa079d549c89335b9af5868105df4c23be6 |
| scripts/tests/test_hepta_ci_dependencies.py | 570a6edaa530c4dd6f837e76cf78b523527886bf |
| runtime-binary-closure.patch | 17fa58fed17d96ad51cf7ad4eb1e17fc41405582 |
| python-tests-final.log | e3adea7e99b6ec45585d0efc23cf8c9bc4f23c8c |
| preservation.json | 8774741205cf57b7a93f3ad4fc62c09598d80cfc |

The source and these records are published as a separate stacked change on PR #7404. Its base includes the independent output-capture and Bash restoration fixes needed by the same original suites. The protected-main merge must wait until the prerequisite lands and the exact candidate gates pass.

## Executable hash boundary

The recorded SHA256 is checked immediately before the original `just test` command. The pinned nextest 0.9.103 sets its own `NEXTEST_BIN_EXE` values and does not overwrite `CARGO_BIN_EXE`; the original wrapper inherits the environment, and infer reads its dedicated source-built path. However, nextest internally runs Cargo to build tests. Feature unification can rebuild a binary at the same path after this preflight. The record establishes a current-source Cargo artifact before test dispatch; it is not an immutable-byte attestation of the executable at its eventual spawn and is not a PoUW proof. No source or assertion change is required to address this prerequisite-supply scope.

## Original runner-suite fixture follow-up

At the first runtime candidate `2a4ed583027552db0b9ae4571650e1871c7f0da3`, source-head job 141400685478 and base-merge job 141400685779 each ran 45 original execution-record tests: 43 passed, 2 failed. `WorkflowCommandBindingTests` copies the real planner into a temporary miniature repository but did not copy its newly imported sibling helper. The failure was `FileNotFoundError` before the original shell assertions.

Four added fixture-copy lines supply that exact helper. All original assertions, commands, timeouts, receipt checks and 45 test methods remain unchanged. The original discovery command then passed 45/45 locally in 7.657 seconds, followed by the original `just fmt` and whitespace check. Both complete official failing logs, the complete passing local log and source are retained in the gzip. This is additional runner verification; it does not close the native Rust failures.

A repository-wide search found one other copied planner fixture in `test_hepta_native_feedback.py`. Its original suite was then run before repair: 18 passed and 5 failed in 2.247 seconds, all before the intended test dispatch. The same four-line helper copy fixes it; 23/23 original tests passed in 2.871 seconds. AST comparison confirms all 15 original methods in the execution test file and all 23 in the feedback file are identical; the remaining runner-test files are untouched. Final formatting and whitespace checks passed. The current source delta is five files and 592 changed lines: the original 584-line implementation plus eight fixture-copy lines.
