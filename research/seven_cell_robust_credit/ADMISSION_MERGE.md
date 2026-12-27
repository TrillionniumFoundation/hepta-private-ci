# 同时重建普通任务的预算、清理和学习准入

[主干增量一](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/da77a48081114befb518ce4b39d357934a46c98e/research/cell_system_review_20261227/validation) · [增量二](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7719608ac61ad748381e56485fe8544000b9e02e/research/cell_system_review_20261227/validation) · [输入清单](admission_inputs.json) · [重建器](admission_merge.mjs) · [32 文件身份与分支差异](admission_result.json)

**两个候选的改动可以合并。** 研究分支已有带代次的准入读取，不能直接用主干候选的文件覆盖。这里提供从两个精确基底产生 Rust 增量的程序。没有替换正在使用的运行时。主线从上次 21,697 个路径新增两个提交，分别更改 62 和 40 个路径。按相同口径，第二个提交后有 21,792 个路径、366,094,043 字节。两个增量的全部变动文件都从确切提交读回。

## 逐层验证

1. 从 9f1ae428 恢复 [3bb 目标交接](OBJECTIVE_CHAIN.md) 的 17 个文件。应用 v4 预算核心的 12 个文件及后续真锁回归的 9 个文件，与一次性应用组合补丁的 17 个文件逐字节一致。另从 3bb 重建四个可塑性准入文件。
2. 预算组合补丁与准入补丁只有 state.rs 重叠。按原始文本唯一匹配并重算两侧行号。先应用预算或先应用学习准入，29 个路径的结果相同。随后重建 v5 新增的七项文件版本，分别在学习准入前后应用，最终 32 项均相同。四份源码包逐文件摘要均与重建结果相符。七个输入或上下文变体全部拒绝。
3. 对[研究分支原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/991bcb556aad8badfbe55f9a4ea2817b33749ce8/codex-rs/hepta-agentd/src)，只替换第一段差异开头那一行匹配上下文，使之精确匹配已有的 then_some。保留原有 admitted_generation 在同一把锁下读取运行状态与代次。两段修改在原文件第 629、925 行开始。三个测试文件与上游候选字节相同。生产方法委托已有 automation_admission_ready，既有参数和拓扑生产者走同一检查。

## 运行含义

把 Running、服务就绪、关键存储、撤销、必要端口、全局准入和未隔离视作七个布尔条件。从固定源码抽取两个谓词，对 128 种逻辑组合逐项比较。1 种共同允许，112 种共同拒绝，15 种由允许变为拒绝。四个新的单项拒绝条件分别是关键存储、撤销、必要端口、全局准入未就绪。没有断言全部组合在实际生命周期可达。检查时刻通过也无法证明落盘前状态一直有效。

v5 对准入失败作有限清理。只有本次新建、仍在初始阶段、修订号为 1、完整回执仍相符的运行才进入取消路径。已有的幂等运行保持原样。保留已发生的策略回执，无法推导出 attach 后任意失败的事务回滚。普通任务需要的独立信用、唯一账本写入方、生产者和下一次使用仍须单独验证。

## 重建命令

在含清单中三个提交的仓库内运行 `node admission_replay.mjs`。程序经 Git 读取固定提交，不读工作树中的同名 Rust 文件。加 `--research` 输出适配研究分支的四文件补丁，加 `--after-v4` 输出在 3bb 与 v4 之后应用的学习准入补丁，后者也已在 v5 之后比对。两份输出均只写标准输出。

本次用 V8 执行重建及负例，Git 输入来自固定提交文件与原始归档。未执行 Node 命令行包装、git apply、Rust 编译或测试。2026-12-27 15:25 UTC [第一门](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52124931418) 的 standard-gate 仍为 queued。该门本身只检验前置候选。即便后续通过也不能代替 32 项合并版本与研究分支版本的独立验证。
