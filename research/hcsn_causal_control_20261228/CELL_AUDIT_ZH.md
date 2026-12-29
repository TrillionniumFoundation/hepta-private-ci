# Hepta Neuron、Cell 与 RSI 的接口审查

核对日期为 2026-12-28。此处核对公开的 hepta-private-ci 特定接口及关联研究分支。主线源码定位固定在 [6f9c1d5adba582098378573a56cee66a112c15ec](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec)。分支数值按各自冻结报告列示，本次没有重跑这些历史 Rust、HIA 或 GPU 实验。新增 CPU 直接赋权实验在[本目录报告](RESULT_ZH.md)。

## 应共享什么，什么必须独立

保留一个不可变、带代次的事件编码器，为同一次输入多个消费者共享一次表示。每个 Cell 保留独立的可编辑读出、状态、来源与撤回记录。跨事件的时钟、观测可用时间、输入缺失、重置边界要显式记录。可寻址长期记忆独立保存。PFT 可协调参数编辑及保持约束。具体动作须由完整候选集、预算和外部执行许可决定。模型输出只能提出候选。

[CellRoleV1](../../codex-rs/hepta-types/src/cell_role.rs#L26-L38) 有 11 项。[CellDefinitionV1](../../codex-rs/hepta-neuron/src/cell_types.rs#L50-L59) 实际持有 SparseConfig。新增角色绑定必须保留旧结构的回放语义。以下分工是设计映射。

| 功能族 | 当前角色 | 需要的输出与独立检验 |
|---|---|---|
| PERC | Representation | 有来源和缺失掩码的事件表示。检验跨域迁移与前端冻结后的退化。 |
| MEM | MemoryRead | 可寻址读写、作用域、撤回和慢记忆。与精确键值表比较，清空短期状态后测旧知识。 |
| PRED | Predictor | 只用当时可见信息，输出预测分布、误差和校准。对照当前值保持、简单滤波和隐状态清空。 |
| CTRL | Value、Decision、Planner、Router | 同合法动作集下的净效用，含计算、等待和通信。保留零动作、拒绝与慢路径。 |
| VERIFY | Evaluator | 来源、残差、范围、保留集及越界证据。独立判定由候选生成者以外的主体完成。 |
| ACT | ActionProposal | 具有身份、时限和最终内容摘要的提案。核对真实外部结果与崩溃恢复。 |
| LEARN | Plasticity | 逐细胞信用、可修改子空间、保留约束、父代和实际下一次消费。 |
| 横切 | Communication | 有限消息、停止、开销和撤销。做同预算、同度重连与断边消融。 |

## 已核实的数值与运行边界

| 主线源文件 | 接入要求 |
|---|---|
| [SharedEncoderOwnerV1](../../codex-rs/hepta-neuron/src/shared_encoder.rs#L204)、[CellHeadV1](../../codex-rs/hepta-neuron/src/cell_head.rs#L14-L23) | 单次 encode，Q24 幅度 ≤ 8，共享最多 4,096 个 Cell，宽度 ≤ 4,096，head 至多 16 个动作、262,144 个参数。 |
| [PinnedQ24ProjectionV1](../../codex-rs/hepta-infer-core/src/pinned_projection_v1.rs#L27-L28)、[运行时](../../codex-rs/hepta-neuron/src/runtime_types.rs#L22-L27)、[borrowed buffer](../../codex-rs/hepta-infer-core/src/stem_feature_binding.rs#L185) | 前者源宽 ≤ 1,024、输出 ≤ 512。运行时输入 ≤ 512、调制量 ≤ 8。借用视图不发放权限。宽 2,048、2,560 须完整投影并单独版本化，禁止静默截断。 |
| [population](../../codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs#L136-L169)、[最新 native bridge](../hcsn_continuation_20261228/editing/native_bridge/RESULT_ZH.md) | 前者仍用 IdentityEncoder。后者已接原生投影、缓存、共享和两头，45/45。7 步新 tiny 前向，0.1B 仅回放保存输出。16 行全投影与整数参考一致，原生两头回显和取反，价值为 0、不确定性为 1。无策略校准证据。 |
| [Agentd main](../../codex-rs/hepta-agentd/src/main.rs#L128)、[canonical 入口](../../codex-rs/hepta-agentd/src/state.rs#L654-L674)、[学习生产者](../../codex-rs/hepta-agentd/src/plasticity_learning_producer.rs) | 读取的 main 安装 product runner，canonical 组合还要求 invocation provider。真实 façade 存在，未从这里确认普通 HCSN 请求已走完生成、回执、信用、编辑、采用和下次消费。 |
| [V1 分片](../../codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs#L119-L146)、[PFT 候选](../../codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs#L132-L196) | V1 是 2～16 个逻辑 owner，每个 1 片，单片 ≤ 64 MiB，限 F32LE、F64LE。三档 F32 最低需 7、31、60 片，后两档不能整模经 V1 提交。PFT 上传还须真实求解与前向证据，现成解析读出不能冒用该身份。 |

建议在保留 V1 的前提下，新增逻辑 owner 与物理块分离的协议。完整验证张量名、形状、dtype、连续覆盖、权重版本、来源与读取时的实际字节。发布必须证明 worker 真实使用对应版本。数值比较还要覆盖量化后的完整父子差值、全轨迹合法动作和成本。

## 关键分支与门槛

| 冻结来源 | 需要保留的证据与反例 |
|---|---|
| [直接记忆 1452730c](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/REPORT_ZH.md) | 三档均有真实 MEM 替换、11/11 角色知识和 132 次 HIA 调用。紧凑读回误差为零，稠密路径约 1e−4。角色名读回不足以证明任务能力。 |
| [Cell system b073e59b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b073e59b2c8c4a06d680304eb31aad740c9994cc/research/cell_system_continuation_20261227/README.md) | 受控 NDU 前缀、worker、双 WAL、journal 与 canonical 续接，四库 870/870。缺独立评价仍拒绝。T5 等步长递归信用差值区间跨零。T6 高预算 24/24 正收益，低预算误拒 512 次。均限有限开发实验。 |
| [Cell federation 4f1bcfc6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f1bcfc65bfbc5e95c70d19cd353fc3bc4189ed5/research/cell_federation/continuation_20261228/README.zh-CN.md) | 已有受控 CAS 竞争、代次 1→2 和下一次真实物理执行。旧对象失效及撤销被测。独立用户长期消费、HCSN 基座正式接入另验。 |
| [Cell utility fbf3d23e](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fbf3d23e3d16394ffd75e7f087d4aaff8a7daeab/research/cell_utility/circuit_transfer/README.md) | 142 条评分请求的分组均值，新边 27.21%，单入口 27.42%，联合岭 39.50%。不能从节点数推断互补收益。 |
| [Cell training ffed4b5a](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffed4b5a8c067eefc77d51a6c8c85dfecc419137/research/cell_routing_20261226/PROGRESS_2.md) | 九臂、36 定向比较、两种环境律和三种样本组合得到 216 个条件，四项联合下界过门数为 0。独立配对观察仍为 512。 |
| [七细胞 f564ad39](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG130_PLAN.md) | 登记了 16 路交付时限复测。预先登记不计作已通过。 |

## RSI 最小验收

按[执行合同](../../docs/learning/CELL_EXECUTION_IMPLEMENTATION.md)及[规模矩阵](../../docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json)，先用同一次普通请求串联获准输入、实际前向、目标与候选动作、外部回执、逐 Cell 信用、不可变候选、独立选择、许可采用或明确拒绝、冷启动下一次使用。再测试无更新、固定与学习路由、单头、共享与重复编码六臂，在 1、8、64、256、1,024、4,096 个逻辑 Cell 上计时、计费、检查旧代拒绝、队列公平和恢复。新旧参数或状态的组合都需全轨迹重放。

最后分开父代模型和改进器。固定父代 P0/P1 与改进器 I0/I1，交叉交换做四臂，同信息、预算和未接触的任务族。至少两个后继代保留旧任务并改善独立未来净收益，才有把增益归给改进器的依据。以上是验收设计，尚未取得这些生产证据。
