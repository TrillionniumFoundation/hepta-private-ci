# 真实 HCSN 生产端与固定 epoch 统计聚合边界

## 结论与本次资格范围

仓库已有可执行的 HCSN `StreamingRidge` 研究生产端：实际 `BatchedFlow.step` 生成冻结编码器特征，累积 Gram / 特征—目标矩阵，以解析正规方程生成独立读出候选。它有完整数值状态、成本日志、冷恢复以及 Rust 候选端口。无需重新创造一个同名的玩具生产端。

本次完成的是精确版本的源码定位、字节身份核验及固定 epoch 可合并条件推导。它没有执行新的 HCSN 训练，没有把原 unit fixture 当成真实任务收益，也没有实现或认证跨 owner 聚合。现有 Python 和 Rust 测试源码提供了原合同的验证入口；本文件不把读取测试源码记作本轮测试通过。

必须区分两棵源码树：

| 对象 | 精确版本及状态 |
| --- | --- |
| 当前 CellHead / shadow consumer | `3ffe1e370c2759322f6598b1221e11e7521f4c8e` |
| 已审 HCSN 生产端与候选端口 | PR #7149 的 `8b538954e3db0763b9eb24b6159d17b80f286f26` |
| 本次读取的 PR #7149 当前 head | `99da1c9fa36d134aea7f39be57b290cbad677089`；`backend.py` 与上行逐字节相同 |

在本轮集成参考 `3ffe` 树中，`cell_update.rs`、`hcsn_streaming.rs`、`hcsn_streaming_update.rs`、`hcsn_streaming_cost.rs`、`hcsn_recovery.rs` 这五条精确路径不存在。按 neuron / types / agentd 检索也没有该研究分支的 `CellUpdateRequestV1`、`CellUpdatePortV1`、`HcsnStreamingStateV1` 定义。当前存在的是 `HcsnShadowReadoutV1` 消费者。因此，下述端口是已存在的研究分支实现，不能声称已接入本轮集成树，也不能把整个旧分支当成当前 CellHead 实现直接覆盖。

## 1. 精确来源与可复用接口

`SOURCE_MANIFEST.json` 给出 14 个实际文件的完整 SHA-256、Git blob SHA-1、源码版本和获取位置。`SOURCE_AND_RECEIPTS.tar.xz` 保留完整原字节及连接器读取回执；它是源码证据包，不是新训练结果。

当前 `hcsn-readout-contract.json` 固定的四个 Python 源码 hash 均与本次从旧研究树取得的原文件相同：

| 实际文件 | SHA-256 |
| --- | --- |
| `qualification/hcsn_streaming/backend.py` | `da220cea8c907d041c86c001e56f4404a74d8121e089685661e7db8167735940` |
| `qualification/hcsn_streaming/request.py` | `641dda5e01dd4bbbf8cb0e3a8e7be710a34819ab26c60f0078712801980d88b8` |
| `qualification/hcsn_streaming/backend_tests.py` | `8a18b52ae60867d489b273f3c520b503f2886d682f913061b2a6b1927437ffaf` |
| `qualification/hcsn_adaptive/batched_flow.py` | `6910d146a9138ae5a109285a5c68102c870a248b1f69fe93f0b55c7789348495` |

其中 `backend.py` 的 Git blob 为 `a4c334f57435a78df66e4e917cd46faf7f4c93ff`，原文件 20,882 字节。上述摘要均由原字节计算并与消费者 contract 逐项比较。

### Python 生产端

`StreamingRidge.__init__` 只接受 CPU FP64 的确切 `BatchedFlow` 和带 bias 的 `torch.nn.Linear`，重建标准模块并复制已给参数，冻结 flow 和 active readout 的梯度。它同时保留实际 population、signed content、boundary 和整数微秒时钟。`observe(inputs, dt, targets, boundary)` 调用原 `flow.step`；有监督目标时，以实际返回特征拼接常数 1 更新统计量。`propose()` 求解并返回复制的候选读出，保持 active readout 不变。[原生产端](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/qualification/hcsn_streaming/backend.py)

