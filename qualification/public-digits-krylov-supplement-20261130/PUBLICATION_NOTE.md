# Publication base and exact source reconstruction

This supplement is published as additions on Dense PR #7614 for review. Its execution evidence belongs to the historical measured source below, not the complete #7614 integration tree or current main. The previously frozen qualification payloads remain unchanged.

## Three distinct source identities

| Identity | Meaning |
|---|---|
| `168f2c9aa87749614cc785654cc31369d0aa02f0` | Actual local historical base of the measured worktree. The new example, protocol and harness were additions on this base. |
| `d28e19fb275915ec6336ca8c0e2a4d87ad871975` | Upstream full-checkout base from which archived measured source can be reconstructed. |
| `efb8a3a80181220351141cae2caec328cbb78b3c`, tree `10c6f026f5f85d1e8b95d218538391c71f1935bc` | Dense PR #7614 publication base, checked through GitHub and the matching local tree. This is the review stack, not the measured complete integration tree. |

A GitHub commit lookup for historical `168f2c9a...` returned HTTP 422, `No commit found for SHA`. Reviewers must not be required to fetch that local commit. This does not establish why it is absent remotely. Reconstruction uses upstream d28 and the actual archived bytes instead.

The original 20 publication paths are additions absent from the Dense base. They do not overwrite the old `digits_head_compare.rs`, library implementation, manifests, lockfile or dependencies. This note and `PUBLICATION_BASE_REVIEW.json` are additional publication documentation, outside the already frozen 19 payloads and their `DELIVERY.json` index.

## What actually ran

Qualification ran 159 tests: 156 original library tests of the historical source and three new example tests. All passed, with zero skips. This differs from the later integrated Neuron tree containing 227 tests; it is not a whole-current-main test claim.

One original release/locked ELF ran seven qualification children and the fixed 21 measurement children. All 28 completed successfully. Unsuccessful iterative checkpoints at 16 and 32 iterations remain in the cost and result records. The measured ELF has 4,159,272 bytes and SHA-256 `dd41f7d21f93d389c22074f9254aa9593fccaeb61b1491034a59e887c6797602`.

After execution, `just fix` made one automatic divisibility-expression change, an explicit equivalent iterator rewrite removed a remaining lint, and `just fmt` formatted the new files. The exact changes are retained in `MEASURED_TO_FINAL.patch` and `SOURCE_MAP.json`; they are not described as formatting alone. No test, build, training or benchmark was executed after final fix/fmt. The measured ELF remains bound to archived measured source, not final formatted source.

The old heldout results had already been observed. This is a supplemental optimizer comparison, not a new blind evaluation. The approximately 1.26–1.29 paired complete-child CPU ratios against CG/PCG are a separate experiment from the earlier approximately 24.4 ratio against 4096-step steepest descent. Timing records from the two ELFs are not pooled.

## Why d28 plus the archive reconstructs the measured source

A complete Git comparison between d28 and local historical 168 contains exactly six changed paths, all under `codex-rs/hepta-neuron/src`. Their historical bytes were checked against the corresponding archived `measured-source` files:

| Historical change | Path | Archived/measured SHA-256 |
|---|---|---|
| Addition | `cell_head_artifact.rs` | `d65ade8cc64a3cab265ec71479a21f5423ede088c1a4bd28a3c3e3f7dbd010dd` |
| Addition | `cell_head_artifact_tests.rs` | `1ee1516c2153ee6f7fa9d5e7c3568b6dc159dea986b558fd5c2745896578229d` |
| Addition | `cell_head_ridge.rs` | `5577da3296672053003bcf6315c43423af9e42dacb69cb583b036331eaeae126` |
| Addition | `cell_head_ridge_solver.rs` | `4e5f56e734d10fd05afb3dce12d1116a0a224dcd1983c53c976ab6a41435b4c6` |
| Addition | `cell_head_ridge_tests.rs` | `8ea2c38a1b4f3e3b9daaa585c5227d3eeaf79eb9ce7cf7f2aa0660038e949e6c` |
| Modification | `lib.rs` | `a6e33bb4005a3f34cb2eade47b5685d6a0f45fdc9996bfe295cc0ec76cbee610` |

The archive contains 107 measured-source files totaling 1,440,477 bytes. All 107 hashes and sizes were verified. The 94 files already tracked by historical 168 also matched their Git blobs. All 84 tracked Rust source/manifest paths in the three local numerical packages are included, together with the five new example files. The exact 99-entry `results/NATIVE_SOURCE.json` source inventory is a subset of those 107 files. The other eight preserve repository instructions, test/format wrappers, the original README and source-preparation context.

The local numerical packages are `hepta-neuron`, `hepta-infer-core` and `hepta-types`. A complete d28 checkout supplies the remaining original workspace metadata and target entrypoints; none differ between d28 and historical 168. A sparse or reduced workspace with fabricated manifests is not an equivalent reconstruction.

The Dense review base has later additions and formatted versions of three dense implementation files. Its dependency package trees, workspace manifest, lockfile, package manifest, Cargo configuration and toolchain configuration match the historical numerical dependency closure. The difference review is recorded in `PUBLICATION_BASE_REVIEW.json`. This static comparison does not transfer historical test results to the complete Dense tree.

