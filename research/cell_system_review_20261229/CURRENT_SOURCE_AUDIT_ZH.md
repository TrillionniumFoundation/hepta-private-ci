# Hepta 七族 Cell、持久运行时与 RSI：固定源码审计

日期：2026-12-29（America/New_York）
仓库：TrillionniumFoundation/hepta-private-ci
固定基线：`c39d5c4022d39977373ea16ccf35cc6c37a7f375`
机器可读配套：[current_source_matrix.json](current_source_matrix.json)

## 1. 结论与覆盖边界

**Hepta 已有可复用的 Cell 运行时基础，也有实际模型训练；当前固定源码尚未闭合普通 Agentd 请求中的七族学习、采用与递归改进链。** 七族身份、泛型 checkpoint、历史读取、更新提案、精确 V2 split 和 durable parent fence 均有具体实现。阻碍已经从“没有泛型 Cell 接口”前移到真实数据、模型、学习器、执行反馈与代际采用的组合。不能继续用旧文档中的已关闭缺口解释现状，也不能把接口、角色数或历史测试数量视为一般 RSI 的证明。[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)、[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)、[S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_journal_history.rs)、[S35](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_split_typed.rs)、[S16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)

这是**有明确覆盖清单的源码审计，不是全仓逐行认证**。本分支审计取得 37 个固定基线文件的完整内容，其中 23 个完整审读、14 个按相关章节或实现位置定点审读。附录逐一列出路径、深度和范围；JSON 保留每个文件的 Git blob SHA 与固定提交 permalink。目录索引和最初的 GitHub 搜索用于发现位置，不代替实现核验。初始目录索引观察到的另一提交仅记录于 JSON，不用于本报告实现结论。

随后在完整 `codex-rs` checkout 上执行 `rg --hidden --no-ignore --glob '*.rs'`，复核 provider、learner 与 split ports 的全部文本出现位置。扫描时 HEAD 为上述 c39，`codex-rs` 工作区无修改，输出完整保留于 JSON。这是仓内 Rust 文本检索：它不证明仓外实现不存在，也不验证未生成的代码、外部部署或运行时动态安装。**本轮架构审计没有运行 Rust 测试、训练实验或部署，也没有修改历史证据或推送远端。**

历史报告中出现的 348、366、368、391 项测试是不同阶段的既有记录，不能相加，也不能改写为本轮运行。自然视频训练结果同样按“已读历史报告、未重算原始数据”归档。新 native 图集成属于另行审查的增量，不反写本报告固定基线。

## 2. 对三个架构问题的回答

### 2.1 能否以 Cell 为基本单位建立仿生系统，并实现 RSI？

从工程可行性看，可以在现有骨架上继续构建：每个 Cell 有可绑定的身份、参数制品、状态 schema、执行与历史边界，更新和迁移也开始具备代际约束。这些条件适合长期状态、可组合学习和故障恢复。可是“可组合”“仿生”和“能自修改”都不足以推出有效递归改进，更不足以推出全面超越现存 agent。当前普通 intelligence 路径仍使用 SparseConfig/SparseTick，并直接调用 `sparse_tick`；已审固定源码没有把七族、真实 learner 和后继采用装进该路径。[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)、[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)、[S22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[S23](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/main.rs)

可以把递进目标分成三个可检验层次：

1. **任务求解器改进**：同任务、同数据权限、同总预算下，候选在独立评价上优于父代，且旧任务能力保留。
2. **改进器发生可继承变化**：变化进入后继使用的代码、参数、策略或实验选择规则；下一次改进实际使用该变化。
3. **改进器带来更好的后继**：从同一父代出发，在相同信息与完整预算下，继承改进器比冻结改进器在独立未来任务上产生更好的后代。

前两项即使完成，也不能自动证明第三项。评估要计入试验失败、候选筛选、数据获取、编译/验证、训练、模型调用、迁移和运行成本，并防止反复查看同一评价集产生选择偏差。这是建议的研究标准，不是本次已经完成的实验。

### 2.2 怎样选择“干细胞”，需要多少分化细胞？

更稳妥的“干细胞”是**共享的可执行合同**：状态、参数、输入输出端口、局部更新规则、预算、谱系和证据身份，而不是要求每一类 Cell 都使用同一个方程。现有泛型 `CellKernelV1`、`K::Checkpoint` 与 mixed/role wrappers 已支持这一方向。当前具体数值内核是 Sparse、TemporalTrace V1、TemporalTrace V2；mixed enum 和 role wrapper 是组合/绑定机制，不能再计为新数值算法。[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)、[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs)、[S13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_mixed.rs)、[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)

HCSN 是值得继续检验的数值候选，但当前 `HcsnPenPhaseV1` 是特定 24-cell、八点 PenDigits 模型，每次预测从零状态开始，不是当前 durable `CellKernelV1` 的一个跨请求持久实现。选择 HCSN 作为下一 profile 时，应先固定其完整动态状态、参数布局、精度、时钟和 ABI，再讨论迁移、局部可塑性或分化收益。[S31](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)、[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs)

七族可以作为初始功能分工。没有证据证明七是最优数目，也没有理由仅凭“更像生物”增加名字。应以同预算实验比较七族、较少合并角色、共享参数/独立状态，以及必要的动态拆分；把分工的收益归因到学习、信息隔离、延迟或资源分配，而不是归因到名称本身。

### 2.3 是否需要推倒现有 framework？

当前证据支持**保留运行时的 typed owner/journal/witness/admission 和现有执行边界，重点改造数值、任务与代际组合层**。这些基础负责代际、权限、可追溯状态和恢复，是下一步真实学习链需要的能力。真正断点在普通请求尚未消费这些能力，而非所有基础抽象必须重写。[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)、[S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_journal_history.rs)、[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)、[S27](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/cell_split_owner.rs)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)

