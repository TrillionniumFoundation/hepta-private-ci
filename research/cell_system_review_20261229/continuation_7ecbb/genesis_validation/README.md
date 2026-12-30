# TemporalTraceV2 精确拆分：实现与验证

已闭合 bare V2 的 live owner → 完整 Q61 拆分 → 单首帧持久化 → 普通 population step → 另一 OS 进程冷恢复继续执行。新增 12 项回归纳入完整 380 项，全部通过。精度丢失变异真实触发断言失败；首轮编译失败及最小修复也完整保留。

六个可审阅提交已推送到 main，末端为 [c8ed4b55](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c8ed4b55da43c9161be5411b0a8474c326533a9f)。17 个最终源码的远端实际 bytes、长度、SHA-256 和 Git blob SHA 全部核验一致，见[发布回执](../delivery/TYPED_GENESIS_CODE_PUBLICATION.json)。

数学前提见[精确拆分推导](../TYPED_GENESIS_DERIVATION.md)。**父 owner 仍可继续写**；当前结果是冻结快照，生产切流需要 durable source fence、目标 ready 和实际路由切换。mixed/role-bound/HCSN 额外状态、真实训练模型及 RSI 净收益仍未由本实验建立。

当前仓库入口：[最终源码清单](v2/FINAL_SOURCE_MANIFEST.json)、[验证摘要](v2/VERIFIED_RESULT.json)、[修复与阶段审阅](v2/FIX_AND_REVIEW.json)、[完整成功归档](v2/validation-v2-results.tar.gz)、[首次失败归档](v1/validation-v1-results.tar.gz)、[证据身份](EVIDENCE_FILES.json)、[云资源兼容检查](RESOURCE_COMPATIBILITY.json)、[完整环境准备记录](SETUP_COMPLETE_RECORDS.json)。以下保留原交接说明，临时路径表示执行时来源；完整命令日志及最终源码在归档内。

## Original verified ROG delivery

The exact candidate passed the requested sequence on the isolated ROG checkout at `f8d3c710c68914cb44f01f45e4232b5bcf2cc19b`.

## Evidence identity

- Successful job: `1a2c284000c-49c7-17c45`, stable key `cell-typed-genesis-7ecbb-rust-validation-v2`.
- Authoritative state: `succeeded`, exit 0, not timed out or cancelled, complete durable output, terminal publication confirmed.
- Result archive: `validation-v2-results.tar.gz`, 108,115 bytes, SHA-256 `bd224c5587213885bc66957ad8c160e4a75a7c357149244ea1cb45cbe1e883e6`.
- Tested source freeze: `a00b0df89ce26f2c7642fa9c3d088a6920a120a4bcb765de2205488d0f7ca717`.
- Tested source archive: `1e65d0b4cb5e0eab8c8be3644e43538ab9c67e29e88f5048f9983cd4ab7132dc`.
- Executed wrapper: `d30da3544caa702e72f3ac283989cb8f887f56a9de0d0280ec11395f0915899b`.
- All transfer chunks, complete archive, every retained command log and all 17 final source files were independently read back and checked locally.

`result/final_source/codex-rs/hepta-neuron/src/` is the integration source directory. Its exact final hashes are in `FINAL_SOURCE_MANIFEST.json`. The tested, before-fix, after-fix and after-fmt hashes are distinct named snapshots in `result/RESULT.json`; do not substitute the pre-format archive for the final bytes.

`PROCESS_REQUEST.json`, `PROCESS_START.json`, `PROCESS_TERMINAL.json` and the complete `process.stdout.log`/`process.stderr.log` preserve the actual job request and terminal observation. `result/VALIDATE_REMOTE.py` is the exact executed wrapper. No root-repository Git action or publication was performed by this validation.

## Actual outcomes

| Gate | Exit | Actual outcome | Command wall seconds |
|---|---:|---|---:|
| Q24-roundtrip mutant | 100 | One selected test executed; one real state assertion failed; 379 tests excluded by the explicit filter | 4.779 |
| Restored exact candidate | 0 | 380 tests executed, 380 passed, 0 skipped | 11.982 |
| `just fix -p codex-hepta-neuron --locked` | 0 | Two automatic test-only clone removals | 12.949 |
| `just fmt` | 0 | Owning formatter completed | 0.329 |
| `git diff --check` | 0 | No diff whitespace errors | 0.007 |

