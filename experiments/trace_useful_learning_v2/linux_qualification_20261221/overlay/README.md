# §9A + §9B Linux source overlay

Date: 2026-12-21 (America/New_York).

This package recreates the reviewed published-parent and fixed-anchor state source in a **new directory**. It includes both original patches and three complete original source inventories. The 89,845,216-byte baseline source archive is an external pinned input already present on ROG; it is not duplicated here.

**Current qualification:** the exact script completed one source-only assembly on main, job `1a29beef65b-d253-7ae8`, exit 0, with all three complete worktree inventories and Git trees equal to their pins. This package does not claim a new Rust test, Linux functional PASS, installed parent, generation-3 candidate, or publication.

At handoff, the separately owned ROG baseline worker had reported 49 of 57 tests passed followed by signal 15, with eight tests unfinished. That baseline is **not PASS**. Its authoritative terminal status and cause investigation belong to the baseline owner. No cancellation cause is inferred here. **Do not start the proposed 9AB Linux gates until root resolves that concrete blocker and authorizes the next execution.** This package performs no automatic retry or scheduling.

## Exact sequence

| Stage | Repository tree | `codex-rs` tree | File/symlink paths |
|---|---|---|---:|
| Original combined baseline | `ee850c3f8d29da5bac7260d9399b173acfb3f6f8` | `0040786aab89b22d17cdd5331437fe5abdd838ad` | 13,585 |
| Apply original §9A patch | `5729c54b10935e7030c2d6b58b2fa47c6c72dc8b` | `c08390009d692f44e1f194abfd721649198aba5d` | 13,590 |
| Apply original §9B patch | `8a93482db2f40823ed85ddbdb7a16adedb122411` | `0c6ac7368da92e1b0d6964357a185526cdf1ad88` | 13,594 |

The two patches must be applied in this order. Neither is regenerated or altered by this package. Source tree identities refer to the exact exported repository, including its research-document snapshot; they are not an assertion about the latest remote commit or upstream ancestry.

| Input | Bytes | SHA-256 |
|---|---:|---|
| External `combined-source-ee850c3f.tar.gz` | 89,845,216 | `48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7` |
| [Original baseline manifest](manifests/00_baseline_ee850.json) | 4,207,075 | `c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3` |
| [Original §9A patch](patches/01_published_parent_9a.patch) | 67,754 | `ab8a714f2c0b955c5385b8b1241fbc16446730c4b215f3e1d76f228ad0f5295b` |
| [After §9A manifest](manifests/01_after_9a_5729.json) | 4,085,994 | `228ed3829f223e6ba63c590d6cf69fb7e6385e97f19aea488caae00158d25201` |
| [Original §9B patch](patches/02_fixed_anchor_state_9b.patch) | 46,380 | `f82744d62bc2d2af1be09a6f2e6210801766714e8262739b8343170eb274c8a3` |
| [Final §9B manifest](manifests/02_after_9b_8a93.json) | 4,087,202 | `11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94` |
| [Assembly script](apply_overlay.py) | 16,455 | `c7dece371f559afadcb9b56fa52b7b7d3b38fe98cb5dc6c2cd0045ad9019c842` |

[INPUT_STAGING.json](INPUT_STAGING.json) preserves actual source paths, copied input identities, test names, and repository guidance identities. The baseline manifest uses `git_blob_sha1`; the later inventories use `blob`. The script normalizes this field internally while preserving every input file's original bytes.

## What the script verifies and writes

`apply_overlay.py` uses the Python standard library and an explicitly selected Git executable. It runs no Rust compiler, model, fitter, scientific experiment, test, network request, publisher, or source mutation outside its newly created output.

Before creating output it verifies every manifest and patch pin, the complete baseline archive SHA/length, all 15,313 tar members, and all 13,585 source file/symlink content hashes, Git blob IDs, and execute modes. It rejects absolute or noncanonical member paths, traversal, duplicate members, hard links, special members, and unexpected symlinks. The sole original symlink is `codex-rs/vendor/bubblewrap/LICENSE -> COPYING`; it remains a symlink to the in-tree regular file.

The output must be absent, have an existing canonical parent without symlink ancestors, and avoid the known running/original source roots as well as the package and archive input directory. Existing output is an error, not an invitation to resume or overwrite.

Extraction uses newly created regular files. It preserves Git execution modes, normalizing regular filesystem permissions to 0644 or 0755. It then independently enumerates and checks the complete actual worktree. Git initialization and all Git object writes occur only inside the new source. The exact baseline inventory is force-added with NUL-delimited paths, retaining original tracked paths that match ignore rules. Git environment/config overrides and external hooks are disabled for these subprocesses.

A local baseline snapshot commit `6f79615c292f8b4d14a08ce9fef936804d74b5fd` was produced in the main validation. The script labels it a local snapshot, without upstream ancestry. Each patch is passed from its already verified in-memory bytes to `git apply --check --index --binary -`, then applied. Each stage must match its full actual file roster, SHA-256, Git blob, mode, complete tree, and `codex-rs` subtree.

On success, `RESULT.json` is created in the new output alongside `source/`. On any failure, the process exits 1 and preserves its new partial directory; where possible, it writes `FAILED.json` with `completed: false`. Do not reuse a partially created output. External acceptance requires **exit 0, no error, all three verified stages, and the exact final manifest/tree**, rather than trusting a success-looking field alone.

## ROG application command

Expected package location after transfer:

`/home/qian-qi/hepta-linux-9ab-d01ae8c518bc-v1/input/overlay-9ab-v1/`

The existing pinned baseline archive is:

