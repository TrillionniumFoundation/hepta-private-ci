# Hepta 七类细胞：计算神经科学与持续自改进研究附录

研究核查日期：2026-12-27（用户时区 America/New_York）。本附录提供研究证据、架构建议和条件性推导；具体实现状态见同目录主报告。证据来自期刊、会议论文、作者官方代码和研究机构原始发布；搜索摘要不能替代本文没有执行的独立复现。

## 1. 对总目标的判断

以 cell 为可克隆、可分化、可学习、可组合的运行单元，能够形成比固定工作流更灵活的 agent 系统。成立的必要条件是：cell 的“分化”实际改变计算、状态、学习规则或动作权限；电路具有可验证的因果作用；局部更新能改善独立评测中的整体能力。仅给七种提示词、工具或模型副本增加生物名称，不能推出 RSI。

RSI 的研究目标应分层：在线状态适应；保留旧能力的持续参数学习；能产生有用结构/工具改动；改进“产生和验证下一代改动”的学习机制。最后一层需要跨代、跨任务、固定资源的证据。对所有现存 agent 的“完全超越”没有单一可证明的比较指标；实际可检验的是在事先确定的任务分布、资源预算、失败成本与迁移任务上取得稳定优势。

### 仓库分类与本研究的对应

主审提供的当前分类为七族 PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN。现有 trainable families 是 semantic 与 temporal，LEARN 通过 host ToolCell；默认可塑范围集中在 MEM head 与 PRED kernel+head。上述事实以主审实际代码核查为准。

| 七族 | CellRoleV1 对应 | 需要独立衡量的功能 | 研究上应避免的混淆 |
| --- | --- | --- | --- |
| PERC | Representation | 可迁移表征、感觉证据与不确定性 | 感知编码结果不等于可靠世界状态 |
| MEM | MemoryRead | 情景检索、出处、压缩、巩固与更新 | 能检索不等于能学习；生成的回忆不等于原始记录 |
| PRED | Predictor | 行动条件下的状态/事件/时间预测 | 观测相关性不等于动作干预预测 |
| CTRL | Value / Decision / Planner / Router | 价值估计、规划、决策、预算与路由 | 同一控制族不意味着四种职责可以共用一个未标类型的标量 |
| VERIFY | Evaluator | 独立质量估计、错误发现、校准 | 可训练评论器不等于不可更改的任务验收标准 |
| ACT | ActionProposal | 动作提议、参数、可恢复执行与结果回流 | 提议成功不等于外部副作用成功 |
| LEARN | Plasticity | 资格迹、更新提议、版本提交、回退与元学习 | host 工具能写权重不等于存在可学习的第七个神经核 |

Communication 是十一种 CellRoleV1 中的横切职责，不必机械变成第八种认知细胞。七族、十一种角色、两个当前可训练底座是三个不同层级的分类。

## 2. 干细胞与细胞数量：推荐可检验的选择法

### 干细胞应是可执行状态模板

推荐把 stem 定义为共享底座参数、可分化适配器、局部状态、更新状态、角色接口、连接规则、预算规则、版本与谱系信息的完整组合。克隆仅复制必要的私有状态，共享不可变底座；分化改变适配器、读写权限、局部目标、时间尺度和消息签名。静态底座不应因每次新 cell 产生而重复占满显存。

先比较三个候选：现有 semantic/temporal 双底座；可训练 recurrent/linear-attention + 小型语义编码器的混合底座；HCSN 的连续状态与 first-passage/reset 核加语义接口。比较必须匹配活跃参数、训练数据、训练计算、推理预算和调参预算。不能因为一个核有闭式表达或脉冲机制就直接宣布它是更强 foundation model。

干细胞最低验收要求：完整快照可恢复；分化后的状态隔离；至少一个任务闭环可学习；持续分布变化下的学习能力；分化后旧任务保留；单元终止和替换不破坏他人的状态；可记录真实 wall-clock、显存和执行成本。

### 七类是起点而非生物学常数

视觉皮层细胞发育图谱存在分层类别和持续分化，形态学研究同时发现连续变化。因此保留七个工程功能族是合理的接口选择，但数量最优性要实验确定。应将“离散角色”与“连续细胞状态、时间常数、可塑性门控和连接形态”分开。

建议做固定七族、角色合并、角色细分、动态拆分四组试验。拆分只有在独立任务上的增益超过额外参数、通信、调度和样本成本时采用；合并必须不损害功能接口和状态隔离。新细胞的建立由预测误差、跨任务梯度干扰、负载和独立收益驱动，避免仅按任务名称创建无限专家。

