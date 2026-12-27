# HCSN 干细胞：2026 年局部学习、记忆与微分研究补充核查

核查日期：2026-12-27。对象是 Hepta neuron / Hepta cell 的全 RSI 基座需求。本文补充架构审计，不改变已经冻结的 HCSN 模型、局部 ridge 编辑器或三档训练权重。引用页码均为下载 PDF 的物理页码；原文件 SHA256、完整来源、读到的章节和实验范围见 [new_literature_sources.json](new_literature_sources.json)。

## 1. 对当前选择的影响

五篇研究提供了三类可用增量：**为局部学习改善表征与深度信用分配，为固定编码的记忆提供在线最小二乘写入，为精确梯度对照降低存储成本。** 其中 Preconditioned DeltaNet 确有 1B 语言预训练；其训练仍使用全模型梯度。其余论文的实证没有建立“用局部 ridge 从头训练出 1B 通用 foundation model”的结论。当前 HCSN 采用无全局 BP 的权重空间编辑，是需要独立检验的技术组合。[S1–S5]

| 研究 | 实际学习信号 | 已报告实证规模 | 对 HCSN 的直接价值 |
|---|---|---|---|
| DMoL | 模块内 BP；共享特征提取器累计各模块梯度 | 图像分类、GCN、图像扩散；ViT-Tiny / Small 等 | 给局部 readout 加深度一致性目标，逐层测量改进 |
| CLAPP++ / DFB | 显式局部导数；实现使用 autograd 和层间 stop-gradient | VGG 图像自监督、冻结特征线性评价 | 研究共享 stem 的局部自监督表征，保留事件结构 |
| Preconditioned DeltaNet | 前向中的在线回归状态；外层 AdamW 与反向传播 | 340M / 1B，分别 15B / 50B tokens | 曲率与读写 key 设计；提供真实大规模循环模型参照 |
| Moonwalk | 精确全局导数；mixed 先 backward，pure 多次全网 JVP | 单卡 CNN 的内存、深度和运行时实验 | 用于节省内存的精确梯度对照；有严格 Jacobian 条件 |
| DeltaNet-PC，**预印本 v1** | RLS 快状态写入；latent settling 和局部参数梯度 | 约 0.20M 参数、有限容量记忆任务 | 为 MemoryRead / 事件记忆设计独立快状态原型 |

这里必须分开三个问题：在线改写记忆矩阵、用局部损失修改共享模型权重、从最终任务取得精确全局梯度。它们的信用分配路径和可证明性质不同。“no global BP”允许明确的局部导数；“forward 中更新权重”也不意味着外层训练没有 BP。

现有编辑器的契约是：显式 CE/MSE 局部导数、局部 readout 反馈、固定入射状态的一步敏感度、分列 ridge 候选、完整前向接受判断，以及相对固定参考模型的训练回放保留门。它不调用 autograd，不做跨层 BP / BPTT。本文的后续建议均应作为新实验阶段，保留这一冻结版本作对照。实现事实见 [WEIGHT_EDIT_REVIEW_ZH.md](WEIGHT_EDIT_REVIEW_ZH.md)。

## 2. DMoL：局部深度目标能借鉴，单调性有条件

**原文核验。** 每个模块接收共享特征与上一模块的预测分布；以真标签和停止梯度的上一预测组成局部反向 KL 目标。Algorithm 1 先无梯度生成教师，再重新计算共享特征，对各模块和共享特征提取器求梯度。它明确使用模块内 BP。理论在足够表达能力、逐输入精确最小化，或实际局部目标不增等条件下得到深度改进。图像实验包括 ViT-Tiny；附录补充 ViT-Small、DenseNet121。ImageNet 主表 BP / DMoL 为 63.68 / 63.74；附录 CIFAR100 的 DenseNet121 为 79.64 / 77.85，存在退化。原文未给出十亿参数 foundation 训练。[S1，pp.3–5、7、20、27]

