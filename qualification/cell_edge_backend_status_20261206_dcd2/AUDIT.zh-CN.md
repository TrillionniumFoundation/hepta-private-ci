# hepta-private-ci 学习路径与 Cell 组合核验

核验日期：2026-12-06。源码范围固定为 main `494689d10dde0883f9140b9ed6c42f1c97833fac` 与最新已发布学习候选 `8f3ad9ed419dd9017fdf13c117a752649bfd8ead`，并核对已有研究报告、相关本地分支以及全 `codex-rs` 调用点。11,434 个 Git blob 校验指构建输入身份，不表示逐行人工审计了全部文件。

## 1. 结论

仓库已具备可执行的稀疏神经状态、共享编码器、固定特征 Cell head、闭式 ridge 更新、跨来源 sufficient statistics、source retention、durable 训练和真实 owner 组合组件。继续把它描述成“只有空接口”不准确。

但这一固定候选仍没有从普通用户正在使用的外部 agent，自动进入 V3 预约、独立 outcome、真实数值训练行、精确权限签发、candidate 采用和实际 FinalUse 的完整生产调用链。库级真实组合测试不能补上这些入口。

当前数值学习主要发生在固定特征空间上的小型 head。它证明了一条可以不用 BP 更新的受限路径，尚不证明可自动训练整套特征、学会所有现有大模型能力或随用户规模自然形成 foundation model。

## 2. 代码与证据矩阵

| 部分 | 实际已存在的能力 | 当前不能推出的结论 |
|---|---|---|
| [稀疏 kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/EXECUTION.md) | Q24 状态、泄漏、侧向抑制、局部竞争、稳态阈值、受投影 eligibility；明确宽度和边数上限 | 普适语言学习、全局可微神经训练或无界规模组织 |
| [SharedEncoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/shared_encoder.rs) | 一个真实 owner 前向生成被多个 Cell 共享的不可变特征；校验 request/input/encoder/generation/output 绑定 | 跨 WAN 的低延迟张量通信或自动特征对齐 |
| [CellHead ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_head_ridge.rs) | 对真实数值训练行做 parent-regularized affine head 拟合，冷载 Q24 artifact | 重写 frozen encoder、等价替代 transformer 全模型训练 |
| [Action-only SourceSet](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs) | 明确源 context 下合并兼容 sufficient statistics；绑定 action 顺序、特征 ABI、父模型；上限 16 来源/256 行 | 任意维度/语义模型直接合并，或者用户越多必然越好 |
| [source retention](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_head_update_source_retention.rs) | 在每个来源的真实保留行上比较更新，失败拒绝 | 未见来源上的普适泛化；隐私无泄漏 |
| [CellEdge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_edge.rs) | 实际 base 特征加固定 upstream head 的 ReLU action logits | 自动发育的通用网络 |
| [边选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_edge_selection.rs) | 对 Direct 与一个固定 ReLU edge 分别做真实 ridge，按精确训练目标/算术代价选择 | 未参与选择的 held-out 优势，完整拓扑搜索或因果通信价值 |
| [Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-automation/src/circuit_v2.rs) | 有界、带类型和 durable 激活语义的工作流图 | 该图本身已经是学习到的数值 Neural Circuit |
| [R7 owner 组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-agentd/src/cell_head_reserved_memory_owner.rs) | 原配置 sink Arc 身份、原 Memory owner、原 Ledger writer 的锁序与同步 callback 组合 | daemon 自动训练入口、真实来源签发、实际教师标签 |

## 3. 不用 BP 的成立范围

令增广固定特征为 `z_i`，包含偏置坐标，父权重为 `W0`。现有 solver 的目标是：

`L(W) = sum_i ||W z_i - y_i||² + lambda ||W - W0||²`

兼容来源的统计量为 `G = sum_i z_i z_i^T`、`B = sum_i y_i z_i^T`，闭式更新满足：

`W (G + lambda I) = B + lambda W0`。

[statistics core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs) 先以 i128/Q48 组合原始矩；不能平均各用户权重或逆协方差来冒充等价 pooled solve。[solver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs) 对 FP64 解做 inverse residual、条件数和 backward residual 检查，随后显式量化成 Q24 artifact。固定特征宽度至多 64，这个局部问题无需 BP；获得速度优势仍需在相同数据、精度和硬件预算下比较前向编码、统计、求解、校验、保留评估的总成本。

Action-only profile 只学习动作通道，冻结 value/uncertainty/threshold。没有独立 reward 时不能给这些通道编造监督标签。原测试已有“正确 pooled fit 仍可能恶化少数来源”的反例，说明正合并代数不提供单调效用定理。

精确 subtraction 能从当前统计量移除原始行；如果 encoder 或父权重已经吸收其信息，则该动作不等于全模型 unlearning。

## 4. 真实运行时仍需连接的边界

既有 [RUNTIME_INGRESS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3ad9ed419dd9017fdf13c117a752649bfd8ead/qualification/reserved_memory_integration_20261205_f0372/RUNTIME_INGRESS.zh-CN.md) 已逐项定位 R1–R7。本轮以候选8f3ad9重新检查调用点，更新判断如下：