## 3. 七类细胞的下一步研究和 HIA 开发方向

### PERC：多时间尺度、带校准的表征

研究：比较共享表征、角色适配器、分支化表征在跨模态缺失、噪声和任务迁移上的效果。树突多分支启示是对输入和反馈保留不同通道；不是把所有输入强制转换成一次脉冲。最低基线包括普通编码器与保持相同计算量的 recurrent encoder。

HIA：明确 Observation / Representation 消息结构、模态与时间戳、缺失值与不确定性；只读共享参数与私有适配器分离；先把 shape、dtype、ownership、device 与执行成本纳入接口。候选可塑性由 LEARN 提交，不让事件处理线程直接修改共享参数。

验收：噪声与分布迁移后的下游成功率；置信度校准；适配增益与旧任务保持。编码器速度、参数变化量和事件数不能单独代表认知进步。

### MEM：情景记录与慢速巩固

研究：并列保存可追溯的情景记录与压缩表征；按惊讶度/任务价值选取 replay；慢速语义巩固必须评估细节遗失和虚构重构。神经科学中的记忆重构说明压缩有效，同时说明仅靠生成重构会改变细节。应为来源事实保留可检索原始证据。

HIA：区分 MemoryRecord、retrieval result 和 reconstruction；实现版本、出处、时间、衰减、删除与失效语义；replay 读取稳定快照。对记忆 head 的更新必须报告检索端到端收益，不以局部 loss 下降冒充 agent 能力提升。

验收：延迟检索、长序列任务、旧事实修正、同名冲突、压缩率与事实保持；记录 replay 读写和训练成本。

### PRED：动作条件世界模型与事件时间

研究：将预测目标拆为下一状态、事件发生时间、终止/reset 与反事实动作。HCSN 特别适合研究不规则时间和事件边界；仍需与相同容量 RNN/SSM 比较。EventProp/延迟学习资料表明精确事件梯度可行，但要求明确动力学、跳变条件和适用域。

HIA：版本化 transition kernel；显式 delta-time；事件队列确定性顺序；reset 前后状态、refractory 与终止原因；可控随机数和可回放轨迹。若采用近似梯度，名称与接口必须明确为近似，不能把 reset 省略后仍声称运行的是原 first-passage 模型。

验收：有限差分与解析/伴随梯度一致性（避开切触等不光滑边界）；多事件、近同时事件、长时间稳定性；held-out intervention 误差和规划收益。

### CTRL：价值、决策、规划、路由分职

研究：保留不同奖励大小与延迟的分布信息；区分价值预测误差、执行误差、学习门控和资源代价。2025–2026 多巴胺与胆碱能研究支持异质信号及时序门控，不能据此把生物多巴胺简单等同一个 NDU 标量。全局 NDU 可以是外层优化目标，局部信用分配仍要解决。

HIA：在同一 CTRL 族内使用 ValueEstimate、DecisionProposal、Plan、RouteDecision 等明确消息；支持可取消规划、预算令牌、deadline 和有界队列。路由学习必须计算通信与等待成本。

验收：价值校准、尾部损失、延迟回报、机会成本；同一计算预算下比较单步策略、规划策略与动态路由；断开或打乱特定连边后的行为变化。

### VERIFY：独立评估与可校准评论器

研究：训练可学习的 critic 检测模型错误，同时保持最终任务验收数据与规则独立。验证器面对分布变化和新型错误要报告漏检与误报，不只报告接受率。多评论器是否有益由误差相关性决定，复制相同模型/提示词不保证独立性。

HIA：分离可训练评分器和只读验收接口；候选 cell 无权改变评测集、成功定义、资源计量和交付结果。评测记录应绑定模型版本、数据分割、真实执行结果和成本。

验收：对真实失败样本、遗漏前提、工具超时与错误高置信输出进行检测；新版本在旧任务的回归率；评估开销与有效改进比例。

### ACT：提议与执行结果闭环

研究：动作时序和结果预测要同 PRED 联训或交替验证；技能组合和选项终止比无限增加动作类别更重要。生物运动信号提示动作强度、动作误差与价值不应混为一体。

HIA：明确 ActionProposal 到执行 receipt 的生命周期；副作用执行有 idempotency、超时、取消与补偿/回退语义；权限与资源状态来自运行时。ActionProposal 只是候选，只有观测到外部结果才产生相应完成记录。

验收：扰动、部分执行、重复事件、网络延迟、重启恢复；任务成功率、执行成本和恢复率。