它最适合本项目的部分是附录中的数值回归目标。用本项目的符号重新表达，对第 \(l\) 层的某个**已经有真实标签的 head**，可考虑：

\[
\mathcal L_l=\alpha\|y-\hat y_l\|^2+
(1-\alpha)\|\operatorname{sg}(\hat y_{l-1})-\hat y_l\|^2.
\]

若把输出本身当作自由变量，最优目标为 \(\alpha y+(1-\alpha)\hat y_{l-1}\)。这为局部 ridge 提供一个可解释的目标构造候选；实际 dense 块只能在自身特征列空间内近似这个目标。源论文也给出回归形式，但其参数求解用局部梯度。[S1，p.22]

**针对 HCSN 的分析。** 可以用它减少“每一层独立拟合某个局部目标、最终 readout 却不受益”的脱节，并对 next-observation 和 Value 分别记录每层误差。必须保持各 head 的单位、mask 和标准化独立；不能将缺少标签的 Planner、Router、MemoryRead 一并赋予虚构教师。

这一目标还不足以解决表示学习。当前 ridge 编辑会改变上游特征、renewal 状态与后续层输入；论文在固定教师和函数空间里的推导，不会自动覆盖这种有限容量、相互变化的参数系统。应检查实际逐层输出及最终输出，而不是把目标公式当作单调性验收。

深度方向的一致性也不能代替时间方向的 retention：上一层教师可能同样遗忘旧事实，或与已纠正事实冲突。现有固定训练回放仍需保留，教师生成、接受门和独立评价应分别记账。论文的并发吞吐图还包含 CPU Python threading 模拟及显式锁等待，其设备并行条件不能转换为本项目的 1B 实测加速。[S1，pp.24–25]

## 3. 局部自监督：最重要的是可学表征，而非更换术语

**原文核验。** CLAPP++ 用具有空间位置依赖的可学习反馈矩阵比较正负视图；DFB 使用停止梯度的顶层特征作为局部参考。实现 Algorithm 3 使用 autograd，并在层间截断梯度。精确等价于全局 SSL 梯度的主要定理要求深线性、方形正交层，以及局部反馈矩阵达到相应最优点；它不是一般非线性网络的结论。实证为 VGG 图像自监督后冻结特征的线性分类。ImageNet 的 DFB 为 44.16%，同框架 BP-CLAPP++ 为 48.52%，BP-InfoNCE 为 55.19%；因此标题中的匹配不能泛化到全部数据集。[S2，pp.3–8、20]

对本项目，这比仅给输出 head 增加数据更贴近一个关键缺口：**共享 stem 是否学到了能够被多个角色复用的表示。** 当前真实报价域只能证明局部数值表示是否改善，不能代表工具、计划、记忆、协作路由之间的迁移。可借鉴的设计是让一个真实事件的不同合法观测形成正视图，例如请求元数据与同一请求的工具结果结构；保留时间位置、因果链与字段类型，避免过早池化成单个均值。

正负样本必须来自任务定义。不同 episode 可能共享同一工具能力或同一计划子目标，不能直接视为语义相斥；有共同来源的副本也不能同时成为独立正例和测试样本。未来 outcome 可以作为有时间绑定的监督，但不能进入作决策时尚不可见的输入视图。

DFB 把顶层表示作为参照，会增加前向、缓存或教师刷新需求；如果顶层表示本身很弱，它也不能凭空给底层提供正确语义。HCSN 的 RMS、门控、输入条件 renewal 和变化特征违反上述线性正交前提。把论文的局部梯度改为 ridge，又构成新的算法。值得检验的是表示可分性、跨角色迁移和真正的任务收益，而非仅测局部梯度与 BP 的夹角。

原文的低激活内存分析还应与完整实现区分：主要训练使用 Algorithm 3，理想流式 Algorithm 1 / 2 的峰值激活估算不等于全部训练权重、优化器和缓存的实测总内存。[S2，p.9、pp.19–20]

