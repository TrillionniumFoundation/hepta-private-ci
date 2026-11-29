# Infer issuer process fixture review

This directory records the original failures, the local execution boundary, and the candidate collection checks. [`evidence.tar.gz`](evidence.tar.gz) contains the complete local logs, baseline reconstruction audit, original patch, and official execution-artifact extraction. [`source-manifest.json`](source-manifest.json) fixes the six candidate source hashes; [`evidence-manifest.json`](evidence-manifest.json) fixes the archive hash and member list.

## Scope and evidence status

Tested source base: `7c6318e719abaaa89b66e76bfccb43838e7dcca1`, tree `171496afaf7e9942bc5cc19d606fe130308b58a5`, in `TrillionniumFoundation/hepta-private-ci`. Publication parent: `a4f7ad5974ec15713dc0c0492dd11009de2cd90b`, tree `024c02484fe9b8556bfae02a7b9eb4e311665e2e`, branch `fix/macos-ci-readiness-20261129-c157`. The official complete parent tree was read and all six affected paths were compared: the three existing blobs are identical, and all three new paths are absent in both bases. This verifies patch applicability; it does not claim execution at the newer full parent. Six source/build files change (**284 insertions + 94 deletions = 378 changed lines**); production `final_use_authorizer.rs`, production security policy, all deadlines, CI configuration and skips remain unchanged.

This repairs the size of a test peer, not a demonstrated production authorization defect. The original positive test used its own large Rust unit-test executable as the issuer. It computed its initial digest, then production code computed that executable's full digest before and after the grant exchange. The request remains subject to the unchanged 30-second maximum. Official failures show a request timeout, but no per-stage tracing proves which phase exhausted that deadline. A subsequent official musl job passed the original fixture, confirming the failure is not deterministic.

## Official baseline

The initial #7404 run `46276442041` at `a8af90a0478262933f23d105fa05c1eab07c5f70` failed this original test in Linux GNU job `141388767119` and musl job `141388767140`:

`final_use_authorizer::tests::linux_connected_peer_is_bound_before_and_after_grant_exchange`

Both show `Error: "final-use authority request timed out"`, with 45 passed / 1 failed, 49.77 seconds for the unit-test target. Their result may be shared through remote execution; these are not claimed as independent timing trials. The newer musl job `141399810387` succeeded according to root's fresh official review. No deterministic production failure is claimed.

Official GNU execution artifact `15315984578` records the failing executable as:

`bazel-out/rbe-fastbuild/bin/codex-rs/hepta-infer-worker-host/hepta-infer-worker-host-unit-tests-bin`

- Size: **506,469,792 bytes** (~483 MiB).
- SHA-256: `5d3bdd1ec7a9b0b7a21d52839f4f7b57f6c71dac6fb0ba88f8697c7cfefd75d9`.
- Failed TestRunner action: 49.864 seconds, remote, not cached, exit 101 / NON_ZERO_EXIT.
- Artifact ZIP SHA-256: `1ff3623a0bc6d7ee15ffaa947866ba6d643ac182ad85185b6f1e35f138a89069`.
- The action's path says `rbe-fastbuild`; exact Rust compiler profile flags were not available in the extracted command arguments. No Cargo-profile equivalence is assumed.
- The three source-proven full hashes imply about 1.5 GB of executable reads. A proposed ~20-second initial hash is only an inference and is not reported as a measured stage.

Full original logs and parsed artifact evidence are preserved separately. Native candidate results are to be added only after actual execution.

## Exact preservation map

