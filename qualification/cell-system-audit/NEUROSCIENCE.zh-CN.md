# 七类 Cell：增量神经科学核验与干细胞 family 的可证伪选择

研究截点：2026-12-14，America/New_York。此文件是父任务的中间研究笔记；未修改仓库，未运行文献作者模型。

已阅读 `qualification/cell-biomimetic-system/NEUROSCIENCE.zh-CN.md`、`STEM_SELECTION.zh-CN.md`、`qualification/cell-system-integration/STABILITY.md` 和已有信用实验协议。本笔记承接“1 契约 + 2 family + 7 职责”，不把这些既有结论重新记为新增成果。

## 1. 本轮可直接影响开发的增量

### 1.1 资格迹正确并不意味着 recurrent credit 正确

e-prop 的原始论文明确区分局部资格迹与理想学习信号；后者包含其他神经元未来活动产生的间接影响，通常需要近似。[R1] 2026 的 GLE 给出了依赖特定动力学的局部在线近似路径。[R2] ICML 2026 COLA 又提供了以临界动力学为基础的候选，并报告与序列长度无关的辅助状态开销。[R3]

**研发决策：**保留现有 Q24 资格迹与三因子 head 核；下一闭合项应当是小型有反馈回路中“学习信号对应什么导数、近似偏差是多少”，然后才是迁移完整 PRED 学习。不能因为 `credit × eligibility` 的整数结果正确，就把完整回路梯度认定为正确。

### 1.2 仅延长资格迹，不能保证深层回路的少样本学习

2026-11-14 发表的 gBTSP 原始研究在前馈和递归网络中构建了行为时间尺度可塑性的理论框架，也明确发现信用传播速度受到深度和 CA3 式递归的限制。[R4]

**研发决策：**时序 family 必须交叉扫描奖励延迟、回路深度和拓扑；只在固定短序列上提高资格迹 decay，不足以选择该 family。终点包括达到目标表现所需样本、旧能力保持、状态和学习消息字节。长时间 trace 是候选机制，不是自动成立的长期信用解法。

### 1.3 有界性、遗忘和可塑性必须分别测量

ICML 2026 的 spectral-collapse 工作研究新任务开始时曲率方向与有效秩消失，并在受限网络模型下给出可学习条件。[R5] 同年的 dynamical-isometry 工作把 Jacobian 奇异值分布与可塑性联系起来，并提出相应正则化及 AdamO。[R6] 另一项 InterpLayers 工作提供固定参考路径和可学习投影路径的候选。[R7]

**研发决策：**LEARN 记录三种不同终点：旧任务保持、新任务学习速度，以及特征/梯度方向的有效秩与休眠比例。有界权重、trace 和状态只是数值前提。新 family 若长期保持低 loss，却逐渐无法学习新规则，不能算持续学习通过。诊断性谱计算可以先用独立 Python/数值参考，不必一开始把矩阵分解写成 HIA 生产核。

### 1.4 稳态机制也有失稳区域

现有 N14 iTDS 研究已经纳入仓库。重新核对原文后，有两个限制值得明确进入实验：调制强度过大时出现权重无界增长；部分更快训练配置的泛化更差。[R8] 最新 VAMP7 生物实验支持活动依赖的负反馈机制，但不能推出软件中的任意反馈参数都稳定。[R9]

**研发决策：**至少设置无稳态、适中稳态、过强稳态三个预定强度；同时量化学习速度、保持、饱和比例和有效秩。现有 `STABILITY.md` 对径向 L1 缩放的分析应保留：范围约束与收缩不是同一结论。

### 1.5 原信用扩散研究的“拓扑效益”需要收紧归因

现有 N4 的 PNAS 2026 原文报告：在稀疏反馈条件下，扩散有益；随机重排空间位置后的 diffusion 学习表现与 local diffusion 相近，而局部性在部分任务中只对梯度方向一致性产生小幅改善。[R10]

**研发决策：**保留 local、shuffled、全局混合、无扩散对照，分别统计任务效益和通信成本。若 local 不优于 shuffled，不应据此发展昂贵的物理仿生布局；可以保留便宜的信用混合算子。

## 2. 基础干细胞现在应该如何选择

继续采用共同的持久状态机接口，选择两个初始实现 family：

