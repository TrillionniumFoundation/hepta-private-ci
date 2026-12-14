# 七类 Cell 的神经科学依据与可证伪开发计划

研究截点：**2026-12-14（America/New_York）**。
本文补充同目录的系统审计，讨论机制选择与实验设计；不将文献结果视为 Hepta 已具备的能力。

## 1. 继承哪些结论，新增什么

本报告沿用前次 [Cell/RSI 审计][prior-audit] 的“**1 契约 + 2 可训练 family + 7 职责**”、独立 EVAL、分层接口与阶段性 HIA 迁移方案。
前次已经提出 editor × target 交叉评价，并核算了 EVOLVE-1 的适应—保持权衡及 Kaggle 的 NoUpdate/成本结果；这些不是本次新成果。
七类实现以 [owner closure 固定版本][population] 为证据，研究分支能力不能自动计入 main。

本次增量是把 2025–2026 年原始研究转成具体、可被否定的机制假说，并明确每类 Cell 应测什么、什么结果不足以支持它。
全文区分四种证据：**生物实证**、**计算模型结果**、**条件数学推导**与**Hepta 待验证工程假说**。
预印本单独标记；作者代码已定位不等于已在 Hepta 复现。

**判断：以 Cell 为计算和可塑性单位的系统具有研发可行性，但现有证据没有证明持续 RSI，更没有证明全面超越现有 agent。**
可验证的目标应是：在明示任务分布与资源预算下，提高任务效用、保持能力和后续改进效率。
“更像生物”“角色更多”“可以改自己的代码”分别描述设计或机制，不能替代这三个结果。

## 2. 七类、十一角色与七种记忆群分别是什么

| 分类 | 内容 | 解释边界 |
|---|---|---|
| 七类研究 Cell | PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN | 当前工程职责，不是生物学证明的最优数量 |
| main 的 `CellRoleV1` | Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication | 十一项细粒度语义；枚举存在不证明生产 dispatcher 或习得专门化已经完成 |
| HNMF memory populations | Sensory Trace、Episodic Binding、Semantic Concept、Procedural Skill、Predictive World、Utility/Salience、Meta-Memory | 记忆内部功能，可分布在多个 Cell，也可由共享实例承载 |

真实生物细胞分类也有不同分辨率。小鼠全脑图谱报告 34 classes、338 subclasses、1,201 supertypes、5,322 clusters；2026 BICAN 进一步强调跨物种、多模态与共享本体。[T1]、[T2]
这些研究没有给出软件最优 Cell 数量，不能以脑细胞名称为七类职责补造必然性。

**EVAL 是七类之外的采用 authority。** VERIFY 判断任务事实、约束和动作；EVAL 判断更新是否有资格被采用。
两者可以交换证据，但候选程序不能因此获得修改最终评价数据、评分定义或采用规则的能力。

建议的 HNMF 映射如下；它是设计关系，不表示已有完整生产接线：

| 记忆群 | 主要承载职责 | 关键协作 |
|---|---|---|
| Sensory Trace | PERC / MEM | PRED 使用时间、缺失与来源信息 |
| Episodic Binding | MEM | PERC 提供观察，ACT 提供实际结果，VERIFY 检查一致性 |
| Semantic Concept | MEM | LEARN 巩固，VERIFY 提供反例与证据 |
| Procedural Skill | ACT / MEM | CTRL 选择，LEARN 更新，VERIFY 检查后置条件 |
| Predictive World | PRED | MEM 提供经验，CTRL 使用预测 |
| Utility/Salience | CTRL | LEARN 分配信用，MEM 调整存取优先级 |
| Meta-Memory | MEM / VERIFY | CTRL 选择补查或弃权，LEARN 校准 |

功能依赖不要求每步串行调用七个完整 LLM。职责、记忆类别、进程边界和模型副本数量应独立选择。

## 3. 基础干细胞：共同契约与具体模型分开选择

软件干细胞宜继续采用共同的持久状态机契约，包含 typed ports、状态布局、更新算子、资源界、生命周期与谱系。
语义 family 提供共享表示及私有 head/adapter；时序 family 提供 action-conditioned 的状态演化。
具体 encoder、decoder、GRU、对角递归或新核都属于候选实现，须在同一任务与成本面板中竞争，不能靠生物名称选定。

