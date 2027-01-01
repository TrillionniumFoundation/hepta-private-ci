# Standard main-workspace plasticity gate: closed

Date: 2026-12-27. Repository baseline: `90a03492417982213b6230476bd33c8f20499831`.

The real, unchanged main workspace completed:

```text
just test -p codex-hepta-plasticity --locked --retries 0
```

Exit status was **0**. Nextest executed **86 tests: 86 passed, 0 skipped**, including all six `generator_v3::context_tests` regressions. No retries were requested. Total command duration was 111.1815 seconds, including fresh dependency resolution and compilation; the nextest test phase reported 0.435 seconds.

This closes the previously recorded missing-Git-dependency gate for the scoped `codex-hepta-plasticity` test in the standard workspace. It is not a full-workspace test-suite result. The historical isolated run (86 passed) and its expected red regressions remain valid separate evidence; their historical logs are not rewritten.

## What ran

The repository's existing root `justfile`, `scripts/just-shell.py`, `scripts/run-nextest.py`, Cargo manifests, Cargo.lock, and nextest configuration were used unchanged. The actual working directory was `/tmp/hepta-cell-222d/repo`; `just` selected its ordinary `codex-rs` working directory. No direct `cargo test` command was issued by the investigator. The standard nextest workflow internally compiled its test binaries as usual.

Existing real tools were used from `/workspace/scratch/e683e72245d6/toolchain`. `CARGO_HOME`, `CARGO_TARGET_DIR` and `TMPDIR` pointed into this validation directory. Build jobs were limited to one, network retries to zero, and Cargo's HTTP timeout to 30 seconds. The inherited sandbox/network controls were preserved. Neither TLS verification nor any certificate/network security control was disabled or changed. No escalation, alternative endpoint, dependency replacement, path patch, manifest edit, or lockfile edit was introduced.

The preflight copied ten existing official crate archives into the private Cargo cache (1,050,728 bytes). Cargo itself then obtained the fixed Git checkouts and the necessary registry metadata through its ordinary network path.

## Exact fetched Git revisions

Each actual Cargo checkout was read with `git rev-parse HEAD` and matched a revision already pinned in the unchanged Cargo.lock:

| Dependency | Fetched and locked revision |
| --- | --- |
| crossterm | `45fecb9508105988f42fe6ff0441783ed3717f92` |
| tokio-tungstenite | `0e5b2d73aa18dd9f0a50ee9ff199d5aef7594186` |
| tungstenite-rs | `4fffad30fe373adbdcffab9545e9e9bf4f2fc19f` |
| rules_rust | `b56cbaa8465e74127f1ea216f813cd377295ad81` |
| nucleo | `4253de9faabb4e5c6d81d946a5e35a90f87347ee` |

A separate diagnostic using the ordinary Git CLI attempted a shallow fetch of the same crossterm revision into a private bare repository. That diagnostic exited 128 with `SSL certificate problem: self-signed certificate in certificate chain`. Its failure is preserved in `GIT_FETCH.json` and `git-fetch.stderr.log`. It was not used to claim successful fetching. The standard Cargo path independently completed all five fetches and the full scoped test run. No attempt was made to bypass or repair the CLI certificate error because it was not needed to complete this gate.

Cargo emitted an existing warning that the local `imbl v6.1.0` patch was not used in the crate graph. The command still completed successfully with `--locked`; no `cargo update` or manifest change was performed.

## Integrity and storage

Preflight and post-run SHA256 comparisons covered 289 files: Cargo manifests, Cargo.lock, the selected crates' Rust sources, and relevant runner/configuration files. **All 289 were unchanged.** `git diff --name-only` returned no tracked changes, and `git diff --check` returned 0. Pre-existing untracked research reports were not altered by this investigation.

At preflight `/workspace` had 37,859,328 bytes free, while `/tmp` had 2,899,841,024 bytes free. New Cargo cache and compiled output were kept in this directory on `/tmp`; post-run `/tmp` still had 2,582,683,648 bytes free. The run did not require a large workspace rebuild or consume the nearly full `/workspace` volume for new Cargo state.

The repository's unmodified nextest configuration places its JUnit result under the existing ignored workspace path `codex-rs/target/nextest/local/junit.xml`, independently of the Cargo target directory. That generated report was copied into this validation directory as `workspace.junit.xml`; no source file or configuration was changed to redirect it. Its run UUID is `abf88f35-373c-4eb0-9edb-3a58a846ec46`, which matches the captured console log. XML parsing confirms 86 cases and no failure, error or skipped elements.

## Evidence to retain

| File | Purpose |
| --- | --- |
| `FINAL_VALIDATION.json` | Compact final result and closure scope |
| `WORKSPACE_RUN.json` | Exact command, exit code, duration, output location, JUnit counts and integrity checks |
| `workspace.stderr.log` | Complete build and nextest output |
| `workspace.stdout.log` | Captured stdout (empty for this successful run) |
| `workspace.junit.xml` | Fresh 86-case nextest JUnit result |
| `PREFLIGHT.json` | Initial revision, 289 file hashes, copied archive identities and free-space measurements |
| `FETCHED_GIT_REVISIONS.json` | Actual Cargo checkout revisions |
| `GIT_FETCH.json`, `git-fetch.stderr.log`, `git-fetch.stdout.log` | Separate Git CLI diagnostic, including its certificate failure |
| `run_workspace.py` | The recorder used to invoke the unchanged standard command |
| `ARTIFACT_MANIFEST.json` | Sizes and SHA256 identities for the retained small evidence files |

Keep the small evidence files when integrating the review. Do not commit `cargo-home/`, `target/`, `tmp/`, or `crossterm-readonly.git/`. They are real local dependency/build state, not deliverables. No commit or push was performed by this investigator.
