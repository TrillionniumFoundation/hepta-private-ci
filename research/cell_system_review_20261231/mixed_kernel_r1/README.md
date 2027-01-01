# Mixed Cell：Program 与 PhaseBelief 的冻结组合候选

本目录保存固定基线 `940591e536be9246361b7aa846f15993f1ac767b` 上的 8 文件候选、条件组合论证及独立审阅。生产改动是在既有 Sparse、Temporal、TemporalV2 分派中加入带类型的 Program 与 PhaseBelief；具体 kernel 的状态转移、信号、digest、sequence 和 encoded-byte 接口继续委托原实现。

[组合引理](MIXED_KERNEL_COMPOSITION_LEMMA_ZH.md)在固定配置、完整相同输入及正常执行条件下证明分派保持，有限序列由归纳获得。它明确给出跨分区、原 journal、原 deadline、外部结果读回和版本迁移所需的额外条件。[独立审阅](MIXED_KERNEL_COMPOSITION_INDEPENDENT_REVIEW_ZH.md)接受该限定论证。

六个新增用例覆盖 Program 与 Phase 各自的真实文件交错/恢复、错误状态或配置拒绝，以及 pending 原 operation 的晚到读回。8 文件已经过实际格式化并逐字回读；本快照尚未完成候选 Rust 编译、Clippy 或首次 crate 测试。锁定 workspace 依赖准备仍在进行，格式通过不能替代测试。[来源和状态清单](FORMATTED_SOURCE_CANDIDATE.json)记录精确原像与候选身份。

本目录是可审查的源码候选，未在此发布中替换活动的 `codex-rs/hepta-neuron` 源。五种 kernel 表示、七个功能族和十一种角色是不同层次；新增枚举分派不构成新增智能能力或系统 RSI。
