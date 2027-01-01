# 2026 年末研究增量：将局部可塑性变成可检验的 Cell 机制

## 文献范围与项目决策

本增量以2026-12-31为用户侧检索截止，核对论文发表信息与作者的原始摘要/出版社条目。部分出版社全文入口本次返回不可访问，不能把摘要核对写成全文复现。下述Hepta设计为工程推论，论文各自的生物或基准结果不自动成为Hepta的实现资格。

新研究进一步支持把共享表示、上下文门控、局部credit、保持信号和学习资源分开建模。它们没有给出一个适用于所有角色的唯一干细胞方程，也没有确定软件Cell必须有固定生物类型数量。当前七族/十一角色仍可承载这些机制，优先增加可区分的状态和学习合同。

## 1. 上下文选择可塑性的具体位置

Onasch等的 *Assembly-based computations through contextual dendritic gating of plasticity*，Neuron，2026-08-21在线发表，研究非线性树突与不同抑制群体如何支持重叠assembly及跨区关联。摘要报告上下文相关的去抑制在树突层面控制塑性，示例包含有歧义的视觉—听觉关联。[出版社原条目](https://www.sciencedirect.com/science/article/pii/S0896627326005830)，[作者摘要](https://pubmed.ncbi.nlm.nih.gov/42628522/)，DOI `10.1016/j.neuron.2026.07.028`。

对Hepta的具体候选是：Perception共享encoder产生不可变特征，Memory/Control的专用head使用显式上下文选择读写参数组；前向路由与更新路由分别记录。首先比较不分化的条件化head、固定mask、可学习mask和独立head；测旧任务保持、歧义输入、上下文缺失以及路由开销。没有必要把每个assembly实现成独立进程。

Francioni等的 *Vectorized instructive signals in cortical dendrites*（Nature，2026）则为参数组特定教学信号提供实验动机。[原论文](https://www.nature.com/articles/s41586-026-10190-7)。Hepta可以检验同一全局目标下的局部credit，而不把“向量反馈”误写为所有标量奖励无效。每种eligibility是否对应所需估计器仍需单独验证。

## 2. 预测电路中的分布式credit

Perks等的 *Connectome analysis of a cerebellum-like circuit for sensory prediction*，Nature，2026-09-02，结合电鱼小脑样结构的连接组、记录和模型研究预测性感觉抵消。原摘要指出抑制/去抑制输入、跨阶段结构和回返连接分别参与教学、credit分配与预测效率。[出版社原条目](https://www.nature.com/articles/s41586-026-10690-6)。

对应Hepta，Prediction应能接收Action的原动作副本和可见外界反馈，区分“自己的动作造成的可预测变化”与外源误差。内部预测、动作反馈和外部观察需要不同时间戳；没有原动作因果身份就不能用事后观测宣称已完成credit。下一实验比较单点更新、两个指定位置联合更新和打乱动作副本，同时保存实际误差、稳定性及全部更新费用。数学上的被动Gaussian模型不自动覆盖动作会改变环境的情形。

## 3. 稀疏更新同时需要校准与成本核验

Pache和van Rossum的 *Mistake Gating Leads to Energy and Memory Efficient Continual Learning*，Neural Computation，2026-11-05提前在线，按当前和过去错误控制更新；作者摘要报告其实验中更新次数减少50%–80%，并报告重放存储与类别不平衡方面的结果。[作者摘要](https://pubmed.ncbi.nlm.nih.gov/43057301/)，DOI `10.1162/NECO.a.1602`。本次未取得可读出版社全文，因此尚未核其完整设置或复现算法。

Hepta的直接工程问题是：哪些Cell在什么反馈下值得更新，以及跳过之后改变了哪个目标。更新次数不是完整能耗；encoder、门控、eligibility、原件保管、验证和失败恢复都需计费。

相邻[精确参考](THEORY_AND_HIA_PLAN_ZH.md)已实际核验一个更简单的当前错误门反例：在Bernoulli(1/4)、q=2/5的概率预测中，Brier平均梯度由+3/10变成-3/10。正概率逆权重可以恢复均值，但同一步长下的方差会使风险上升；裁剪又会改变该均值。它不是对论文完整“过去错误记忆”机制的反证，而是本项目移植机制时必须明确的合同。

## 4. 保持信号可参与学习动力学

De Haan等的 *Continual Learning through Control Minimization*，ICML 2026，PMLR 306:23316–23351，将新任务学习与旧表示保持写成活动动力学中的竞争信号。摘要将平衡点的更新解释为隐式包含旧任务曲率，并报告无需重放的基准结果。[正式论文条目](https://proceedings.mlr.press/v306/de-haan26a.html)。

对Hepta，可先在一个有解析Jacobian的小head上比较原受限编辑、显式低秩保持项和局部控制动力学。完整记录求平衡迭代、残差、旧功能损失和新任务效用；达到何种精度才能消费所得更新必须事先声明。摘要的平衡点性质不等于有限步、无梯度、零存储或零代价地编辑任意大模型。

已有PLATE的冻结子空间更新也可以作为同预算候选族，[ICML 2026正式条目](https://proceedings.mlr.press/v306/cosentino26a.html)。是否采用依赖当前权重、坐标、候选有效载荷与完整保持集，不依赖候选的生物名称。

## 5. Router的抑制门也可学习

*Synaptic plasticity of prefrontal long-range inhibition regulates cognitive flexibility*，Neuron 114(19)，2026-10-07，研究前额叶长程抑制通路在规则切换中的塑性与功能。[出版社原条目](https://www.sciencedirect.com/science/article/pii/S0896627326003235)，DOI `10.1016/j.neuron.2026.04.028`。

在软件中可以把它转成一个可失败的假设：Router不只选择当前分数最高的child，还应在可见上下文改变后调整选择性抑制，防止旧路由持续压制新技能。先比较固定路由、context-conditioned路由及带保持约束的可学习路由，测切换延迟、旧技能恢复、错误触发及额外调用。不得用未见的正确任务标签直接提示应切换到哪个child。

## 6. 对七个功能族的研发落点

| 功能族 | 此次研究支持的机制候选 | 必须完成的具体接线与评价 |
| --- | --- | --- |
| Perception | 共享encoder与上下文专用head | 原特征身份、一次编码的真实调用；缺失/歧义模态、独立encoder对照和全部费用 |
| Memory | 可重叠内容与上下文写门、保持信号 | 查询内容真正进入执行上下文；错误/旧记忆删除和打乱后收益是否改变 |
| Prediction | 联合充分状态、动作副本与多位置credit | 先完成现有完整HIA帧和原owner接线，再评主动动力学；保留iid负结果 |
| Control | 有预算的wait/observe/abstain及可塑性路由 | 固定终点完整belief oracle到HIA只读query；不能以增加观察次数解释收益 |
| Action | 动作副本与原终态形成因果锚点 | 原decision/dispatch/outcome时间和UNKNOWN对账，不把再次调用当原终态 |
| Verification | 目标特定风险、保持与成本 | 冻结候选、独立任务、完整失败；正确率、校准和净效用各自报告 |
| Learning | 局部eligibility、选择门和保持项 | 核更新估计器或明确为提案；原参数字节→有限候选→同owner采用→不同任务冷使用 |

上述路线优先修复已有计算链。完成后，再依据足够稳定的负迁移、不同时间尺度、充分状态与成本优势决定增加子类型；不能把功能清单或论文中的生物细胞数量当成已完成的分化能力。

## 7. 近期实现与实验顺序

第一层完成正在执行的真实构建和普通启动接线：live withdrawal、同一artifact owner的support映射、真实context消费、原任务feedback和长期学习owner。第二层在一个固定head和固定数据合同上实现有界候选，比较无更新、现有编辑、错误记忆门、正概率门与可用训练基线。第三层才把选出的机制写成HIA数值核并核原生完整帧、溢出/拒绝、有限预算和故障恢复。

任何新门都不能修改已经冻结的评价目标或删除负结果。收集多代谱系时，还要证明前代改进器确实产生并采用了后代改进器，而不是把外部研发提交当作Hepta自主RSI。
