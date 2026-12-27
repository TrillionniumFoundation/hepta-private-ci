# 从最新神经科学到七职责开发：机制与验收更新

日期：2026-12-27（America/New_York）。本稿更新[原总体路线](../cell_system_audit_20261226/RESEARCH_AND_PLAN.zh-CN.md)，结合[第二批源码审阅](repository_coverage/semantic_batch2/SEMANTIC_REVIEW.zh-CN.md)。下文将论文观察、工程推断和已完成实现分开。论文信息来自实际检索的期刊/大会原始条目及其摘要、讨论；本轮没有宣称逐篇重做生物实验或复核全文数学证明。

## 1. 三个核心问题的当前判断

Hepta 可以继续建设以持久状态、可塑参数和类型化连接为单位的 cell system。现有 owner、journal、generation、FinalUse、恢复及候选采用骨架可承载这条路线；最新代码已把实际 worker、neuron publication 与 canonical 后续阶段接起来。能否形成递归改进，取决于改进器本身在后续任务中的效率、保留和总成本，而不能由 cell 命名或迭代次数推出。[当前执行交付](canonical_neuron_continuation/DELIVERY.zh-CN.md)

干细胞首先是一套共享生命周期及计算契约。保留已有两个模板：共享语义特征加私有 head；有界时序状态加多输出 head。它们允许共享基座和批处理，而把角色相关的小头、快速状态、eligibility 和来源留给各实例。七类 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 是职责分解，独立参数的数量和活跃实例数须另行配置。

七类适合作为首个可比较配置，但目前没有证据证明七是最优类型数。应在相同任务、参数、活跃计算、消息和训练预算下比较合并与拆分配置。生物中的快慢时序、树突分支或胶质功能也不要求每种机制独立成为一个软件 class。

框架采用针对性重构：保留 DecisionCell→Circuit→Organ→CNS；将执行身份、真实输入、反馈和采用接通。现有原型不需要先整体丢弃才能开展细胞研究。来源仍未接通的端口应保持显式未就绪，避免以名称完整代替功能完整。

## 2. 最新研究带来的四项具体约束

### 2.1 向量信用继续优先于无差别全局广播