状态 schema 是 `hepta.hcsn.streaming-ridge-state.v1.cpu-f64.erlang.population`。完整封装包括 parameters、backend、显式 `optimizer=NotUsed`、controller、显式不用 RNG、全部成本日志和 history。history 保存完整 FP64 Gram / cross 的 IEEE bit patterns，并明确没有保留过去 autograd tape。64 MiB 是完整封装上限；达到上限会拒绝，不会静默丢弃日志。

`snapshot()` 与 `restore()` 检查数值几何、有限值、计数、正规矩阵正定性和完整成本日志。恢复需要调用方独立持有的 checkpoint digest / binding，并保留 checkpoint 之后已经实际消耗的工作，记为 discarded，而非退回费用。恢复同一运行的数值状态不等于合并多个运行。[原恢复说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/qualification/hcsn_streaming/README.md)

### Rust 状态、候选与 owner

| 实际接口 | 已实现的责任 | 不提供的结论 |
| --- | --- | --- |
| `HcsnResearchStateCodecV2` / `restore_hcsn_research_state_v2` | 以外部保留的 binding、clock 和 checkpoint digest 恢复确切完整状态 | 不授权采用或更改 live model |
| `HcsnStreamingCodecV1` | 解码配置、完整 populations、clock、Gram / cross、controller 和费用；验证 `PopulationGrid` 时钟、geometry、正规矩阵及日志 | 不执行 PyTorch 数值内核；不认证工人自报的 source / runtime |
| `HcsnStreamingUpdateAdmissionV1` | 独立 request、recovery binding、base parameter digest、宿主实测 peak memory | 内存不能用 tensor size 或零值替代 |
| `HcsnStreamingUpdatePortV1::prepare` | 重验 sealed state、scope、generation、完整 request、dataset、冻结参数、实际已计费成本、资源上限；验证候选正规方程残差 | 不证明独立任务增益，不证明精确全局最优，不提供多 owner 统计 merge |
| `CellUpdatePortV1::propose` | 对确切已 admitted request 单次返回候选；相同端口再次使用会冲突 | 不发表 artifact，不授予 adoption authority |
| `propose_cell_update` | 检查前后 owner 的 scope / definition / frontier / writer epoch 未变化及 candidate 预算、参数范围、下一 generation | 不是 source ID 去重或全 epoch 聚合事务 |

`prepare` 检查的是 `(G + λP) Θ ≈ H`，每个元素的残差上限为 `1e-10 * scale`；注释明确它只是浮点方程一致性检查。候选携带 `DENY_ALL` 和 8 项 lineage：base checkpoint、base parameters、完整状态、cost journal tail、候选读出输入、完整 request、clock、最终 parameter artifact。原端口没有把任何新 JSON 字段当成认证的 source owner。[候选端口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/codex-rs/hepta-neuron/src/hcsn_streaming_update.rs)；[原 owner 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/codex-rs/hepta-neuron/src/cell_update.rs)

### 当前消费者与 plasticity 的区别

`3ffe` 的 `HcsnShadowReadoutV1` 固定七维特征的 `LegacyStepInitialActiveRisk` 观测律，完整 artifact 和独立 contract pins 必须吻合；其 authority 是 `DENY_ALL`。同一源码树也有 `PhysicalStepFullPopulationRisk`，两种观测律即使维度与别名相同，也不能混作同一个 Gram。该消费者不做训练统计聚合。[当前消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ffe1e370c2759322f6598b1221e11e7521f4c8e/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs)

当前 `PlasticitySufficientStatisticsV1` 是 eligibility / modulator / trust region 对应的局部 group delta 产物。其路径包含求均值的整数舍入、Q24 乘法、各组 clamp 与总 L1 收缩；这些操作不与分区求和交换。它没有以 CellHead 的有序 mask 生产 Gram / cross，不能仅因名称含 sufficient statistics 就把最终 group deltas 当作可加正规方程统计量。[当前 plasticity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ffe1e370c2759322f6598b1221e11e7521f4c8e/codex-rs/hepta-neuron/src/plasticity.rs)

## 2. 真实优化目标：bias 不正则化，损失没有除以样本数

