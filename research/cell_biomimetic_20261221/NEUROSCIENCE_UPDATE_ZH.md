# 七谱系的计算神经科学更新与下一项机制实验

日期：2026-12-21，America/New_York。固定研究参照：
`feee57e21565ac71db95f61cb86b10a2c55580fc`。

本文更新外部研究核对、机制解释与下一实验设计；没有产生新的训练样本、
模型评测、原生调用或产品部署结果。实验方案在执行前还须形成独立冻结协议。
已有资格、原始结果与不利结果保持原义。

## 1. 接续最新实现，不重复建立已经存在的内核

已读取 12/19 工作计划、12/20 审计，以及更新的
[系统审计与下一计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/SYSTEM_AUDIT_AND_NEXT_PLAN_ZH.md)、
[最新研究决策](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/LATEST_RESEARCH_DECISIONS_ZH.md)、
[HIA 时间 ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/hia_temporal/CONTRACT.md)、
[记忆分辨率推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/memory_resolution/MATH_CONTRACT_ZH.md)、
[时间分割合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/memory_resolution_evidence/TIME_CONTRACT_ZH.md)
及 [Q24 固定点分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/memory_resolution_evidence/FIXED_POINT_ANALYSIS_ZH.md)。

七责任谱系是 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN**。
11 个 `CellRoleV1`、HNMF 的七种记忆 population、计算模板和实例数量是不同维度。
保持一个公共生命周期、两类初始计算模板与七责任谱系；新的论文不构成修改
类型数量、已有权限边界或当前版本合同的理由。

最新 continuation 已有二维 HIA forward、backward、受限 drive 学习和 ordinary26
原生资格，不能继续把“写出一个 2×2 核”列为尚未完成的工作。当前时间核使用
Q24 backward Euler（BE），而非精确矩阵指数：状态半径 8，
`lambda=L/256`、`1/4 <= lambda <= 2`，`|omega| <= 3`，
`delta=T/256`、`0 <= T <= 512`。零时间仍校验参数，状态字节不变。
精确时间流、BE 离散解与 Q24 原生解已经有分开的误差合同。

本轮产品推进优先服务于真实 A5a 完成记录交接；下面的长期预测实验是下一项
独立研究，不替代交接和实际消费者接线，也不要求重训基础模型。

## 2. 相较昨日计划的实质增量

| 已有内容 | 本次新增的决策信息 |
|---|---|
| 已提出多时标旋转 SSM，并保留随机模型 | 进一步核到论文的长延迟和冻结参数实验；把“短任务可拟合”与“时间表征可迁移”拆成两个确认问题。 |
| 已证明 BE 旋转改变有效阻尼 | 质量实验增加 matched-attenuation 对照，避免把旋转的效果与衰减变化混为一谈。 |
| 已有状态距离、固定点和冷恢复 | 加入读出可观测性及状态干预；非零残留和字节恢复正确不自动等于任务能够利用历史。 |
| 已有 DGM、GEPA、SEAL、HyperAgents 等比较 | 新增 ALMA 对记忆 schema/retrieve/update 的自动设计对照，以及 NeurIPS 2026 多 agent 评测中的三层简单强基线。 |
| 已讨论 CritL 与等距维护 | 明确区分任务输入输出 Jacobian、layer-wise Jacobian 与 recurrent state transition；先在适用参数子集比较，不能把三者当同一量。 |

## 3. 2026 年 11–12 月与相关正式文献核对

下面只概述论文证据。具体 Hepta 假设在后文另列。提前在线的已接受版本具有
正式 DOI，但不冒称已完成最终排版；会议身份由官方目录或 proceedings 核对。

