# 保留 main 的 Cell 写入隔离与分化恢复约束

日期：2026-12-30，America/New_York。

## 已核实差异和本次整合

本轮学习集成基底为 `32c1e8994c032c138af25712ddc6b752fdcdc00c`。同日冻结的 main 为 `8f76f94205906ce70aeb6d8c558cb5b1524d609b`。完整枚举两个 `codex-rs/hepta-neuron/src` 目录，得到 main 中 36 个新增或有差异的文件；另有本轮新增的 head/campaign/trajectory 文件，仅在学习分支存在。

发现的实际兼容问题是：学习分支仍使用旧 `CellStateOwnerV1` 和 Sparse 专用的 `propose_cell_update`，而 main 已实现泛型更新、`require_writable`、`PartitionFenced` 和 inference-only 角色检查。直接把学习分支视为主线替代版本会遗漏这些已有约束。

本次按 main 原 Git blob 引入 34 个源文件，包括原生实现和其原回归。对 `lib.rs` 只增加 2 个模块和 5 个导出；保留全部本轮学习接口。对 `head_learning_contract.rs` 保留本轮版本，其与 main 的差异仅是新增的统计身份摘要。未替换 Cargo 依赖，未覆盖已封存的训练、负结果、原生验证记录或来源身份。

## 恢复的原有行为

- 学习提案在 learner 接触前和返回后都检查实际 owner 可写性。fenced 或不确定的 journal 不得继续准备、推理、重置或提出更新。
- `propose_cell_update<K: CellKernelV1>` 沿用原核类型，不把 TemporalTrace/Mixed 强制转换为 Sparse。
- inference-only 角色在调用 learner 前拒绝训练更新。
- TemporalTrace V2 的分化材料保留完整 Q61 原始状态和显式局部坐标顺序；原 source、children、generation、归一化、encoder、来源 frontier 和 writer epoch 均验证。
- 所有 child 由一个受见证的 genesis frame 安装；冷恢复从原字节和原 witness 恢复，不用新生成状态代替旧结果。
- 父级 fence 通过实际 journal 持久化，精确重试返回原结果，旧准备 token 和重新打开后的父分区仍受隔离。其他未冻结分区继续遵守原共享存储边界。
- 已有 Sparse/CJ03 日志格式和只读入口保留原兼容约束；新的 genesis 头不伪装成旧格式。

这些是上游已经存在的实现，本次工作是防止集成退化。它们没有授予路由切换、模型接纳、FinalUse 或支付权限。分化后状态精确保留也不等于新能力或自组织收益。

## 审查与验证范围

已逐段审查原 owner fence、journal append/replay、typed split、genesis 和调用 gate 的差异；逐文件按冻结 SHA 回读来源。复制的原回归包含父 fence、跨进程恢复、故障、typed journal 和 inference-only 场景。

本次提交尚未执行新的 Rust 测试。正在验证的上一批 32c 代码不受本分支影响；本整合将使用同一 Mac 原生验证队列核验实际编译、原 Neuron 回归与受影响 Agentd 调用方。此前其他分支的通过记录不算成本次结果。

这是限定 Neuron 子树的兼容整合，不是整个 main 的合并。其他 crate 的 `CellStateOwnerV1` 实现必须在编译和调用检索中检查；不得用默认允许的方法绕过新接口。详细原 Git blob 映射见 `UPSTREAM_NEURON_FENCE_SOURCE.json`。
