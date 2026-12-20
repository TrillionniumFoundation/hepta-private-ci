# 细胞范式、现有自改进系统与下一阶段比较协议

更新：2026-12-20。本文区分外部研究事实、项目当前证据和下一阶段设计。文献检索截至该日；外部结果不能充当 Hepta 的实验结果。

## 1. 可实现方向与真正需要比较的对象

以 cell 为有版本、带私有状态、可组合、可训练和可恢复的基本单位，是可实现的工程方向。现有 owner、artifact、staged runtime、真实 sequence reader 与共享训练入口值得保留。当前需要打通实际学习器、候选资格、采用事务和 daemon 调用关系，并让数值 ABI 与这些生命周期绑定。

“七种角色”“两种实现模板”“七个网络节点”“七个大模型”是不同概念。本轮七节点 HIA 稳定回路验证了两个预先声明拓扑下的状态更新和冷恢复；它没有训练七种功能角色。建议保持一套共同 cell 合同，先支持两个实现模板：共享表征上的 head/adapter，以及具有私有时间状态的动力学 cell。角色通过所需信息、可执行动作、目标与成本分化，数量由任务消融决定。

现有 agent 范式已经包含代码自修改、权重适应、搜索历史继承和内部状态。因此不能把“可自改代码”或“带记忆”本身当作 Hepta 超越现存系统的证据。

