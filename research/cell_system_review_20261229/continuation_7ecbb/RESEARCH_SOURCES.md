# 七族 Cell：一手研究来源与机制映射

核验日期：2026-12-29。本文记录外部研究依据，不替代当前源码审计或执行回执。
来源仅使用论文、作者机构原文、出版社和会议官方页面；预印本单独标记。
文中的工程映射是待验证的迁移假设，不是原论文已经证明的 Hepta 性质。
本文件新增于 continuation_7ecbb；不修改此前审计报告、结论或测试计数。

## 1. 沿用项目的七族与十一种角色

命名对照来自相邻 [SEVEN_CELLS.md](../SEVEN_CELLS.md) 的运行契约说明。
本文不根据旧报告推断当前 main 的实现、测试或部署状态；这些由本轮代码审计确认。

| 族 | 专属 role | 文献相关机制 | 需要区分的对象 |
| --- | --- | --- | --- |
| PERC | Representation | 持续分化、预测残差、快速感觉适应 [S01,S02,S03] | 输入表征、隐状态、参数版本 |
| MEM | MemoryRead | 时间迹、保留与再生、稳态维护 [S05,S06,S07] | 精确记忆、活动迹、可塑参数 |
| PRED | Predictor | 多层感觉预测、局部信用分配 [S02,S07] | 预测、真实未来标签、未观察结果 |
| CTRL | Value / Decision / Planner / Router | 抑制与去抑制、递归稳态、资源控制 [S02,S04] | 任务价值、稳定性、执行预算 |
| VERIFY | Evaluator | 独立评测、选择偏差、同预算比较 [S10,S11,S12] | 选择集、新种子、新任务 |
| ACT | ActionProposal | 闭环任务执行与行为反馈 [S02,S09,S11] | 建议、实际效果、效果回执 |
| LEARN | Plasticity | 局部迹、快速更新、再生、改进器演化 [S03,S06,S07,S12] | solver 收益、editor 能力、采用 |

Communication 是七族各自允许的横向 role，不是第八族。
因此上述合同是 7 families、11 roles、17 个允许绑定；不是 17 种独立算法。
分化、生长、修剪和再生是横跨 LEARN、CTRL、VERIFY 及状态 owner 的生命周期机制。
这里不新增 GROW family，也不将生物细胞类型与软件 family 作一一对应。

## 2. 最新机制证据

### S01 — 连续分化而非固定类型清单

