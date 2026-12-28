# 原生 Cell head 快照执行

新增 example 直接调用现有 CellHeadV1 与 SharedEncoderOwnerV1。输入为明确提供的 Q24 特征，输出保留动作 logits、value、uncertainty、abstain、输入与动作身份。请求大小、行数、维度、重复标识和严格 JSON 字段均受限制。

本次在集成源码上执行 just test -p codex-hepta-neuron --all-targets：320 项通过，0 项跳过。随后 scoped just fix 和 just fmt 均通过，两个新增 Rust 文件的字节摘要保持不变。实际基准 HEAD、overlay 摘要、命令与日志摘要保存在 GATES.json，完整输出以 gzip 原样保留。

Linux 的实际四臂执行由 Chain 独立采集，使用同一现有 head/encoder 实现与锁定依赖的构建子集。其 private archive 与成本记录由独立回读器保留；这里的 crate 测试不替代那些进程观测，也不代表真实用户或 foundation model 训练。

特征 driver 明确是 supplied_q24_features。接口不会把提供的特征重新描述成已训练 encoder，也不执行采用、部署或奖励。