| 边界 | 候选8f3ad9当前状态 | 闭合需要的实际证据 |
|---|---|---|
| R1 首次 InputReservation/Generator | 结构化 predecision capture 存在；首次预约 writer/真实 V3 Generator 仍缺生产组合 | 真正决策前预约的原始输入、签名、时序与 cold recovery |
| R2 Observer/capture V3 | 现有 native capture/worker durable 路径仍是 ProductionDecisionV2/旧 wire；保留历史 outcome 恢复能力 | V3 原始预约祖先贯穿真实 Observer、durable intent、签名与恢复；本地 R2 草稿需单独固定发布 |
| R3 Evaluator freeze | `freeze_reserved_dataset_v1` 有真实实现；本候选调用者仅测试 | 真正 runtime freeze request 路由与 Evaluator 证据；本地 R3 草稿不能追认进本候选 |
| R4 Memory Replay issuer | 精确 scope/revision/consumer/purpose grant 与 consumer 已实现 | 实际 Memory owner 为本次学习签发 Replay，而非借用其他 scope |
| R5 strict ModelUpdate issuer | lease adapter 重新验证原 preview 与 revision；它是 verifier | 真实持久化 frontier、issuer 与两阶段获取 grant 后重新入场 |
| R6 轨迹到 typed rows | full-row commitment 可绑定实际数值行；现有样本由 fixture 构造 | 明确版本化的真实 action/feature/label 生成器及前置数据处理许可 |
| R7 owner/daemon 组合 | #8052 已实现同一原 Ledger + Memory 的库级锁序组合 | 普通 daemon bootstrap、队列、取消、重试、同一 durable journal 路由与 FinalUse |

全 Rust 树中 `with_shared_terminal_runtime` 的调用仅出现在测试 fixtures（定义之外）；`run_intelligence_with_durable_learning` 的调用只在集成测试；新 R7 helper 的调用只在其 owner tests。runtime 本身已有 callable owner.run，不能说“没有实现”，也不能以该存在性声称普通部署已启用。

这里的检索结论限定于固定仓库 tree，不等价于证明外部服务或未固定工作树不存在相关实现。原始 signed rows 保证的是来源声明与字节绑定，独立标签真实性、留出效用和最终链上奖励仍需分别验证。

## 5. 分支整合状态

GitHub 实时核验 main 和 #8052；本地 git graph 显示 main 是8f3ad9祖先，候选在其上30提交、528个路径差异，其中127个 neuron路径。因此只读 main 会漏掉大量真实学习进展。

| 标识 | 性质与可确认的状态 |
|---|---|
| main `494689d10dde0883f9140b9ed6c42f1c97833fac` | 默认分支；不含上述30个候选后续提交 |
| `1fea30c632d24fb96eb2ffcdca4fa2827afd7ff0` | #8052 的发布 base，是8f3ad9祖先；reserved Memory fit 已纳入8f候选 |
| `8f3ad9ed419dd9017fdf13c117a752649bfd8ead` | #8052 已发布、open、未 merge；本修复的准确父提交 |
| 本地 hepta-training `5978026634ab21f1544b4b9d4df8e31f1348078e` | 与发布 base `1fea30c632d24fb96eb2ffcdca4fa2827afd7ff0` 的完整 tree 完全相同，均为 `6a5c6a8e5f38572e6a0b234bbf0bd612b5d3abe3`；training 内容已纳入8f。GitHub commits API 不识别本地SHA，不将它作为公共永久链接 |
| 本地 hepta-r3-freeze `b1bd5b3093afb4d8e6ad157a6e4dda21da42d4aa` | 本地 R3 工作；不在8f/main祖先链，API不识别此SHA；8f调用点没有该生产 freeze 路由 |
| 本地 hepta-research `e6e1d2361b797e8308cad38d662e1e786ca10f48` | 独立研究成果，非8f/main祖先；其对照实验不能自动视为合并后的生产实现 |
| reserved-runtime 工作树未提交组合 | 已有 R2/R3/R7 整合草稿和完整 gate 的失败记录；未追认到8f固定源。应保留其既有负结果，不重建或覆盖 |

代码整合需要逐文件/tree 比较，不以 merge ancestry 单独裁定。云端恢复后完成了原先中断的比较，完整结果在 `BRANCH_CONTENT_COMPARISON.json`。本地 training 与发布 base 是同一完整 tree；8f 在其上仅有7份 R7 代码文件变化。R3 与8f有31份代码路径差异，其中 `native_reserved_*` 和 `reserved_outcome_history*` 确实存在于 R3、缺于8f。research 与8f有207份代码路径差异；其变化方向逐项保留，不能把这一总数解释为207项未合并功能。此补充仅更新审计证据，不改变原受测 Rust 源。

## 6. 本轮闭合的具体 blocker

CellEdge 这一实际数值边此前吞掉底层不确定状态，破坏上层的失败 fencing。旧码反例、修复后424测试和最终源校验均已封存。该问题与此前 CellDag driver error 修复不同：本轮针对 `CellEdgeEncoderV1`，没有把其他分支 DAG 的修复当成这里已经完成。

接下来的关键路径是完成真实 producer 与授权/采用/FinalUse 入口，再用独立用户/任务/时间切分的实验检验效用；训练目标下降、签名正确或工作流成功都不足以替代该效用证据。更大规模 Circuit 是否有价值，需保留无通信、固定/随机同算力图、串行等价图以及端到端延迟/字节数对照。本报告不为这些尚未完成的实验填写成功结果。
