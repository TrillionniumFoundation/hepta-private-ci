# PFT / Neuron / Cell 学习消费链：固定版本审计与本轮修复

审计日期：2026-12-27，America/New_York。所有判断针对下列固定提交，未把专题检查称作全历史分支逐行审计。

## 1. 固定来源和当前实现

| 仓库/范围 | 已读取的版本 | 结论 |
|---|---|---|
| hepta-private-ci main | a09f6a410113eea200c5d4651d1c61d8dc7e0fea | 已有真实 shared-terminal owner 调用链；普通词表 PFT 消费尚未装入该 actor |
| PFT 当前研究分支 | 35d3c729b985037bdf7ddd71f49537a34dac9758 | 已有真实两片 F64 loader、computed φ、词表校正；仍接收独立 base logits |
| Trillionnium-Chain main | 660e56ddb933c9a30740599d86ea932d07dc6f5e | 现行文档明确要求复用 Hepta 既有 owner；正常产品任务尚未全链路接入 |

main 的 [shared_terminal_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 已有 ledger freeze、train、revalidate、publish、load、predict，预测还检查 cancellation 和 admission。不能沿用“没有真实调用者”的旧判断。其产品 resident family 和训练 profile 仍是既定 terminal-value 及 pen-phase 范围，没有自动接上 50304×9 词表校正。

[PFT parameter shard V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) 校验完整 stream、形状/encoding/owner 布局、generation 与 manifest，要求 2–16 个 owner、每 owner 恰一片、每片不超过 64 MiB。最大 raw 总量为 1 GiB，对完整 F32 是 268435456 个参数。这是当前接口容量，不能由研究多 chunk 文件自动提高。字节匹配也不等于 worker 的边界求解声明已被数学验证；[boundary candidate contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) 明确把独立数学/非线性回放留给 admitted host。

当前 [CELL_SPLIT_OWNER.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md) 仍说明未装入 canonical Agentd startup；[CLAIMS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/evidence/CLAIMS.json) 的 systemLearning、ndu、neuron 仍分别为 L0_STATIC、D0_SPECIFIED_ONLY、N0_METAPHORICAL。这些是证据等级，不否认已有数值组件。

[NDU FBSDE specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/learning/NDU_FBSDE_SPEC.md) 已明确 Z 不是参数梯度，仍需 justified unroll/adjoint/估计器；共同坐标、driver、单位、条件矩、真实终端结果与独立评价都不能省去。闭式可加统计或参数持有实验不能替代这些条件。

Chain 的 [HEPTA_HANDOFF.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md) 把大模型训练、任务权限、选择和最终消费放在已有 Hepta owner；链侧记录贡献/确认事实。本次审计没有对任何密码算法做分析，也没有把链确认当成模型质量证据。

## 2. 本轮关闭的具体接口缺口

原 [typed feature adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/codex-rs/hepta-agentd/src/pft_vocabulary_feature_adapter.rs) 接口是 `forward_hidden(base_logits, hidden)`。虽能保证 φ 从 supplied hidden 真实算出，base logits 仍由 caller 单独提供。配错 prompt、hidden 行、checkpoint 的 base 数组，在长度和有限性都满足时仍可进入数值运算。

本轮新增独立准入原始输出头的 producer，以及只接收 hidden 的 Agentd 组合 adapter。内部从同一不可变切片计算 head logits 和 φ，再调用已有真实 loader/correction。原始 checkpoint、词表、head bytes 均核对，返回前要求两个 producer 的 hidden 摘要相同。两个 lib.rs 的 module 与公开导出已在交付树中补齐。

实际一次 96 行资格全部通过：4,829,184 个 base logits 与独立 F64 公式最大差为零；校正后最大差 8.881784197001252e−16；φ 最大差 2.220446049250313e−16。旧 PyTorch F32 base 与新 F64 profile 最大差 1.6209744160278206e−5，预设逐元素浮点界最大使用比例 0.053123；base 和 corrected 的 argmax 都为 96/96 保持。14 个新拒绝检查、35 个原有拒绝检查及 11 个总体核对通过；总体核对包含拒绝检查汇总，不再相加当独立案例。

它关闭 supplied-hidden→head/φ→校正的同源计算条件。没有在线运行 Transformer，没有 CURRENT/actor 上线，也没有新的语义训练或未见数据收益。原兼容 API 仍然存在，生产 caller 必须显式迁移后才可受此新路由约束。

完整源、输出身份、冻结容差和成本在 `delivery/same_hidden_v1/`。原始科学输出、首次成功构建、格式化后构建和日志均保留。真实四 crate 与三个 Agentd helper 编译，完整 Agentd actor 未构建。

## 3. 仍需闭合的产品与研究出口

- 在线模型 owner 返回绑定 request、token position、checkpoint/generation 的 hidden 与结果，接入现有 CURRENT、withdrawal、expiry 和独立选择；不得另造一套 registry。
- 将本轮 additive consumer 接入实际 actor 的 resident family、加载请求和下一 generation 恢复，按产品入口验收；源码中存在 helper 不等于该入口已经启用。
- 原两机参数持有训练仍须 fail-stop/recovery 资格。既有 PREPARED/COMMITTED 交换之后本地提交不构成故障共识；在任一 owner 本地提交后终止可能造成版本分歧。
- 强度更高的真实模型表示学习、独立新队列平均/尾部/保护效用，以及数据提取、导数、通信、执行、持久化的总成本仍需实证。
- 本补丁重算 50304×128 输出头，增加每行 6,438,912 次乘加和约 25.76 MB 常驻原 head；这是明确的来源正确性收益与额外计算成本，不能直接宣传成训练加速。

## 4. 发布建议

由根代理从明确父提交 `35d3c729b985037bdf7ddd71f49537a34dac9758` 建立独立研究分支，按 `tree_entries.json` 创建原子 Git tree/commit，不覆盖持续变化的 main。四个产品文件包括必要 lib 导出；研究目录含复现工具、清单及原始收据。后续合并 main 时先确认既有 typed correction/features 依赖一并存在。