## 4. Preconditioned DeltaNet：有真实 1B 预训练，外层仍是全局梯度训练

**原文核验。** 论文从累积 key 协方差的逆矩阵出发，对 DeltaNet 的读写更新做曲率校正；实际高效版本用有界对角预条件器，读 key 与写 key 可以不同。1B 的 PGDN / PKDA 在 SlimPajama 上训练 50B tokens，使用 8 H100、AdamW、梯度裁剪，并实现 forward / backward kernel。主表的常识平均分 GDN→PGDN 为 55.44→56.38，KDA→PKDA 为 55.43→56.64。它没有训练 1B 的普通 PDN；“340M KDA”实际是 355M。完整外层训练仍需要梯度。[S3，pp.4–8、21–22、25]

其精确最小二乘解释可以用下面的通用 RLS 形式理解。固定历史编码 \((k_i,v_i)\)，令 \(P\) 为正则化 key Gram 矩阵的逆，则：

\[
u_t=\frac{P_{t-1}k_t}{1+k_t^\top P_{t-1}k_t},\qquad
S_t=S_{t-1}+(v_t-S_{t-1}k_t)u_t^\top.
\]

这里 \(S_t\) 是序列内的快记忆状态。高效对角近似降低存储和计算成本，同时放弃完整协方差的信息；它与精确 RLS、当前 HCSN 的两状态 renewal 都不是同一个算子。[S3，pp.3–6]

**针对 HCSN 的分析。** 第一项可用启示是检查 key 的尺度和相关性。当前编辑器对选中列已经求解完整 ridge Gram 系统，不能把它描述为“尚未利用曲率”，再默认对角算法是无损升级。如果为数值效率做变量预条件，必须同时正确变换正则项与先验；否则要作为新近似算法，重新做误差和接受率比较。

第二项是让基座的动态状态与可寻址记忆分工。Erlang 两状态适合连续衰减、事件驱动更新和有界动力学；矩阵记忆适合关联检索，但状态量、schema、所有权、撤销和 checkpoint 成本都会改变。添加快记忆后，应分别测基座表征、关联检索、实际任务和跨编辑保留，不能只凭长上下文检索得分判断全 RSI 学习完成。

第三项是保留严肃的大规模参照。该论文支持“循环架构可在 1B 级进行语言预训练”，没有支持“同样规模已经能用当前无全局 BP 的局部 ridge 达到同等质量”。它的 key 归一化与预条件器范围有具体稳定条件，不能据此推导全模型或 RSI 反馈闭环稳定。

## 5. Moonwalk：解决精确导数的存储问题，不能替代信用分配

**原文核验。** Algorithm 1 先取得最终损失对输入的全局 cotangent，再用 vector-inverse-Jacobian product 向前恢复各层 cotangent 与参数梯度。mixed 模式明确先执行 backward；pure 模式通过按输入坐标重复全网 JVP 取得种子。精确恢复依赖层 Jacobian 满行秩及高效右逆；非 submersive 部分需保留额外片段。论文报告单张 RTX3090、batch128 的 CNN：2D 配置 9.5→6.6 GB，1D 配置 14→7 GB。全文没有总参数量或十亿级语言训练结果。[S4，pp.4–9、14–15]

**针对 HCSN 的分析。** 当前输入由 8 维扩张到 1024 / 2048 / 2560 维，对应 Jacobian 的秩至多为 8，不能满行秩。可从投影后开始，或保存丢失的 cotangent 分量，但这些都需要重新计入成本。24 个事件本身有 192 个输入坐标，也不能称为只做 8 次 JVP 就恢复整条序列的精确梯度。