建议的三个组合面是：

- **数值面**：选定 HCSN profile → 完整持久 checkpoint → 可重复执行 → 精确重放与故障恢复。
- **任务面**：真实观察/目标 → PERC/MEM/PRED → CTRL → ACT → 独立 outcome；每一个箭头有实际制品或宿主材料。
- **代际面**：授权数据 → 实际 learner/editor → 参数候选 → 独立评价 → 采用或保持 → 下一普通请求消费 → 重启后仍消费正确代际。

任何一个组合面都不能由一个字段、类型名称或默认 mock 取代。

## 3. 七族、11 个 role 与 17 个绑定

当前精确映射如下。类型声明与运行绑定都已进入源码；`Communication` 是每个族都允许的横向 role，并非第八族。[S07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-types/src/cell_role.rs)、[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)

| 功能族 | 专属 role | 共同 role | 允许绑定数 |
| --- | --- | --- | ---: |
| PERC / Perception | `Representation` | `Communication` | 2 |
| MEM / Memory | `MemoryRead` | `Communication` | 2 |
| PRED / Prediction | `Predictor` | `Communication` | 2 |
| CTRL / Control | `Value`、`Decision`、`Planner`、`Router` | `Communication` | 5 |
| VERIFY / Verification | `Evaluator` | `Communication` | 2 |
| ACT / Action | `ActionProposal` | `Communication` | 2 |
| LEARN / Learning | `Plasticity` | `Communication` | 2 |
| 合计 | 10 个专属 role | 1 个共同 role | 17 |

`bind_role` 校验 scope、cell、generation、bundle、state schema、objective、metric profile 及不同 evidence owner，并让 family/role 进入 definition identity；wrapper 保留底层 `K::Checkpoint`。因此它不只是文档标签。但 17 个绑定不是 17 种学习算法，不证明七类都有专门训练器，也不证明普通运行入口会调用它们。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)

## 4. 旧 blocker 中已经前进或关闭的部分