- Gao et al., *Continuous cell-type diversification in mouse visual cortex development*.
- 状态：Nature 正式文章，在线发表于 **2025-11-05**。
- [出版社原文](https://www.nature.com/articles/s41586-025-09644-1)
- [PMC 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12589121/)
- 结果：发育图谱显示精细类型在不同阶段持续出现，并刻画分化分支。
- 映射：共享祖细胞程序、分化状态、谱系和成熟阶段应分别表示；关联所有七族。
- 验证：固定七族合同下，比较固定亚型与可分化亚型的能力、成本及稳定性。
- 边界：小鼠视觉皮层的细胞谱系不能推出软件恰好需要七类。

### S02 — 连接结构参与跨层信用分配

- Perks et al., *Connectome analysis of a cerebellum-like circuit for sensory prediction*.
- 状态：Nature 正式文章，**2026-09-02**；采用正式版本，不混用 2025 预印本。
- [出版社原文](https://www.nature.com/articles/s41586-026-10690-6)
- [PubMed 正式版本记录](https://pubmed.ncbi.nlm.nih.gov/42686902/)
- 结果：电鱼回路的抑制、去抑制及层间和递归连接，使多个可塑性位置协同预测。
- 映射：PERC / PRED / CTRL / LEARN 的前馈、反馈、误差与调制信号应有不同合同。
- 验证：同任务比较结构化反馈、打乱反馈、固定局部学习和无预测控制。
- 边界：该特定生物回路的证据不是任意异步软件图的收敛证明。

### S03 — 树突事件触发快速可塑性

- Xiao et al., *Rapid neocortical network changes via dendritic plateau-induced plasticity*.
- 状态：Nature 正式文章，**2026-12-23**；本轮可核验的最新神经科学主文献。
- [出版社原文](https://www.nature.com/articles/s41586-026-11435-1)
- 结果：小鼠高级视觉区出现 plateau 相关快速适应；抑制相关树突降低适应速度。
- 映射：PERC / MEM / LEARN 可研究时间迹与稀疏事件触发的快速更新通道。
- 验证：比较事件触发与连续更新的样本效率、旧任务保持及噪声敏感度。
- 边界：单试次生物可塑性不能证明任意直接权重编辑优于 BP。

### S04 — 异质递归系统需要主动稳态

- Maryada et al., *Stable recurrent dynamics in heterogeneous neuromorphic computing systems using excitatory and inhibitory plasticity*.
- 状态：Nature Communications 正式文章，**2025-07-01**。
- [出版社原文](https://www.nature.com/articles/s41467-025-60697-2)
- 结果：交叉稳态可塑性调节异质神经形态硬件中的兴奋和抑制活动。
- 映射：CTRL / LEARN 维护活动、饱和、资源和消息压力；VERIFY 独立检查约束。
- 验证：延迟、丢事件、参数扰动、队列压力下的恢复和任务损失。
- 边界：硬件上的稳定结果不能直接提供 Hepta 的增益、延迟或公平性常数。

### S05 — 成年回路的稳定需要持续维护

- Sancho et al., *Astrocyte CCN1 stabilizes neural circuits in the adult brain*.
- 状态：Nature 正式文章，在线 **2025-12-17**；卷期发表于 **2026**。
- [出版社原文](https://www.nature.com/articles/s41586-025-09770-w)
- [PMC 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12823447/)
- 结果：星形胶质细胞分泌的 CCN1 参与成年视觉皮层多类细胞的回路稳定。
- 映射：MEM / CTRL / LEARN 的维护应持续运行，可塑性与成熟度需要分别控制。
- 验证：关闭维护、固定维护和反馈维护三者对持续学习与损伤恢复的影响。
- 边界：这是机制启发；不借用该论文指定软件阈值或声称已经实现胶质功能。

## 3. 历史机制锚点

### S06 — 可塑性丧失与低效用单元再生

- Dohare et al., *Loss of plasticity in deep continual learning*.
- 状态：Nature 正式文章，**2024-08-21**。
- [出版社原文](https://www.nature.com/articles/s41586-024-07711-7)
- 结果：所研究的持续学习任务出现可塑性丧失；少量低效用单元持续重置可改善。
- 映射：LEARN 记录效用与成熟期，CTRL 分配再生预算，MEM 监测旧能力保持。
- 验证：同时测新任务适应速度、旧任务保持、有效秩、低活动比例和再生成本。
- 边界：不能概括成所有梯度法失效，也不支持不加选择地重置全部细胞。

### S07 — 局部时间迹与在线学习信号

- Bellec et al., *A solution to the learning dilemma for recurrent networks of spiking neurons*.
- 状态：Nature Communications 正式文章，**2020-07-17**。
- [出版社原文](https://www.nature.com/articles/s41467-020-17236-y)
- [PMC 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC7367848/)
- 结果：e-prop 结合局部 eligibility traces 与学习信号，支持在线递归网络学习。
- 映射：MEM 保存有界时间迹；PRED / LEARN 消费对应版本和实际 outcome 的信用。
- 验证：与全轨迹方法比较误差、内存、延迟和长期信用传递。
- 边界：近似学习信号不自动等于任意递归网络的精确全局梯度。

### S08 — 共享局部规则与损伤后的再生

- Mordvintsev et al., *Growing Neural Cellular Automata*.
- 状态：Distill 正式研究文章，**2020-02-11**；历史机制锚点。
- [原文及交互实验](https://distill.pub/2020/growing-ca/)
- 结果：共享局部规则可长成目标图案；持续性和损伤训练影响保持及再生能力。
- 映射：七族共享的事件 / 状态协议应支持局部节点失效后的可重放恢复。
- 验证：局部删除、状态损坏、通信阻断与恢复后的任务收益和成本。
- 边界：图案生成或再生不是通用推理或 RSI 的证据。

### S09 — 共享发育程序生成图结构

- Najarro, Sudhakaran & Risi, *Towards Self-Assembling Artificial Neural Networks through Neural Developmental Programs*.
- 状态：**ALIFE 2023 已发表会议论文**；不是 NeurIPS / ICML / ICLR 主会论文。
- [作者机构出版记录](https://researcher.itu.dk/en/publications/towards-self-assembling-artificial-neural-networks-through-neural/)
- [作者代码](https://github.com/enajx/NDP)
- 结果：共享局部发育程序生成网络结构和权重，在简单任务上展示概念验证。
- 映射：LEARN 提议分化与拓扑变化，CTRL 控制资源，VERIFY 核验采用条件。
- 验证：固定结构、随机结构、手工结构与发育结构保持同一计算预算。
- 边界：作者代码说明尚未为速度优化；不能当作生产系统或一般 RSI 证明。

## 4. 自我改进与改进器评测

### S10 — 保留多样化谱系的程序自修改

- Zhang et al., *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*.
- 状态：**ICLR 2026 已发表会议论文**；2025 预印本不再是唯一可用版本。
- [正式 proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/aa5f5e6eb6f613ec412f1d948dfa21a5-Abstract-Conference.html)
- [作者原文](https://arxiv.org/abs/2505.22954)
- 结果：维护 agent 档案，生成自修改候选并通过代码任务实测选择。
- 映射：LEARN / MEM 保留提案谱系和失败，VERIFY 评测，ACT 记录真实执行。
- 验证：多样档案与贪心单链比较；候选数、token、运行时间和失败成本一起记账。
- 边界：限定评测中的收益不证明无限改进，也不是已完成基础模型训练自治。

### S11 — 改进程序本身成为可编辑对象

- Zhang et al., *HyperAgents*.
- 状态：列入 **NeurIPS 2026 官方目录**；作者 arXiv v2 为 **2026-11-01**。
- [作者原文](https://arxiv.org/abs/2603.19461)
- [会议官方目录](https://neurips.cc/Downloads/2026)
- 结果：task agent 与 meta agent 组成可编辑程序，报告改进机制及跨域迁移。
- 映射：LEARN 的候选生成程序单独版本化；VERIFY 分别评测任务能力和改进能力。
- 验证：冻结改进器、更新改进器、固定 task agent 的对照需分别报告。
- 边界：已核验官方目录；海报详情页访问受限，不臆造其评审或额外结果。

### S12 — 权重编辑器的递归能力与选择偏差

- Wu et al., *R^3 = RSI Freedom? One Model, Three Roles, and the Ability to Improve the Improver*.
- 状态：**arXiv 预印本**，v1 **2026-12-21**，v2 **2026-12-22**。
- [摘要与版本记录](https://arxiv.org/abs/2612.35479)
- [完整正文](https://arxiv.org/html/2612.35479v2)
- 结果：分别评测 solver / editor / improver；选择面板增益与 fresh-seed 增益不同。
- 映射：LEARN 通过实际修复效果选择编辑器；VERIFY 保留独立任务及随机种子。
- 验证：新旧编辑器都从相同 solver 出发，另设冻结编辑器和约束匹配随机编辑。
- 边界：原文 §6 指出固定面板选择偏差；多代复利和持续提升仍是开放问题。

## 5. 使用这些来源时的限定

1. 七族角色是工程合同；文献支持功能分化，并未确定软件的最优类型数。
2. 共享程序、实例状态、权重、学习规则、结构和 adopted version 必须分别记录。
3. 精确记忆与可塑性时间迹不能互相代替，也不能只靠 role 名称断言已实现。
4. 分化 / 再生 / 修改提案应复用已有 owner 和采用流程，不另开无来源的旁路。
5. 来源、数值实现、真实宿主执行、独立任务收益和 RSI 是不同层次的证据。
6. 选择集、同题新种子和新任务是三种不同评测，不互相转记通过数。
7. 保留父代导致的选择分数不下降，不等于总体性能或改进器能力单调提升。
8. 若已有机制、实验或理论覆盖这些问题，应补当前运行接线，不重报为新发明。
9. 正式论文与预印本分列；S12 用于方法论比较，不改称同行评审结果。
10. 本文件不声称已经测得任何实际 Hepta 的收缩增益、时延、公平性或扰动常数。

## 6. 本轮独立数学核查的适用边界

共同加权收缩的异步误差界可用于一个固定维度、满足明确时序合同的比较系统。
它要求所有切换矩阵共享同一个正权重向量和小于一的统一行增益上界。
更新公平性须覆盖任意连续 B 个状态转移，延迟源为 t-d 且 0<=d<=D。
在这些假设下，滑动历史窗的最大超额误差每 B+D 步至多乘一次 q。
该条件命题不证明实际七族图满足条件，不覆盖未经约束的出生、重置或状态迁移。
正式推导、独立有理数检查与实验由相邻本轮成果分别给出，不借用文献替代证明。