### LEARN：局部资格迹、更新提交与元学习

研究：先在已明确的 MEM/PRED 参数范围内实现有意义的连续学习，再逐步开放 PERC/CTRL/ACT 适配器。测试三种更新：普通梯度；局部资格迹乘标量信号；局部资格迹乘角色/分支特异教学向量。局部机制与全局最优的一致性是研究问题，不是架构图能保证的性质。

HIA：更新由 Proposal、候选快照、评测、提交/回退构成；更新必须指明基版本、目标参数块、优化器或资格迹状态、预算和样本来源。用 copy-on-write 或短原子提交避免运行中的 cell 读到半份新参数。工具调用的学习控制器与可学习的 meta-controller 要分别统计。

验收：长期新任务可学性、旧任务遗忘、参数干扰、过时更新拒绝、失败回退；固定预算下下一代生成有效更新的效率；不同任务序列与随机种子重现。

## 4. 架构结论：应重构边界，保留可验证资产

推荐把框架分成：执行与权限底座；状态与事件层；可插拔 cell kernel；动态电路和调度；独立学习/评测控制面。保留现有 semantic 与 temporal 算子作为兼容实现，再逐个纳入稳定接口。若直接全量重写，已有行为基线和可复现实验很容易丢失。

HIA 的价值在显式状态、内存所有权、可验证 effect、稳定 ABI、确定性重放与细粒度 kernel 优化。它不会自动提供信用分配、泛化、持续学习或正确的生物模型。应分别报告 HIA 与参考实现的功能一致性、性能、资源，以及模型层面能力。

电路必须由反事实/干预测试验证。只展示连接图、信息流量、同步或类似脑区的命名不足以证明功能组织。可以固定节点和度分布，比较真实学习连边、随机重连、静态调度和无通信版本；分别测成功率、迁移、时延与通信量。

## 5. 可执行的实验矩阵与条件性理论保证

### 对照矩阵

1. 现有固定 agent；现有两个可训练 family；七角色但不学习；七角色加局部学习；动态角色/拓扑。
2. 共享底座 + 角色适配器；七个独立底座；动态拆分/合并。匹配活跃参数、内存与计算。
3. 不 replay；均匀 replay；价值/惊讶度 replay；先压缩后 replay。评估事实保留和新任务学习。
4. 标量全局目标；角色矢量目标；资格迹加门控；精确/近似梯度。不能让各组额外使用不同数据。
5. 固定拓扑；学习路由；随机重连；删除关键边。区分结构开销与功能收益。
6. 只改参数；只改工具/工作流；同时改学习机制。若要宣称 RSI，应测下一代改进能力而非仅同一 benchmark 得分。

从小型可完整回放的基准开始，再扩到跨模态与长任务。Colab/Kaggle 可作为训练执行节点，但实际使用必须有可验证任务 ID、硬件、开始/结束、数据与产物；不能把提交长任务等同于持续研究。

### 条件性候选提升判据（本附录提出的设计，不是已实现保证）

令第 g 代候选在新鲜、独立、同分布的配对评测上取得收益差 d_i，已扣除约定资源成本，并预先把范围限定在 [-B,B]。记均值为 d_bar。Hoeffding 的单侧界给出：

`LCB_g = d_bar - B * sqrt(2 * log(1 / alpha_g) / n)`。

仅当 `LCB_g > epsilon` 时接受，可把该次误接受非正改进的概率限制在 alpha_g。若 `alpha_g = 6 * alpha / (pi^2 * g^2)`，则求和界将所有代的误接受概率限制在 alpha；多个域再分配各域检验预算。这里的成立条件是每次候选评估使用独立于候选产生过程的新鲜数据，范围与成本在看结果之前固定，样本量与检验停止规则预先确定（或换用有效的序贯方法）。重复查看同一验证集、可选停止或让候选改评测器会破坏这个简单结论。

这只说明在指定分布和统计假设下如何筛选有限候选，不证明任务外泛化、无限提升、求解所有开放问题或数学意义的普适 RSI。实际可先使用小型任务统计该边界是否过于保守，并确定需要多少样本；不能为了提高通过率删除失败任务。

## 6. 原始文献索引与证据分级

每项均为释义；无长篇转载。2026 年条目已核对原始期刊/会议页面，部分额外通过 PubMed/PMC 交叉核实。Nature 主域的若干全文 open 返回不可用，相关内容以可搜索到的原始网页摘要和正文片段为限；下列有 PMC/正式会议页者可直接复查。

### 细胞分类与电路