| 应分开的对象 | 示例 | 不能混同的变化 |
|---|---|---|
| 共享基底 | 冻结 encoder/decoder、只读算子 artifact | 换 base 不是普通局部状态更新 |
| 稳定身份 | 端口、状态 schema、允许算子与能力 | 改任务标签不自动改变长期类型 |
| 表型配置 | adapter/head、时间常数、调制灵敏度 | 参数不同不自动证明功能互补 |
| 实例状态 | belief、hidden、episode/cursor、短时痕迹 | 推理适应不自动等于学习 |
| 任务角色 | 本轮承担 PRED 或检索职责 | 角色数量不等于独立模型数量 |
| 谱系与采用 | 父版本、提案、评价、采用、回滚 | 生成候选不等于候选已用于服务 |

Fezf2 小鼠研究发现，建立亚型身份的基因还能参与活动依赖的抑制输入调节；另一项电生理研究显示，神经调制按细胞与受体类型改变计算表型。[N1]、[N2]
工程推论是保持身份、快状态和慢适配的分层；这不支持每一步任意改写全部内核。
更换 encoder 后，相同维数不保证语义兼容，表示桥接、迁移与保持必须独立验收。

暂不为仿生性直接增加“胶质”第八类。先把资源、稳态和调制做成跨 Cell 控制平面。
2026 胶质网络示踪发现特异、可塑的局部与远程网络，可启发数据图与调制图分离；是否值得增加独立服务仍由延迟、成本、故障隔离和效用决定。[N5]
旧 Kaggle 研究已表明，已知 task ID、同参数与更新时钟下，shared bank 与 routed heads 可完全等价。[prior-audit]
继续增加亚型之前，应先证明负迁移、时标差异、通信或故障域使这种等价不再成立。

## 4. 最新证据能支持哪些机制

| 原始研究 | 证据性质 | 本文采用的有限结论 | Hepta 中仍需验证 |
|---|---|---|---|
| 树突向量教学 [N3] | 小鼠 BCI 与因果扰动 | 教学信号可依各神经元的任务角色而异 | 局部信用是否改善样本效率与任务效用 |
| 信用扩散 [N4] | RSNN 计算研究 | 所测稀疏反馈任务受益，稠密反馈优势弱 | 通信成本、拓扑与适用范围 |
| 胶质多天痕迹 [N6] | 小鼠记忆实验 | 慢状态与后续重遇共同参与记忆稳定 | 巩固选择是否优于固定 replay |
| 关键期信用分配 [N7] | 斑马鱼实验与模型；预印本 | 先组织连接、后降低结构塑性可保护学习 | 何时重连、何时固定及其保持代价 |
| GNCA 分化 [N8] | 形态生成模型分析；预印本 | 共享局部规则可形成不同状态群体 | 是否形成有工具能力且互补的 Cell |
| 程序性独立回放 [N9] | 小鼠实验 | 程序性回放可独立海马并关联后续表现 | MEM 与 ACT 两种回放是否有净收益 |
| 多巴胺快速调制 [N10] | 小鼠因果实验 | 快速行动时序调整可与慢学习并行 | CTRL 快状态是否提高成功率而非只改变速度 |
| 分域元认知 [N11] | 人类行为实验 | confidence 偏置、敏感度与效率可分离 | VERIFY/MEM 是否需要分域校准 |

这些结果来自特定动物、任务或人工模型。生物中发现一个机制，不证明其软件类比优于现有算法。
树突与注意力映射、慢速稳定反馈也可加入候选清单，但都应先做局部复现与等预算对照，不能直接要求替换基础模型。[N14]、[N15]

## 5. 七类研究路线与 HIA 开发边界

本节均为**待实施实验**。算子描述不是声明仓库已经具备对应 API。
共用验收顺序为：数值/状态语义一致 → 完整调用与恢复 → 机制消融 → 独立任务收益。

### 5.1 PERC：内容表示、预测反馈与来源

**假说。** 共享 encoder 上的短时反馈调制，可在缺模态和分布变化时改善感知，不必每次重训 base。[N3]、[N12]
**HIA 边界。** 先实现有界投影、mask、归一化、残差/误差信号和局部状态；媒体 encoder 通过已获资格的 provider 提供。
输入保留事件时间、可用时间、模态与来源；预测补全必须与真实观察区分。
**实验。** 固定 encoder、数据及总预算，比较无反馈、正确反馈、打乱反馈；加入异步模态、遮挡、缺失和未见组合。
**判据。** 同时测终局任务成功、来源错误和额外延迟；只有重构误差下降不足以证明感知收益。
**否定条件。** 正确反馈与打乱反馈无差异，或收益被额外计算解释，则不采用该反馈机制。