| Original component | Candidate | Preservation |
| --- | --- | --- |
| Linux-only positive case | `tests/final_use_process.rs`, same test basename | One lib test moves to one integration test; no original case is dropped. |
| Protected temp root and socket | Root mode `0700`; `process-bound.sock` mode `0660` | Same ownership and permission checks in production. |
| Issuer process | Dedicated `test_final_use_issuer` process | Socket peer is now a small executable. Production obtains actual socket PID/UID itself. |
| Initial expected pin | `/proc/<ready-child-pid>/exe`, `/proc/<ready-child-pid>/cgroup`, host boot ID | Pin describes the actual issuer instead of assuming parent/child cgroups match. |
| Proc text canonicalization | `[u8]::trim_ascii_end()` | Original loops while `u8::is_ascii_whitespace`; both remove exactly the maximal ASCII-whitespace suffix. |
| Issuer UID | `rustix::process::geteuid().as_raw()` | Same expected owner. Production connected-peer check is unchanged. |
| Timeout | `Duration::from_secs(30)` converted to milliseconds | Original `MAX_ISSUER_TIMEOUT` is 30 seconds. Production deadline unchanged. Readiness and child cleanup have separate 30-second bounds outside the request. |
| Signer | `SigningKey::from_bytes(&[45; 32])`; signer id `authority-owner` | Same real Ed25519 signer and verifying key. |
| Authority state | temp `authority-state`, epoch 9, revision 1, empty revoked set | All original config values preserved. |
| Binding | Same subject UUID, destination `provider:codex-app-server`, request `[41; 32]`, scope `[42; 32]`, payload `[43; 32]` | Exact expansion of original `binding(41)`. |
| Grant | revision 1 head, nonce 11, no denial; expiry now +60,000 ms, not-before now -1,000 ms | Exact original shared signing fixture. `grant.signing_bytes()` is still signed and verified. |
| Request protocol | schema 1, `runtime.codex.turn_start`, deny unknown fields, max 16 KiB | The extracted fixture preserves original field order, checks and messages. |
| Response protocol | Same schema/revocations/optional signed grant/denial, u32 framing and flush | Original signing body extracted into a generic stream fixture; no authorization stub. |
| Core assertion | `authorizer.claim(expected.clone()).await?`; `token.enter(&expected)?.matches(&expected)` | Same exact-binding assertion and `process-bound token lost its exact binding` failure. |
| Both identity captures | Original production function called unmodified | Full executable hashing, PID/starttime, UID, cgroup, boot ID and before/after snapshot comparisons remain. |
| Peer lifetime | Signing task returns its stdin handle; test drops it only after claim and token-entry assertion | The actual child stays alive through production's second process capture; EOF then ends the peer, whose success is checked. |
| Other tests | Six remaining tests in this file keep their original bodies | `serve_once` is the only changed remaining helper: accept/split and delegate to the same signed fixture. |

The relay is pure `std`, accepts one Unix socket, forwards bounded request/response frames, and waits for control-pipe EOF. It does not sign, generate grants, interpret authorization, cache hashes, retry requests, extend deadlines, or replace the production client. The original signed fixture now serves both the retained unit tests and this integration test.

## Cargo and Bazel collection

Real `cargo metadata --no-deps --locked --format-version=1` succeeded. Its package record includes:

- Existing `hepta-infer-worker` binary.
- New declared `test_final_use_issuer` binary.
- New integration `final_use_process` test target (`test: true`).

Cargo's integration target builds same-package binaries. Bazel `defs.bzl` reads `DEP_DATA` from `@crates//:data.bzl`, which is generated by the existing `crate.from_cargo` extension in `MODULE.bazel`. Once generated, the macro emits each binary and includes same-package binaries in integration-test runtime data and `CARGO_BIN_EXE_*` mappings. `tests/*.rs` is the existing integration glob. The sole BUILD addition gives the integration compilation access to its included shared fixture source.

The actual original `just bazel-lock-update` recipe succeeded with exit 0 (78.894 seconds) using the supported system-CA startup option. It produced no `MODULE.bazel.lock` diff. Actual Bazel query also succeeded. It generated `:test_final_use_issuer` and `:hepta-infer-worker-host-final_use_process-test`; the latter includes the new binary in `data`, supplies `CARGO_BIN_EXE_test_final_use_issuer`, and includes the shared fixture in `compile_data`. The saved `bazel-generated-infer-data.json` is extracted from the real generated `@crates//:data.bzl`, whose SHA-256 is `1dcdc4ceb13acf6af475e3640920fcac07d3a97df67a99927b3a5905474c5f18`. The first attempt failed at the embedded JDK's environment CA trust, before package collection could complete. Bazel explicitly ignored the first retry's `JAVA_TOOL_OPTIONS`; that failed attempt is retained. The supported retry adds only `--host_jvm_args=-Djavax.net.ssl.trustStore=/etc/ssl/certs/java/cacerts` through a temporary out-of-repository launcher while invoking the original `just bazel-lock-update` recipe. It uses the existing system Java trust store without weakening TLS validation or altering repository configuration. These are successful lock/collection checks, not a passed Bazel test execution. Static macro inspection is not substituted for execution.

## Release packaging boundary

This follows the existing Cargo/Bazel fixture-binary convention used by RMCP test servers. It is **not** structurally a Bazel `testonly=True` target: `codex_rust_crate` emits ordinary `rust_binary` targets. A generic `cargo build --workspace --release` may build fixture binaries. The claim is specifically that the established production release packaging does not select or ship this helper.