把原 `observe` 的一行冻结特征增广为 z=(f,1)，把绝对目标记为 y。当前代码累积

\[
G=\sum z z^\top,\qquad H=\sum z y^\top,
\quad P=\operatorname{diag}(1,\ldots,1,0),
\quad (G+\lambda P)\Theta=H.
\]

因此当前目标是平方误差**总和**加上非 bias 权重的 ridge penalty。这里的 P 不是 I，bias 不被惩罚。带样本的 `G+λP` 必须正定；λ>0 本身不足以在零观察时为 bias 提供正定性，所以原代码禁止无监督样本的 `propose()`。

若分区 D₁,…,Dₖ 构成相同冻结数据集的无重复覆盖，则实数算术下 `G=ΣGₛ`、`H=ΣHₛ`。全局只加**一次** `λP`。把每个 owner 的 `Gₛ+λP` 直接相加会得到 `G+kλP`，已改变目标。候选 `Θₛ=(Gₛ+λP)⁻¹Hₛ` 一般不能通过平均恢复全局解。

若另设平均损失 `N⁻¹Σ||zΘ−y||²+λ||Θ_nonbias||²`，其正规矩阵变成 `G+NλP`。这是一份不同合同。共享每个 owner 的均值 Gram / cross 时，还必须保留样本数并做有权合并；不能忽略大小差异。

原 backend 拟合的是完整 readout 的**绝对目标**。本轮 Q24 `CellHeadV1` 的最多 32 维 masked delta、parent 保留条件、动作语义与量化规则是另一份合同。若对冻结 parent 拟合 delta，则 cross 通常改为相对 parent / 固定坐标贡献的 residual，正则化究竟约束绝对权重还是 delta 也必须重新声明。旧 `readout.bias/readout.weight` 全参数 mask 不能被默默重解释成 Q24 的 32 个索引。

## 3. 哪些数据可分区，哪些状态不能直接相加

统计量代数可加不要求样本独立；样本独立是某些效用检验的另一个假设。这里需要的是**同一份冻结 feature / target 数据**的唯一计数。下面分别讨论数据产生与统计合并。

| 分区方式 | 合并条件 |
| --- | --- |
| 不同独立 episode，各自从已声明初始状态开始 | 冻结同一 flow 参数、geometry、观测律、目标、损失、权重规则与 epoch；每个 episode 内按原顺序运行；可合并其 Gram / cross |
| 同一连续 episode 在时间上切开 | 后段必须接收前段实际 acknowledged complete state、时钟和 frontier；不能重新初始化后宣称还是原特征 |
| 已冻结、可验证来源的 feature rows 分区 | 同一 feature basis / parent / epoch，目标与权重一致，source event 唯一；可合并统计量，不需把最终 populations 合为一个状态 |
| 同一事件出现在重叠窗口或重放中 | 若合同学习单位是同一决策事件，只能计一次；若明确声明加权重复，则权重必须事前固定并被 epoch 约束 |
| 不同 episode 的最终 population / boundary / clock | 不能通过求和、平均、拼接 JSON 得到某个原 single-owner backend 的合法下一状态 |
| 改变 encoder、flow 参数、观测律、reset 规则、action / target 定义、mask 或 loss | 不能沿用旧 epoch 的 Gram / cross；需重新声明身份并重算或合法迁移 |

`BatchedFlow` 的特征取决于完整 population history、boundary、dt 和观测入口。仅固定网络权重，未固定或验证状态来源，仍不足以宣称独立重放得到同一特征。当前完整 codec 的 controller 还绑定固定 batch 的计数整除关系；多个 owner 的不同 batch、独立 clock 和成本 journal 不能伪装成一个旧 schema 的 controller。

允许两个不同决策使用重叠上下文不等于允许重复计费同一个决策。原始文本 hash 也不能单独定义学习贡献：不同获授权事件可以有相同内容，反过来同一事件的重编码不应变成新贡献。

## 4. 必须分开的 epoch 与 source 身份