### 5.2 MEM：事件事实、语义压缩与慢速巩固

**假说。** 可追溯事件、压缩语义和慢速巩固分开，可降低干扰而保持事实细节。[N6]、[N13]
压缩 RAG 已由前次审计讨论；本次新增的是利用慢速痕迹与重遇选择巩固的实验，而非宣称新造了记忆体系。
**HIA 边界。** 先做事件/trace、确定性检索、排序、压缩和失效；保留 exact 作为对照，生成重构作为带来源的候选。
**实验。** 交换相似情节的人物、时间和工具结果；比较 exact/RAG、纯 embedding、概念加残差、固定 replay 与痕迹选择。
**判据。** 共同测事实正确率、冲突、删除、旧知保持、存储字节、训练曝光量和总延迟。
**否定条件。** 提高 recall 却增加无来源细节，或只靠更多 replay 获益，则不能归因于分化记忆。

### 5.3 PRED：动作条件化与稀疏信用

**假说。** 在反馈稀疏、延迟较长的回路中，局部资格迹配合信用扩散可提高训练效率。[N3]、[N4]
**HIA 边界。** 先迁移有界 transition/readout、eligibility 和信用消息；小模型保留 BPTT 参照。
观察推进、反事实预测、训练更新和采用分别记账；不能让 `predict(action)` 隐式消耗真实事件。
**实验。** 交叉比较稀疏/稠密反馈、局部/随机扩散、正确/打乱信用；加入转移反转、长时延和未见动作组合。
**判据。** 报告梯度方向差、隐藏 NLL、决策 regret、状态恢复与消息成本；样本量和通信总量保持可比。
**否定条件。** 只在特定稀疏条件有效就限制适用范围；没有优于 BPTT 或固定预测基线时不替换。

### 5.4 CTRL：快速调制与慢速策略

**假说。** 阈值、动作倾向和预算的快状态调节，可在不更新策略参数时适应环境变化。[N2]、[N10]
**HIA 边界。** 分别表示任务价值、风险、信息价值与费用，再做有界归约与快状态更新。
NDU 与多巴胺只是可比较的抽象，不能直接宣布两者等价；外部目标和 EVAL 标准不在可编辑状态内。
**实验。** 固定参数开/关快调制，比较 fixed hybrid、learned router 和预算匹配策略；使用能区分相关性与信息价值的任务。
**判据。** 同时测成功率、regret、时延、频率和成本，区分“做得更快”与“做得更对”。
**否定条件。** 更多动作只提高频率、增加费用或损害成功率，则不计为学习进步。

### 5.5 VERIFY：分域校准、弃权与独立评价

**假说。** 按任务域校准并允许补查/弃权，可降低错误高置信及错误动作的总损失。[N11]
**HIA 边界。** 承担可判定的类型、范围、来源绑定和前后置条件；语义判断由显式模型提供，校准 artifact 单独版本化。
VERIFY 可以发现任务错误，但不能因为给自己打分而获得 EVAL 的更新采用权。
**实验。** 加入不可回答、过时记忆、相同表面不同真值、跨域转移；在相同 coverage 与总预算下比较。
**判据。** 报告误报、漏报、Brier/log loss、选择性风险、补查成本和终局损失；少量零错误或恒定分数不够。
**否定条件。** 收益只是普遍拒绝更多任务，或校准仅在原域成立，则不得称通用 verifier 已完成。

### 5.6 ACT：可执行技能与独立回放

**假说。** 对技能序列与前后条件的回放，可产生不同于检索过去文本的巩固收益。[N9]
**HIA 边界。** 实现有界技能状态、typed action 和结果反馈；执行权限、幂等、副作用和恢复由宿主 owner 持有。
模型提出动作、宿主实际执行、环境结果和任务成功分别留下可核对记录。
**实验。** 比较固定脚本、逐步 planner、技能回放；加入 API/环境变化、中断、重复消息和新技能组合。
**判据。** 由独立环境终局验收，计成功率、错误副作用、恢复率、延迟和完整成本。
**否定条件。** 只记住既有脚本，或模拟成功不能转成实际成功，则不计为可迁移程序性能力。