**R1. Continuous cell-type diversification in mouse visual cortex development. Nature, 2025-11-05.** 原始实验图谱：568,654 个高质量单细胞转录组、200,061 个高质量多组学细胞核，覆盖发育时间；揭示多层类别与持续分化。启示是分层类型、连续状态和发育过程应分别建模；不能由此推出七种人工 cell 是最优。

URL: https://www.nature.com/articles/s41586-025-09644-1


**R2. An unsupervised map of excitatory neuron dendritic morphology in the mouse visual cortex. Nature Communications 16:3361, 2025-04-09.** 数据驱动形态分析覆盖三万余个兴奋性细胞；多数形态呈连续谱，部分深层例外。它支持保留连续形态参数，并不否定所有离散功能类型。

URL: https://www.nature.com/articles/s41467-025-58763-w


**R3. Functional connectomics spanning multiple areas of mouse visual cortex. Nature 640:435–447, 2025.** MICrONS 将约 75,000 个神经元的功能响应与含二十余万细胞、约五亿突触的电镜结构配准。它是结构与功能共同研究的实证资源；一个小鼠的连接数据不能直接定义通用 agent 架构。

URL: https://www.nature.com/articles/s41586-025-08790-w


### 信用分配、调制、动力学

**R4. Francioni et al. Vectorized instructive signals in cortical dendrites. Nature 652:1254–1263, online 2026-02-25.** 小鼠神经反馈任务中对胞体/树突成像，并用光遗传扰动检验教学信号与学习。证明的是特定任务中神经元特异教学信号的实证存在，不是整个脑执行标准反向传播。

URL: https://www.nature.com/articles/s41586-026-10190-7

可访问全文: https://pmc.ncbi.nlm.nih.gov/articles/PMC13112360/

PubMed: https://pubmed.ncbi.nlm.nih.gov/41741650/


**R5. Meng & Wang. Global error signal guides local optimization in mismatch calculation. Nature Communications 17:3868, 2026-03-12.** 理论/计算研究及既有数据再分析；局部抑制突触的三因子规则可在论文的 ReLU 预测误差模型中达到与梯度下降相同的最优解。不能把其证明外推到任意 HCSN、任意 NDU 或所有异步 cell。

URL: https://www.nature.com/articles/s41467-026-70354-x


**R6. Jang et al. Acetylcholine demixes heterogeneous dopamine signals for learning and moving. Nature Neuroscience 29:840–850, 2026-03-25.** 大鼠决策任务中的光学记录发现多巴胺与胆碱能信号相对时序，与后续学习或动作活力有不同关系。工程可借鉴有类型的调制通道与时序门控；这仍不是把每一种神经递质等同一个软件变量的根据。

URL: https://www.nature.com/articles/s41593-026-02227-x

PubMed: https://pubmed.ncbi.nlm.nih.gov/41882194/

PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC13061617/


**R7. Sousa et al. A multidimensional distributional map of future reward in dopamine neurons. Nature 642:691–699, 2025-06-04.** time–magnitude RL 建模结合小鼠行为/神经记录，关注奖励大小和延迟分布。它可启发 CTRL 的时间与回报分布表示，不为金融式全局 utility 的具体选择提供唯一生物学依据。

URL: https://www.nature.com/articles/s41586-025-09089-6


**R8. Yao et al. Dendritic computation bridges neuroscience and foundation models. Nature Communications 17:11654, 2026-10-15.** 计算与机器学习研究，把简化树突状态同线性注意力建立联系，提出 SparseLA 及混合注意力实现。可作为 HCSN/SSM 的实际对照。论文中的极长上下文结果不是对任意任务记忆、所有硬件效率或生物等价性的证明。

URL: https://www.nature.com/articles/s41467-026-77929-8

PubMed: https://pubmed.ncbi.nlm.nih.gov/43020781/

PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC13759539/

作者官方代码: https://github.com/BICLab/Dendritic-Foundation-Model


**R9. Vock & Meisel. Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse. Nature Communications 17:12512, 2026-12-18.** 新近计算研究，使用跨预训练模型分析和训练干预研究信号传播/雅可比放大与学习表现。值得新增稳定性诊断与消融；不宜仅凭最新论文把所有 cell 都硬锁到同一“临界点”。作者页面明确声明相关专利申请；本项目仍需独立复现。

URL: https://www.nature.com/articles/s41467-026-79645-9

PubMed: https://pubmed.ncbi.nlm.nih.gov/43212309/

PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC13886294/


### 记忆、可塑性与可执行基线