| 项目 | c39 已有事实 | 当前证据不覆盖的部分 |
| --- | --- | --- |
| 泛型 Cell 执行与 checkpoint | `CellDefinitionV1<K>`、encoder/snapshot/admission/prepared/inferred/proposal/owner 保留 `K::Checkpoint`；sealed kernel 提供运行校验、frontier 与 step。[S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs)、[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs)、[S13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_mixed.rs) | 没有据此完成任意 HCSN profile、生产任务图或真实学习器。 |
| 类型化历史读取 | `CellHistoricalCheckpointV1<K>`、`CellWitnessedHistoryV1<K>` 保留原状态类型，验证 suffix 与独立 witness；读取不调用模型、不自动修复。[S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_journal_history.rs) | 历史可读不授予当前训练权限，也不证明数据/credit 选择正确。 |
| 泛型更新提案 | `propose_cell_update<K>` 已实现；检查 current writable、scope/definition/frontier/epoch、base bundle/相邻代际、dataset/mask/credit、预算、参数变化与候选绑定。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs) | 候选仍由外部 learner 提供；此函数本身不训练、不采用，不会通过事后预算检查强制中断已经超时的训练。 |
| InferenceOnly 更新边界 | 在触及 learner 前拒绝不允许更新的 role，并在 learner 返回后再次校验 owner 的可写状态。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)、[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs) | 不替代真实训练作业的资源隔离和执行预算控制。 |
| TemporalTrace V2 精度 | 权威状态为 Q61 `Vec<i128>`；Q24 readout 是有损投影，不能用其重建权威状态。[S36](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/temporal_trace_v2.rs) | 不等于任意模型都适合此精度或已有跨模型迁移。 |
| bare V2 split/genesis | 精确保留完整 i128 状态，校验源、索引、generation、clock 和状态；源 codec 的 checked-add 检查后继 sequence/clock 可表示性。[S35](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_split_typed.rs)、[S37](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs) | role/mixed migration、完整生产 readiness、路由切换与谱系预算。 |
| durable parent fence | 最新已有记录报告 391 项通过，包含受控 mutant 的失败与实际双进程冷恢复。[S16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md) | 该历史报告不证明 role/mixed 迁移、生产 route CAS 或外部效果 exactly-once；本轮未重跑。 |

旧 `BLOCKERS.md` 的 LEARN-01 仍把 update 描述成 Sparse 专用，旧 `SEVEN_CELLS.md` 的部分缺口也落后于当前实现。正确做法是保留其历史意义，用固定当前源码矩阵导航。全局 `docs/STATUS.md` 中的 L0 等表述是规范基线声明，不应覆盖后来研究目录的具体实现与结果。[S18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/BLOCKERS.md)、[S05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/SEVEN_CELLS.md)、[S03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/docs/STATUS.md)、[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)

## 5. 各族的真实进度与下一步垂直实验

### PERC：Representation

已存在角色绑定、有界投影和共享 encoder 合同；population 演示入口使用 IdentityEncoder 与无状态 affine heads。研究模型已经能消费自然输入，但该演示本身不能证明自然输入表征进入普通 Agentd。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs)、[S20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)、[S34](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_population.rs)、[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

下一步应固定一个可重放的观察格式和 encoder 制品，把它实际安装进 chosen profile，并同时报告表征质量、下游任务收益、输入变化下的稳定性与完整成本。关键退出条件是普通请求消费真实编码结果，独立 outcome 能回到相应观察和版本。

### MEM：MemoryRead

已有 Sparse/Temporal 状态、类型化历史和独立 memory artifact/model adapter。事实记忆、连续隐状态和历史证据是不同对象；保留其身份才能解释撤回、遗忘和训练权限。[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs)、[S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_journal_history.rs)、[S32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/memory_model.rs)

`MemoryCellModelPortV1` 是冻结整数制品的模型读出，temporal prediction 当前明确为零；不能把它当作已实现完整时序世界模型。下一步应让真实检索结果参与任务选择，独立记录检索信用；候选采用时同时测新任务收益、旧任务保持和事实来源的可撤回性。[S32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/memory_model.rs)

### PRED：Predictor

角色与预测相关接口已经存在，研究侧也有真实自然视频训练。下一阶段应把行动条件未来预测、校准和分布变化评价与 CTRL 的实际决策收益连接；一个较低的离线预测误差并不自动改善规划。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)、[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

### CTRL：Value、Decision、Planner、Router

当前允许四个不同控制 role 加 Communication，已有候选 mask、校准和预算后退等接口。但角色身份不证明四套专门算法已经实现。普通路径的 Sparse owner 输入仍是重要集成限制。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)

应固定真实候选动作和任务约束，把状态、目标、memory/model 信号送到实际选择端。分别对照无规划、固定路由、强基线规划与选定算法，记录计算成本和失败后的可恢复行为。Planner 或 Router 的增加必须产生可测增益。

### VERIFY：Evaluator