## Archive and input restoration

Use a new independent, full checkout at d28. Do not overlay the publication branch or an active worktree. Verify that the new checkout is clean and its HEAD is exactly d28 before copying archived files.

The archive next to this note is `QUALIFICATION_EVIDENCE.tar.xz`:

- Size: 507,696 bytes.
- SHA-256: `1d415dfd0d6720f4781ba6a6fb01483f6f25f6275bca18133c2df5fa230aa5cf`.
- It contains 472 payload members plus `PAYLOAD_MANIFEST.json`.
- The payload manifest SHA-256 is `39485a1be1a8a462c885d70d77e1a4b38d8f2818c861a1c1cfcffc0b0bc31f03`.

Extract into a separate new evidence directory and verify every member against `PAYLOAD_MANIFEST.json`. Copy the 107 paths from `measured-source/` onto the d28 checkout using `evidence/MEASURED_SOURCE.json` as the exact copy list. Verify each copied path's SHA-256 and size afterward. Use `measured-source`, not `final-source`, and leave every other checkout file at d28.

Use extracted `original-inputs/` as the harness `--original` argument. It includes all ten files pinned by the frozen protocol, the old parent artifact and costs, and the actual old measured `native-source/codex-rs/hepta-neuron/examples/digits_head_compare.rs`. The old example belongs under `original-inputs/native-source/`; adding it to the reconstructed package would change the enumerated source inventory.

Reconstruct the current source inventory exactly as `run_supplement.py::sources` does and compare it to the 99 entries in extracted `results/NATIVE_SOURCE.json`. This includes all `.rs` files recursively in the three local packages, their manifests, the four Cargo/toolchain configuration files and six frozen protocol/harness files. There must be no extra Rust source in those packages. Original-source files and protocol inputs must pass the unmodified harness checks. The 107-file overlay is sufficient for these source checks; Git HEAD remains d28 with a verified overlay, not historical 168.

## Independent re-execution procedure

These commands describe a future independent reproduction. They were not executed during publication-base review. Read the restored repository instructions first. Use Rust 1.96.0, the original `just`/nextest workflow, unchanged lockfile and profiles, and a cache containing the locked dependencies. The actual build receipt records compiler commit, LLVM version, platform and source identity. Existing scripts use `--offline`; dependency preparation must not change lockfile or manifests.

Choose new absolute paths for reconstruction, extracted inputs, target, build receipt directory and results. The latter two directories must not exist. None may be inside frozen original inputs. Never overwrite the historical results. In the commands, `repro_study` is the restored checkout's `qualification/public-digits-krylov-supplement-20261130` directory.

From the reconstructed checkout, run the scoped original test command with an independent target and one build job:

```sh
CARGO_BUILD_JOBS=1 CARGO_TARGET_DIR="$repro_target" just test --locked --offline -p codex-hepta-neuron --lib --example digits_head_krylov --retries 0
```

Use the restored scripts for a fresh build and new run:

```sh
python "$repro_study/build_supplement.py" --original "$repro_inputs" --target "$repro_target" --out "$repro_build"
python "$repro_study/run_supplement.py" qualification --original "$repro_inputs" --binary "$repro_target/release/examples/digits_head_krylov" --build-receipt "$repro_build/BUILD_RECEIPT.json" --out "$repro_results"
python "$repro_study/run_supplement.py" measurement --original "$repro_inputs" --binary "$repro_target/release/examples/digits_head_krylov" --build-receipt "$repro_build/BUILD_RECEIPT.json" --out "$repro_results"
python "$repro_study/report_supplement.py" --original "$repro_inputs" --out "$repro_results"
```

The protocol requires CPU 0; the harness refuses if it is unavailable. The build/run scripts reject profile/Rust flags overrides, altered source/input hashes, mismatched ELF or build receipt, overwritten results and changed qualification bindings. Do not bypass checks or change thresholds, checkpoints or order to obtain a run. A new build needs its own actual receipt; all new children and failures remain in its new result directory.

Reconstruction establishes source identity. It does not promise that another build path, host or installation produces a bit-identical ELF or identical timings. Historical ELF bytes were preserved separately and are not in the small qualification archive. Protocol `base_commit` remains original source provenance; the script does not infer current Git HEAD. Record the actual d28-plus-overlay checkout identity for a new reproduction, rather than claiming a fetchable historical commit.

Running the publication branch directly is expected to fail the original numerical-source hash checks: the review base and final formatted files differ from measured bytes. This refusal is intentional. Use the verified reconstruction to reproduce; use the publication branch and `MEASURED_TO_FINAL.patch` to review final changes.

## Limits of the check

Publication-base and reconstruction checks were read-only Git/blob/archive comparisons. They did not rebuild or rerun tests, model fits, children or the report after final fix/fmt. They establish a reconstruction route and distinguish measured source, final source and publication integration. They do not establish whole-repository CI, production training, an advantage over all optimizers, or foundation-model scaling.
