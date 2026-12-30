# Hepta 细胞式 RSI：全仓审计与 HIA 开发方案

研究日期：2026-12-29（America/New_York）。主仓库：TrillionniumFoundation/hepta-private-ci；执行支持：hepta-runtime。

## 核心判断

Hepta 具备建立以 cell 为单位的可塑、可组合 agent system 的基础。当前应保留已有执行所有者、typed 状态与持久化骨架，重点补齐七类细胞的实际机制以及普通请求的学习、采用和后继使用闭环。现有证据尚未建立通用 RSI 或全面超越现有 agent。

干细胞应首先是一套版本化生命周期、状态、端口、局部学习与资源契约。HCSN 可以作为共享动力学核心的候选；精确记忆、感知表征和不同任务适配器仍须单独建设。暂保留七个功能族、十一种角色，并用等资源实验决定是否分出更多类型。不能把增加模型参数或更换角色标签计作新能力。

## 交付索引

- [主仓库PR #8852](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8852)：typed Worker、数值来源修复、联合低通适配器及审计证据；最终已推送d81470ee；前一完整审计提交为1601d5cf。
- [Runtime PR #761](https://github.com/TrillionniumFoundation/hepta-runtime/pull/761)：provider诊断修复；已推送f45378e7。
- [固定审计目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1601d5cf577c831acc2fba584b31420df6db7bee/research/cell_rsi_audit_20261229)：源码图、研究路线、阻塞项、全仓清单、Worker和两次Colab原件。
- [最终发布及62b增量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d81470eeff49325566d80e3533b829ec1c4b06c6/research/cell_rsi_audit_20261229/delivery_supplement_62b)：全局law梯度、真实checkpoint工件链、默认文档门和CI修复；最终本轮共134个文件。
- [七族HIA算子开发规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1601d5cf577c831acc2fba584b31420df6db7bee/research/cell_rsi_audit_20261229/HIA_CELL_OPERATORS.md)：明确的拟议接口、状态和验收顺序。
- [共同范数推导与实现范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1601d5cf577c831acc2fba584b31420df6db7bee/research/hcsn_continuation_20261229_r2/JOINT_LOWPASS_COMMON_NORM_ZH.md)。

发布状态观察于2026-12-29 23:09:17（America/New_York）：主PR #8852的head为d81470ee、open且未合并，新head有9项queued检查；Runtime PR #761仍open且未合并，9项检查success、3项in_progress、1项skipped。两个PR均未作为已安装版本。以上为源码与研究交付，本报告没有把研究缺口或CI失败标为通过，也没有声称已经连续执行20小时。

## 审计范围

固定全仓基线为 2b59076f64d65e5068fddbbae5590b07c517368f。清点29,279个Git文件条目，591,527,027字节；扫描28,390个文本文件、376,819,139字节；另有889个二进制或超出文本扫描界限的文件。相关文本匹配3,777个，远端分支头6,323个。

这是完整文件与分支头清点，不表示逐行评审所有文件或所有分支历史。深入审查集中于当前规范、Cell/kernel/journal、Worker、Agentd、学习与采用、HCSN实验、HIA安装能力及资源调度。40个规范模块均有源码根；53个Hepta Rust crate中52个登记，compiled-use归属仍未闭合。文件扩展名计数不能代表HIA重写完成率。

本报告区分当前源码、本轮实际测试、既有实验记录、已安装能力和外部研究。上游既有实验不计入本轮执行数。审计期间 main 先前进至 07111fcb，再前进43个提交至14f3088db850d9e957c0adb6a6f9bb6471dfc3f4；后一增量按完整Git差异审阅308个路径，最终固定树29,627个条目。没有把GitHub比较接口截断到300个路径的结果当作完整覆盖。随后又审阅九个提交、52个新路径，固定到4e0379b3f92693ddd21eb90363f334ccbe3b2c02，树共29,679条目。前三次增量均未覆盖本轮九个工程修复文件或六个joint v2冻结输入。最终又审查4e0379至62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb的36个提交、178个路径，固定主线树达到29,855条目；该增量同样与本轮原发布文件无交集。

## 七类细胞的当前状态

源码为七个family、十一种role、十七个合法family-role绑定。Control包括Value、Decision、Planner、Router；Communication可绑定任一明确family。当前真正的动力学核是Sparse、Temporal V1、Temporal V2；Mixed组合这些核，Role wrapper绑定职责及身份。角色数量不能视为独立认知机制数量。

| 功能族 | 已有实现 | 下一项能力验收 |
| --- | --- | --- |
| Perception | 角色/输入/参数绑定，特征reader与数值head | 跨模态语义、新模态学习与旧模态保持 |
| Memory | 独立partition、checkpoint/history与重放 | 选择性写入、巩固、检索和未见技能组合收益 |
| Prediction | 持续Temporal状态，V2保留Q61精度 | 动作条件多步预测、误差和置信度；trace平滑不等于世界模型 |
| Control | 决策/abstain、实际数值router、有限NDU改进 | 局部credit、真实成本下规划与动态组织收益 |
| Action | 有身份和成本的proposal/decision | 既有执行owner下的真实环境效果与任务完成确认 |
| Verification | 指标/单位/证据绑定与committed-decision关联 | 独立评价质量、保留能力和新任务准则 |
| Learning | typed update、credit/plasticity和长期proposal owner | 比较、采用、后继消费和改进器自身进步的闭环 |

当前核心接线里的HcsnPenPhase是固定八步、宽度24并每次重置状态的小型模型；HcsnShadowReadout是七个固定特征上的ridge head。14f新增研究路径则已有持久上下文C、快态及slot的真实HCSN事件执行，因此不能再笼统声称全部HCSN没有持续内容状态。持久C研究接口尚未成为带typed journal、版本迁移和普通Agentd调用的生产CellKernel。

需要纠正旧报告：generic typed update、InferenceOnly拒绝、bare Temporal V2精确split/genesis和parent fence已在主线实现。其范围仍不包含任意role-bound/mixed/HCSN迁移与实际生产路由切换。普通Agentd的invocation provider默认None；源码调用点尚未显示它长期建立和驱动完整Cell learner/adoption loop。proposal owner已有真实状态，但它不承担selection、installation或promotion。

这些判断对应固定基线的codex-rs/hepta-neuron/src/cell_role.rs、cell_kernel.rs、cell_update.rs、cell_population_genesis.rs，以及hepta-agentd/src/config.rs、runtime.rs、plasticity_runtime.rs。仓库随附SEVEN_CELL_SOURCE_MAP.md列明具体符号和已存在的测试范围。

## 框架重构的具体边界

40个规范模块覆盖契约与所有权、执行与推理、目标/NDU/认知、记忆、学习评价与工件、工具/UI/browser等层面，具备承载cell的基础。优先保留单一状态写入者、持久化、outbox/reconcile、当前run不可变快照与后继版本采用。改造重点是cell间的typed数据/教学/调制/结构端口、专门状态机制、预算约束和实际宿主安装。

学习状态应分布在对应功能族：感知保有模态统计、预测保有残差、动作保有技能回放、控制保有资格迹。Learning负责更新规则与元学习，不集中接管所有参数。稳态、休眠、回放和修复可作为共同生命周期状态，暂不增加第八类。

普通请求必须反复完成：目标→实际cell执行→独立结果→局部信用→候选→保持/收益/成本评价→新版本采用→后继普通请求使用→进程重启恢复。执行成功、参数变化和单次评分提升都只是其中某一段。

### 目标运行关系

```mermaid
flowchart TB
  O["冻结目标与预算"] --> C["感知、记忆、预测与控制"]
  C --> A["动作提案"]
  A --> X["既有执行所有者"]
  X --> E["独立结果观察"]
  E --> L["各功能族的局部更新"]
  E --> V["独立验证"]
  L --> P["候选参数或结构"]
  P --> V
  O --> V
  V --> R["版本采用与恢复"]
  R --> S["后继普通请求"]
  S --> C
```

这是开发目标图，尚未表示默认Agentd完整安装。Learning协调更新规则，候选须经既有采用接口才能影响后继请求。完整RSI实验还需证明改进器本身在新任务和同预算下更有效。

## 干细胞的具体选型原则

建议共同stem包含四类状态：动力学与短期执行状态；可编辑参数、资格迹和长期统计；端口、邻接关系、能力profile与分化谱系；资源消耗、保留能力锚点与版本。独立评价的权威状态仍由评价所有者保存。

基础参数可共享，cell分别保存适配器与动态状态。HCSN先承担有解析约束的连续状态和局部更新候选，Temporal/Sparse保留为可恢复的工程基线，精确episode存储承担必须逐项可靠回忆的内容。感知encoder、技能表示和输出head需要以实际任务学习验证；从物理公式正确或参数构造成功，推不出语言/规划能力已经形成。

初期优先测三个问题：相同完整成本下HCSN是否比当前MLP/递归模型更好；相同旧能力保持要求下局部编辑是否比重新训练更省；分化新增实例的收益能否覆盖通信、调度和维护成本。现有视频和字节结果说明强基线不可省略。直接读出改善平方目标却恶化NLL，也要求优化目标与最终任务效用一致。

跨cell传输需要共同表示版本或经验证的对齐器。同一个shape/schema只保证结构一致，不保证两个latent space具有相同语义。分化与合并须保留具体checkpoint和谱系，Temporal Q61状态不得从Q24读数重建。

## 12 篇主要原始来源

每一条的“工程映射”均是本次建议，不是论文对 Hepta 的验证。

### 1. 类型数取决于组织层级，不存在生物学唯一的七类

- **Yao et al.** *A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain*. **Nature**, 2023-12-13. DOI: 10.1038/s41586-023-06812-z.
- 原文：<https://www.nature.com/articles/s41586-023-06812-z>
- 已证实：该小鼠全脑图谱采用层次分类，报告 34 classes、338 subclasses、1,201 supertypes、5,322 clusters/types。
- 适用边界：这些是指定转录组/空间分辨率下的分类，不能将类数直接移植为软件组件数。
- 工程映射：统一 stem 契约，层次化能力标签，可增殖的实例，类型与状态分离。对比固定 K=1、3、7 与预算约束下自适应 K，而不是事先宣布 K=7 最优。

### 2. 抑制连接应有具体对象和输入区室

- *Inhibitory specificity from a connectomic census of mouse visual cortex*. **Nature**, 2025-04-09. DOI: 10.1038/s41586-024-07780-8.
- 原文：<https://www.nature.com/articles/s41586-024-07780-8>
- 已证实：作者以细胞类型与树突区室分析皮层抑制连接，给出比全局抑制系数更细的连接规律。
- 适用边界：连接图谱不是学习算法，也不是特定计算最优性的证明。
- 工程映射：通信边注明目标端口、作用范围和可塑性权限；将抑制/竞争实现为稀疏可配置的局部机制。统一惩罚广播不能替代细胞间信用分配。

### 3. 树突提供细胞级有符号教学信息

- **Francioni et al.** *Vectorized instructive signals in cortical dendrites*. **Nature**, 2026-02-25. DOI: 10.1038/s41586-026-10190-7.
- 原文：<https://www.nature.com/articles/s41586-026-10190-7>
- 已证实：小鼠 neurofeedback BCI 任务中的胞体与远端树突信号含不同信息；树突信号与细胞在任务中的作用、学习中的活动变化相关，定向光遗传干预破坏学习。
- 适用边界：作者仍区分在线计算信号与真实突触教学信号，尚不能把该结果当作脑执行标准 BP 的证明。
- 工程映射：数据消息与教学消息使用不同端口；全局 NDU 目标经局部信用模块产生向量教学信号，避免给每个 cell 同一个标量更新。

### 4. 皮层存在支持快速学习的 plateau/BTSP 机制

- **Yaeger et al.** *Dendritic plateau potentials drive rapid plasticity and learning in the neocortex*. **Nature**, 2026-12-23. DOI: 10.1038/s41586-026-11327-4.
- 原文：<https://www.nature.com/articles/s41586-026-11327-4>
- 已证实：成年清醒小鼠 V1 第 5 层锥体细胞的树突 plateau 可伴随单次感觉表征变化；脑片实验显示秒级关联窗口内的突触特异可塑性，光遗传操作影响新的感觉—奖赏关联学习。
- 适用边界：局部一次学习证据不等于任意网络无需训练或万能权重编辑。
- 工程映射：维护资格迹和稀疏学习事件；事件发生时更新受影响的局部参数，不必每一 tick 全网反传。比较长短资格迹、随机事件与任务相关事件。

### 5. 神经调质教学信号可异质化

- **Liebana et al.** *Dopamine encodes deep network teaching signals for individual learning trajectories*. **Cell**, online 2025-06-11；期刊 2025-07-10，188(14):3789–3805.e33. DOI: 10.1016/j.cell.2025.05.025.
- 原文：<https://www.sciencedirect.com/science/article/pii/S0092867425005756>
- 作者公开稿：<https://pmc.ncbi.nlm.nih.gov/articles/PMC7619352/>
- 已证实：长期小鼠决策学习中，多巴胺信号对应部分刺激—选择关联，光遗传操纵会选择性改变关联；具有异质教学信号的深层模型解释相关数据。
- 工程映射：NDU 仍可为统一外部目标，但内部更新要有任务/通道/细胞定位，资格迹乘局部调制比全局标量乘所有权重更值得测试。

### 6. 回放可以参与构造新组合

- **He et al.** *Human hippocampal ripples coordinate planning sequences and compositional representations in neocortex*. **Nature Neuroscience**, 2026-05-06，29:1711–1721. DOI: 10.1038/s41593-026-02291-3.
- 原文：<https://www.nature.com/articles/s41593-026-02291-3>
- 已证实：28 名癫痫患者的颅内记录中，海马 ripple、回放和 mPFC 中组合推理表征更新相协调，回放强度与推理效率有关。
- 适用边界：临床记录的相关性与机制解释应区别于完全因果证明。
- 工程映射：memory cell 输出可组合的状态转移/技能片段，供规划系统离线重组；评价未见过的技能组合，而不仅是检索记忆中的原轨迹。

### 7. 回放不必依赖单一中央记忆系统

- **Thompson et al.** *Replay of procedural memory is independent of the hippocampus*. **Nature Neuroscience**, 2026-07-23，29:2237–2248. DOI: 10.1038/s41593-026-02362-5.
- 原文：<https://www.nature.com/articles/s41593-026-02362-5>
- 已证实：小鼠程序性学习的背侧纹状体离线回放与后续行为改善相关，其特征在双侧海马损伤后仍存在。
- 工程映射：允许执行/技能子系统拥有自己的局部回放缓冲和巩固调度，跨 cell 通过统一事件协议协调；不要求所有学习都经过单个 memory cell。

### 8. 稳定性是持续维护的主动功能

- **Sancho et al.** *Astrocyte CCN1 stabilizes neural circuits in the adult brain*. **Nature**, 2025-12-17. DOI: 10.1038/s41586-025-09770-w.
- 原文：<https://www.nature.com/articles/s41586-025-09770-w>
- 已证实：转录组、电生理和成像证据支持成年视觉皮层的星形胶质细胞通过 CCN1 维持突触与回路稳定性。
- 工程映射：稳态模块监测激活率、参数尺度、连接拥塞与输出漂移，调节更新速率和增殖/剪枝。不能把胶质细胞简单理解为无状态的资源调度器；软件模块仍是功能类比。

### 9. 持续学习应直接测量可塑性丧失

- **Tang et al.** *Mitigating Plasticity Loss in Continual Reinforcement Learning by Reducing Churn*. **ICML 2025**, PMLR 267:58883–58904.
- 原文：<https://proceedings.mlr.press/v267/tang25g.html>
- 已证实：论文将 continual RL 的输出 churn 与 NTK 秩下降联系起来，提出 C-CHAIN 并在多组 RL 基准评估。
- 工程映射：每次更新除报告当前收益，还记录旧任务输出漂移、新任务学习曲线、有效秩及闲置单元比例。有效秩是诊断代理，不能替代行为保持率。

### 10. 多模态持续编辑需要分开统计和编辑子空间

- **Li et al.** *Modality-Decoupled Online Recursive Editing*. **ICML 2026**, PMLR 306:72428–72455.
- 原文：<https://proceedings.mlr.press/v306/li26ji.html>
- 已证实：M-ORE 从近端投影构造闭式更新，以 Sherman–Morrison 递推更新；视觉投影与文本模块各自维护局部性统计，并使用固定正交低秩编辑子空间。
- 工程映射：可在 HIA 中实现小型确定性线性编辑核，按模态分别维护统计量，用精确保留样本检查更新后输出。论文任务为特定 MLLM 编辑，不是从零造 foundation model。

### 11. 长期编辑要建模更新之间的统计关系

- **Ma et al.** *More Edits, More Stable: Understanding the Lifelong Normalization in Sequential Model Editing*. **ICML 2026**, PMLR 306:84195–84250.
- 原文：<https://proceedings.mlr.press/v306/ma26f.html>
- 已证实：论文研究 running statistics 对 value gradients 的归一化，在 ridge regression 的特定设定下分析更新正交性和范数；StableEdit 使用 warm-up 和 whitening。
- 工程映射：局部编辑状态必须持久化，不能每次重置为单轮编辑。比较无归一化、逐 cell 归一化和跨 cell 共享归一化；观测数千次编辑后的新旧任务曲线。该论文没有证明任意非线性网络可无限无损编辑。

### 12. 已发表的自修改 agent 给出有限 RSI 对照

- **Zhang et al.** *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*. **ICLR 2026** poster；OpenReview 于 2026-01-26 标注发表，2026-04-11 更新。
- 官方论文：<https://openreview.net/pdf?id=pUpzQZTvGY>
- 官方作者页面：<https://sakana.ai/dgm/>
- 已证实：通过 agent 自身代码的提出、评估与保留，实现 coding benchmark 上的改进，并保留多样化 agent 档案作为后续搜索起点。
- 适用边界：论文重点是冻结 pretrained foundation model 下的工具和工作流改进；它没有展示 foundation model 从零训练的递归升级。这是 Hepta 必须公平比较的既有 self-improvement 基线。
- 工程映射：分别评估任务求解器提升与“产生下一代改进的学习器”提升；保留冻结学习器和同预算随机搜索基线。

## 可落实的 stem 与分化原则

### 映射仓库现有七类（主审计已确认名称）

现有 `CellFamilyV1` 为 **Perception、Memory、Prediction、Control、Action、Verification、Learning**，共有 11 个 role；`Control` 中包含 `Decision/Value/Planner/Router`，`Communication` 横跨 family。该清单已由当前主线源码与调用点审查确认。以下不新造第八类：

| family / role | 下一步机制 | HIA 层应暴露的实际对象 | 必须有的消融或故障试验 |
| --- | --- | --- | --- |
| Perception | 模态分离的表示、置信度与局部适配；将前馈表征和教学输入分开 | 模态/形状明确的观测端口，特征状态，局部键统计，教学端口 | 单模态/跨模态遮挡；感知适配是否破坏旧模态；类型合法但语义错配 |
| Memory | 分开的情景、语义与技能记录，支持局部回放和跨模块组合 | 有时间/版本的 episode、压缩状态、检索和回放策略 | 旧信息复现、新组合泛化；集中与分布式回放在等内存下比较 |
| Prediction | 学习可检验的状态转移、奖励和不确定度，供 planner 调用 | 输入状态/动作，预测分布或明确误差范围，多步 rollout 状态 | 分布外转移、反事实动作、随预测步长增加的误差；错误预测是否被 control 识别 |
| Control / Value | 全局目标分解为通道和 cell 相关的教学向量 | NDU 分量、资格迹引用、局部 credit 向量，目标版本 | 标量广播、局部向量、打乱向量三方对照；延迟奖赏迁移 |
| Control / Planner | 以记忆中的 primitives 组合候选行为，借 prediction 模拟 | 有预算的组合图、候选 rollout、价值比较，成功/失败反馈 | 未见过的 primitive 组合，屏蔽回放或打乱时序后的变化 |
| Control / Router | 按信息收益、成本和拥塞进行稀疏路由、竞争和抑制 | 端口和边的类型、稀疏路由权重、队列/时间/内存预算 | 相同有效算力下稀疏与全连接，单 cell 故障，路由抖动/拥塞 |
| Control / Decision | 把预测、价值和可执行约束合并为最终动作选择 | 行为候选、任务上下文、动作前置条件、决策记录 | 目标冲突、预测误差、相同反馈不同代价；比较规则/固定策略基线 |
| Action | 可组合技能与真实环境转移；本地程序性回放 | 明确输入前置条件和执行结果的 skill，运行时反馈，局部 replay | 动作失败、延迟、状态变化；工具返回成功但任务目标未完成 |
| Verification | 固定的行为证据与独立评价；这主要是工程角色 | 接受准则、完整结果、父代/候选差异，独立任务集 | 错误结果、伪报成功、选择集泄漏；候选不能改评价目标或答案 |
| Learning | 选择局部更新法、长期统计、更新接受/拒绝、必要时分化 | 资格迹、投影/低秩编辑、长期归一化、分化事件和代际版本 | 多轮编辑后的旧能力留存；冻结/可学习更新器；不可行编辑是否真实返回 |

`Communication` 应提供跨 family 的统一消息与回放格式。数据、教学、调制、结构变更消息需要不同契约，不能用一个不区分语义的自由文本总线承担全部功能。这里的区别服务于归因和兼容性，不是要照搬生物分子。

**关键架构判断：Learning 是更新规则与元学习的组织者，并不意味着所有可塑性状态都集中放在 Learning cell。** Perception 的模态统计、Memory 的压缩/巩固状态、Prediction 的转移残差、Action 的技能回放、Control 的资格迹应由对应模块保有。这种组织允许各功能族独立维护局部状态。它能否减少跨 cell 传输、中央调度及总成本，需要在相同总内存、数据与执行预算下测量；副本同步和恢复费用也须计入。

这七类在软件职责上是合理分解；仍须以功能和消融证明各角色，不能借对应的脑区/细胞名直接宣称机制已经存在。

建议统一 stem 保存四类状态：

1. **执行状态**：局部动力学、短期状态、可重放事件序列。
2. **可学习状态**：局部权重、资格迹、统计量、可编辑参数集。
3. **结构状态**：能力 profile、输入输出类型、邻接边、分化父代。
4. **评价状态**：任务分布、旧任务锚点、资源实际开销、当前版本和回退版本。

固定的七类 profile 可以承载不同能力，但每一种都须有独立输入、输出、更新信号和破坏性消融。仅更换标签、系统提示或同一个核的不同常量，不能算已开发了七种机制。

“分化”应由实际不可兼容性触发，例如保护旧功能时新目标落在不可编辑子空间、跨任务梯度/更新冲突持续存在、状态/带宽预算不足。在预算允许时生成新实例并进行模块级评估；新实例必须证明其增益足以支付调度和维护成本。

## 一个可证明、可测试的局部权重编辑核

以下是标准投影优化的独立推导，适用于线性读出，**不冒称新文献中的完整算法**。给定读出矩阵 W、当前输入 x、目标 y、保护键矩阵 K，令 P 为 span(K) 的正交补投影，即 P=I−KK†。考虑：

`min_Delta 0.5 ||Delta||_F^2 + eta/2 ||(W+Delta)x-y||_2^2`, subject to `Delta K = 0`, `eta > 0`。

令 r=y−Wx、z=Px，则该严格凸正则化目标的唯一极小点为：

`Delta = eta * r z^T / (1 + eta ||z||_2^2)`。

推导：可行更新只需作用在 K 的正交补；目标涉及其中的方向 z，所有其他方向只增加正则项。设 Delta=a z^T，代入并解二次目标的一阶条件即得结果；亦可用 Sherman–Morrison 公式。于是 `Delta K=0`，且 `y−(W+Delta)x = r/(1+eta||z||^2)`。

可检查后果：

- 保留键上的线性读出严格不变；有限精度实现应给明确数值容差。
- 若 r≠0 且 z≠0，新目标残差按给定比例下降；有限 eta 通常不会精确实现新目标。
- 若 z=0 且 r≠0，保护约束使这个输入上的目标无法改善；应返回受阻状态，评估扩容/分化，不能将零更新记为学习成功。这不表示正则化优化问题无可行解。
- 若 r=0，目标已经满足，应返回零更新与 already-satisfied；不计作新增学习收益，也不计作失败。
- 实际非线性网络的下游行为、保护键之外的分布和 HCSN 正权/动力学约束不由此推导覆盖；有额外约束时要重新解受约束问题并验证可行性。

这给出一个很小但真实的闭合单元：声明约束—求解—执行—核对保持量—接受或拒绝。它比宣称任意权重编辑保证 RSI 更容易作为正式 HIA 算子验证。

### 已执行的局部数值检查

原 v1（现逐字保存为 `protected_cell_edit_experiment_v1.py`）曾在本地 Python 3.12.16 / NumPy 2.3.5 执行。20 个固定种子覆盖 80 个可编辑实例与 20 个输入落在保护子空间的冲突实例。保护键最大漂移为 `4.3128983829507214e-15`；预测的残差缩减公式最大误差为 `1.360049579787417e-14`；20 个冲突实例均返回零更新和不可编辑状态。同样数据的无约束更新在受保护键上的平均漂移为 `1.074411182384023`。该网格没有在后来的 active v2 脚本上重跑。

后续独立审阅发现原示例没有区分零残差：r=0、z=0被标为blocked，r=0、z≠0被标为edited。原脚本逐字保留为v1，原80/20结果未改。v2新增严格零残差的already_satisfied分支；五个确定性边界中，v1有两个预期失败，v2全部通过，包括极小但非零残差仍可编辑。没有重跑原随机网格，不能把新脚本身份套到旧80/20结果；本修复只涉及示例语义。

完整记录在 `protected_cell_edit_results.json`。该实验验证线性局部公式及其不可行边界；没有运行 HIA 编译器，没有测量真实 agent 收益，也不是 RSI 闭合的证据。双精度容差和近零子空间判定需要在正式 HIA 数值类型下重新标定。

## 六组可证伪实验

| 实验 | 对照与变量 | 主要终点 | 失败如何解释 |
| --- | --- | --- | --- |
| 类型数 | 同参数量、同总 FLOPs、同通信预算下 K=1/3/7/自适应 K | OOD 成功率、尾延迟、能耗代理、迁移效率 | 七类无优势则不宣称其必要；检查角色是否真正不同 |
| 向量信用 | 同数据下广播标量、局部向量、随机打乱向量 | 学习样本效率及旧任务回归 | 随机向量同样有效说明信用模块未被任务使用 |
| 稀疏 plateau 更新 | 无事件、随机事件、误差触发事件；资格迹时常数扫描 | 延迟奖励任务回报与每次成功更新成本 | 只有短延迟有效则未解决长期信用 |
| 分布式回放 | 统一 memory、各 cell 本地回放、混合；总缓冲固定 | 新组合任务成功率、恢复时间、通信字节 | 增益只来自更多记忆或更多算力则不归因拓扑 |
| 长期编辑 | 独立单次、RLS/投影、带归一化；连续多任务编辑 | 新目标误差、保护集漂移、旧任务留存、新任务学习速度 | 当前目标改善伴随持续旧能力丢失则未闭合持续学习 |
| 递归改进 | 冻结更新器、自修改更新器、同预算随机搜索 | 多代后单位预算的独立新任务收益；更新器自身的学习效率 | 仅求解器增益而更新器不改善，应称局部自适应而非强 RSI |

### 评价纪律

分开训练/编辑集合、候选选择验证集合和封存任务族测试集合；长期反复选择不得消费同一封存测试集。每个候选记录完整前后版本、数据划分、随机种子、实际成本和拒绝原因。盲测由不参与候选生成的固定评价器读取。至少汇报配对差异与置信区间，并保留无效/失败候选，防止搜索选择偏差。

递归改进不是把循环跑很多轮。应测量第 g 代更新器在同预算的新任务族上生成有效改进的能力，并对比固定初代更新器；框架重写、权重变动和测试通过都不足以单独替代这个终点。


## HIA 当前能力与执行次序

实际默认HIA支持Core v1–v9、Linux x86-64 object/shared生成；manifest仍声明hosted-python worker、whole_worker_self_hosted=false、whole_native_delivery_qualified=false。默认ABI围绕整数、布尔值和byte buffer；可选软件F64/SSE2历史profile不能自动算作当前安装能力。

完整Temporal V2候选含421条静态Core操作、102轮除法、40-byte输入和24-byte输出。历史记录中admission与ELF生成成功，但borrowed入口不在独立machine checker范围，lowering_refinement=unsupported，evaluate因缺必要claim被拒绝。512 prepared、0 native workload executed仍是真实边界。

14f的新原生结果需要同时承认：n≤4单列margin gate保存10,439次原生资格调用、12次方向负控及另外2次量化补充；n=2特化保存29次新核、42次通用核对照及五项SMT义务。guarded mac32通过当前MCP服务执行471个唯一输入、两侧共942次native调用，四项required claims均proved。其baseline和candidate相同，outcome=unchanged，不能当优化收益。来源：[小核增量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/wsp_checkpoint_bridge_20261229_c072/hcsn_two_cell_proof)、[151聚合的当前拆分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md)。

本轮对三份发布清单的15/20/62文件进行SHA复核，重算n=2的Fraction oracle并核对mac32完整measurement和ledger，没有新增native或solver执行。前两个包的ELF/object另存附件，本轮只核对公开回执，未冒称重读二进制；mac32原件确在Git中，已重新计算SHA。当前manifest为e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53，catalog/backend/worker/native helpers身份与原mac32执行一致，未观察到安装更替或adopt。151元素的数组遍历、进位提取、符号与最终舍入仍在host。

开发次序：Cell ABI和具体checkpoint → Q61数值/舍入/溢出 → HCSN affine/duration/reset/first-passage → 投影/递归编辑 → 七类adapter/调度 → native验证/采用 → Agentd后继请求 → 多代改进器。每步绑定源码、目标、编译器和状态schema，不能删除失败claim来扩大通过范围。

七族首个有界算子已经写成仓库开发规范HIA_CELL_OPERATORS.md：Perception的冻结decoder＋局部affine；Memory的context advance/reset与有界检索/回放；Prediction的动作条件单步/有限rollout；Control的credit、route、plan和select；Action的skill提案及结果观察；Verification的父代/候选证据比较；Learning的受保护投影编辑和递归统计。每项规定input/state/output、dtype/shape/预算、现有或待接通的写入owner、拒绝和恢复语义及首个任务验收。

首版pilot采用明确有界形状和资源，属于新开发合同，不是当前已安装能力。先通过参考算子、准确状态提交和新进程恢复，再实现并验证HIA路径，最后进行任务收益实验。完整成本从首次编码和统计构造开始，包含搜索、验证、失败候选、回滚和持久化；不能仅比较最终热态算子的时间。

原有异步checker在非负增益M、共同正权w、Mw≤qw、0≤q<1、延迟≤D、每B步更新全部坐标、归一化扰动≤ε时，验证误差界 ε/(1−q)+q^floor(t/(B+D))×初始超额。它检查声明和有限trace，不能替代真实模型增益依据或任务质量。分化改变维数时还需状态映射和新范数。最新实际HX约束另作增量审查。

## 本轮 Worker 修复与真实持久化测试

主仓库已推送首个工程提交 [5f642fb41097c3b2eb5147a53e3eaa33b7f8d849](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5f642fb41097c3b2eb5147a53e3eaa33b7f8d849)，PR为 [#8852](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8852)。共九个生产/测试文件，覆盖typed Worker和下节数值修复。随后已自动推送汇总提交 [1601d5cf577c831acc2fba584b31420df6db7bee](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1601d5cf577c831acc2fba584b31420df6db7bee)，合入审阅到的4e0379主线并加入共同范数适配器、七族开发合同、完整审计及执行证据。发布清单含122个本轮文件、约3.57MB，逐项SHA核对，单文件不超过500KiB。远端分支头与提交树已读回确认；推送不代表PR已合并或运行时已安装。

实际缺陷是上游CellPopulation/owner虽支持泛型kernel，Worker dispatch、prepared输入校验、编码与恢复却固定Sparse。新增dispatch_prepared_cell_with_kernel及recover_cell_step_with_kernel，把kernel类型贯穿真实执行链；旧Sparse入口仍作为兼容包装，原owner/request/clock/WAL检查保持。

新增测试走真实Unix issuer、数值Worker、control/metrics WAL和Cell journal。Temporal V2的Q61值1441151880680718721在状态持久化/恢复中保留非零低37位137361113473；role/mixed测试实际执行Temporal V2及Sparse兄弟。恢复消费已完成计算，没有新增issuer联系。八项bridge案例全部通过。

完整worker crate首轮188/189通过，剩余既有Agentd案例因为缺少从源码构建的Codex CLI而失败；构建CLI后精确重跑该案例通过。因此189个唯一案例都有成功覆盖，但这不是一次189/189全绿运行。随后按AGENTS.md完成just fix和just fmt，未在其后重跑Rust测试；reader/input内容未变，bridge及新增测试仅有记录在案的格式变化。这些测试证明同一进程中关闭/重开WAL的恢复路径，尚不能替代SIGKILL、电源中断或跨构建身份迁移试验。

新readout身份包含reader/input源码字节。修复后的新构建需要绑定自己的profile和模型定义，不能把旧journal的资格自动转给新二进制。

## 本轮数值修复与真实 Colab 验证

修复三个真实缺陷：有限输入可能产生inf条件数；有限叶节点残差合并或目标误差加总可能溢出；DirectProgram仍锁定旧模型指纹，使当前三个构造测试失败。前两项现在明确拒绝不可表示结果。第三项声明stable_duration_affine_v2 profile，保留原始commit/blob与旧SHA，并对当前来源重新验证，不改写历史HIA资格。

Colab CPU实际通过39项：observable readout 10、mergeable readout 12、DirectProgram 4、qualification 9、long duration 4。覆盖当前来源加载/旧来源拒绝、真实protected-head保存安装回滚、独立RK4、矩阵指数、一二阶导数、gradcheck与gradgradcheck。

状态：passed；测试39，failures=0、errors=0、skips=0。81源码753852字节在执行前后身份均一致。版本：NumPy 2.4.6、SciPy 1.16.3、Torch 2.14.1+cpu；CPU单线程。测试8.306秒，含预检脚本12.347秒。

原result.json为27235字节，SHA256=3ffbed84069db6446d908eebe83b4f8251dcc3458f8b5678249fbe0721a7cf86。请求cell-rsi-0cac303a-20261229-v1已COLLECTED且运行时released，提交和释放各一次。初始qiqian因账户占用拒绝，在确认没有该请求记录和执行后，保持请求身份改用tomas。

另有37项既有cell graph/Python Core回归通过，属于参考算法与声明检查。本地32通过/3跳过与Colab39通过存在重叠，不能相加为71个独立实验。此次CPU结果不是HIA native profile资格。

## 既有学习结果和最新 main 增量

现有冻结视频V2记录已经证明真实训练及有效早期帧路径：HCSN/MLP各两seed、每臂400步。按六个测试capture平均，HCSN MSE为0.00977754、MLP为0.00953669、复制末帧为0.01049845；HCSN优于复制，但MLP在六个capture中有五个更好，HCSN更新耗时约为MLP的8.8–10.1倍。两臂并非等算力，不能据此归因普遍结构优势。来源：[固定视频复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b59076f64d65e5068fddbbae5590b07c517368f/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)。

有限已知模型中的NDU也有真实非零改进：18个反转基线模型均替换动作，共66个状态，最小批准正优势下界约3.29e-5。这不是自然环境的在线控制或完整成本收益。来源：[有限NDU复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b59076f64d65e5068fddbbae5590b07c517368f/research/cell_system_review_20261229/continuation_7ecbb/MAIN_INCREMENT.md)。

main随后前进九个提交至07111fcb2be4c72dd75695acb45d32dd5958f318，42个新增路径没有覆盖本轮修复文件。实际HX已给出L=(2189/1600)|W|及列L1预算640/2189，对F64落盘值精确验收并向内舍入；已有965/965保存检查。该升级应明确承认，不能继续说只有抽象gain矩阵。

新增HX+theta自然字节Colab实验也有真实端到端学习，embedding发生变化；最佳HCSN测试NLL为2.713810/2.703525，仍落后同池bigram的2.377333。直接读出提升平方拟合目标，却有较差NLL/校准，不证明通用无BP学习。十三个源码SHA与固定新main一致，执行、COLLECTED和释放记录齐全。WSP新增在固定parent预算和四行支持下排除31/31错误行的受限可达性结果，没有新ACT或NDU收益。来源：[固定增量](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/07111fcb2be4c72dd75695acb45d32dd5958f318)。

这些都是本轮审阅的上游实验，不与本轮39项Colab数值回归合并计数。readiness块余量1/10不能直接作为完整记忆系统速率；原始theta卷积与归一低通记忆是不同动力学。

### 14f3088：联合记忆、持久上下文与原生核的新进展

固定新main已经有一般有限bank联合门：输入为已证明的影响矩阵、调用方给定衰减率、严格正共享bank和readiness权重；保存的5,040项资格对应四份源码身份均匹配。强反馈再生论证进一步给出有限个正记忆模式、有界Lipschitz发放率、正恢复率下的唯一不变law和有界Wasserstein遗忘界。原130项资格对应保留的archive_v1；raw比值高精度修正另外通过19个定向检查，不能写成修改后完整130项重跑。来源：[联合反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/hcsn_continuation_20261229_r2/MEMORY_FEEDBACK_ZH.md)、[再生性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/hcsn_continuation_20261229_r2/MEMORY_REGENERATION_ZH.md)。

这已经闭合了该有限抽象模型的定性长期law问题。剩余问题更具体：实际raw z驱动与证明中binary R驱动的过程身份、raw扩大状态域的实际HX导数资格、无限谱极限、实用遗忘速率，以及浮点/native/owner接线。真实111/151模式bank的保守再生常数极小；数学上正的速率不等于实际可用的混合时间。原两细胞诊断的“界1”是除以直径后的归一化值；原度量直径为4。

新持久C实验把原输入投影一次，再经固定context head构造C；C在每次实际HCSN事件继续驱动块，decoder没有输入/C捷径。图像、语音各四条原训练输入，38次NDU forward、3,040次二分、2次implicit及2次显式chain backward，16组方向差分通过且0弱信号，45个固定接口拒绝及2个终点守卫有效。其独立公共审阅报告63,669项核对，没有重新读取48个私有Tensor或重跑模型/根/反向。本轮只读审查这些原件，未把它们计作新增实验。来源：[持久C资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/README_ZH.md)。

该实验有0次optimizer更新、0次native调用，没有测得训练后的质量优势或owner集成。此前Initial54弱信号失败以及视频/语音质量负结果仍应保留。

### 4e0379：概率坐标修正与真正首达/重置算子

最后固定增量增加了概率坐标修订和Brownian首达/重置计数，九个提交52个路径不覆盖本轮修复。概率修订沿用固定HX/theta骨干，将旧log-target编码精确变换为概率坐标，再做simplex投影及正平滑。原先直接读出NLL为4.769873/4.752126，单纯解析幅度编辑后改善到3.044970/3.041641，没有新增梯度更新；新的NLL选择直接解为2.994752/2.997454，优于同平方目标固定200步BP，但仍落后旧全参数交叉熵BP的2.713810/2.703525和bigram的2.377333。

固定外部Oz诊断也保持这个排序：新直接解NLL为2.973213/2.991459，旧全参数CE BP为2.716044/2.723659，bigram为2.445920。Alice测试章已经被前阶段观察，不能恢复为新盲测；Oz仅作一次外部书籍分布诊断，两个seed不是两个独立数据集。来源：[固定修订报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e0379b3f92693ddd21eb90363f334ccbe3b2c02/tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md)。

这支持“找到并修好一个具体权重/监督编码缺陷”，不支持“所有学习可由直接编辑取代”。成本同样必须完整：共享SVD约0.058–0.071秒，但16候选验证需约9.85–11.79秒；纯解析编辑约0.00015–0.00021秒，也仍需验证选择。当前小线性子问题的便宜求解，不能按相同比例外推整个训练加速。保存的科学主体耗时168.802378秒，driver记录181.097406秒，但源码在创建/哈希私有ZIP和最终JSON之前已停止该计时，不能称为完整生命周期。回执中的run请求至响应272.393秒、执行认领至回收439.050秒、计划至回收523.753秒各含编排/等待/收集，既不等于纯计算时间，也不等于实际账单。本轮另核对36文件发布清单和21科学源身份，重新检查7,638项保存记录算术/选模与4个篡改对照，没有新模型执行。当前bigram已经使用同一512×32训练槽位，不能用“看过更多训练章”解释它的领先。

新的首达/重置算子在固定齐次Brownian活跃期、严格正reset距离、确定正不应期及独立重启增量下，导出单日期计数law、矩、log MGF和解析Jacobian。原1,602项资格对应保留的archive_v1；随后独立应力检查发现原条件导数存在溢出，逆Mills比率修复已有258项定向检查，两组源身份及parent绑定均经本轮只读核对。没有把258项写成原1,602项全重跑。来源：[首达/重置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e0379b3f92693ddd21eb90363f334ccbe3b2c02/research/hcsn_continuation_20261229_r2/FIRST_PASSAGE_RESET_ZH.md)、[Mills修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e0379b3f92693ddd21eb90363f334ccbe3b2c02/research/hcsn_continuation_20261229_r2/FIRST_PASSAGE_MILLS_ZH.md)。

目前必须统一三个不同模型的身份：Brownian首达/重置的单日期计数，binary readiness加有限记忆的PDMP，以及实际HX/theta学习中的确定性z状态推进。各自结论已经推进，但不能直接拼接成同一个生产生成元的完整证明。单日期计数边际不能独立抽样后当作有正确联合law的脉冲路径，也不能代替在线模型所需的距离/不应期年龄等完整状态。正漂移远离边界时每次触及概率小于1，重复reset仍最终停止；这要求干细胞选择时明确机制，不是给reset贴标签即可解决。

## 本轮新增的共同范数适配器

一般联合理论已由14f主线提供。本轮新增的是固定实际HX/F64权重类的适配器：逐cell允许不同非负混合系数，包括零项；对整个准入权重类使用同一范数，便于比较受约束的参数切换。

过程声明为R二元、初始q在[0,1]，q′_jk=λ_k(R_j−q_jk)，y_j=Σ_k α_jk q_jk，其中λ_k>0、α_jk≥0、每行精确和为1。固定HX导数界给出L_ij=(2189/1600)|W_ij|及列和不超过2/5，恢复率ρ=1/2。共同跳跃耦合与Dini记忆不等式给出联合比较系统，无需假设各cell独立。

取 c=min(1/20,λ_min/20)，b_jk=α_jk(2/5)/(λ_k−c)，g_j=ρ−c−Σ_k λ_k b_jk。利用λ_k/(λ_k−c)≤20/19可得g_j≥11/380>0。再令v_jk=b_jk+g_j/(2mλ_k)，全部v严格正，并有readiness列余量g_j/2>0和每个记忆列正余量。因此D=Σ_j|R_j−R′_j|+Σ_jk v_jk|q_jk−q′_jk|满足E[D_t]≤exp(−ct)E[D_0]。

范数不随准入范围内的W变化；rates/alpha固定且两侧使用相同外生参数安排时，界继续适用。改变rates/alpha、双方不同的状态依赖学习、结构增减及真实任务收益需要另外分析。raw卷积q′=−λq+R不满足这里的归一化状态盒子；raw比较矩阵有正特征值仅表示该充分比较界失效，不能据此声称真实非线性系统不稳定。

实现的v2只接收能无损表示为binary64的指定实数类型，先检查有限形状与1..128个cell、1..256个模式；拒绝bool、complex、任意隐式float对象、无长度迭代器、非正/非有限率及不精确归一化。c及范数以精确有理数字符串保存，避免把下溢的正数记作零。

初版九项测试通过后，独立检查发现NumPy大整数静默舍入、complex丢虚部和bool被接受三项缺陷。初版代码、结果和失败记录完整保留。修复后的本地15项通过，源码六文件35,793字节前后身份相同；根另重放三个缺陷，全部明确拒绝且无warning。测试包括实际HX导数/生成元、独立比较矩阵与指数、慢模式和raw范围反例，以及与上游compile_margin的一例交叉调用。独立Colab CPU执行现已完成：15通过、0失败、0错误、0跳过，六文件SHA前后相同。Python3.13.18、NumPy2.4.6、SciPy1.16.3，进程线程数前后均为1；测试0.078秒，含预检脚本0.435888秒。新请求cell-rsi-0cac303a-20261229-joint-v2已COLLECTED、owned runtime已released，run/release各一次。原result.json为14,662字节，SHA256=9610f33d5e95c83ec757f039e1ec26d66e284fd2705dd31a52830c9a3b85e092。它复核同一本地15项，不计成30个独立实验，也不复用前一39项或上游5,040项。


## Runtime 发布与剩余工程边界

[hepta-runtime PR #761](https://github.com/TrillionniumFoundation/hepta-runtime/pull/761) 已发布commit f45378e7ba37c5c167c28b59711e65123d55b57e。它修复provider错误被压成HTTP_ERROR的问题，仅保留类型受限的HTTP状态、封闭RPC action/status和unknown-effect标记。原源码对新增回归有3个错误，修复后全部50项router测试通过。没有更改账号认证、重试或当前安装。Kaggle qiqian本次refresh401只说明该次观察，不能推断其他账户同因；本轮任务已由Colab完成。

首个主仓库PR的全仓Codespell报告228行错误，九个改动文件中没有相应错误；blob policy在Fence初始化阶段失败，未进行文件大小检查。这些是实际CI阻塞，不能记作全绿或绕过。后续commit的状态以其自身检查为准。

严格模块检查仍有compiled-use一项缺口。220份Cargo.toml未发现外部依赖或别名调用；该crate是proposal-only动作ABI、VecDeque队列和未配置sandbox，没有真实OS/browser执行。需要确定产品调用者和执行/终态/reconciliation所有者后再登记，不能靠猜owner刷绿。此前保存的 `scripts/hepta-docs.py verify --profile development` 与 derived consistency 检查通过；它们与默认 `scripts/hepta-module-docs.py verify` 是不同门禁，不能互相替代。默认门在干净的1601提交上先被浅克隆的历史祖先判定阻塞；标准有界加深历史后五个祖先判定全部通过，默认门进一步明确报出多模块映射源码已变化或在历史锚点不存在。原失败与修复后观察均保留；本轮没有把旧资格记录直接改绑当前提交。

仍需闭合：普通Agentd实际Cell安装和后继采用、持久HCSN kernel、七类专门学习与局部信用、role/mixed/HCSN迁移及真实路由切换、完整HIA borrowed-loop验证、新源码HIA资格、多代改进器在独立新任务上的完整成本净收益。每项都需要具体实现或实验，不能由文档检查、单步数值稳定或历史测试总数代替。

## 怎样判定递归改进

将任务求解器P与产生改进的过程U分开。在独立新任务上交叉运行(P0,U0)、(Pg,U0)、(P0,Ug)、(Pg,Ug)。同一初代求解器上，Ug相对U0能否以同预算产生更好结果，才隔离出改进器自身进步；Pg搭配固定U0的改善主要反映求解器积累。还需报告交互及旧能力保持。

架构对照应有相同任务、信息、工具权限和目标，改变参数共享、状态分区和路由组织。1/3/7类对照不能删除对照臂的必需功能。完整成本包括失败候选、评估、回放、通信、编译和存储。测试集被用于调整下一代后应转为开发信息，未来收益需要新任务族。

训练更久、持续改权重或重复筛选不自动构成递归改进。验收应测量新任务的单位完整成本收益、旧能力保持、改进器产出效率及跨代可重复性。


## 最后发布增量：62b主线与d81470ee交付

最终提交 [d81470eeff49325566d80e3533b829ec1c4b06c6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d81470eeff49325566d80e3533b829ec1c4b06c6) 的两个父提交为原交付1601d5cf和已审主线62b3f011。新tree为031367297e7425e6323889acd09e8fde97cfb249，本地完整staged tree与GitHub新tree一致，远端branch/head/parents已读回核实，工作树干净。原122份交付不变，新增12个路径（含Windows工作流修复及增量证据），合计134个本轮路径。

### 全局 law 梯度的新进展

`research/ndu_portfolio_continuation_20261229/natural_inputs/global_law_gradient_v1` 完成了两个固定四原子等权分布的一阶分块梯度接线。每个模态先对整份 law 求一次 NDU cotangent，再按两个 B2 块重放并累积参数/输入梯度。保存原件记录 8 次模型 forward、2 次整律标量 forward、2 次整律标量 backward、4 次模型 backward、160 次标量迭代，以及 6 个实际拒绝。

这是原 `content_ndu_gradient_v1` 图像/语音模型的资格推进，不是 persistent-C 模型续训；没有 context head、optimizer 更新或 native 调用，也没有重跑原 B4 对照。四个固定样本及概率均冻结，不能外推总体无偏性或真实在线分布漂移。

若隐式全局目标满足 `F(U,Y,p)=0` 且 `F_U` 非零，一阶链式法则给出 `dU/dtheta = sum_i alpha_i dY_i/dtheta`，其中 `alpha_i=-F_Yi/F_U`。分块正确性要求先绑定完整 law 的 cotangent，在各块重放期间保持模型代际、原子顺序、概率及模型状态一致。对每个小块独立重算非线性 NDU 后取平均，一般不等于该整律导数；冻结 cotangent 的 surrogate 也不能直接用于二阶导数或可学习概率的完整导数。

本次复核只读原公开数值、源码和 manifest，没有加载私有 Tensor 或新增模型/反向调用。该接线为分布式局部学习提供可执行起点，但普通 Cell 的信用分配、采用与后继任务仍需集成。

### WSP：实际 checkpoint 的原生工件链完成

固定的 Linux stdio MCP 原件表明，预选的 9,988 字节 checkpoint 已完成一次旧字节负控、一次 768 元素原生 patch 和一次原生 restore。candidate 与先前冻结候选的全文件 SHA 一致，restore 的全部字节及 SHA 与原 child 一致；正常 EOF、exit 0。该具体工件缺口已闭合。

实际完整 binary 来自 Runtime `2d6af0fc259986e2a048c1fc783b800fe987805f`。两个相关源文件与后来的候选版本同源，只能支持该组件事实，不能继承新 binary 的完整 CI、FirstPassageMass guard 或完整 HIA 资格。原 Mac 平台拒绝包保留。工件仍声明 `behavior_evaluated=false`、`production_eligible=false`，没有生产激活或新质量评估。

Tokenizer 当前纯序列路径复演为 32/32，通过时没有 encoder forward；历史 GPU capture 未保存对应输入字节，不能用当前重建补造历史一致性。其 cgroup 峰值碰到 1 GiB 上限，不能据此批准完整 encoder。云三样本协议仍只是设计，runner、完整私有输入身份及实际资源资格未闭合。

新的 top-4 支持集仅由历史 parent head 耦合确定，为 `[454,467,298,456]`，旧 child 差分和固定 ACT 成本继续扣除。含交叉项的有限扰动配对界排除原 31/31 错行在该预算、该支持族中的修正；最小间隔/上界为 8.2005175475，最小剩余间隔 0.1359351691。范围是固定 capture 的理想实数模型、F64 求值，不是任意 F32 候选的全域数值证明，也没有新增候选或交易收益。

本次 WSP 审阅核验五份 manifest 所列 55 文件、406,280 字节，另对保存的 tokenizer 和可达性记录重新聚合。新增 tokenizer、模型、原生与 provider 执行均为零。

### 默认模块文档门：区分环境与历史资格

在干净的 `1601d5cf` 上，默认 `scripts/hepta-module-docs.py verify` 首先因浅克隆而无法确认五个历史 sourceBase 的祖先关系。采用服务器支持的标准 `git fetch --filter=tree:0 --deepen=1600` 补齐固定 main 的提交历史后，五项祖先命令全部返回 0；没有修改 `.git/shallow` 或校验逻辑。

完整默认门随后仍返回 1，明确报出 27 个模块的问题：8 个模块的映射源码已变化，19 个模块的映射路径在历史锚点不存在。这是实际资格记录陈旧，不能继续归因于浅克隆。原失败和历史补齐后的原观察均随附；没有把 sourceBase 直接重指当前 HEAD 来刷过门禁。

此前 `scripts/hepta-docs.py verify --profile development` 及 derived consistency 的通过记录仍有效于其原命令和范围，不能替代默认 qualification 门。`compiled-use` 的实际 owner 归属也仍待闭合。

### Windows checkout 修复与其他 CI 结果

`1601d5cf` 的 Windows Bazel clippy 在 `actions/checkout` 遇到已有长路径，Git exit 128，尚未执行 Bazel/clippy。仓库原 `core.longpaths=true` 设置位于 checkout 之后，因此无法修复这一步。

本次在 `.github/workflows/bazel.yml` 的四个 Windows 入口（shard、native main、clippy、release build）加入 checkout 前的 Windows-only 配置，检查 Git 退出码并读取 bool 值。补丁仅增加 40 行；移除四个新步骤后，整个 YAML 与原版完全相同，原矩阵、权限、目标和所有旧步骤保持。临时副本应用和 YAML 结构核验通过；没有宣称已在本地执行 PowerShell 或 Windows。

另两项失败具有独立原因：base-merge 身份门发现 event base `4e0379` 与运行时 main `d6cd52` 不同；Blob size policy 的 Fence 在 checkout 前无法验证本地 service-addon 的可执行文件身份，返回 `local_control_inventory_unavailable`，没有执行文件大小检查。不能将后者笼统归为网络故障，不能删掉 Fence 或放宽 allowlist 来消除。当前没有找到与该精确失败对应、已验证有效的版本修复。

该 head 的 Codespell 实际报告 236 处、83 个文件。与本轮 122 个路径相交的 8 处全部位于保留的首次 CI 日志摘录，活跃源码/文档没有命中；其余 228 处在本轮路径之外。保留这些历史原文，不修改原始失败记录来消除拼写检查；此门仍记作失败。

本次合入已审查的固定 `62b` 主线并提交 Windows 修复。新的 CI 必须按新 head 单独观察；推送不等于已合并、已安装或 CI 全部通过。完整原始失败仍保留在相应 GitHub job，随附 JSON 列出固定链接和官方配置依据。

### 仍未闭合的 RSI 主路径

七族接口及 Worker 修复已经推进，现有持久化和执行所有者应保留。下一步仍须实现普通 Agentd 的完整 Cell 安装、独立评价和后继采用；统一真实 HCSN 状态与生成元身份；完成 role/mixed/HCSN 迁移、路由切换及进程崩溃恢复；完成完整 HIA borrowed-loop 的独立验证。多代改进器的优势必须在新任务上，以冻结改进器对照、旧能力保持和完整资源成本独立证明。

本次补充没有新增训练、native 性能实验、生产采用或周期任务，也没有把上游已有科学运行计作本轮新增执行。


固定原件入口：[global-law](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb/research/ndu_portfolio_continuation_20261229/natural_inputs/global_law_gradient_v1)、[native checkpoint](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain)、[top-4可达性](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb/research/wsp_checkpoint_bridge_20261229_c072/top4_support_reachability)。本次global-law身份复核覆盖114个发布成员、22科学源、38原身份别名和60归档映射，全部匹配；集合有重叠，不相加为实验数量。