2026 年 *Vectorized instructive signals in cortical dendrites* 报告了细胞特异、带符号的树突教学信号，并通过干预研究树突处理与学习的关系。该研究也保留信号究竟如何对应不同学习算法的开放问题。[Nature](https://www.nature.com/articles/s41586-026-10190-7)

对 Hepta 的推断是：全局 NDU 可以共享目标，但局部更新应接收各自的敏感度、传播因子和有效反馈。不能把同一个效用标量乘到所有参数就认定解决了信用分配。已完成的 NDU 推导给出正确递归传播；T4/T5 又显示数学上的正确梯度不保证在固定更新次数与不同实际步长下有最好的任务分数。下一步保留精确参照、逐 cell 近似、广播和实际步长控制，同时评价成本。[推导](ndu_credit/RESULTS.zh-CN.md) [T5](t5/RESULTS.zh-CN.md)

### 2.2 快慢是计算时间尺度，不是固定的脑区标签

2026 年 *Dendritic plateau potentials drive rapid plasticity and learning in the neocortex* 报告小鼠视觉皮层中的平台电位、快速感官表征变化及相关学习干预。这提示皮层也存在快速可塑性机制，不能将海马与皮层简单硬编码成唯一快／慢对应。[Nature](https://www.nature.com/articles/s41586-026-11327-4)

MEM 的实现因此采用显式状态寿命：快速状态何时产生、何时清除；慢参数何时接受巩固；两者之间如何保持当前输出。T7 正在准备快状态、慢状态和巩固消融，使用共享且有干扰的特征、顺序任务流、强 replay 对照。每个边界重置是冻结实验假设，不作为生物必然规律。已有 MemoryCell SGD lab 的单次 split/merge 不替代这项顺序巩固实验。[源码审阅](repository_coverage/semantic_batch2/SEMANTIC_REVIEW.zh-CN.md)

### 2.3 Replay 可以分布于不同记忆系统

2026 年 *Replay of procedural memory is independent of the hippocampus* 报告纹状体程序记忆相关重放在海马损伤后仍可存在，并讨论其与后续表现的关系；选择性破坏特定重放以判断全部因果贡献仍有方法挑战。[Nature Neuroscience](https://www.nature.com/articles/s41593-026-02362-5)

软件上的候选方向是让 episodic、semantic 和 procedural 记忆共享消息及来源契约，各自保留重放时机与预算。它们可以是同一 MEM 谱系内的不同配置。不要先增加一个拥有全部经验与采用权的中央“海马 agent”。现有八通道检索、来源撤回和 generation 检查可复用；重放选择、梯度更新和独立采用仍各有输出。

### 2.4 局部生物规则仍有传播深度与循环依赖成本

2026 年 *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity* 将 BTSP 类规则用于前馈和递归任务，并指出信用传播速度受到网络深度或循环结构限制。[Nature Communications](https://www.nature.com/articles/s41467-026-79000-y)

HCSN 的 first-passage/reset 算子可提供有结构的时序计算，但解析单元不能自动消除跨单元信用和部分观测问题。需要分别验收单元动力学、网络传播、学习信号、长期任务收益；对局部规则的真实近似误差和延迟计账。

## 3. 权重编辑与 HIA 的选择

BetaEdit 指出近似零空间仍可能产生知识泄漏，并研究累积编辑中的历史约束。这要求 Hepta 保留旧能力与多次编辑后的干扰测试，不能将一次线性保护等同于全网络知识不变。[IJCAI 2026](https://ijcai.org/proceedings/2026/508)

MoEEdit 将路由稳定性纳入专家编辑；M-ORE 将不同模态模块的局部统计分开。对 Hepta 的可检验假设是把 representation、router 和参数编辑的边界显式绑定，记录编辑前后的路由、状态和输出。应按冻结容量与真实激活比较，不将复制大量 cell 槽位视为新知识。[ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html) [ICML 2026](https://proceedings.mlr.press/v306/li26ji.html)

ICML 2026 的 *Memory Savings at What Cost?* 将 checkpointed BP 纳入与前向 AD、零阶方法的对照，强调内存减少可能增加收敛计算和时间。Hepta 应保留强 BP/重放参照，分别记录激活内存、额外候选、wall、训练次数和总效用；直接编辑并不自动获得成本优势。[论文](https://proceedings.mlr.press/v306/panchal26a.html)

HIA 的当前收益是明确数值语义、可固定机器码身份和可验证执行接口。当前固定 Q32 kernel 只承担实际 scalar delta；Python/Rust 前向、梯度和完整控制链的计算尚不能计为 HIA 原生执行。下一迁移对象应是 MEM/PRED 前向、状态更新、reset 与 eligibility，而不是把脚本外层改成 HIA 名称。向外区间舍入还需要独立内核，不能复用 toward-zero 乘法冒充上下界。

## 4. 七职责的下一开发出口

| 职责 | 当前可复用实现 | 紧接着的研究与代码 | 有效出口 |
| --- | --- | --- | --- |
| PERC | stem/shared feature、完整模型 tuple | 原始模态输入、时间与缺失掩码；特征来源和不确定性；共享批处理 | 噪声、缺模态与分布变化下控制净效用，包含编码成本 |
| MEM | 真 SGD、数值 MemoryCell、八通道检索、持久恢复 | 快慢状态与巩固门；参数编辑、replay、来源撤回、再次可学性 | 新旧任务与再访曲线，强 replay 对照，全缓冲和拒绝成本 |
| PRED | 非零 Q24 双 affine head、有界时序模板 | T6 从真实采样记录估计转移/反馈，并对实际候选步计算区间；后续扩展多时域和未知表征 | 预测校准、完整数据支持和控制收益一起通过 |
| CTRL | Value/Decision/Planner/Router、NDU 递归信用 | 将估计误差、动作支持、预算与机会成本纳入选择；记录行为 propensity | 在完整成本下胜过固定策略/never-read，风险与失败保留 |
| VERIFY | Rust 全对象重算、固定 ELF 精化、角色/材料绑定 | 向外舍入及迁移关系；独立评价数据和升级 trust 接入 | 错误检测与拒绝有依据，评价不能被候选自己重写 |
| ACT | 真 worker、双 WAL、neuron publication、canonical continuation | 冷 owner/后续阶段恢复，真实 provider 装配与独立 evaluation | 实际受控任务、正确效果、无重复副作用及恢复成本 |
| LEARN | 原生 delta、当前 owner 前置检查、原提案链 | 真实反馈→局部信用→参数/结构候选→独立采用；改进器本身的继承对照 | 新任务上改进效率、旧能力保留和累计搜索成本 |

T6 的对象是有限 tabular PRED，不是新的多模态 foundation model。其完整轨迹和实际行为分布用于消除先前已知模型实验的一个具体缺口。下一步可以逐项换成可学习表征、部分观测和非平稳动力学；每次变化都保留同任务强对照，避免同时改变所有模块后无法归因。

## 5. 生物机制怎样进入可检验的系统

按单次 cell 执行，可将状态区分为快速 x、慢参数 theta、局部敏感度 e、记忆 M 与图 G。共享编码输出一次生成，各 cell 消费同一版本输入；它们产生消息和效果提案，由 owner 执行。学习更新在独立的后续阶段产生候选，并显式记录改变了哪一组状态。

巩固、分裂、合并和权重编辑必须给出状态变换。只复制状态坐标不能保证递归动力学不变；只约束当前输出不能保证未来状态与行为不变。程序、参数、图、缓存、eligibility 和在途消息的版本需要一起说明。已有迁移 journal 和 typed split 是可复用基础，收益则由原 T3-GRAPH 消融评价。

RSI 的评价对象仍是改进器 psi。分别冻结固定、重置和继承三臂的父系统、任务输入和累计预算；后续任务不得参与该代候选选择。记录全部候选和失败，让“更好的改进方法”与“投入更多搜索”可区分。有限多代比较可以支持限定任务上的改进结论，无法由此推出对所有 agent 的全面优势。

## 6. 当前结果对旧审计的更新

原 2026-12-26 报告固定了当时的源码和资源观察。随后已经完成固定两函数 ELF 的独立精化、17 个完整 profile 比较、canonical neuron 接续、Agentd 原生数值门控，以及 T3/T5 等实际 Colab 作业。旧报告的“接口暂不支持”和“未发现可提交云 worker”是历史状态，不应覆盖本目录的更新回执。[当前总表](README.md)

完整框架的生产采用、独立后续收益和多代 RSI 仍应依据 [BLOCKERS.json](BLOCKERS.json) 的具体验收项推进。字节覆盖、源码语义、数值证明、执行通过和科学收益分别记账；任何一项都不能替代其余项目。