role metric/evidence 与已提交决策和 current witness 有绑定约束；这是证据身份条件，不是指标真实性的证明。下一步需要真实执行端提供独立 outcome，并防止候选与评价过程共享本应隔离的信息。持续选择候选时，应使用未来任务或严格控制评价复用。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs)、[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)、[S25](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/objective_runtime.rs)

### ACT：ActionProposal

已有 advisory proposal、durable admission、commit/replay，宿主也有 objective/执行机制。剩余工作是把真实选中动作送到 driver，并将动作身份、代际、执行结果和独立 outcome 连起来。取消、重试、丢 ACK、进程中断和重启都要有明确恢复语义；本地 journal 的一致性不能单独证明外部效果 exactly-once。[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)、[S25](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/objective_runtime.rs)、[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)

### LEARN：Plasticity

泛型更新提案、参数 mask 与 next-generation candidate 已进入源码；研究侧也确实存在训练。缺的是普通运行链中具体 learner 的生产实现、参数制品、独立评价与采用/保持后的真实消费。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)、[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

`HeadStatisticsV1` 已实现精确整数 Gram/RHS、sample 去重和 action 排序变化下的合并，输入有 64 features、16 actions、65,536 rows 等边界。它是有价值的学习统计合同，但不等于求解器、参数制品生成、采用或任务收益。可选一个受控 head 作为第一条真实 learner 垂直链，在不扩展全系统复杂度的前提下检验数据→候选→评价→采用。[S33](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/head_learning_contract.rs)

## 6. 完整 codex-rs 符号复核：三个真实组合断点

扫描范围是 checkout 下所有 `.rs` 文件，含 hidden/ignored 路径。命令与完整输出已写入 JSON 的 `coverage.full_tree_symbol_evidence`。下列“没有找到”仅指该固定源码范围。

### 6.1 普通 invocation provider 未实现或安装

`AgentdIntelligenceInvocationProviderV1` 出现在 trait、配置字段/getter/setter、export 和 state 存储中；完整检索没有发现具体 `impl`，也没有发现 `with_intelligence_invocation_provider` 的调用。`hepta-agentd/src/main.rs:121–128` 安装了 runner，不能据此当作 provider 已安装。[S22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[S23](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/main.rs)

`intelligence_product.rs:223–225` 的 owner 输入含 SparseConfig、SparseTick 和 Option<SparseCheckpoint>；`collect_neural_signal` 在 413–427 行直接调用 `sparse_tick`。实际缺口是从真实 objective/source/model/memory/NDU 材料构造请求，使用选定 population，并把决策交到执行端与独立 outcome。只补一个返回默认值或摘要字段的 provider 不会闭合这条链。[S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs)

### 6.2 通用 Cell learner 仅有测试实现

`CellUpdatePortV1` 的三个实现均位于测试：

- `codex-rs/hepta-neuron/src/cell_tests.rs:444`：Learner。
- `codex-rs/hepta-neuron/src/cell_parent_fence_tests.rs:67`：Learner。
- `codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs:103`：RecordingLearner。

`propose_cell_update` 的仓内调用也仅见测试。这支持“通用生产 learner 未接入该固定 Rust 树”，而不是“全项目没有训练”。修复应实现实际数据读取、训练或编辑、候选内容、独立评价和后继消费；不应仅把测试 learner 重命名。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs)、[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

### 6.3 split 编排有七步，生产 ports 尚未实现

`CellSplitExecutionOwnerV1` 已编排 ArtifactCas、StateMigration、ShadowChild、IndependentSelection、FinalUseReady、SupervisorFence、CnsRouteCutover 七个阶段。完整检索中 `CellSplitExecutionPortsV1` 唯一实现是 `hepta-agentd/src/cell_split_owner_tests.rs:89` 的 MockOwners。真实迁移、shadow、fence 与路由 CAS 需要实际 owners、安装入口和跨进程故障验证。[S27](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/cell_split_owner.rs)

这不是要求先把全部迁移能力做完再开始任务实验。可以先用固定拓扑闭合普通学习/采用链，然后按具体任务需要扩展 role/mixed 迁移；但不得把编排 trait 的存在算成生产 cutover 已完成。

## 7. 实际学习证据、强基线与 RSI 声明

已读自然视频 V2 历史报告包括 HCSN/MLP 各两个 seed，四个 arm 各 400 次 AdamW 更新；D/V/H 按 capture 分割为 21/7/6，V 选定 checkpoint 后封存再读取 H。报告中的 HCSN mean test MSE 为 0.009777538561，last-frame 为 0.010498451035，MLP 为 0.009536693522；MLP 同时有较低更新成本。**这些数值来自已有报告，本轮未重算数组、未重训。**[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

这说明项目已有学习，HCSN 在这个报告的特定条件下也优于一个简单基线；但必须同时保留 MLP 的更好结果。64 个共享参数 patch 状态不是七个持久功能族，更不是对所有 agent 范式的胜利。下一轮实验应从这一实际结果出发，用同完整预算、不同未来任务、任务收益和改进器继承对照定位 HCSN 的优势区间。

一般 RSI 仍未由本次证据建立。把自己提出的新实验做完、把测试数增加、或反复优化同一合成任务，均不能单独证明改进器的后代净收益。

## 8. 可执行开发顺序与退出条件

| 顺序 | 具体工作 | 可审核退出条件 |
| --- | --- | --- |
| 1 | 固定一个 HCSN 持久 profile | 完整动态状态、参数/时钟/ABI 身份、owner/replay 与故障路径在准确数值域内通过。 |
| 2 | 选定一条真实 learner/editor 路径 | 明确数据权限、实际候选参数 bytes、资源计账和失败语义；产出非 mock 候选。 |
| 3 | 装入普通 Agentd | 真实宿主材料生成输入，provider 在普通启动安装，实际选择交到 driver。 |
| 4 | 接独立 outcome | 观察、候选、动作、代际与 outcome 可追溯，评价者独立且不泄漏未来信息。 |
| 5 | 采用/保持与后继消费 | 独立评价决定采用或保持；下一普通请求和冷恢复使用正确版本，父代可保留。 |
| 6 | 按需求扩展迁移/cutover | 完整状态保真；目标 ready、父冻结、路由 CAS 和失败恢复由真实 owners 验证。 |
| 7 | 完成实际 HIA profile 资格 | 精确 Core、机器 bytes、ABI、工作负载和 owner 消费均有对应证据，不外推不相干 profile。 |
| 8 | 检验递归改进器 | 同父代、同信息、同总预算，在独立未来任务上比较固定与继承改进器，并报告旧任务保持和失败。 |

HIA 资格应绑定实际执行的 profile。一个固定增益标量内核的资格不能直接证明任意 HCSN 动态状态、borrowed buffer、训练器、全图调度或生产 owner 的正确性。将某个计算路径接上 HIA 是明确局部进展，不能通过扩大证明适用范围宣布全部 blocker 关闭。

当前 JSON 将剩余问题归为 R01–R06：HCSN durable profile、普通七族组合、真实 learner/采用、生产迁移/cutover、HIA 完整 profile、独立任务与改进器净收益。每项都有退出条件，`all_blockers_closed` 明确为 `false`。

## 附录 A：实际审读路径、深度与固定源码链接

“完整审读”表示该文件整体经过审读；“定点审读”表示虽取得完整文件，但只针对记录范围核查，不声称逐行审完。源码实现和报告文字分别计证据；报告中的既有执行不计为本轮执行。以下 37 项就是本分支审计覆盖清单，不能用“全量”一词把它扩大为 27,033 个 tracked paths 的逐行审计。

| ID | 固定路径与 permalink | 深度 | 审读范围 |
| --- | --- | --- | --- |
| S01 | [AGENTS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/AGENTS.md) | 定点审读 | 读取适用于本任务的仓库和 Rust/codex-rs 约束；不是源码功能审计。 |
| S02 | [docs/readiness/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/docs/readiness/README.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S03 | [docs/STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/docs/STATUS.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S04 | [docs/DEVELOPMENT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/docs/DEVELOPMENT.md) | 定点审读 | 重点核对总体模块、学习层级、快慢环路和演化路线。 |
| S05 | [research/cell_system_review_20261229/SEVEN_CELLS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/SEVEN_CELLS.md) | 定点审读 | 核对版本边界、七族矩阵、阶段更新和历史实验限制。 |
| S06 | [research/cell_system_review_20261229/typed_integration/CANDIDATE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/typed_integration/CANDIDATE.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S07 | [codex-rs/hepta-types/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-types/src/cell_role.rs) | 定点审读 | 精读角色枚举、能力/更新模式和角色定义绑定；未逐项重审所有测试。 |
| S08 | [codex-rs/hepta-neuron/src/cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_types.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S09 | [codex-rs/hepta-neuron/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_role.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S10 | [codex-rs/hepta-neuron/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/lib.rs) | 定点审读 | 检查导出、模块挂载及 Cell/HCSN/temporal 相关项。 |
| S11 | [codex-rs/hepta-neuron/src/cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_update.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S12 | [codex-rs/hepta-neuron/src/cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_kernel.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S13 | [codex-rs/hepta-neuron/src/cell_mixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_mixed.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S14 | [research/cell_system_review_20261229/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/README.md) | 定点审读 | 核对阶段结果、云端观察与剩余事项；历史计数不转记本轮。 |
| S15 | [research/cell_system_review_20261229/typed_update/VALIDATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/typed_update/VALIDATION.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S16 | [research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S17 | [research/cell_system_review_20261229/INTEGRATION_PATH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/INTEGRATION_PATH.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S18 | [research/cell_system_review_20261229/BLOCKERS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/BLOCKERS.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S19 | [codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S20 | [codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S21 | [codex-rs/hepta-neuron/src/cell_journal_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_journal_history.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S22 | [codex-rs/hepta-agentd/src/intelligence_ingress.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_ingress.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S23 | [codex-rs/hepta-agentd/src/main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/main.rs) | 定点审读 | 检查启动组合、runner 安装与 provider 调用。 |
| S24 | [codex-rs/hepta-agentd/src/intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/intelligence_product.rs) | 定点审读 | 精读 owner 输入和 collect_neural_signal 的 Sparse 执行边界。 |
| S25 | [codex-rs/hepta-agentd/src/objective_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/objective_runtime.rs) | 定点审读 | 追踪 ObjectiveStart / RunStart / canonical admission 相关路径。 |
| S26 | [codex-rs/hepta-agentd/src/shared_terminal_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/shared_terminal_cell.rs) | 定点审读 | 检查真实 train/publish/load/predict API 和 source revalidation 边界。 |
| S27 | [codex-rs/hepta-agentd/src/cell_split_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-agentd/src/cell_split_owner.rs) | 定点审读 | 检查七步编排、ports、恢复与 effect 接口；未重审所有编码和故障路径。 |
| S28 | [research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md) | 定点审读 | 核对自然视频历史报告的训练、D/V/H 和边界；原始误差矩阵未本轮重算。 |
| S29 | [research/cell_system_review_20261229/continuation_7ecbb/ARCHITECTURE_AND_PLAN_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/ARCHITECTURE_AND_PLAN_ZH.md) | 定点审读 | 核对最新架构判断、七族路径与 RSI 判据。 |
| S30 | [research/cell_system_review_20261229/continuation_7ecbb/IMPLEMENTATION_AUDIT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/research/cell_system_review_20261229/continuation_7ecbb/IMPLEMENTATION_AUDIT.md) | 完整审读 | 审读整个报告的声明、版本及证据范围；历史执行未重跑。 |
| S31 | [codex-rs/hepta-neuron/src/hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S32 | [codex-rs/hepta-neuron/src/memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/memory_model.rs) | 定点审读 | 检查 artifact/model port、整数读出和置零的 temporal prediction 通道。 |
| S33 | [codex-rs/hepta-neuron/src/head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/head_learning_contract.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S34 | [codex-rs/hepta-neuron/src/cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_population.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S35 | [codex-rs/hepta-neuron/src/cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/cell_split_typed.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S36 | [codex-rs/hepta-neuron/src/temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/temporal_trace_v2.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |
| S37 | [codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c39d5c4022d39977373ea16ccf35cc6c37a7f375/codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs) | 完整审读 | 审读整个文件的实现、边界与错误处理；未执行该文件测试。 |

## 附录 B：机器可读复核说明

配套 JSON 保留 `audit_scope`、`coverage`、`families`、`claims`、`remaining` 和 `next_action`。每个 claim 含独立的 `claim/evidence/remaining/next_action`，C08–C10 另外绑定本轮实际全树检索输出。固定 commit 和每个文件的 blob SHA 可以区分当前源码、历史报告与后续增量，避免用旧结论覆盖新实现或用新实现改写旧执行范围。
