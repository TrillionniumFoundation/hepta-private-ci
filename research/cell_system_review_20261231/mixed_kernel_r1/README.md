# Mixed Cell：五种带类型内核已进入活动实现

本次提交把已完成实际资格的 8 个文件加入 `codex-rs/hepta-neuron`。`CellMixedKernelV1` 和对应 checkpoint 现含 Sparse、Temporal、TemporalV2、Program、PhaseBelief。配置、状态、digest、sequence、信号与 encoded-byte 接口继续委托具体内核；每个分区仍绑定原内核，恢复时拒绝错误状态类型或变化的配置。

## 实际结果

当前 neuron 源码基于 `b63d56340a6d74e00c911b47ea61b2954d67c285`，叠加这 8 文件后，`just test -p codex-hepta-neuron` 的锁定、离线、零重试执行实际 **516 通过、1 忽略**。全部六个新增文件日志/恢复用例各通过一次。随后限定 crate 的 Clippy 和格式化均退出 0，全部 11,879 个已测源路径字节保持不变；之后未重跑测试。Clippy 仍报告四项未改动上游源码警告，详见 [实际结果](ACTUAL_QUALIFICATION_R6.json)。

新增用例直接比较混合 owner 与独立 typed owner 的完整状态和回执，覆盖交错执行、drop/冷重开、错误 checkpoint 类型、配置替换、pending 原操作晚到读回及原截止时间。Program 的离散状态和 Phase 的真实时钟/四相后验得到保留。拒绝路径不写入新日志，不重新派发已经发生的外部操作。

## 版本与证据

[活动源码清单](QUALIFIED_SOURCE_R6.json)绑定全部 8 文件；[当前依赖闭包](CURRENT_DEPENDENCY_CLOSURE_R6.json)逐项核当前 crate、默认路径依赖、锁文件及 27 个外部 fixture。其他 workspace 模块和可选 feature 没有因此获得全量测试资格。完整原始归档由 Library 保管，公开保留 [全部 516 用例的派生明细](ACTUAL_TEST_CASES_R6.json)及[root原件复核](ROOT_ORIGINAL_READBACK_R6.json)。

原 R4 的首观察 Q24 断言失败和更早的编译失败均保留。[首观察引理](ZERO_ELAPSED_FIXTURE_LEMMA_ZH.md)说明固定 fixture 的正确前提。目录 `source/` 与 `FORMATTED_SOURCE_CANDIDATE.json` 保留此前发布的未合格 R3 快照，不能替代本次活动 R6 身份。

[组合引理](MIXED_KERNEL_COMPOSITION_LEMMA_ZH.md)及[独立审阅](MIXED_KERNEL_COMPOSITION_INDEPENDENT_REVIEW_ZH.md)给出固定配置、完整同输入下的条件保持论证。五种内核、七个功能族和十一种角色是不同层次；本次闭合异构状态组合和日志恢复，真实任务收益、HIA 业务采用与系统 RSI 继续需要各自结果。