### 5.7 LEARN：少量塑性、关键期与结构选择

**假说。** 快状态、中速参数和慢结构分离，先分化接线、后低频重连，可改善适应—保持权衡。[N7]、[N8]、[N14]
**HIA 边界。** 先做资格迹、归一化、裁剪、稳态与更新约束；更新产生不可变候选，经独立 EVAL 决定采用。
继续保留有限塑性槽位；同一时间开放更多参数必须证明收益，不能以“七类都可塑”为目标。
**实验。** 固定图、每步重连、先分化后固定、低频重连四组，同数据、参数和总更新预算。
**判据。** 分别测新任务学习、旧任务保持、角色塌缩、故障恢复及跨代 editor 效应。
**否定条件。** 复杂结构不优于共享 Cell 加 role tag，就减少自由度，不以形态更复杂作为进步。

## 6. 全局 NDU 与局部信用需要怎样的关系

不能把“标量 NDU”本身认定为无法学习。若 Cell 的随机策略适当分解，全局回报可以与正确的局部资格迹形成策略梯度：

$$
\nabla_{\theta_i}J
=\mathbb E\!\left[\sum_t(R-b_{i,t}(h_t))\nabla_{\theta_i}\log\pi_i(a_{i,t}\mid h_t)\right].
$$

该式由轨迹概率的对数导数得到；假设参数作用范围、采样和可积性成立，且 baseline 不依赖对应被采样动作。
共享参数、跨 Cell 耦合和随机环境必须按真实计算图处理，不能直接套独立 Cell 公式。
其方差可能很大；把同一个正负值直接乘到全部参数，也没有自动提供局部贡献方向。

因此树突向量教学与扩散研究支持的是“检查信用信息、比较效率”的路线，不是“生物学证明标量奖励无效”。[N3]、[N4]
应显式分开 **NDU 目标 → credit estimator → 学习算子 → 独立采用 gate**。
最小消融包含广播标量、标量乘局部资格迹、个体信用乘资格迹、信用扩散，以及打乱信用和稠密反馈对照。
小模型用 BPTT 检验方向偏差，大任务用外部收益检验最终价值；这些实验验证局部机制，不直接验证 RSI。

## 7. 如何让七类分工实验具备辨识力

前次 shared-bank/routed-head 等价结果已经说明：相同输入信息、独立参数与更新规则，仅换存储布局可能得到同一个模型。[prior-audit]
一条分工链要依次回答三个不同问题：信息是否互补、学习归纳偏置是否有益、分开执行是否值得成本。
人为让一个分支独占信息，再显示双分支胜过缺信息的单分支，只回答第一个问题。

| 必须设置的对照 | 排除的解释 |
|---|---|
| 同信息、同函数族的 monolithic/shared bank | 仅把参数拆成多个 Cell 名称 |
| 同参数、数据与训练曝光量 | 更大容量或更多 replay |
| 正确路由、打乱路由、学习路由 | 使用 oracle task ID 造成虚假优势 |
| 单支清零、双支清零、补偿资源后的消融 | 冗余分支或仅增加计算量 |
| 冻结 / MEM-only / PRED-only / 联合塑性 | 无法归因的联合更新 |
| 快状态 / 参数更新 / 结构更新分别关闭 | 将推理适应、学习和演化混为一谈 |

可设计互补任务：MEM 保存跨 episode 的身份/规则，PRED 估计当前动作条件化转移；最优动作需要二者。
同信息共享模型仍须参与比较，确认“分开成为 Cell”是否带来独立价值。
任务族与开发/确认划分以底层环境、来源和 episode 为单位；同情境的多种排列不能算多个独立任务。

新的候选排序研究也必须保持这一解释边界：列表排列不变是程序性质，任务效用是统计性质。
若 shared-context 显式增加 context×risk，而对照只有加性 context，反转任务上的差异可以由表示容量解释。
这样的结果可支持表示修复，不能直接支持细胞分化或 editor 变强；严格同假设的 monolithic 负对照应保留。

## 8. RSI：延续 EVOLVE-1，增加确认强度

前次 EVOLVE-1 已实施 solver × improver 2×2；三个 discovery lineage 中，新 improver 的新任务增益较低、遗忘也较低，qualified 为零。[prior-audit]
前次已核算权重敏感度；不能事后改目标权重把旧结果重新宣称为 RSI 阳性。
旧 Kaggle 的 NoUpdate 和搜索成本结果同样是研发依据，重复运行成功不改变其科学结论。