冻结系数后，renewal 的二维状态转移有非零指数对角项，这不代表包含输入依赖、RMS、门控、残差与所有时间步的完整层 Jacobian 已经有高效稳定的右逆。sigmoid 饱和和归一化还可能造成数值条件问题。需要独立构造算子并与小模型 FP64 精确梯度核对，才能用于本架构。

因此，Moonwalk 适合列为节省激活内存的**全局梯度对照候选**。它把全局信用以另一种计算顺序传递，并未证明当前一步局部敏感度得到同样的更新；也没有训练期间记忆保留的保证。其大空间 CNN 的激活主导场景与当前短事件、小 batch 的 1B HCSN 不同，不能直接承诺 30%–50% 总显存收益。更详细的算子与实验核查见 [MOONWALK_REVIEW_ZH.md](MOONWALK_REVIEW_ZH.md)。

## 6. DeltaNet-PC：最贴近在线记忆需求，但仍是小规模预印本证据

**原文核验。** arXiv:2610.15185v1 于 2026-10-10 提交，本次按预印本处理。观察事件用 RLS 更新快记忆；查询事件固定记忆及参数，迭代优化 key/value latent，再计算局部参数梯度，每条序列更新一次慢参数。没有跨时间 BP，但存在梯度和多步 settling。MQAR 配置约 197,376 个可学习参数，固定高斯 token codebook；有限容量的合成记忆和 Omniglot-MNIST 配对任务有高召回率。未测试 foundation 预训练。其 131k 长度显存实验不表示能无误记住 131k 个独立项目。[S5，pp.3–9、18–21、28]

**针对 HCSN 的分析。** 这最适合设计 Hepta cell 的有限容量 MemoryRead / MemoryWrite 部件：把真实观察写入快状态，把有明确来源的查询目标用于学习编码与读出，避免每个记忆事实都通过慢权重编辑保存。必须继续保留外部事件 ID、编码器版本、来源修订、允许使用的时间和撤销状态。数值矩阵本身不能替代这些 owner 语义。

RLS 对过去 key 的保留以固定编码为前提。若慢编码器已经更新，旧矩阵中的向量与新查询不再处于同一表示空间；需要冻结该版本、版本化并存，或从合法回放重建。有限维度、冲突 key、噪声和持续写入也会产生干扰，不能把一个求解公式解释为无限长期记忆。

该预印本还揭示了一个很实际的成本区别：MQAR 上 PC 的每条训练流耗时 18 ms，对照 DeltaNet 为 0.42 ms；前者在该任务达到指定精确召回所需的呈现次数更少，累计时间才更短。论文使用的 batch 和 settling 次数不同，因此“样本效率较好”“单步更快”“总任务更快”应分别报告。[S5，p.30]

在本项目中，应先测有限容量、编码版本迁移、撤销后检索和真实问题答案来源，再考虑扩大慢权重。原有 MemoryV6 合成试验可以做资格验证，但必须保持 synthetic 标识；它不能补上尚未取得的真实跨角色监督。

## 7. 可执行的研究优先级与验收

下表列的是**未实施的新阶段候选**。本次文献核查没有把任何候选写入已经冻结的训练路径，也没有用论文结果替代三档模型自身结果。

| 优先级 | 候选增量 | 当前可复用部分 | 必须独立取得的验收证据 |
|---|---|---|---|
| P0 | 通用 RSI 的真实事件与监督 | owner 事件契约、mask、source manifest | 非交易工具/计划/记忆/路由的可归因轨迹；因果及时间切分；没有标签的角色保持缺失 |
| P1 | DMoL 式局部数值目标 | masked numeric heads、ridge、完整前向接受门 | 同初始化、同数据、同计算预算；逐层与最终 head 均报告；Value 与预测不能互相掩盖 |
| P1 | CLAPP++ 式表征辅助目标 | 真实未标注事件、typed encoder、共享 stem | 合法多视图定义，跨角色迁移，与 head-only / 当前局部法 / 同规模梯度对照比较 |
| P2 | DeltaNet-PC / RLS 记忆部件 | 快慢状态分离、固定编码、回放来源 | 容量、干扰、版本变化、撤销、查询延迟、总成本；合成与真实分别报告 |
| P2 | 预条件与求解器研究 | 现有完整 Gram/ridge、数值资格脚本 | 与原解及正则一致性、低精度误差、真实 GPU 成本；对角近似单列 |
| P3 | Moonwalk 精确梯度对照 | 有界状态方程与算子级小模型 | 满秩条件、种子成本、右逆稳定性、全局梯度误差及实测总显存 |