建议新增聚合合同把共同的**语义 epoch**与每个 worker 的**来源回执**分开。现有完整 `CellUpdateRequestV1` 绑定 scope / agent / cell / run 和局部预算；把整个 request hash 当作共同 epoch 会把合法不同 worker 也排除。因此以下字段是最小设计要求，尚不是已实现的新 owner。

共同 epoch 至少绑定：

1. frozen flow / encoder / parent parameter artifact、generation、代码与数值 profile、geometry、完整 feature 名称与观测律；
2. 有序 action 或输出 namespace、target 构造与版本、训练来源准入规则、样本权重、loss、ridge 数值、bias penalty、SUM / MEAN normalization；
3. 有序 trainable mask，是否绝对权重或 delta，量化与溢出规则；
4. episode reset / continuation 规则、允许来源 cut、时间边界、授权与撤回语义；
5. 规范合并顺序 / 精确累加约定和资源上限。

每个 shard 仍需独立绑定实际 principal、来源 owner、episode / decision event IDs、源 ledger frontier、输入与 target 身份、完整起止状态 / 时钟、实际 request、费用日志、源码与运行时、stat bytes 和分区覆盖。hash 相等只说明字节一致；认证源 owner 与授权由现有可信 owner 提供，不能由客户端自填非零 digest 替代。

去重至少有两层：chunk digest 防止重复交付相同 chunk；全 epoch 的稳定 `source event ID + target role/version` 防止改 chunk 边界、改 run 名或重放后重复计入同一个学习事件。若定义源事件还需 owner namespace，namespace 必须由真实来源权威确定，不能允许提交者任意起名。

接受 shard 应是一次原子操作：验证 epoch / 来源与覆盖，检查所有 source IDs 未消费，合并统计并登记所有 IDs，发布新的聚合 revision；任何失败都不得只提交一半。一次单进程拒绝测试只能证明测试实现的原子逻辑，不能代替真实分布式 storage owner 的 compare-and-set、crash recovery 或认证资格。

## 5. FP64 数值限制与状态的正确复用

原 schema 保存 IEEE bits，支持恢复**相同顺序**后继续算；这不保证把样本重新分批或把局部矩阵求和后得到逐位相同的浮点结果。`(a+b)+c` 与 `a+(b+c)` 的舍入可以不同，`design.T @ design` 的内层求和也受分块方式影响。

可选的新合同包括：固定 epoch 的确定分区与合并顺序；或使用明确的数值误差与后验验收；或采用精确 / 超累加器并在最终规定位置舍入。三者提供的承诺不同。不能在保留原 FP64 schema 名称的同时宣称任意分区逐位不变。为 Q24 masked head 另做 checked integer 原始矩累加也是不同 profile，需独立界定 count、权重、乘加界与最终舍入。

保留 Gram / cross 也不能替代本轮 CellHead 的每个 guard 动作和 margin 检查。平方损失统计控制平均拟合目标；有限状态上的 argmax 约束及完整 Circuit 冷验证属于另一个验收合同。

## 6. 最小后继实现与保持 open 的依赖

有意义的最小路径是复用原 `StreamingRidge.observe`、原完整状态与独立 cost journal，新增只导出**已冻结 epoch 的统计片段**的研究接口；另以独立聚合记录保存各 owner 的真实 lineage，不制造一个假的单 owner complete state。合并结果只产生候选参数，继续由独立 artifact、evaluator 和 adoption owner 验收。

下一次有限实验应事前固定同一真实原 backend 的分区和输入来源，保留一个完整参考与分区结果，比较实际特征、Gram / cross、相同 `λP` 的候选和正规方程残差；另外只尝试一次重复来源和一次 epoch 不匹配，并核对拒绝前后的 accumulator 身份。若输入来自原 unit fixture，结果只能报告软件/数值合同，不能增加真实任务样本数。所有尝试、失败和浮点差异均保留。

仍 open：真实 source ID 认证和授权、跨 owner 原子去重与恢复、全 epoch 保留风险预算、隐私/撤回、本轮集成树兼容端口、真正未暴露任务效用、联合候选保留验收、生产采用与奖励资格。此次定位和代数推导不会自动关闭这些项。