| family | 当前最合理起点 | 下一候选 | 决定是否替换的实证 |
|---|---|---|---|
| 语义 | 固定表示底座 + 私有小 head/adapter；exact memory 仍为事实基线 | EmbeddingGemma 2 进入表示对照；保持 base 冻结 | 中文/代码/跨模态来源匹配、更新后身份事实保持、完整加载/索引/decoder 成本 |
| 时序 | 现有 GRU 作可微参考，简单对角递归作基线 | 输入门控稀疏状态更新；随后再比较 e-prop、GLE、COLA | 相同信息和完整预算下，动作条件化预测、延迟任务、梯度误差、长期可塑性与恢复 |

Google 官方资料与现有选型一致：EmbeddingGemma 2 的文本/代码核心 270M、全模态 740M、输出 768 维、Apache 2.0。它是 embedding 模型，不能独立承担所有七个角色的生成或工具行为。[R11]

现有 N15 树突/attention 工作确实提出输入驱动的稀疏内部状态更新；它的主要工程贡献位于单元内部的计算结构，并非证明任意细胞图会自行组织为更强 agent。[R12] 适合先借用其小型稀疏更新设计做 family 对照，不应以其大模型长上下文结果直接替换整个 Hepta 底座。

**为什么仍是两 family，而不是直接七种独立模型？**这是降低工程复杂度的起始假说，不是已证明的最优数。把任意两个确定性 Cell 的状态拼接，再在一个共享调度器中保留各自的转移，原则上可复现原计算；拆分后的优势必须来自可验证的学习归纳偏置、参数干扰、时标、通信或故障隔离。七个职责名称本身不构成表达能力优势。

## 3. 可直接作为 HIA 学习接口验收依据的数学对象

以下为条件推导，不是对当前实现已通过的声明。

对可微递归单元，设 `h_t = F_theta(h_(t-1), x_t)`，损失 `L = sum_t ell_t(h_t)`。精确前向敏感度满足：

```
H_t = D_h F_t H_(t-1) + D_theta F_t
dL/dtheta = sum_t (d ell_t/d h_t) H_t
```

如果多个 Cell 之间存在回路，`D_h F_t` 是联合状态的 Jacobian，非对角块包含跨 Cell 反馈。只保留本地块是一种近似，必须说明丢掉了什么路径。对于特定神经元模型，e-prop 采用资格迹与学习信号分解；并不能把任意 `lambda * e + pre * post` 都称作精确梯度。[R1]

建议每个可训练 family 的 qualification 明示：

1. 状态转移方程、输出函数、loss/NDU、可变参数集合、feedback 延迟、episode/reset 语义。
2. 资格迹如何由该方程导出；学习信号是精确导数、随机无偏估计，还是有偏近似。
3. 与有限差分及 BPTT/RTRL 的方向、相对误差和单步损失变化；再测 Q24/浮点差异。
4. 状态写入、学习候选、采用和下次消费之间的 owner 事务；更新版本不隐式重解释旧状态。

全局标量奖励并非数学上不足：带正确局部 score-function 资格迹的策略梯度可以从标量回报学习。问题是当前 estimator 的因果对应、方差与成本，而非给奖励改成向量就自然正确。仓库现有文档已正确说明这一点，应该保留。

## 4. 跨 Cell 收缩与记忆时长的张力

单 Cell 对自身状态稳定，不保证联合回路稳定。例如：

```
h1_next = 0.5*h1 + 0.75*h2
h2_next = 0.75*h1 + 0.5*h2
```

每个单元固定外部输入时的自反馈系数为 0.5，联合矩阵却有特征值 1.25。若用硬范围约束，数值可以有界，但可能进入饱和而失去区分能力。因此要检查联合输入—状态映射；独立核的通过记录不能相加成回路稳定证明。

另一方面，强行令全部递归状态强收缩会缩短记忆。在线性递归 `h_next = q*h + u` 中，脉冲影响经过 T 步为 `q^T`；每步误差最多 epsilon 时，累计误差上界为 `epsilon*(1-q^T)/(1-q)`。较大的 q 延长记忆，却放大有限精度误差的最坏上界。此推导支持把持久事实交给明确的 MEM 存储，把时序隐状态用于有限时域预测，而不要求单一递归核同时解决所有时间尺度。

COLA 的近临界方案、保塑性工作的近等距方案与生产 owner 的范围/恢复约束属于不同层面；不能把“临界性更好”或“越收缩越好”设为无条件全局规则。

## 5. 下一轮最有辨识力的四个实验