**representation、retention、credit assignment 要分开验收。** 表征要证明对未直接拟合的真实角色有用；retention 要在固定合法回放及独立未来评价上成立，不能只看相邻层教师或单条序列记忆；信用分配要证明真实终局目标能影响正确的上游特征，不能用候选被训练目标接受代替泛化收益。

当前 8 维报价、下一观察和 PAPER Value 是首个具备可追溯监督的训练域。新的论文扩大了架构候选空间，却没有把该域自动扩展为 Hepta neuron / cell 全部角色。通用性缺口最先需要的是**真实、可归因、可切分的跨角色经验**，随后才是能够利用这些经验的局部学习机制。

## 8. 来源与复核边界

本次已取得并读取四篇正式论文及一篇预印本的完整 PDF，检查了算法、主文实验和相关附录；没有复现作者训练代码。官方网页的 PDF 浏览器读取一度失败，随后经 TLS 校验从网页所链接的官方 PDF 地址完整下载并计算 SHA256。文中算法适用性判断是针对本项目的分析，不是原作者做过的 HCSN 实验。

- **[S1]** Chenhao Ye 等，*Depth-Progressive Monotonic Learning without Global Backpropagation*，ICML 2026，PMLR 306:148583–148610。[官方页](https://proceedings.mlr.press/v306/ye26q.html) · [完整 PDF](https://raw.githubusercontent.com/mlresearch/v306/main/assets/ye26q/ye26q.pdf)。共 28 页。
- **[S2]** Wu S. Zihan 等，*Can Local Learning Match Self-Supervised Backpropagation?*，ICML 2026，PMLR 306:168340–168361。[官方页](https://proceedings.mlr.press/v306/zihan26a.html) · [完整 PDF](https://raw.githubusercontent.com/mlresearch/v306/main/assets/zihan26a/zihan26a.pdf)。共 22 页。
- **[S3]** Neehal Tumma、Noel Loo、Daniela Rus，*Preconditioned DeltaNet: Curvature-aware Sequence Modeling for Linear Recurrences*，ICML 2026，PMLR 306:122566–122605。[官方页](https://proceedings.mlr.press/v306/tumma26a.html) · [完整 PDF](https://raw.githubusercontent.com/mlresearch/v306/main/assets/tumma26a/tumma26a.pdf)。共 40 页。
- **[S4]** Dmitrii Krylov、Armin Karamzade、Roy Fox，*Moonwalk: Inverse-Forward Differentiation*，AISTATS 2026，PMLR 300:2314–2322。[官方页](https://proceedings.mlr.press/v300/krylov26a.html) · [完整 PDF](https://raw.githubusercontent.com/mlresearch/v300/main/assets/krylov26a/krylov26a.pdf)。下载 PDF 含附录，共 15 页。
- **[S5]** Todd Morrill、Richard Zemel，*DeltaNet-PC: Test-Time Memory Without Backpropagation Through Time*，**arXiv 预印本 2610.15185v1**，2026-10-10。[摘要及版本页](https://arxiv.org/abs/2610.15185) · [固定 v1 PDF](https://arxiv.org/pdf/2610.15185v1)。共 32 页。

原文表格与图形未作为本报告附件复制；下载 PDF 仅留作核查证据。结构化清单记录了每个结论的算法类别和范围，便于下一阶段重查版本及归因。