- `.github/workflows/rust-release.yml` explicitly selects `codex`, `codex-app-server`, `codex-code-mode-host`, `codex-responses-api-proxy`, and platform-specific `bwrap`; builds and archives only selected binaries.
- `.github/workflows/rust-release-windows.yml` uses the explicit primary/app-server binaries and Windows sandbox/helper set; the new fixture is absent.
- `scripts/codex_package/targets.py` defines only `codex` and `codex-app-server` variants; `scripts/codex_package/cargo.py::source_binaries_for_target` adds only the established code-mode/sandbox helpers.
- No release matrix, archive list, package variant, feature, CI selector, ignore or skip is changed.
- The package remains `publish = false`. The non-Linux helper entrypoint exists only so the normal target graph compiles on the existing matrix; the original case remains Linux-only.

## Candidate verification

The actual `just test -p codex-hepta-infer-worker-host --test final_use_process` command completed compilation, then failed: 1 test run, 0 passed, 1 failed, 0 skipped. The original local profile made two tries; both failed immediately because the child reported `Operation not permitted` and the parent saw readiness EOF. The command exited 100. The real built helper was spawned, but local execution did not reach the production grant exchange or its pre/post identity assertions. Full log: `just-test-process.log`.

A single independent minimal AF_UNIX / SOCK_STREAM control in the same exec sandbox failed with errno 1 at **socket creation**, before bind or listen (`unix-bind-control.json`). No sandbox change, skip, alternate execution route or deadline change is used. The original fixture was invoked once with its original source and the original just entrypoint: `just test -p codex-hepta-infer-worker-host --lib -E 'test(final_use_authorizer::tests::linux_connected_peer_is_bound_before_and_after_grant_exchange)'`. It also failed with EPERM before the exchange, exit 100, 0 passed / 1 failed / 45 filtered out, with the unchanged local profile making its normal two tries. The script temporarily removed all three new source files from the worktree and restored all three modified files to HEAD; the recorded diff against HEAD was empty. A separate read-only reconstruction audit then captured status and Cargo metadata for that same original materialization: only the original library and `hepta-infer-worker` targets exist. Git status contains three deleted intent-to-add placeholders; the corresponding files are absent, and backups are outside the repository. It does not contain live new tests or binaries. The candidate was restored with byte-for-byte SHA checks in `finally`. This audit is explicitly distinguished from the timing of the single test invocation.

The produced native helper is 510,072 bytes, SHA-256 `357a2ad621f16c3d2f52c2b263881eff0822aa428c58b98ea5866a43b45b4f81`, under the requested Cargo debug=0 profile. This is an observed artifact size, not a speedup measurement and not a same-profile comparison to the official Bazel executable. Candidate Bazel size and official native execution remain unmeasured/pending.

The retained original pure pin-field case was then executed on the candidate with `just test -p codex-hepta-infer-worker-host --lib -E 'test(final_use_authorizer::tests::linux_issuer_process_pin_checks_each_field)'`: **1 passed, 44 filtered out**, exit 0. This also compiles the changed unit-test `serve_once` caller of the extracted signing fixture. It does not exercise or close the blocked process-exchange case.

Final `just fmt` succeeded. No tests were rerun after formatting. The final `just bazel-lock-check` succeeded using the same supported system-CA startup parameter; neither Cargo.lock nor MODULE.bazel.lock changed. `git diff --check` also succeeded.

| Check | Actual result |
| --- | --- |
| Candidate process-exchange just test | FAIL: EPERM before exchange, exit 100; 0 passed / 1 failed / 0 skipped |
| Original process-exchange just test, one invocation | FAIL: same EPERM boundary, exit 100; 0 passed / 1 failed / 45 filtered |
| AF_UNIX socket-creation control | FAIL: errno 1 before bind |
| Candidate original pure pin-field case | PASS: 1 passed / 44 filtered; changed unit fixture compiles |
| Cargo metadata, candidate | PASS: library + original worker bin + new helper bin + new integration target |
| Cargo metadata, original-source reconstruction | PASS: only original library + original worker bin |
| Original Bazel lock update | PASS with supported system trust store; initial TLS failures also retained |
| Actual Bazel target/data/env generation | PASS, real generated DEP_DATA and expanded rules saved |
| Final Bazel lock check | PASS; no lock diff |
| Final just fmt and whitespace diff check | PASS |

Full native command logs, Cargo/Bazel collection records, baseline comparison, formatter output and final source hashes are included in the handoff. The process-exchange gate is **not passed locally**. Formal Linux CI at the exact candidate head must run the moved case before acceptance; no Windows or macOS execution claim is made.