DGM 与 Hyperagents 说明有限自修改系统的可行性；Waiting for Gödel 则直接分离 editor 与 target，指出任务成绩提高不必然伴随编辑质量提升。[A1]、[A2]、[A3]
后一研究及交叉评估逻辑已进入前次审计；本次应增加以下控制，而非重新声称首次提出。

1. **真实异质 target。** 用表示、记忆、时序、路由、验证、技能与保持等不同缺陷家族；不只是同一分类生成器换 seed。
2. **信息匹配。** 新旧 editor 看到相同日志、工具、历史记录与明确的日志位置；交换 memory/controller，分辨经验积累与改进机制。
3. **目标冻结。** 事先确定任务收益、保持底线、风险和完整成本；lambda 来自使用场景或独立开发集，同时报告 Pareto 结果。
4. **真实采用。** 候选经过 owner 进入后续服务，完成冷启动、状态读回与恢复；evaluator 和隐藏数据保持独立。
5. **统计单位正确。** source/outer lineage 为单位，四臂和同源 target 配对/聚类处理；attempt、trajectory、重载次数不是独立来源数。
6. **再递归一次。** 一次新 editor 胜出只支持局部反馈；继续在未见 target 上测其后代，外部模型和计算增长单独计费。

分别报告外部任务效用、固定 target 的 editor 差值与区间、适应/保持、错误高置信、tokens、运行时间、内存、通信和历史搜索摊销。
区间与停止规则应在确认前固定；hash 和唯一 ID 能约束工件身份，不能证明样本独立。
有限阳性只支持规定分布、预算和版本下的机制效益，不证明无限 RSI 或全面超越其他 agent。

## 9. HIA 实施顺序与研究止损点

| 阶段 | 交付 | 进入下一阶段所需证据 |
|---|---|---|
| 契约与真实接线 | encoder/decoder 身份、来源/费用、状态 owner、独立 EVAL | 真输入到实际服务结果可追踪、可冷启动恢复 |
| 固定图局部核 | transition、readout、归一化、eligibility、预算归约 | 与独立参考一致，边界/溢出/状态语义明确 |
| 两塑性点消融 | 冻结、MEM-only、PRED-only、联合及稳态控制 | 新任务收益与旧能力保持可归因，完整成本可比 |
| 七职责互补 | 同信息共享模型、路由与分支消融 | 存在不能由容量、曝光或额外信息解释的效益 |
| 结构选择 | 低频分裂/合并/重连、谱系与恢复 | 比固定结构有净效益，失败可回退 |
| 元改进确认 | 新来源 editor × fixed-target、多代复验 | 独立评价、真实后继使用、同预算正效应 |

HIA 的贡献是可检查的数值、状态与资源语义及可部署内核；语言变化本身不提供新的学习定理。
当前原生整数核通过不等于整个训练、GPU 路径、宿主或七类服务已经 HIA 化，具体范围以执行证据为准。
若新机制不优于简单基线，应撤回该机制或保留为实验候选，避免仿生复杂度遮蔽负结果。

## 10. 原始来源、日期与阅读边界

日期采用论文在线发表日期；另有说明的为卷期或 arXiv 版本日期。只将原始论文及作者发布作为论据。
部分页面直接打开受 cookies/reCAPTCHA 限制，相关结论限于可见的官方摘要、正文片段或 PubMed 原始摘要。
本报告未复现下列作者模型；生物机制到 Hepta 的迁移始终是上述可证伪假说。