| 来源 | 本次核对的公开状态 | 对当前计划的约束 |
|---|---|---|
| [N1] Cone、Clopath、Costa：gBTSP 理论 | Nature Communications，2026-11-14；检索到的出版商版本标为已接受、提前在线 | 深度和 CA3 样循环限制快速信用分配。需要在不同延迟和深度下检验，不能由秒级 trace 推出普遍 few-shot。 |
| [N2] Rossbroich、Zenke：E/I 局部误差编码 | Nature Communications，2026-12-08；已接受、提前在线 | 原文默认用完整前向权重的 Jacobian 构造最优 top-down 信号，研究的是误差编码机制，不是已经解决低成本全局信用分配。 |
| [N3] Lu 等：多时标状态空间模型 | Nature Communications，2026-11-02；出版商检索版本为提前在线，PubMed 另列卷 17、文章 12225 | 随机初始化可以解决原短延迟任务，但更长延迟与仅重训读出的结果不同；不能仅凭训练准确率挑选时间模板。 |
| [N4] Vock、Meisel：CritL | Nature Communications 17，12512，2026-12-18 | 研究全模型指定输入输出的传播指标；较大模型使用隐式 power iteration。维护成本、惩罚强度和过强正则的退化都应计入。 |
| [N5] Rosseau、Müller、Nowe：Dynamical Isometry / AdamO | ICML 2026，PMLR 306:105718–105755 | 关注 layer-wise Jacobian 的奇异值分布与可塑性；只控制最大奇异值并不等价。 |
| [N6] Zhao 等：Experience Faithfulness | ICML 2026，PMLR 306:162243–162268 | 经验被保存在系统中不等于行为依赖它；需要对原始/压缩经验做独立因果干预。 |
| [N7] Xiong、Hu、Clune：ALMA | NeurIPS 2026 官方目录、UBC 官方列表及作者项目页均列出 | 自动搜索记忆的存储结构、检索和更新程序，是 MEM/LEARN 比通用 prompt 搜索更直接的强对照。 |
| [N8] Jwalapuram 等：Automatically Orchestrated Multi-Agent Advantage | NeurIPS 2026 官方目录、作者 camera-ready 项目页与会议材料均核到 | 在论文所测设置中，自动多 agent 的额外成本常未获得相应收益；简单上下文分离和明确任务分解仍可能有效。不能外推为全部多 agent 都无用。 |
| [N9] Zhang 等：HyperAgents | NeurIPS 2026 官方目录及作者机构列表已核到 | 将任务程序与改进程序共同纳入可编辑对象；有限基准结果仍不建立无界递归改进。 |

N3 的原文进一步报告：随机模型能完成原 30-step 任务，但延迟扩展到 175+ steps
时表现退化，冻结内部参数后只重训读出仍未恢复；结构化初始化在这个迁移问题上
不同。作者还比较了内部动态参数与输入、读出参数的相对变化。[N3]
这提供下一实验的动机，不表示 Hepta 的独立二维 BE 块已复现该论文的 HiPPO
初始化、网络容量、任务或训练过程。

## 4. 旋转时间状态的三个可证伪假设

### H1：时间基底的价值体现在迁移，不仅是短任务拟合

先在短延迟上训练，再分别测试更长的实际时间、更密/更稀的事件序列和新任务
读出。比较四种适应方式：完全冻结、只训读出、训练 drive 与读出、完整可训练
参照。训练初始点、可见输入、反馈释放时间和选择预算保持相同。

若新读出可从冻结状态恢复性能，支持“基底可复用”；若必须重训动力学才能
适应，说明它更接近任务专用表示。两种结果均保留。若 ordinary 历史模型已经
达到更低风险，则不把 native 时序资格写成学习方法优势。

### H2：BE 中的旋转和阻尼必须解耦比较

沿用既有 BE 记忆分析的记号：

\[
M_\delta=\frac{(1+\lambda\delta)I+\omega\delta J}
{(1+\lambda\delta)^2+(\omega\delta)^2},\qquad
q_\delta=\|M_\delta\|_2=
\big((1+\lambda\delta)^2+(\omega\delta)^2\big)^{-1/2}.
\]

因此固定 `lambda,delta` 而令 `omega=0`，同时改变了相位和衰减。
“旋转 vs 无旋转”若没有第二控制组，不能把质量差异全部归于相位基底。