The full suite's nextest execution interval was 7.152 seconds; the larger command wall time includes build/runner work. These are wall times, not aggregate CPU usage. There were no Rust test runs after fix or fmt.

The mutant changes only the exact-copy expression to a Q24 projection and re-expansion. Its failure is a runtime assertion in `exact_genesis_preserves_reachable_low_bits_and_population_cold_successors`, not a compilation failure. The wrapper's `finally` restored the complete original codec, then rechecked all 17 candidate hashes and all five protected hashes before the full run.

The process regression recorded producer PID `1676538` and consumer PID `1676544`, with final Q61 `[[24, 28], [-8, -2]]` and journal digest `e1daa50e4276e7b03e3db8d4815ce796282150b5697deb5517e7439a8a3edf0f`. The identical line appears twice because of `--success-output immediate-final`; this is one test run, not two experiments.

## Preserved first failure

The original v1 job `1a2c281bb72-49c7-17be8` compiled the test target and exited 101 after 6.573 seconds. It reported 26 instances of E0659 for a single cause: the core test file's glob-imported `assert_eq` macro conflicted with the prelude. No test executed, and this failure was not accepted as the counterexample.

Its complete archive is retained separately at `../hepta-typed-genesis-validation-7ecbb-v1/validation-v1-results.tar.gz`, 50,015 bytes, SHA-256 `618a0d1668290e084e0640f99b3963f96dd690bd766e5273f16686b461ae0216`.

The v2 source changed only one line before repeating the same gates: an explicit `use pretty_assertions::assert_eq;` in `cell_temporal_split_tests.rs`. That file's tested SHA is `601ea1bd1731de05e1da25000f10ff979ad011adf811c2112dd4f4374a0a58c6`. The other 16 candidate files retained their frozen bytes. Before overlaying v2, the wrapper verified v1's restored 17 hashes, rechecked the exact baseline Git objects or path absence, and checked the five protected files.

## Fix/fmt changes and warnings

Clippy's two automatic edits removed `source.spec.clone()` at the final use in two tests, replacing it with `source.spec`. Each single-edit reconstruction matches the independently recorded after-fix SHA exactly; details are in `FIX_AND_REVIEW.json`. Production files were unchanged by fix. Formatting then affected ten of the 17 files.

Two nonfatal test lints remained: `clippy::type_complexity` and `clippy::cloned_ref_to_slice_refs`. The existing unused `imbl` patch warning also appeared. The fix command passed; this delivery does not claim a warning-free build. No Cargo manifest or lockfile was changed.

## Reproducibility and resource scope

The request used CPU quota 400%, memory 4 GiB, nice 5 and timeout 1,800 seconds. The exact environment overrides were:

```text
PATH=/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin
RUSTUP_TOOLCHAIN=1.96.0
CARGO_TARGET_DIR=/var/tmp/hepta-test-82bfb0d6061d/target
CARGO_BUILD_JOBS=4
CARGO_INCREMENTAL=0
CARGO_NET_OFFLINE=true
CARGO_PROFILE_DEV_DEBUG=0
CARGO_PROFILE_TEST_DEBUG=0
```

Observed tools were Rust/Cargo 1.96.0, just 1.58.0, cargo-nextest 0.9.154, rustfmt 1.9.0-stable and Clippy 0.1.96. Full version outputs are retained. ROG was selected under the pre-existing resource compatibility review; this run does not claim a Colab or Kaggle allocation.

## Review and integration boundary

The final diff is 2,408 additions and 35 removals, 2,443 changed lines total, including 902 production lines. A dependency-consistent review split is contract/codec 445; durable journal 357; population wrapper 100; core regression 571; fault regression 529; process regression 441. The fault and process module hooks move with their files. Intermediate stages were not independently compiled; the validated final tree must remain byte-identical when those stages are assembled.

This closes the bounded bare-TemporalTraceV2 precision/persistence/normal-step/cold-reopen chain demonstrated by these tests. It does not establish mixed or role-bound migration, parent quiescence, production cutover, clock-epoch authentication, a trained HCSN model adapter, seven-family integration or RSI improvement. Full-precision future coordinate equality remains conditional on matching tau, mapped normalized drive and time increments. Tests exercise a deterministic model port through real owner and process persistence paths.