`/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1/input/combined-source-ee850c3f.tar.gz`

The following command is supplied for the coordinated future source assembly; it was **not run on ROG by this handoff**:

```sh
/usr/bin/python3 \
  /home/qian-qi/hepta-linux-9ab-d01ae8c518bc-v1/input/overlay-9ab-v1/apply_overlay.py \
  --baseline-archive /home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1/input/combined-source-ee850c3f.tar.gz \
  --output /home/qian-qi/hepta-linux-9ab-d01ae8c518bc-v1/assembly \
  --git /usr/bin/git
```

The receiver base directory exists after transfer; `assembly` must not exist. The resulting source location is `assembly/source`. All preflight checks are built into this command. Optional `--preflight-only` reads and verifies the archive/package without creating output or claiming Git assembly; a successful preflight does not replace the three-stage application result.

The original running baseline source, target and Cargo home remain at `/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1/`. The handoff never writes there.

## Planned, unexecuted Linux qualification

Only after root's decision on the baseline cancellation, the gate owner can establish a new source, a new recorded temporary root, and a separately coordinated target/cache plan. A new target such as `/home/qian-qi/hepta-linux-9ab-d01ae8c518bc-v1/target-linux-rust196` keeps ownership explicit. Any warm cache reuse/clone must be recorded after the previous owner is terminal; this package neither creates nor mutates a Cargo target or Cargo home.

Use the unchanged repository `just test`, not raw `cargo test`. Run from `assembly/source/codex-rs`; the parent `justfile` sets the working directory and executes the ordinary Nextest wrapper. The proposed additional platform scope is:

```sh
just test -p codex-hepta-agentd --test decision_replay_binding \
  -E 'test(ridge_training::published_parent::)' --locked --offline

just test -p codex-hepta-agentd --lib \
  -E 'test(fixed_anchor::codec::tests::)' --locked --offline
```

The first filter covers eight §9A tests and seven §9B tests, including the nested fixed-anchor module. The second covers two codec units. These are source-derived expected counts, **not results**. Actual test discovery, PASS/FAIL/skips/retries and full raw logs determine qualification. No baseline worker, route or CLI test is silently relabelled as a §9B test.

Known ROG tool identities are preserved in [ROG_BASELINE_GATE_PLAN.json](ROG_BASELINE_GATE_PLAN.json) and [ROG_BASELINE_TOOLCHAIN_AND_ABI.json](ROG_BASELINE_TOOLCHAIN_AND_ABI.json), copied from the original owner's actual records. Those documents describe the separate baseline, not a new overlay execution.

| Tool/configuration | Recorded value |
|---|---|
| Python entry | `/usr/bin/python3`, 3.14.4 (owner observation) |
| Rust toolchain | `1.96.0-x86_64-unknown-linux-gnu` |
| Rust compiler | `1.96.0 (ac68faa20 2026-05-25)` |
| Cargo | `1.96.0 (30a34c682 2026-05-25)` |
| Rust/Cargo entry | `/home/qian-qi/.cargo/bin/{rustc,cargo}` rustup shims |
| `just` | baseline `tools/bin/just`, 1.51.0, SHA `b73359690704c2aaa0cdfb5b262e6fbf819a8be8cdea2d87565dd441dc7b3f8d` |
| Nextest | baseline `tools/bin/cargo-nextest`, 0.9.137, SHA `c30eb94a67e43308fafce4c755fe65f23798e0a4182111013dd5274ef1150b7a` |
| Compile jobs | `CARGO_BUILD_JOBS=2` |
| Normal `just test` | `RUST_MIN_STACK=8388608`, `NEXTEST_PROFILE=local` |
| Repository local profile | inherits one retry and 30-second × 2 watchdog; preserve its exact configuration |
| Scheduling | record actual Nextest behavior; `--nocapture` ignores requested `--test-threads 2` in the baseline |

The currently available Codex CLI was built on desktop for the original combination. It is not a §9B CLI build. No refreshed CLI identity is asserted or needed to claim this source assembly.

## Evidence and interpretation

[MAIN_ASSEMBLY_RESULT.json](MAIN_ASSEMBLY_RESULT.json) records the actual Git commands, all stages, exact input hashes, Python 3.14.3 on main, Git 2.54.0 (Apple Git-157), and output path. [MAIN_ASSEMBLY_JOB_STATUS.json](MAIN_ASSEMBLY_JOB_STATUS.json) is the authoritative terminal record: exit 0, no timeout/cancel, no stderr, complete 6,454-byte stdout. The associated launch and raw output are preserved.

Measured source-assembly cost was **13.118273750005756 seconds wall**, **3.710509 seconds process CPU**, and **8.535322 seconds child CPU**. These are samples before final result fsync/printing. They measure archive verification, extraction, Git and full-tree checking only, and imply no model-training or Linux test speed claim.

The existing §9A/§9B Mac gates remain separate sealed evidence: published-parent tests, then 44 integration passes with two existing skipped tests and two codec passes, followed by scoped fix/fmt and exact source identity checks. This handoff does not rerun those Mac gates or modify their original packages.

The source retains the precise §9A/§9B contract: `CurrentPublishedRidgeParent` is published, not installed; cumulative moments retain the fixed original g1 anchor and actual g2 published-source closure; same-Decision conflicts reject; owners are re-read; checkpoint recovery needs an independent expected identity. The V1 first-hop fitting guard remains closed. These files introduce no descendant authorization, g3 production fitter, install/adoption owner, or implicit permission.

The source-only assembly result closes the reproducible handoff step. Actual Linux qualification remains pending the separately recorded execution decision and future gate results.
