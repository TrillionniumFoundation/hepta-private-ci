# 新 authored readout root 源阶段（未执行 Rust gate）

源代码独立于旧 ObservedGoalErrorModelV1：`FrozenSoftwareFeatureBasisV1` 严格保留独立特征协议的完整 encoder/base 原件；`AuthoredGoalErrorRootV1` 不接受调用方权重、均值、方差或校准。生成完整 3073 个 FP64LE 数值，1024 mean=+0、1024 scale=32、1024 coefficients=+0、bias=+0；32 是 sqrt(1024) 的固定尺度，不从任何数据估计。

新的 binary profile 为 `hepta.authored-zero-goal-error-readout.f64le.v1`，包括有长度前缀的初始化法则、完整 basis 原字节和全部参数。恢复先验完整 payload SHA，再按法则重新构造并逐字节比较；重哈希后的非零权重、旧 normalization、NaN 和 -0 仍不能进入 authored root。

生成的 V2 manifest 仅把此 readout 的常量初始化标为 DatasetIndependent。Qwen 预训练底座保留为完整外部冻结依赖，basis/base digest 留在 lineage；不声明其预训练来源独立或无数据。source_dataset_digests 为空、generation=1、无 predecessor。后续真实 native Dataset 训练必须产生另一 DatasetDerived 后代，不能改写这个 root 或复用旧 parent。

manifest 构造不签名、不发布、不授予 Replay/ModelUpdate、不采用。后续 source consumer 仍须实际执行的新 features-only 原件、当前 Memory/Dataset、ModelUpdate lease 和完整 Artifact publication/current/withdrawal 门。所有旧 V1、历史 trained head 及 shadow DENY_ALL 保留。

本阶段新增两个 Rust 测试（完整字节恢复与重哈希污染拒绝、外部 basis 与 manifest 边界），源码已注册，尚未运行。新 initializer 两个 source 文件已列入 BUILD.bazel compile_data。父线统一 package gate 前保持 PRETEST；没有新 model forward/program/训练或科学 cohort。

## 旧 parent 为何不能自动成为新 root

旧 `from_frozen_readout` 会复制原 TRAIN mean/scale/coefficients/bias。外部 parent manifest 需要原 `training_data_sha256`、`adapter_sha256`、`source_plan_sha256`、完整 checkpoint/readout 数值、encoder/base、runtime/device/objective pins，并要求原 Artifact 注册中的精确 payload/完整前驱、当前 signed CURRENT、实际 withdrawal owner。现有原件不能证明的来源不可用新 native 签名补成历史事实。

若继续继承旧模型，应恢复原外部训练样本、原 plan/adapter、参数和运行时记录，并按明确外部 DatasetDerived 模式登记；这仍不补出历史 native TRAIN custody。采用另需独立新任务、旧能力、校准与成本验证。新 authored 入口避开继承旧数值，不解除这些下游采用门。
