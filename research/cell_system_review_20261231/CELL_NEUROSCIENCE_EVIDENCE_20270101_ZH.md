# Cell 神经科学与持续学习证据表

核验截止：2027-01-01（America/New_York）。用途：为 Hepta 的 cell ABI、分化和评估提供可追溯的研究依据；不重复项目实现审计，也不把外部论文结果计作 Hepta 已完成的能力。

表中“工程映射”均为待检验假设。**B** 表示动物实验或生物数据证据，**M** 表示计算模型、数学推导或机器学习实验，**S** 表示 agent 软件系统及其评估。不同层次的证据不能直接互相替代。正式卷期年份与首次在线发表年份不一致时分别注明。

## 1. 生物结构、分化与稳定性

| ID / 类型 | 题名、年份与正式来源 | 原论文真正支持的机制 | Hepta 可测试的工程映射 | 不能推出的结论 |
| --- | --- | --- | --- | --- |
| N1 / B | Gao 等，**Continuous cell-type diversification in mouse visual cortex development**，2025，*Nature* 647:127–142。[DOI](https://doi.org/10.1038/s41586-025-09644-1)；[作者论文 / PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12589121/) | 发育期转录组与表观组图谱重建细胞分化轨迹；大类、亚类与更细类型在不同阶段形成，出生后仍出现进一步细分。 | 将稳定的能力契约、可塑性参数、运行状态和分化谱系分开记录；比较“新增类型”与“同类型状态调节”在未见任务上的收益和维护成本。 | “持续分化”不等于所有类型都没有边界，也不证明成年细胞可以任意重编程；**生物分类数量不能决定软件 cell 类型数量**。 |
| N2 / B + M | Ding 等，**Functional connectomics reveals general wiring rule in mouse visual cortex**，2025，*Nature* 640:459–469。[DOI](https://doi.org/10.1038/s41586-025-08840-3)；[全文](https://pmc.ncbi.nlm.nih.gov/articles/PMC11981947/) | MICrONS 数据支持视觉层级内及跨层、跨区的功能相似性连接偏好；特征相似性比仅有空间邻近更能解释细尺度连接，并存在高阶下游群体相似性。任务训练的 RNN 可出现相似结构，其消融显示功能影响。 | 对“特征/任务亲和路由”与随机、稠密路由做相同边数、带宽和算力的对照；测任务性能、干扰及故障传播，而非只画漂亮拓扑。 | 不是所有脑区、所有 cell 都应同类互连的证明；重建连接图本身不提供学习规则，也不等于已经获得智能。 |
| N3 / B | Tafazoli 等，**Building compositional tasks with shared neural subspaces**，2026 卷期（2025-11-26 在线），*Nature* 650:164–172。[DOI](https://doi.org/10.1038/s41586-025-09805-2)；[全文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12872450/) | 猴在三个有组合关系的任务间切换时，共享感觉与运动表征子空间；任务信念与相关子空间的灵活调用有关。 | 让不同任务复用同一表示/计算组件；留出训练中未出现的组件组合，比较共享组件与每任务独立组件的适应速度和负迁移。 | 三个相关任务的结果不证明任意组合都可零样本解决；共享表示不自动赋予无限递归推理或通用智能。 |
| N4 / B + M | Liao 等，**Inhibitory plasticity supports replay generalization in the hippocampus**，2024，*Nature Neuroscience* 27:1987–1998。[DOI](https://doi.org/10.1038/s41593-024-01745-w)；[作者论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC11583836/) | 不同抽象层次的模型表明，抑制性突触的 Hebbian 时序可塑性可调节 replay 内容并支持泛化；小鼠光遗传实验验证了模型的一项关键预测。 | 在 replay 预算相同的条件下，比较均匀、优先级和带抑制调节的重放；记录重复样本占比、稀有任务保留、泛化和错误强化。 | 不能把任意拒绝器称为生物抑制机制；抑制全部高频经验也可能损害学习，论文不保证软件方案必然获益。 |
| N5 / B | Lai 等，**Astrocytic Ca²⁺ prevents synaptic depotentiation by limiting repetitive activity in dendrites during motor learning**，2025，*Nature Neuroscience* 28:2296–2309。[DOI](https://doi.org/10.1038/s41593-025-02072-4)；[作者摘要](https://pubmed.ncbi.nlm.nih.gov/41083843/) | 小鼠运动学习中，降低星形胶质细胞 Ca²⁺ 会使部分重复活跃树突发生突触去增强；腺苷受体激活可防止相关重复活动和去增强。 | 单独检验“活动历史驱动的更新限流/恢复期”：比较固定限流、动态调节和无调节，测适应速度、更新振荡与旧能力损伤。 | 将调度器命名为 glia 不构成机制复现；生物 Ca²⁺/ATP/腺苷通路不能直接翻译成一套已证明有效的软件控制参数。 |

## 2. 在线信用分配与长期可塑性

| ID / 类型 | 题名、年份与正式来源 | 原论文真正支持的机制 | Hepta / HIA 可测试的工程映射 | 不能推出的结论 |
| --- | --- | --- | --- | --- |
| L1 / M | Ellenberger 等，**Backpropagation through space, time and the brain**，2026 卷期（2025-12-26 在线），*Nature Communications* 17:66。[DOI](https://doi.org/10.1038/s41467-025-66666-z)；[作者论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12770517/) | GLE 从神经元局部失配能量推导动态与参数梯度下降；利用前瞻动态，在所设动力学条件下在线近似时空反向传播。 | 在有限状态的 HIA 微型动态网络中，显式定义状态、局部误差与更新；先与数值导数/参考梯度核对，再比较学习误差、延迟、内存和稳定性。 | **局部、在线不等于无梯度**；不证明生物脑实际使用该算法，也不保证在任意递归 cell 图上精确等价于 BPTT。 |
| L2 / M | Wang 等，**Model-agnostic linear-memory online learning in spiking neural networks**，2026，*Nature Communications* 17:1745（2026-01-19）。[DOI](https://doi.org/10.1038/s41467-026-68453-w)；[作者论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12913608/) | BrainTrace 统一神经元/突触动态描述并生成在线学习代码；先对状态 Jacobian 作对角近似，再利用脉冲/电导输入的结构近似压缩 eligibility trace，降低在线信用分配内存。 | 将状态依赖图、导数/近似规则、trace 生命周期与 reset 语义作为实验接口；用相同序列和模型分别量测 trace、参数、优化器状态与运行缓冲区的内存。 | 不是任意动态模型的无损压缩；线性 trace 内存不等于整个网络、参数或全系统都线性。该方法仍使用导数/学习信号，不能改称“无反传、无梯度学习”。 |
| L3 / M | Dohare 等，**Loss of plasticity in deep continual learning**，2024，*Nature* 632:768–774。[DOI](https://doi.org/10.1038/s41586-024-07711-7)；[全文](https://pmc.ncbi.nlm.nih.gov/articles/PMC11338828/) | 在论文持续学习任务中，标准训练可逐渐丧失新学习能力；continual backpropagation 结合梯度更新与低效用单元的小比例再初始化，维持可塑性。 | 对可替换的学习单元实施效用估计、成熟保护期与有限更新预算；独立报告新任务学习速度、旧任务保留、休眠比例和表示秩，并与不替换、随机替换对照。 | **可塑性损失不等于遗忘**；改善前者不自动解决后者。“长期保持”来自有限实验，不能推成无限时间保证或随意重启有持久副作用的 cell。 |
| L4 / M | Cosentino，**PLATE: Plasticity-Tunable Efficient Adapters for Geometry-Aware Continual Learning**，2026，ICML，*PMLR* 306:21560–21583。[正式论文页](https://proceedings.mlr.press/v306/cosentino26a.html) | 从预训练权重的几何冗余构造近似受保护的更新子空间；更新形为 ΔW = B A Qᵀ，B、Q 固定，仅训练 A；无需访问旧任务训练数据，显式调节可塑性与保留的权衡。 | 仅在可访问权重的可训练组件上与普通低秩适配器做相同可训练参数/预算对照；用独立旧任务评估集测保留，同时测新任务收益与漂移。 | 无旧训练数据不等于无条件保留未知旧分布上的所有能力；不适用于只能调用 API、无法访问权重的模型。几何约束和保证不能直接迁移到任意异构 agent。 |

## 3. 自进化效果与经验使用的证据界限

| ID / 类型 | 题名、年份与正式来源 | 原论文真正支持的机制 | Hepta 可测试的工程映射 | 不能推出的结论 |
| --- | --- | --- | --- | --- |
| E1 / S | Zhao 等，**Large Language Model Agents Are Not Always Faithful Self-Evolvers**，2026，ICML，*PMLR* 306:162243–162268。[正式论文页](https://proceedings.mlr.press/v306/zhao26aw.html) | 对经验实施受控因果干预；在所测框架、模型和环境中，原始经验与压缩经验对决策的实际作用不对称，压缩经验常被忽略或误读。 | 对原始轨迹、压缩记忆分别实施移除、置换和反事实干预；同时测任务成绩与动作对经验的因果敏感性，检查“写入成功/检索命中”是否真正影响决策。 | 有记忆文件、经验摘要或检索 receipt 不证明经验已被有效使用；经验敏感性高本身也不证明决策正确。 |
| E2 / S | Zhang 等，**Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents**，2025 预印本，2026-03-12 修订 v3。[作者论文](https://arxiv.org/abs/2505.22954v3)；[ICLR 2026 官方论文入口](https://openreview.net/forum?id=pUpzQZTvGY) | 基础模型帮助生成和修改 coding-agent 代码，保存候选档案，以编程基准验证变化，并探索多条修改路径。 | 将代码/拓扑候选、学习器参数更新、基础模型版本分开标识；固定外部基础模型与评估预算，测未见任务上的持续增益、失败率和回滚代价。 | **代码自进化不等于基础模型权重训练**；经验性基准提升不等于每次修改都可证明有益，也不证明无限 RSI 或已全面超越现有 agent 范式。 |

## 4. 读表时必须保留的三条边界

1. **cell 数量由工程任务决定。** N1 提供分化过程证据，N2–N3 提供连接与组合证据；它们都没有给出软件系统的最优 cell 数。类型的拆分应由独立能力、状态/学习规律、故障隔离和消融收益决定；普通运行状态变化不应自动变成新类型。
2. **学习机制必须按实际计算命名。** L1 是局部梯度动态与反传近似，L2 是导数/trace 的结构化近似，L3 是梯度更新加选择性再初始化，L4 训练受约束的适配器参数。在线、局部、低内存、无旧数据、无基础权重更新是不同属性，不可互换。
3. **提升声明必须与变更对象对应。** E1 要求验证经验确实影响行为；E2 的代码搜索证据不能替代参数训练证据。Hepta 的细胞学习、结构更新或代码修改，应分别在未见任务、相同总资源和可回滚条件下报告结果，不能由单次演示或持续运行时长宣布 RSI 完成。

## 来源核验说明

本表沿用本轮已核验的原论文，并针对表内机制复读可访问的出版方正文、PMC 作者论文或 PubMed 作者摘要；不使用新闻稿替代机制证据。PLATE 与经验忠实性条目的当前复读依据为 PMLR 正式论文页中的作者摘要，因此未扩展其未复核的定理条件、实现细节或数值优势。DGM 当前可读作者版本为 arXiv v3；官方 OpenReview 入口重读遇到访问验证页。部分 Nature/PMC 页面当前也出现访问验证，本文不把这些访问页当作新证据。

本文是文献证据索引，没有运行新实验，也不改变项目既有 blocker 的验收状态。表内 HIA 学习接口与实验设计均为建议，不声称当前 HIA 已实现这些论文中的自动微分、SNN 编译或训练系统。