新增参考对照为 `M_rot=q_delta R_delta` 与 `M_diag=q_delta I`，固定相同的离散
输入映射、状态宽度、读出容量和训练预算。当前 BE 的 drive 映射也包含状态矩阵；
若连输入映射一起变化，要另设一臂，不能把输入编码变化归因于历史旋转。
该 matched-q 对照先作为明确的数值研究参考，
不是冒用现有 HIA ABI 的已资格原生 profile。系数产生、输入驱动归一化和
额外计算成本单列。若要求全 native，只选择合法网格上的参数对并报告衰减
匹配残差；不能静默截断或改变旧内核合同。

不规则 `delta` 下，匹配要逐步进行；固定一个新的对角 `lambda` 一般无法匹配
整段不同间隔的旋转 BE 轨迹。连续时间精确参照可以比较相同 `lambda`，但结果
不得混报为 Q24 BE 性能。

### H3：状态可区分之后，还要检查是否可读

以下为本次给出的简单线性诊断，不是论文定理或新运行结果。写一个未量化块为

\[
M=\begin{pmatrix}\mu&-\nu\\\nu&\mu\end{pmatrix},
\qquad C=\begin{pmatrix}1&0\end{pmatrix}.
\]

两步无噪声观测矩阵为

\[
\mathcal O_2=\begin{pmatrix}C\\CM\end{pmatrix}
=\begin{pmatrix}1&0\\\mu&-\nu\end{pmatrix},\qquad
\det\mathcal O_2=-\nu.
\]

`nu != 0` 时两个坐标可由两个观测唯一重建；`nu=0` 时第二坐标对这个读出
不可观测。`nu` 接近零时重建可能病态，因此有界状态、非零历史距离与任务
可读性是三个不同指标。该结论要求固定线性块和给定读出；已知输入可以扣除，
未知输入、非线性读出和量化需要另行分析。

对真实候选记录有限时域 observability / controllability Gramian 的最小特征值、
读出噪声敏感度以及任务评分；若只训练 readout，先报告这些诊断，再解释失败。
诊断用于定位，不把良好条件数本身作为任务成功。

## 5. 下一长延迟与跨任务实验的冻结要求

这是待执行方案，当前没有选择新确认 seed、生成标签或报告优势。
现有宏观确认集已经公开，用于历史诊断；新主张使用新的任务族/确认窗口。

### 5.1 任务与时钟的交叉设计

| 任务族 | 目的 | 关键控制 |
|---|---|---|
| 既有有限历史线性族 | 验证普通强基线与已知有效特征仍得到应有表现 | 保留 ordinary26、同历史的 logistic/ridge 与实际训练成本；不通过换 teacher 隐去既有差距。 |
| 延迟线索、干扰与重访 | 测试有限私有状态在可变时长中的任务信息保持 | 瞬时输入不可直接泄露目标；加入时间戳/cue-only 对照，区分真正记忆与计时捷径。 |
| 动作条件隐藏状态与新读出 | 测试同一状态基底能否迁移到新的动作/目标映射 | 固定可见动作与反馈时点；分开只换 readout、改变动力学和改变观测噪声。 |

延迟用**模型实际时间和事件数量同时定义**。例如短窗与其 2、4、8 倍长度
只是待冻结的设计网格，不能只按事件数声称外推。用“相同经过时间、不同事件
密度”与“相同事件数、不同经过时间”两组对照。所有步长留在当前 ABI 网格内；
更长间隔按预先声明的分割策略执行，并把分割计入模型身份及成本。

当前 BE 不具有精确流 semigroup。切分变化引起的状态差按已有
`TIME_CONTRACT_ZH.md` 的截断与舍入分析解释；不把它自动判断为程序错误。
若比较精确 ODE 参照，它是额外机制对照，不是对当前 BE 字节同一性的要求。

### 5.2 强基线与预算