- **Darwin Gödel Machine，ICLR 2026**：维护候选 agent 档案，以代码修改和任务评测迭代搜索。论文的实现并未展示自训练新 foundation model。比较时需要测继承档案的额外收益，而不只比较是否拥有自修改接口。[正式论文](https://openreview.net/pdf?id=pUpzQZTvGY)。
- **Self-Adapting Language Models / SEAL，NeurIPS 2025**：模型生成训练数据和更新指令，通过 SFT 形成持久权重适应，元层用下游效果训练 self-edit。它不等于“无需梯度直接编辑权重”。[会议论文](https://papers.neurips.cc/paper_files/paper/2025/file/6b41e04c41726e2a60e456d0a2b961ab-Paper-Conference.pdf)。
- **Self-Improvement via Fast Tree-Search，ICLR 2026**：把候选自修改的昂贵评测作为瓶颈，以 judge 排序加轻量树搜索减少全评测。Hepta 可研究类似的低成本筛选，但最终独立确认不能由候选自身判断替代。[正式论文](https://openreview.net/attachment?id=wZMNXHPYcO&name=pdf)。

项目中的 RSI 应拆为可测主张：继承上一代改进器后，下一代在新任务上的改进效率继续上升；这种提升同时超过相同底座、相同信息和相同总成本下的直接搜索，并在未参与选型的任务上保留。当前代码闭环与单次任务增益都不足以建立这一结论。

## 2. 生物与计算研究提供的具体线索

| 已发表研究 | 原结果的适用范围 | Hepta 的待检验设计推论 |
|---|---|---|
| Vectorized instructive signals in cortical dendrites，Nature，2026-02-25 | 小鼠特定脑区/任务中的树突教学信号具有方向和细胞差异 | NDU 全局标量仍需局部信用分配；保留有符号的局部 eligibility 信息 |
| Intrinsic stabilization of synaptic plasticity，Nature Communications，2026-03-19 | 网络输出形成的 top-down 信号稳定人工网络可塑性 | 分开快速候选更新与慢速保留机制，比较额外成本和旧任务保持 |
| Dendritic computation bridges neuroscience and foundation models，Nature Communications，2026-10-15 | 多区室计算与现代模型结构之间的联系及计算实现 | 扩展状态模板有结构动机；任意形态与反馈并不自动便于硬件执行 |
| The neuronal circuit architecture of mouse brains，Nature，2026-12-16 | 小鼠神经投射、形态与类型的整合图谱 | 连接、动力学、类型与功能需要多维登记，不能从“七”推断生物学完备性 |
| Smart cellular bricks for decentralized shape classification and damage recovery，Nature Communications，2026-07-13 | 物理模块用共享 NCA 更新和局部通信实现形状分类及损伤定位 | 共享规则加不同局部状态有实证先例；仍须测通信损伤、局部失效与恢复代价 |
| Balancing Plasticity and Stability with Fast and Slow Successor Features，ICML 2026 | 持续渐变 RL 环境中，多时间尺度预测表示稳定化有益 | 同时测突变与渐变；仅用突然任务切换不能代表所有持续学习条件 |

来源：[树突教学信号](https://www.nature.com/articles/s41586-026-10190-7)；[可塑性稳定化](https://www.nature.com/articles/s41467-026-70920-3)；[多区室计算](https://www.nature.com/articles/s41467-026-77929-8)；[小鼠回路图谱](https://www.nature.com/articles/s41586-026-11381-y)；[实体 cellular bricks](https://www.nature.com/articles/s41467-026-75166-7)；[快慢 successor features](https://proceedings.mlr.press/v306/chua26a.html)。

这些研究支持具体机制的候选设计，没有证明通用 RSI，也没有证明七种功能分工最优。ICML 2026 的 [Probing the Inductive Bias of Neural Networks through Learning Random Cellular Automata](https://proceedings.mlr.press/v306/disselhoff26a.html) 表明，局部性、对称性和确定性本身不足以保证多步可学习性。仿生结构必须与可识别性、有效容量、信息可达性和任务分布共同评估。

## 3. 七种分化角色的下一步合同

| 功能角色 | 输入、状态与输出 | 需要实际闭合的结果 |
|---|---|---|
| PERC | 模态数据、时间戳、缺失标记 → 共享坐标的表征及不确定度 | 同版本 encoder 的跨模态校准；替换 encoder 时的状态基底兼容和训练成本 |
| MEM | 事件、私有时间状态、写入预算 → 检索/压缩后的上下文 | 顺序依赖任务的有效保持；删除、干扰、重启和读取成本；快慢记忆消融 |
| PRED | 当前表征、记忆、候选动作 → 条件未来分布 | 多步自身状态滚动误差；分布偏移和观测噪声；强普通模型与动力学模板比较 |
| CTRL | PRED 分布、全局 NDU、资源预算 → 动作/计算分配 | 局部信用与全局目标一致性；完整回报、延迟和计算成本，不能只核局部解析算子 |
| VERIFY | 候选、来源、独立数据和成本记录 → 可审查的资格决定 | 分别判定数值、任务质量与版本适配；确认数据与候选生成分开；跨代错误预算 |
| ACT | 已采用策略、授权动作、外部回执 → 有身份的执行结果 | 重试、取消、部分失败、状态恢复；成功不能仅由提出动作的 cell 自报 |
| LEARN | 未消费观测、源版本、学习器身份 → 候选参数与学习回执 | 真实拟合；同批语义去重；未知状态不重复花费；采用后消费；下一代使用新版本 |

当前新的 LEARN 去重工作针对“源版本 + 完整未消费观测清单 + 学习器/ABI”建立拟合身份。不同外层触发 ID 不应重复拟合同一批数据。拟合回执可以复用，质量资格不能因此自动复用：新的评测数据、产品版本或用途仍需自己的资格记录。

干细胞模板至少绑定 source/parameter epoch、状态基底、时钟、可观察信息、消息类型、资源预算、更新器身份、原生 ABI、恢复策略和允许连接增益。角色声明不能代替可执行模板，模板也不能代替真实训练结果。

## 4. 架构迁移顺序

1. 保留 owner、artifact 存储、staged inference 与已存在的真实训练入口；使每一种产品行为有清楚的版本责任。
2. 把纯数值 HIA 核与 cell 参数、状态、观察清单绑定。生产 daemon 必须实际构造 owner、调用 learner、接收结果并原子采用；测试中的接口存在不等于生产链路接通。
3. 先完成 head/adapter 与时间状态两个模板的生命周期，再扩展多区室、门控和可变连接。每种扩展同时提供状态迁移、误差界和恢复行为。
4. 对同一任务测单体、固定多角色、可分化 cell 三种系统，逐项移除分化、记忆、共享权重、局部塑性和继承搜索。新增结构的收益应超过它的总成本。
5. 只有改进器本身的继承增益跨任务成立后，才升级 RSI 主张。数值正确性与采用事务继续作为必要条件。

状态调制与可变连接条件见 NONLINEAR_STEM_NETWORK_NOTES_ZH.md；全局目标的梯度/伴随信用见 NDU_CREDIT_ASSIGNMENT_ZH.md。它们为实现提供充分条件，不是任务收益定理。异步调度、延迟、状态依赖重连和新细胞出生仍需各自分析与实现。

## 5. 当前实验对下一轮的约束

已封存的 24 案例、8 独立种子宏观实验中，coupled MEM/PRED 新任务校准 NLL 为 0.692929847970，ordinary 强基线为 0.593180015725；逐种子差值均不利于 coupled。对应新训练 dense MAC 比值约 41.903。强基线包含该线性条件任务的有效特征，而神经方案容量、优化器、正则与 MAC 不匹配，因此结果不能外推为所有 recurrent cell 无效，也不能改写成细胞学习已胜出。

下一阶段应先查清有效模型容量、正则、可识别性和输出信用的贡献。候选设计可以包含强基线作为可回退子空间，但“回退后不差”与“新增结构产生独立净收益”须分开报告。既有确认数据已经被看过，后续选型只能把它们当历史诊断；新增主张必须在预先固定的新确认任务上测。

已冻结的已知噪声识别研究只回答：同一个二维 BE 动力学模板中，普通 LS、已知观测噪声矩修正和外源工具变量的估计及多步预测表现如何。它与原先 MEM/PRED 宏观任务不同。即使该研究成功，也不闭合原宏观任务的强基线差距。

本文件是来源核对后的设计决策与比较要求，没有生成新训练数据或执行新 native 调用。它没有宣布生产 daemon、七功能联合学习、跨代 RSI 或完整 HIA 重写完成。
