# 同一真实 Memory 工厂的封闭 Readout/Tool profile（PRETEST）

本阶段仅抽取普通 namespace 的 Memory 初始化与冷恢复；未修改 Artifact publisher、软件 GoalError 数据域、Tool 子进程或当前冻结实验。`ResearchReadoutMemoryV1` 与 `ResearchToolStateMemoryV1` 是不同的封闭类型，没有互相转换；二者只共享同一实际 `HostCurrentCutMemoryV1`、权限注册表、独立 identity floor 与 current-cut 的原初始化/恢复实现。

Readout 的原目录、身份 schema、flat JSON 字段名及次序、workspace/custody 哈希域、Replay 参数族、lease 名、原根文件名与独立 frontier owner 名逐项保留。原 wire 作为 strict 内部枚举的 Readout 分支直接编码，不增加 tag 或 wrapper。原真实恢复测试新增旧 struct 序列化的逐字对照；通用 FileAuthorityFrontierStore 的 frame 只绑定原 JSON 字节和 owner 名，不绑定 Rust 类型名。

Tool 必须传入 `AuthoredToolStateRootV1`，并要求 namespace 的原 objective 等于 conditional-state-function-constraint。新 profile 使用独立目录 `authored-tool-state-memory`、新 strict wire 中的 `tool_state_root_sha256`、完整 typed Tool 参数 scope，以及独立的 source/admin/cut/lease 身份。打开时从原独立 floor 读取完整身份，与数据 JSON、原根完整字节、工作区与参数域精确核对。不存在的目录/current-cut 或半完成创建仍拒绝，不回退另一 profile、不重新初始化。

新原生测试应实际创建普通 Tool owner、写入明确 authored 机制文本（非 Tool Outcome）、获取 Replay、关闭并冷恢复原完整来源、执行真实撤回并确认拒绝，再检查缺失 current-cut 不能被补建。旧 Readout 测试还检查错误 objective 下创建 Tool 失败且不落目录。重复 Tool 创建与只打开另一 profile 都必须失败。两类实例使用原生命周期，不提供第二套授权或测试 signer 的普通入口替代物。

当前只有源码与只读校核：0 Rust 测试执行、0 Python 学习 child、0 新环境工具调用、0 forward、0 科学样本。Bazel 已包含本测试复用的原 request fixture，未增加新的编译时外部文件。下一 gate/just fmt 由父线按唯一冻结源码执行。本阶段不表示 normal Tool train/publish/next-task 链已完成，不授予 GoalError 标签、采用资格或 Hepta 方法优势。