| 编号 | 日期、状态 | 原始论文与入口 |
|---|---|---|
| N1 | 2026-11-26；生物实证 | [The identity gene Fezf2 is repurposed postnatally to specify inhibitory input in an activity-dependent manner][N1]，Nature Neuroscience |
| N2 | 2026-10-19 在线；生物实证 | [Neuromodulatory control of cortical function: Cell-type-specific regulation of neuronal information transfer][N2]，PNAS；[PubMed](https://pubmed.ncbi.nlm.nih.gov/42896062/) |
| N3 | 2026-02-25；生物实证 | [Vectorized instructive signals in cortical dendrites][N3]，Nature |
| N4 | 2026-09-14 在线，09-22 卷期；计算模型 | [Diffusion of neuromodulators for temporal credit assignment][N4]，PNAS；[PubMed](https://pubmed.ncbi.nlm.nih.gov/42735310/) |
| N5 | 2026-04-22；生物实证 | [Astrocytes connect specific brain regions through plastic networks][N5]，Nature |
| N6 | 2025-10-15；生物实证 | [The astrocytic ensemble acts as a multiday trace to stabilize memory][N6]，Nature |
| N7 | 2026-06-29；预印本，生物实验与模型 | [Critical period plasticity enables credit assignment][N7]，bioRxiv；[PubMed](https://pubmed.ncbi.nlm.nih.gov/42427530/) |
| N8 | 2026-07-17 v1；预印本，模型分析 | [Transient State Reorganization and Cell Differentiation in the Developmental Dynamics of Growing Neural Cellular Automata][N8] |
| N9 | 2026-07-23；生物实证 | [Replay of procedural memory is independent of the hippocampus][N9]，Nature Neuroscience |
| N10 | 2026-12-02；生物实证 | [Dopamine reward transients calibrate movement timing via next-trial updates][N10]，Nature |
| N11 | 2026-05-05；人类行为实验 | [Domain generality is an emergent, not inherent, property of metacognition][N11]，Nature Human Behaviour |
| N12 | 2025-04-09；感觉活动建模 | [Foundation model of neural activity predicts response to new stimulus types][N12]，Nature |
| N13 | 2026-06-25；计算模型，前次已引用 | [Hippocampo-neocortical interaction as compressive retrieval-augmented generation][N13]，Nature Communications；[作者代码](https://github.com/ellie-as/hippocampal-neocortical-RAG) |
| N14 | 2026-03-19；计算模型 | [Intrinsic stabilization of synaptic plasticity improves learning and robustness in artificial neural networks][N14]，Nature Communications |
| N15 | 2026-10-15；数学类比与人工模型 | [Dendritic computation bridges neuroscience and foundation models][N15]，Nature Communications；[作者代码](https://github.com/BICLab/Dendritic-Foundation-Model) |
| T1 | 2023-12-13；生物图谱 | [A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain][T1]，Nature |
| T2 | 2026-11-12 卷期；生物图谱/标准 | [Toward an integrated framework for a human and mammalian brain cell atlas][T2]，Cell；[PubMed](https://pubmed.ncbi.nlm.nih.gov/43020018/) |
| A1 | 2025-05-29 首发；计算实验 | [Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents][A1] |
| A2 | 2026-03-19 v1，2026-11-01 v2；计算实验 | [Hyperagents][A2]；[作者代码](https://github.com/facebookresearch/HyperAgents) |
| A3 | 2026-12-03 v1；预印本，计算实验，前次已引用 | [Waiting for Gödel: Do Self-Improving Agents Improve at Improving?][A3] |

[prior-audit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f46cd6015255cde27bed9e180dd14b46dc6f1b09/qualification/cell-rsi-evaluation/AUDIT_ZH.md
[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/population.py
[N1]: https://www.nature.com/articles/s41593-026-02515-6
[N2]: https://doi.org/10.1073/pnas.2609893123
[N3]: https://www.nature.com/articles/s41586-026-10190-7
[N4]: https://doi.org/10.1073/pnas.2608831123
[N5]: https://www.nature.com/articles/s41586-026-10426-6
[N6]: https://www.nature.com/articles/s41586-025-09619-2
[N7]: https://doi.org/10.64898/2026.06.24.734069
[N8]: https://arxiv.org/abs/2607.15726v1
[N9]: https://www.nature.com/articles/s41593-026-02362-5
[N10]: https://www.nature.com/articles/s41586-026-11286-w
[N11]: https://www.nature.com/articles/s41562-026-02443-2
[N12]: https://www.nature.com/articles/s41586-025-08829-y
[N13]: https://www.nature.com/articles/s41467-026-74357-6
[N14]: https://www.nature.com/articles/s41467-026-70920-3
[N15]: https://www.nature.com/articles/s41467-026-77929-8
[T1]: https://www.nature.com/articles/s41586-023-06812-z
[T2]: https://doi.org/10.1016/j.cell.2026.10.031
[A1]: https://arxiv.org/abs/2505.22954
[A2]: https://arxiv.org/abs/2603.19461v2
[A3]: https://arxiv.org/html/2612.06167v1
