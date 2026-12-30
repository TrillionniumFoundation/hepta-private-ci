# Hepta Cell / RSI 全仓审计、条件推导与执行增量

日期：2026-12-30（America/New_York）。固定 main 基线：`adb081b28a1daa46552f022510e37db7a520270b`，tree：`783c2b6c2bd6e80834c36eaafc5b8d549edac3bb`。这是研究与实现审计，不建立第二套全局规范；canonical 开发方向仍由 [DEVELOPMENT.md](../../docs/DEVELOPMENT.md) 及其机器注册表管理。

推送前追加审阅的 main 为 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`，tree 为 `7049ddd4ddc489e5aa4970860257452804267fb8`。两个版本间有 147 个路径变化（144 新增、3 修改）；`codex-rs`、`docs`、`scripts` 及既有 cell graph 工具树完全相同。最新全树清单为 **31,924** 条、文本源码/配置候选 **26,668** 个、相关发现 **5,470** 个，见 [MAIN_REFRESH.json](MAIN_REFRESH.json) 与 [inventory_latest/SUMMARY.json](inventory_latest/SUMMARY.json)。本轮运行仍保留原测试源码身份，不将身份相同写成在新 head 上重新执行。

## 1. 三个问题的直接回答

**Hepta 可以继续发展为以 Cell 为基本单位、具有持续状态、局部适应与结构分化的 AI 系统。当前已有相应工程基础，但没有完成通用 RSI，也没有证据证明全面超越现存 Agent 范式。** 能修改参数、能生成后继、后继任务表现提高、改进器自身效率提高，是四个需要分别验证的层次。最终目标应保持；状态报告不能越过实际结果。

**干细胞宜采用统一发展与生命周期合同，下面容纳异质数值内核。** 当前优先比较共享表征内核、HCSN/Temporal 时间内核，并保留独立的精确记忆状态。HCSN 是有实际计算和解析结构的候选，尚未被证明是所有任务的最佳唯一内核。七族保留为工程基线：PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN；Communication 横跨七族。通过等预算的 K=1、3、5、7、可增长 K 对照决定是否增减，不能从生物学直接推出七这个数字。

**现有 framework 的模块边界值得保留，需要定向重构接线和数据流。** 40 个 canonical modules、现有 CNS、TaskFlow/Neural Circuit、typed Cell、单 writer、journal、witness、ledger、artifact/adoption owner 已具备关键职责。优先将这些 owner 接通，不能再建立一个同时拥有执行、记忆、学习、评价和权限的万能控制器。

本轮有两项可执行增量：打开已运行 population 的泛型更新提案入口；让冻结有限图真正逐步调用已有 HIA 原生核并持续使用其返回状态。另给出状态—可塑性耦合条件推导和 2,000 组精确有理数检查。它们分别解决接口、执行和分析问题，不互相替代为整体能力结论。

## 2. 审计覆盖与项目原方向

完整 Git 路径及对象普查覆盖 **31,780 条 tracked entries**；对 26,545 个文本源码/配置候选路径进行内容发现，得到 5,374 个相关路径；核对 40 个 canonical modules。保存的远端分支快照为 6,346 个 heads，其中四个与本目标最相关的活跃分支进一步逐项追踪。可复现清单和明确覆盖标志见 [inventory/SUMMARY.json](inventory/SUMMARY.json) 与 [inventory.py](inventory.py)。

这是一份全树范围清单加关键实现、消费者、研究及四分支深审，**不是 31,780 个文件逐行全部验证，也不是 6,346 个分支全部合并审查**。完整路径、源码出现次数、历史测试记录都不能代替实际执行。

V8 原计划的目标是 local-first 模块化 Agent：Objective Compiler 固定目标，NDU 统合偏好、效用和成本，Cell/organ 组合执行，因果账本连接长期结果，参数和结构变化以 next-snapshot 方式采用。Cell 自身拥有逻辑身份、有限状态、参数身份与类型化端口；它不必独占进程、数据库、完整大模型或优化器。共享 base、organ adapter 和 cell head 正是现有方向。

现有 CNS 已经承担 Nervous System；TaskFlow 的持久 step/outbox/reconciliation 是 Neural Circuit 演进基础。早期文档中的 `N0_METAPHORICAL` 是初始等级，不可用来抹去后来真实 kernel、权重、恢复和采用研究。反过来，研究工件出现也不自动更改默认产品入口。

### 活跃分支带来的重要修正

| 固定提交 | 已有实质进展 | 对集成的含义 |
|---|---|---|
| `147d79f7aa3ddd941b7630b6aea95f3ec3555935` | 泛型 typed Worker dispatch/recover/encoder、role-bound V2 精确继承与独立进程恢复 | 选取 Worker seam 及配套测试，保留 main 较新的 Q61/fence 合同 |
| `0cc431a7592f3a6c322dce02d26cbe3b7a8ff785` | ObjectiveStart 原材料交接、指定模型 pin、head codec/coordinate 提案、研究用持久 Q24 session | 目标材料及后继精确消费已有可移植实现，不能重复从零设计 |
| `be4611f41ac7654793f300967215ae4b826840af` | 切换输入保护、受限最小范数编辑、有限 HIA 预算核 | codex-rs 与 main 完全相同，研究结果不能记成默认生产安装 |
| `f564ad396e3142fa306b6a40305c6c24b33f539d` | opt-in committed factory、后台 learning-owner、持久 Cell/evaluator、受控两轮学习与冷恢复 | 必须承认已有可选运行时链；339 个 codex-rs 路径分叉，不能整树覆盖 |

五个快照的 Agentd `main.rs` 是同一 blob；默认 invocation provider 都是 None，robust-credit 的 learning runtime 也默认 None。准确缺口是**默认普通任务部署与真实独立结果闭环**，不是“全项目没有接线”。同理，已有研究用持久 HCSN session，缺的是其与生产 `CellKernelV1`、typed journal、普通请求和采用链的结合。详见 [ACTIVE_BRANCH_AUDIT.md](ACTIVE_BRANCH_AUDIT.md)。

### 推送前 main 的两项新进展

Direct Stem V2 来源兼容修复已进入正式 tools 源码，并保存一次 ROG CPU F32 smoke 资格：4 次实际加载、6 次 forward、参数导出后重载、fresh-process 状态续算及 25 个拒绝门通过。模型为 37,212 个标量、32 个 Tensor；训练更新和 native 数值调用均为零。该运行证明有限来源/加载/状态合同，不能扩张到旧 checkpoint payload、0.1B/0.5B/1B 全模型或自然任务质量。64 个公开成员和 20 个科学源文件的身份核对通过。见 [MAIN_DELTA_STEM_REVIEW.md](MAIN_DELTA_STEM_REVIEW.md)。

固定有限跳跃模型的 NDU V2 也补充了闭域、保序、收缩、有限层最优策略取得及显式一阶时间误差理论，13 个 manifest 文件身份一致。其条件包含有限充分状态、固定条件核/偏好、合法盒、`βM≤1` 和 `ρ>λ≥0`；数值资格及真实状态抽象误差仍为 null，新增模型/native/求根调用为零。它是实质条件理论进展，不是通用 HCSN 或 RSI 已完成。见 [MAIN_DELTA_NDU_REVIEW.md](MAIN_DELTA_NDU_REVIEW.md)。

## 3. 七族现状与下一轮 HIA 实现

当前源码是 7 families、11 roles、17 个允许 family-role 绑定。Role wrapper 强制身份与约束，但不会凭空添加新的数值动力学。底层 kernel 是 Sparse、TemporalTrace V1/V2；Mixed 与 Role 是组合包装。

| 族与角色 | 已有真实基础 | 优先补齐的机制与 HIA 路径 | 完成证据 |
|---|---|---|---|
| PERC / Representation | 多模态 projector、共享特征及来源绑定 | 稳定感觉通道与快变上下文分离；明确缺失模态；投影、归一化、gate、encoder ABI 分段原生化 | 原始输入到任务指标的端到端结果，噪声/缺失模态及同预算表征对照 |
| MEM / MemoryRead | typed checkpoint、历史查询、MemoryCellModel、持久日志 | 精确事实/来源/修正与可衰减神经痕迹分开；快写—慢巩固；HIA 历史聚合/readout 接原 owner | A–B–A、远期召回、固定容量遗忘曲线、撤回和重启一致 |
| PRED / Predictor | Temporal V1/V2、预测/校准接口、HCSN 研究核 | 生产 HCSN 状态 schema、信念/不确定性、first-passage/reset；参数与状态同时绑定 | 遮挡/延迟/切换任务的预测、校准与下游决策收益；typed 冷恢复 |
| CTRL / Value、Decision、Planner、Router | 候选合法性、预算与成本、NDU/规划接口 | 根目标驱动的信用与资源分配；批量 value/readout/路由核；区分选择概率与预测分布 | 同一展开预算下任务净效用、尾部延迟、通信/调用成本 |
| VERIFY / Evaluator | metric profile、currentness、独立 evidence owner | 真正独立的环境结果适配器、盲测保持与反例注入；数值统计可原生化 | 错误接受率、评价污染检查、候选失败与回滚记录 |
| ACT / ActionProposal | 类型化 proposal、decision receipt、推理准入与重放 | 接现有 effect owner 执行动作；幂等、取消与恢复；HIA 只计算受约束候选 | 原始任务—真实环境变化—独立结果一致，重放不重复外部效果 |
| LEARN / Plasticity | 资格迹/时间信用、受限权重编辑、泛型提案及 ledger | 真实 `CellUpdatePortV1`、稳定/快速参数块、局部更新、重要性/不确定性、再生/分化；原生 head 求解再到更深核 | 新任务学习速度、旧能力保持、全部成本、采用/保持、下一请求实际消费 |

详细实现和调用链见 [IMPLEMENTATION_AUDIT.md](IMPLEMENTATION_AUDIT.md)。近期重点是 PRED/MEM/LEARN 与真实 CTRL/ACT 反馈串联，而非给七族分别复制完整模型。Communication 继续作为跨族类型化端口和资源能力。胶质/稳态启示可以由 VERIFY 监测、LEARN 调整、CTRL 分配预算完成，不为生物名词增加无独立职责的第八族。

## 4. 干细胞选择：统一合同与可比较内核

建议共同最小状态为 `C=(ports, x, parameters, eligibility, uncertainty, resources, phenotype, budget)`。状态步进、资格迹、参数提案、结构分化使用不同时间尺度；表型差异落实到端口、状态方程、时间常数、连接偏置和局部更新，而非七个提示词。

HCSN 当前主研究候选是输入条件化的两状态 phase-type renewal：

\[
\dot a=\tfrac12-(\tfrac12+Hit)a,\qquad
\dot b=\tfrac34\big((3Call+9Put+4aHit)/16-b\big).
\]

同层速率取自输入，得到三角仿射传播。该结构支持明确状态、时间和局部算子分析；模型时间不能当作物理墙钟。当前 drive/time/gate/out 仍是稠密矩阵，名称中的事件机制不会自动带来稀疏计算收益。0.1B/0.5B/1B 直接赋权展示构造与完整调用，不等于相同数量的知识或七种语义能力；已有七个四维头是数值探针。具体源事实见 [HCSN ARCHITECTURE](../hcsn_foundation_20261227/ARCHITECTURE.md)。

选择方案应同时比较：共享小型表征骨干；HCSN 与 GRU/状态空间/线性递推的时间核；精确外部记忆；各族小型 adapter/head。总参数、训练材料、工具调用、峰值内存、推理与更新的总墙钟都记账。固定本体接口能让内核替换不重做整个宿主。

当前自然视频 V2 的两 seed 原始 summary 显示，HCSN 测试 MSE 为 0.0097256231 与 0.0098294540，MLP 为 0.0095596292 与 0.0095137579；均值分别约 0.0097775386、0.0095366935。该小任务上 MLP 更好，HCSN 更新也更慢。两者均为 400 次更新，但参数/MAC/实际时间不同，不能称严格等计算预算比较。它使用 AdamW/backward，不是“已用权重编辑全面取代 BP”的证据。原记录：`research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/QUALIFICATION_SUMMARY.json`。原始结果保留，下一轮针对表征、记忆和信用机制做消融。

## 5. 定向重构的执行顺序

保留快路径：类型化输入→既有 inference worker→Cell step→受约束决策→现有 effect owner。慢路径：独立 outcome→因果信用/冻结数据集→有界候选→独立评价→artifact/adoption owner→下一快照。结构出生/分裂/合并再走更慢的迁移事务。持续状态、学习参数、逻辑身份、部署进程和数据所有者分别建模。

1. 以 main 的 Q61、typed/mixed、历史查询、精确 genesis 和 durable parent fence 为共同底座。
2. 审阅移植 typed-worker 的泛型 bridge；普通启动必须有具体消费者，而不止行为测试调用。
3. 移植 objective 原材料交接与 model-pin，保证真实任务材料和下一模型身份可追踪。
4. 提取 robust-credit 的 opt-in factory/learning-owner，并接一个真实任务结果适配器；配置完整后验证默认发布入口。
5. 使用本轮 population 更新入口实现真实 learner；候选生成仍不直接采用，学习和评价材料保持分离。
6. 将选定 HCSN profile 接为生产 kernel，冻结实际 buffer、状态、参数、时钟、trap、checkpoint 与迁移 ABI。
7. 完成真实 split ports：源冻结、继承、子代激活、路由切换、失败恢复；最后开放结构和学习规则的联合改进。

不用整树复制旧分支来换取表面统一；每个接口沿现有 owner 合同集成并验证。已存在的限定原生核继续复用，完整循环/buffer/矩阵的独立 lowering 尚缺时明确保留阻塞，不能把标量结果移记为完整 HIA 模型。

## 6. 本轮已执行的增量与复核

| 项目 | 实际交付 | 证据范围 |
|---|---|---|
| population 更新入口 | 12 行 `CellPopulationRunV1::propose_update` 委托原合同，四项持久化回归 | 原 owner 可达；不暴露 journal，不自动采用；测试 learner 不是训练 job |
| Rust 限定验证 | 三个原包源码/manifest 逐字节保留，原锁依赖身份投影；395/395 passed、0 skipped | 原 workspace 依赖获取先失败；限定 harness 不能冒充全 workspace 通过；fix/fmt 状态见实现报告 |
| HIA 有限图真实执行 | 32 条轨迹、13,440 个事件、53,760 次 native 调用，32/32 状态摘要一致；9 项行为测试通过 | 下一事件使用实际 native 返回值；host 仍负责调度；不是新独立机器证明或自然任务收益 |
| 状态—参数推导 | 明确耦合稳定条件、慢提交周期矩阵与误差界 | 2,000 组精确有理检查：1,280 稳定、160 临界、560 不稳定；未实测真实 HCSN 全域增益 |
| GOV-02 复核 | 主干已有严格回执分类；12 项已有回归与 inventory 通过 | 初次失败是 sparse 缺内容；没有为通过而修改分类器 |
| development gate | 补齐 54 个已有 HEAD 小文件后 exit 0 | 总 500,795 字节，原字节不变；不是新增实现，也不代替 Rust 或模块 registry |

细节与原始记录：[HIA_GRAPH_AUDIT.md](HIA_GRAPH_AUDIT.md)、[POPULATION_UPDATE_REVIEW.md](POPULATION_UPDATE_REVIEW.md)、[COUPLED_PLASTICITY_DERIVATION.md](COUPLED_PLASTICITY_DERIVATION.md)、[GOV_CLASSIFICATION_REVIEW.md](GOV_CLASSIFICATION_REVIEW.md)。失败、诊断和正式通过分别保存，不相加为虚假的总通过数。

集成到 `2d7c12b2` 后，254 个测试源码/包文件仍逐字节相同；完整候选的 development gate 再次返回 PASS，57 个原有输入保持原字节，且 97 个变更文件通过 500 KiB 大小检查。记录见 [publication_checks](publication_checks/)。后续记录提交仅保存验证结果；不将本地检查称为远端 CI 通过或 main 已合并。

严格 module registry 仍因 `codex-hepta-compiled-use` 无明确 owner 返回 1。它目前是 proposal-only scaffold，没有完整产品消费者；存在多个概念交集但缺少唯一归属依据。保留真实失败，不通过任意注册掩盖架构选择。完整依据和三条关闭路线见 [MODULE_OWNERSHIP_REVIEW.md](MODULE_OWNERSHIP_REVIEW.md)。

## 7. 从理论条件到真实 RSI 的研究路线

本轮条件比较系统为 `[[q,a],[b,p]]`，0≤q,p<1，a,b≥0 是非负有效误差增益。谱半径小于 1 当且仅当 `(1−q)(1−p)>ab`。在固定系数、周期末共同旧快照语义下，每 k 步提交一次学习，其稳定阈值不变。它说明学习频率控制需要与两条交叉增益一起设计。真实 gate/reset、量化和结构迁移仍需各自给出适用域。比较系统的稳定性是实际系统的充分分析工具，保守上界不通过不能证明实际系统必然不稳定。

任务收益和递归效率另设评价。定义固定总预算 B 下的改进效率

\[
G_B(S)=\mathbb E_\tau[J_\tau(Improve(S,\tau,B))-J_\tau(S)].
\]

要支持改进器变好，应在共同父代、共同信息和共同预算上比较继承/重置改进器，随后用未参与训练与选择的新任务测量。采用 2×2 设计：旧/新求解器与旧/新改进器交叉；冻结基础模型和外部工具；计入失败候选、评价、迁移及回滚成本。单纯增加搜索量、复用已暴露测试、第二轮仅 NoUpdate 或调用更强外部模型，均不足以识别递归增益。

候选先冻结、随后新鲜独立配对评价时，可用标准 Hoeffding 界管理序贯错误接受：`L_j=mean(D_j)−sqrt(2 log(1/δ_j)/n_j)`，`D∈[−1,1]`，`δ_j=6δ/(π²j²)`；只有 `L_j>0` 才接受。每轮 n_j 在读取本轮新样本前固定，可依过去历史选择；不能对同一候选持续采样到 L_j>0 才停止。条件并合界给出总错误概率≤δ。该规则依赖明确分布、独立新数据和预先固定候选；不适用于把同一测试集反复调参，也不保证所有任务单调提升。

最新神经科学建议落实为可检验机制：跨事件资格迹和上下文可塑性、表征复用与隔离的权衡、参数重要性/不确定性、低利用单元再生、功能/任务信用驱动连接。逐篇来源和边界见 [SOURCES.md](SOURCES.md)。这些支持研究方向，不替代 Hepta 的同预算实证。

## 8. 距离原目标的剩余工作

[BLOCKERS_AND_EXECUTION_PLAN.md](BLOCKERS_AND_EXECUTION_PLAN.md) 将生产接入、真实 learner、持久 HCSN、七族功能收益、完整 HIA 路径和递归效率分别列出完成条件。优先固定只读检索—多步工具任务族，在真实观测/动作/结果上闭合全过程，再扩大到多模态和更长持续任务。保留未通过结果用于决定内核与分化，不把一个小 benchmark 的改善改写成通用优势。

本次未创建定时续研任务。没有可调用的 HeptaRuntime/Colab/Kaggle 连接，因此本轮新执行使用本地 CPU；历史 Colab 记录明确按历史记录处理。实际研究与测试日志可复查，本报告不声明已连续运行 40 小时，也不声明所有 RSI blocker 已关闭。