**R10. Bakermans et al. Constructing future behavior in the hippocampal formation through composition and replay. Nature Neuroscience 28:1061–1072, 2025-03-10.** 模拟与海马记录检验组合式状态空间/replay 的行为与位置场预测。可设计 MEM+PRED 的组合迁移实验；不能把环境中的零新训练组合泛化外推为无条件通用推理。

URL: https://www.nature.com/articles/s41593-025-01908-3


**R11. Spens & Burgess. Hippocampo-neocortical interaction as compressive retrieval-augmented generation. Nature Communications 17:7971, 2026-06-25.** 计算模型，以压缩情景、重构和 replay 训练生成网络，研究巩固与记忆失真。包含文本故事与 LLM 机制；属于建模，不是对人脑执行 RAG 的直接测量。

URL: https://www.nature.com/articles/s41467-026-74357-6

代码: https://github.com/ellie-as/hippocampal-neocortical-RAG


**R12. Dohare et al. Loss of plasticity in deep continual learning. Nature 632:768–774, 2024.** 持续学习实验发现失去新任务学习能力与遗忘不同；持续重新初始化少数低效单元可改善所测任务。可用作 LEARN 的强基线，测新任务可学性不能只测旧知识保留。论文用语中的长期保持仍是具体实验范围的结果。

URL: https://www.nature.com/articles/s41586-024-07711-7


**R13. Dorovatas et al. Position: Modular Memory is the Key to Continual Learning Agents. ICML 2026, PMLR 306:169999–170016.** 明确是 position paper，提出结合 in-context 与 in-weight 学习的模块化记忆观点；适合支持设计讨论，不能当作方案已经被实验证明的依据。

URL: https://proceedings.mlr.press/v306/dorovatas26a.html


**R14. Xu et al. TIME: Tensor-Factorized Mixture-of-Experts with Intrinsic Routing for Lifelong Multimodal Knowledge Editing. ICML 2026, PMLR 306:142062–142086.** 方法/实证论文，紧凑张量参数化编辑，并将输入因子与路由结合，研究持续编辑中的干扰和内存增长。适合作为角色适配器/专家生命周期的基线；编辑成功不等于获得完整 agent 学习能力。

URL: https://proceedings.mlr.press/v306/xu26bi.html


**R15. Bellec et al. A solution to the learning dilemma for recurrent networks of spiking neurons. Nature Communications, 2020.** e-prop 用局部资格迹与学习信号构造在线训练方法，是 HCSN 局部学习的经典计算基线。生物合理性和近似性能不等于对任意任务的精确梯度。

URL: https://www.nature.com/articles/s41467-020-17236-y


**R16. Mészáros, Knight & Nowotny. Efficient event-based delay learning in spiking neural networks. Nature Communications 16:10422, 2025-11-24.** EventProp 形式下同时学习权重与延迟，支持多次脉冲和 recurrent 网络，并在指定时间序列任务上评测。是 PRED 的延迟/事件语义基线；论文加速数字不可替代 Hepta/HIA 上的实测。

URL: https://www.nature.com/articles/s41467-025-65394-8


**R17. Liang et al. SpikingLM: Towards Fully Spiking Language Model. ICML 2026, PMLR 306:73744–73762.** 研究死神经元和去掉 Softmax 后 token 竞争问题，提出尺度调整及 Spike2Max。官方代码为 BERT 风格任务，报告的能耗是估算；不能据此宣布本地 GPU/NPU/Colab 已有等比例实际节能。

URL: https://proceedings.mlr.press/v306/liang26ae.html

作者代码: https://github.com/hamings1/SpikingLM


### 自改进系统：实际能做到哪里

**R18. Zhang et al. Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents. ICLR 2026.** 正式会议论文；2025-05-30 作者发布介绍。模型生成代码改动、执行评测并保留候选档案；作者报告 SWE-bench 20%→50%、Polyglot 14.2%→30.7%。这些是在其编码实验设置中，不能直接推出 foundational 权重自进化或所有领域无限 RSI。

会议论文: https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf

作者原始介绍: https://sakana.ai/dgm/

参与机构的会议发表核验: https://vectorinstitute.ai/vector-researchers-advance-representation-learning-and-deep-learning-research-at-iclr-2026/


**R19. AlphaEvolve. Google DeepMind, 2025-05-14 原始研究发布。** 将 LLM 生成、自动评测和演化搜索结合，用于有可计算目标的算法改进。这是机构研究发布，不在本附录中作为已核实的顶会期刊论文使用。其评测先行设计值得参考，效果不能外推到无法可靠评分的任务。

URL: https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/