必须至少保留：无状态 head、普通固定历史模型、GRU、随机稳定时间基底、
结构化时间基底，以及 matched-q 的无旋转对照。单独报告相同状态宽度与
相同累计成本两条比较曲线；两种限制不一定同时满足，不能以一种冒充另一种。

对 native 与参考后端分别报告：状态/读出参数与优化器字节、前向和反向 work、
拟合/失败搜索/模型选择、系数生成、编译、持久化、恢复和实际 serving 成本。
GPU 或 Colab/Kaggle 只在实际 ready 且能回收完整结果时使用；小型线性与
状态诊断不需要启动基础模型训练。

在样本冻结前预声明：主评分、新任务与旧任务权重、允许的非劣界、调参预算、
随机重复与独立任务单位、停止规则及确认数据使用次数。NLL 作为描述性主评分
时保留尾部；如果使用有界统计采纳门，需明确不同的有界评分和适用条件，不能
事后把 raw NLL 套入有界结论。所有失败候选和不利任务分项保留。

### 5.3 冷恢复与状态因果干预

在训练更新前后、episode 边界、长期空档和候选发布前后设置独立进程切点。
同一冻结 native profile 的冷恢复应逐步匹配 Q24 状态、参数、优化器/credit、
时间游标和后续输出，而不只匹配最终指标。不同新请求使用已采纳版本；历史
请求保持原版本与原回执。已有冷恢复资格继续有效，但新组合要验证其新增状态。

科学干预另开评价候选：保留 readout 但清除状态、替换同分布其他 episode 状态、
删除/打乱指定记忆、只改变压缩经验。不得篡改历史请求或把干预作为正常恢复。
比较干预后持出表现，检验收益是否由被宣称的状态/经验导致。[N6]

## 6. 七谱系逐项研究落点

| 谱系 | 接续现有实现的最小研究工作 | 必须回答的问题 |
|---|---|---|
| PERC | 固定真实输入预处理、elapsed、missingness 和特征身份；提供 cue-only/当前输入对照 | PRED 增益来自历史信息，还是输入字段泄露了答案？ |
| MEM | 在现有 head/检索能力旁比较 raw episodic、固定摘要、可追溯压缩与 ALMA 风格 memory design | 改进来自检索内容、更新规则、额外上下文，还是更多模型调用？ |
| PRED | 复用已资格 BE forward/backward/drive 学习，执行 H1–H3 和长延迟迁移 | 结构化时间基底在新读出及不规则采样下是否仍有净收益？ |
| CTRL | 在固定 NDU 下选择读出/记忆/时间候选，显式计量状态维护与模型选择 | 改善来自模型能力还是仅把更多预算分给某些请求？ |
| VERIFY | 分开数值资格、真实任务质量、经验依赖和版本/恢复资格 | 能否避免把状态稳定、冷恢复或良好 Jacobian 当成预测能力？ |
| ACT | 让已授权任务的实际结果回到固定反馈时钟；复用既有效果 owner | 延迟反馈与恢复之后，学习是否引用正确的原动作和结果？ |
| LEARN | 先学有限 replay/读出更新/记忆设计选择，再跨起点比较新旧改进器 | 新程序是否提高下一批未见任务的改进效率，且计入全部搜索成本？ |

ALMA 的新作用是补强 MEM/LEARN 比较，而不是要求 Hepta 复制整套外部框架。
先在同一冻结基础模型、相同输入权限、轨迹数量、检索字节和模型调用预算下，
比较固定 memory 与可变 schema/retrieve/update；最终确认任务不能用于记忆设计
搜索。[N7] 若只更换记忆程序，结果支持记忆机制优化，不自动支持基础模型学习。

对“超越现有 agent”的外层评估，新增三层锚点：同预算单 agent 多次采样/选择、
简单检索与推理上下文分离、显式任务分解并行。它们把采样收益、上下文隔离、
并行降低延迟与细胞可塑性的贡献拆开。[N8] 比较任务应包括真正需要跨请求
学习的序列，不能只用静态问答支持持续学习主张。