| 问题 | 设计 | 能否定什么 |
|---|---|---|
| 状态是否必要、family 是否有益 | 同历史信息下比较历史 encoder、小 GRU、对角递归、稀疏门控递归；另设抹除状态对照 | 仅因 baseline 看不到历史而获得的虚假 family 优势 |
| 局部信用是否闭合 | 2–3 个 Cell 可微反馈网络，交叉改变延迟与回路长度；精确梯度、局部资格迹、向量反馈/扩散 | 算术正确但信用路径错误；只有特定短程任务有效 |
| 持续学习是否保塑 | 重复学习不同规则并再次学习旧规则；冻结、head-only、稳态、重置低活性、正则化等预定有限对照 | 将保持旧任务误认为仍能学习新任务；只靠重置消除历史 |
| 新亚型是否必要 | 同信息共享模型与私有 head，任务相似度/冲突度和状态时标可控 | 分组标签、更多参数或更多计算造成的表面专门化 |

先用 CPU/现有 native 数值路径做小规模梯度和状态诊断；真实 encoder 和长序列训练再由 hepta-runtime 的 Colab/Kaggle provider 承接。远端接受/执行未获得回执之前，不把本地或排队结果列作云实验。

这些实验不会单独验证 RSI。RSI 仍须让新旧 editor 在同信息、同预算、相同未见 targets 上交叉比较，并将其后代再次验证。现有 `Waiting for Gödel` 研究已纳入该原则；作者最新说明对“编辑能力增长”和“只是更省 tokens”作了明确区分。[R13]

## 6. 本轮实际核对的一手来源

以下来源的结论仅限所述实验/理论设定，均未由本子任务复现。

| 标识 | 日期/状态 | 来源与本轮用途 |
|---|---|---|
| R1 | 2020；Nature Communications 原始研究 | [A solution to the learning dilemma for recurrent networks of spiking neurons](https://www.nature.com/articles/s41467-020-17236-y)：精确因子分解与近似学习信号的区别 |
| R2 | 在线 2025-12-26；2026 卷期，Nature Communications | [Backpropagation through space, time and the brain](https://www.nature.com/articles/s41467-025-66666-z)：GLE 局部时序信用候选 |
| R3 | 2026-07 ICML | [Global Credit Assignment via Dynamical Criticality](https://proceedings.mlr.press/v306/wang26be.html)：COLA 与有限开销在线学习 |
| R4 | 2026-11-14；Nature Communications 原始计算研究 | [Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity](https://www.nature.com/articles/s41467-026-79000-y)：深度/递归对快速信用的限制 |
| R5 | 2026-07 ICML | [Spectral Collapse Drives Loss of Plasticity in Deep Continual Learning](https://proceedings.mlr.press/v306/prakash26b.html)：有效秩/曲率诊断 |
| R6 | 2026-07 ICML | [Preserving Plasticity in Continual Learning via Dynamical Isometry](https://proceedings.mlr.press/v306/rosseau26a.html)：近等距正则化候选 |
| R7 | 2026-07 ICML | [Mitigating Plasticity Loss through Architectural Design in Continual Learning](https://proceedings.mlr.press/v306/koeppe26a.html)：固定参考路径与可训练路径的候选 |
| R8 | 2026-03-19；Nature Communications，已在原20来源 | [Intrinsic stabilization of synaptic plasticity improves learning and robustness in artificial neural networks](https://www.nature.com/articles/s41467-026-70920-3)：过强反馈的失稳与泛化边界 |
| R9 | 2026-10-28；Nature 生物实验 | [Presynaptic homeostasis mediated by exocytosis of a SNARE protein](https://www.nature.com/articles/s41586-026-11201-3)：活动负反馈的生物依据 |
| R10 | 2026-09；PNAS，已在原20来源 | [Diffusion of neuromodulators for temporal credit assignment](https://pmc.ncbi.nlm.nih.gov/articles/PMC13598169/)：局部与打乱扩散的归因边界 |
| R11 | 2026；Google 官方模型资料 | [EmbeddingGemma 2: The Developer Guide](https://developers.googleblog.com/en/embeddinggemma-2-the-developer-guide/)：核对规格，不以厂商排名替代 Hepta 选型 |
| R12 | 2026-10-15；Nature Communications，已在原20来源 | [Dendritic computation bridges neuroscience and foundation models](https://pmc.ncbi.nlm.nih.gov/articles/PMC13759539/)：内部稀疏状态更新与 agent 拓扑区分 |
| R13 | 2026-12-04 作者说明，论文 12-03 v1 预印本；已在原20来源 | [Waiting for Gödel](https://inherentlabs.ai/research/waiting-for-godel)：editor/target 控制与效率指标边界 |
