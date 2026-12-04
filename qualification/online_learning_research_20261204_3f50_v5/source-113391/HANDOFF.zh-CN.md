# 113391 精确 Neuron 基线与 Stage A 支持材料

## 已完成的字节恢复

固定父提交为 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`。`source/` 包含该提交 Neuron 子树的全部 165 个跟踪文件，1,642,155 字节；每件实际正文的 Git blob、模式、大小均与固定索引相等，并由实际正文独立重建 8 个 Git tree，最终 Neuron tree 为 `5086f880351f43359b0e18888112e884d6a67ba4`。

`dependency-envelope/source/` 包含 69 个支持文件：原 infer-core 全部 20 件、types 全部 37 件，以及原 workspace Cargo.toml/lock、Rust toolchain/format 配置、Cargo 配置、nextest 配置、justfile、3 个原脚本和 AGENTS.md。完整支持文件为 944,645 字节，并由实际正文重建 13 个子树节点。其 infer-core/types、`.cargo`、`.config` 顶层 tree 都等于固定 113391 和 main494 对应 tree。所有重要配置与原 main494 对象相同。

Stage A 的 7 个源文件仍是原 prefmt 冻结 `974ca0cc4e8a6f910ef4e05547f7f0cd8c9492b39310b2ba61d1a4d873e3ebe5`：6 个修改路径的 before 逐字匹配此完整固定父树，1 个 preview 测试文件在父树中确实不存在。恢复不产生新的源码版本、编译结果或测试资格。

## 可直接交给唯一执行者的路径

- 原完整 Neuron：本目录 `source/codex-rs/hepta-neuron/`。
- 原支持配置与直接本地依赖：本目录 `dependency-envelope/source/`。
- 原 A 冻结：`/tmp/hepta-cell-audit-3f50/training-async-owner-source-v1/stage-a-prefmt-v1/`。
- 原门计划：`/tmp/hepta-cell-audit-3f50/training-async-owner-gate-plan-v2/PLAN.json`。
- 当前静态发现补充：本目录 `TEST_DISCOVERY_ADDENDUM_V2.json`。

`TEST_DISCOVERY_ADDENDUM.json` 的第一版把原 PHASE 环境变量名字缩写错了；已保留原件，并在 V2 改回实际常量 `HEPTA_TRAINING_CRASH_FIXTURE_PHASE`。该文档修正没有修改或运行原测试。

## 准确的闭包边界

三个实际 Cargo manifest 的本地路径依赖链是 Neuron → infer-core/types、infer-core → types；types 没有本地路径依赖。这里恢复了这三个包的全部跟踪正文和原配置，未物化完整工作区、外部 registry/Git 依赖或 Rust 工具链。

原 workspace Cargo.toml 仍有 190 个成员模式及原 path/Git patches；不能删掉成员或改写 workspace 来把此小包伪装成原完整构建。唯一执行者需要从既有逐字节核验的完整源/锁图准备实际 Cargo metadata 和选定编译闭包。此处的 source recovery 不替代那一步。

固定 113391 与 main494 的 codex 顶层元数据差异包括 Neuron 和 hepta-automation。后者 Cargo.toml 已实际读取，blob 与 main494 完全相同；其余 automation 生产正文未在此恢复，也没有被声明相同。原 scripts tree、Cargo/lock、toolchain/format 配置及本片直接依赖都已明确核同。

## 原门与实际测试发现

静态扫描完整 154 个跟踪 Rust 文件，没有发现 ignore 或 cfg_attr(ignore) 标记。这个结论只属于源扫描；原 nextest 真实发现、平台过滤与实际通过数仍待执行。

保留原 `just test -p codex-hepta-neuron --offline --test-threads 2`，原 local profile 的 30 秒 × 2 超时、一次 retry、原全部断言和工作量。两项 A 新测试必须真实被发现和执行。两个原进程父测试均不可用单独 child 的空运行成功代替：

1. `cell_head_training::tests::crash::actual_process_exit_preserves_unknown_and_exact_completed_readback`：父进程分别驱动 admitted/completed 阶段，child 实际 exit 42，随后冷读原文件/witness、比原结果并拒绝第二次 fit。
2. `journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame`：父进程用真实路径启动原 child，实际 commit 后 exit 0，再冷开并核原 checkpoint。

原 selected formatter 必须使用真实 `scripts/format.py::rust_file_command`、原 owning Cargo edition/toolchain，不从空 diff 声称完成格式门。正常顺序仍为格式和实际字节冻结、原完整 package tests、原 fix、final fmt。若后置工具改字节，单独记录映射，不能把较早 tested identity 静默贴给新字节。

当前 A、B1、B2 都是 SOURCE_ONLY；没有新增 native、Cargo、rustfmt、Bazel、模型或数值实验。当前 10270 资格源/target/cache 均未改动。本包作为后续独立 A 资格的精确输入，不借用其他组件的测试结果。