## 7. CritL、等距与稳定时间核的兼容范围

目前 BE 状态映射严格收缩是有界性和数值误差分析的重要条件。AdamO 的
layer-wise 等距、CritL 的整体输入输出指标、PRED 的状态 Jacobian 应使用
三个不同名称和测量位置。把一个最大奇异值调整到 1，不等于全谱等距；
把状态衰减全部消除也不等于实现高效长时记忆。[N4][N5]

下一实验先保持已有时间核合同，比较普通正则、replay，以及只施加于适当
可训练读出/adapter 的维护候选。若修改 recurrent 参数域、积分器或允许增益，
应成为新的 profile，重新给状态域、时序误差、完整恢复及任务证据。
不能让“临界”成为取消已验证边界的通用理由。

## 8. 结论的升级条件

1. 现有 HIA 数值与恢复能力是基础工程进展；本文件不重复将其记为新完成项。
2. 长延迟持出表现、旧任务保持、matched-q 消融与普通强对照共同支持时，
   才增加“旋转时间基底带来可迁移任务收益”的证据。
3. 真正消费已采纳产物并回收实际反馈之后，才能把研究内核的收益转到产品链路。
4. 新旧改进器从相同 checkpoint 出发，在未见任务族、同总成本下比较后续改进，
   才讨论递归改进；与 HyperAgents、ALMA 和普通搜索的区别须落实到此处。[N7][N9]

## 参考来源

- [N1] Cone, Clopath, Costa. *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*. Nature Communications, 2026-11-14. https://www.nature.com/articles/s41467-026-79000-y
- [N2] Rossbroich, Zenke. *Encoding local error signals by breaking the balance of excitation and inhibition*. Nature Communications, 2026-12-08. https://www.nature.com/articles/s41467-026-79423-7 ; 原文方法限定见 https://www.nature.com/articles/s41467-026-79423-7_reference.pdf
- [N3] Lu et al. *State space models naturally produce time cell and oscillatory behaviors and scale to abstract cognitive functions*. Nature Communications, 2026-11-02. https://www.nature.com/articles/s41467-026-79286-y ; 原始提前版本 https://www.nature.com/articles/s41467-026-79286-y_reference.pdf ; 元数据 https://pubmed.ncbi.nlm.nih.gov/43132809/
- [N4] Vock, Meisel. *Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse*. Nature Communications 17, 12512 (2026), 2026-12-18. https://www.nature.com/articles/s41467-026-79645-9
- [N5] Rosseau, Müller, Nowe. *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/rosseau26a.html
- [N6] Zhao et al. *Large Language Model Agents Are Not Always Faithful Self-Evolvers*. ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/zhao26aw.html
- [N7] Xiong, Hu, Clune. *Learning to Continually Learn via Meta-learning Agentic Memory Designs*. NeurIPS 2026. 作者原始项目与方法说明 https://yimingxiong.me/alma ; 官方目录 https://neurips.cc/Downloads/2026 ; 作者机构确认 https://www.cs.ubc.ca/news/2026/12/neurips2026
- [N8] Jwalapuram et al. *The Illusion of Automatically Orchestrated Multi-Agent Advantage*. NeurIPS 2026. 作者 camera-ready 项目 https://multi-agent-eval.github.io/ ; 官方会议材料 https://neurips.cc/media/neurips-2026/Slides/139826.pdf ; 官方目录同 N7。
- [N9] Zhang et al. *HyperAgents*. NeurIPS 2026. 官方目录与 UBC 列表同 N7；作者机构的结果和范围说明 https://vectorinstitute.ai/neurips-2026-machine-learning-research-papers/

核验方式：出版商/会议 primary 搜索、作者原始项目、官方会议目录和机构发表列表。
部分 Nature 直接正文打开和 NeurIPS poster 页面未能访问；引用范围限定在实际返回
的出版商摘要、方法片段、原文 PDF 索引和已打开的官方目录/作者项目，不声称
已经逐篇复现全部实验或审读全部补充材料。
