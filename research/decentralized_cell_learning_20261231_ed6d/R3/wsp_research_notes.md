# Hepta 去中心化权重编辑：外部研究核验、充分统计与评估推导

日期：2026-12-31。与双仓源码审计配套的研究、推导和可复现实验。

本文没有声称读取了生产 Checkpoint、使用了 pocket4 的训练数据、完成了远端硬件基准，或证明通用 foundation model 已形成。下列实验是明确标识的合成数学实验。本文给出的公式是针对指定模型的推导；不是给未核验的 Hepta 实现补写完成声明。

## 1. 结论

Hepta 的解析 Cell 适合建立真正无需反向传播的局部在线学习：固定共同特征上的线性映射可以用递推最小二乘精确更新；不同节点可以交换可加的充分统计而不是平均任意权重。这个结果在明确条件下是一个可证明的分布式训练算法。

将它扩展成通用 foundation model，还需要共同表示、可观测上下文、覆盖新状态的经验、Cell 分化、组合信用分配，以及独立部署收益。节点增多、代码通过测试、编辑范数变小，都不自动保证这些条件。

截至本次核验，公开文献支持局部编辑、记忆更新、推理病态修复和受约束在线适配，未支持“权重编辑全面优于 BP”的结论。最新工作中，有的确实不算参数梯度，有的只在最后写入阶段使用闭式线性代数，还有的明确依赖梯度。比较时必须区分。

## 2. 一手来源与可采纳结论

下表中的证据来自作者主页、官方代码或会议出版方。研究博客、工具仓库和预印本分别标明出版状态；各项结论按对应来源的范围使用。

| 研究 | 出版状态 / 核验来源 | 与 Hepta 相关的结论与边界 |
| --- | --- | --- |
| Sparks of Weight-Space Programming | 作者研究博客，2026-11-02；2026-11-12 增补。https://rikiyat.github.io/blog/weight-space-programming/ | 将权重当程序，由通用 LLM 读写。作者明确说 WSP 是概念而不是一项通用优化算法。Qwen3.5-0.8B 的显著案例主要解除推理循环；同文 Gemma 3 270M 未确立数学能力提升。可作为故障定位和小型机制修复的依据。 |
| WeightBench | 2026-11-13 预印本。https://arxiv.org/abs/2611.18553 及 https://github.com/Aayush-Marasini/WeightBench | 42 项任务区分读、修、写、不可行编辑与无数据压缩；限定前向预算、留存运行账本。作者报告的强弱项表明应单列“不可行时拒绝编辑”能力，不能只测成功示例。 |
| Weight-Space Programming Needs a Standard Library | 2026-12-14 预印本。https://arxiv.org/abs/2612.22773 及 https://github.com/Exorust/wsp-toolkit | 静态代数原语、CLI/MCP/SDK 可以改善受限 WSP harness。最直接的工程启发是类型化、可审计、可撤销的编辑原语；这些基准不能代替 Hepta 的真实端到端验证。 |
| Edits Without Abilities | 作者社区实验报告，2026-12-02。https://huggingface.co/blog/Misraj/edits-without-abilities | 六类视觉语言任务、两台机器隔离练习和私有测试，揭示格式/终止修复与缺失感知能力的区别；应将输出长度、失败原因和真实任务成功率一起记录。 |
| ROME | NeurIPS 2022。https://papers.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html | 对定位后的事实关联执行秩一写入。官方 https://github.com/kmeng01/rome/blob/main/rome/compute_v.py 含 Adam 和 loss.backward()；“闭式权重写入”不是整个流程无 BP。 |
| EMMET | Findings of EMNLP 2024。https://aclanthology.org/2024.findings-emnlp.903/ | 在保留—写入目标下统一 ROME/MEMIT；给出批量等式约束编辑。可借鉴其约束式，而不能把有限事实编辑推广为所有能力的训练。 |
| AlphaEdit | ICLR 2025。https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html | 将写入限制在保护输入的零空间。官方 https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py 同样使用梯度优化目标向量。理论中的保护关系针对给定键矩阵；采样得到的保护矩阵不是全输入空间。 |
| CrispEdit | ICML 2026。https://proceedings.mlr.press/v306/ikram26a.html 及 https://github.com/zarifikram/CrispEdit | 以能力损失的低曲率方向约束编辑，使用 K-FAC 与矩阵免显式构造的投影。算法仍计算梯度；更适合作为能力保留的强对照，不能归为纯无 BP 方法。 |
| StableEdit | ICML 2026。https://proceedings.mlr.press/v306/ma26f.html | 分析长期归一化与 ridge 回归，涉及更新渐近正交和有界性，采用 warm-up 与 whitening。对 Hepta 的启发是持续统计和条件数管理；长期稳定不等于所有来源的净收益为正。 |
| RLSEdit | IJCAI 2026 Main Track。https://ijcai.org/proceedings/2026/265 | 将长期层级键值编辑写为带初始权重和 anchor 正则项的累计二次目标，通过 Woodbury 递推使单次成本不随历史长度增长。与固定基底 Cell 的方案很接近；仍须另查目标键值如何产生，不能仅据递推公式宣称全流程无梯度。 |
| MeZO | NeurIPS 2023。https://proceedings.neurips.cc/paper_files/paper/2023/file/a627810151be4d13f907ac898ff7e948-Paper-Conference.pdf 及 https://princeton-nlp.github.io/mezo/ | 前向差分可以省反传内存，是无需 BP 的实际对照；仍是有查询成本的优化，不是“无需学习数据/计算”。 |
| SANE | ICML 2024。https://proceedings.mlr.press/v235/schurholt24a.html | 权重表示学习能够为新模型初始化等任务提供支持；它本身是学习得到的表示，不等同于零训练的通用权重理解器。 |
| NiNo | ICLR 2025。https://proceedings.iclr.cc/paper_files/paper/2025/hash/48a4f41ff000b121eabe7b2491b24aef-Abstract-Conference.html | 通过神经元连接建模和参数预测加速 Adam；原方法保留常规优化步骤，不能当作完全替换 BP 的证据。 |
| Agent Lightning v1.0 | Microsoft Research 官方发布，2026-10-07。https://www.microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses/ | 保留真实 agent harness，通过模型代理和 rollout 控制面收集执行轨迹并训练。支持 Hepta 的 sidecar/协议适配方向；其 RL 后端和去中心化独立验证并不是同一问题。 |
| MuLoCo | ICML 2026。https://proceedings.mlr.press/v306/therien26a.html | 研究低通信训练的内部优化器和 worker 数；worker 增加的效果受更新质量与配置约束。不能用“参加人数更多”替代有效训练扩展性实验。 |
| Petals | NeurIPS 2023。https://proceedings.neurips.cc/paper_files/paper/2023/hash/28bf1419b9a1f908c15f6195f58cb865-Abstract.html | 展示跨异构、可掉线设备的模型推理/微调，说明容错和负载均衡是可实现的系统问题；未证明专家的能力能自动合成。 |
| DAgger | AISTATS 2011。https://proceedings.mlr.press/v15/ross11a.html | 学习策略会改变后续状态分布，单纯在教师已走过的轨迹上拟合存在分布漂移；部署状态上的反馈与再标注应进入实验。 |
| Weight-Space Programming as Compilation | 2026-12-29 预印本。https://arxiv.org/abs/2612.46094 | 将已知程序确定性编译为权重，支持结构化 Cell 原语与可解释编译路线。论文同时研究通过冻结 planner 反传训练视觉部分及把梯度算法编译进前向，不能把执行接口只有 forward 当作全流程无需梯度。 |
| MapWSP / Evaluating Fluency and Knowledge Transfer in LLM Weight Editing | 2026-12-29 预印本。https://arxiv.org/abs/2612.45923 | 作者报告局部文本困惑度下降，但未迁移到其他文本、数学、科学和推理，部分编辑损害准确率。Hepta 的前向局部指标须与跨任务收益分别验收。 |
| A Systematic Study into Weight-Space Programming | 2026-12-30 预印本。https://arxiv.org/abs/2612.48142 及 https://arxiv.org/html/2612.48142v1 | CIFAR-10 分类与 WikiText-103 主指标中，最佳写入程序依赖数据拟合且仍落后 BP；但 §4.3 的两个写入模型在五项 passage 检索任务上优于匹配验证困惑度的 BP checkpoint。该结果支持能力结构的差异，既不支持全面优势，也不支持所有任务都落后。 |
| Closed-Form Last Layer Optimization | 2025-10 首稿、2026-11-06 第三版预印本。https://arxiv.org/abs/2510.04606 | 将闭式最后一层与 backbone 梯度更新结合，直接说明可把解析结构用于免去部分优化，同时保留表示学习。 |

REA 的可核验项目是 https://github.com/morluto/rea ，定位为供 agent 使用的逆向分析工具接口。可借鉴“读取—定位—解释—修改—验证”的交互结构；本次没有找到足够一手证据将其命名为某个已建立的权重训练算法。

## 3. 共享特征下的精确去中心化闭式学习

### 3.1 模型和假设

固定共同特征 phi(x) in R^d，输出 y in R^m，Cell 的可编辑读出为 W phi(x)，W in R^(m x d)。节点 u 的样本权重 omega_i 非负；所有节点使用相同的：

1. 特征语义、特征次序、归一化、时钟/Reset/状态版本和输出坐标；
2. 初始权重 W0 与正定正则矩阵 Lambda；
3. 样本加权约定，明确使用样本和还是均值；
4. 已去重的增量，或明确把重复当作加权目标的一部分。

优化目标为

    J(W) = sum_u sum_i omega_i ||y_i - W phi_i||_2^2
           + tr[(W-W0) Lambda (W-W0)^T],   Lambda > 0.

各节点产生

    S_u = sum_i omega_i phi_i phi_i^T,
    T_u = sum_i omega_i y_i phi_i^T.

令

    H = Lambda + sum_u S_u,
    G = W0 Lambda + sum_u T_u.

则唯一最小解是

    W* = G H^{-1}.

**证明。** 对 W 求导得 2(WH-G)。由于 S_u 半正定、Lambda 正定，H 正定。任意非零扰动 Z 的二阶项 tr(Z H Z^T)>0，所以驻点唯一且为全局最小点。节点求和与先集中数据再求解得到同一 H、G，故两者在实数算术中精确相等。

实现中应对 H 解线性系统，不应构造显式逆矩阵。浮点加法不结合，分布式不同加和顺序产生舍入误差；验证应记录精度、条件数、归约规则与残差，而不是把数学等价误写为任意平台 bitwise 相同。

这一定理完全不需要 BP，但仅解决固定特征上的这个二次目标。非线性 encoder、改变状态定义的 Reset、参数化时钟、轨迹执行以及 NDU 长程收益，不在该定理的结论内。

### 3.2 递推更新

已有 P=H^{-1}、W=GH^{-1}；新批次列矩阵 X in R^(d x b)，Y in R^(m x b)。定义 M=I+X^T P X，则

    P_next = P - P X M^{-1} X^T P,
    W_next = W + (Y-WX) M^{-1} X^T P.

由 Woodbury 恒等式及新法方程直接得到。历史长度不再出现在每次求解的维度中，但仍需 O(d^2+md) 状态、O(d^2 b + b^3 + mdb) 量级算术；这不是常数内存相对于模型维度的算法。

数值实现可以维护 Cholesky / square-root 状态。若加入遗忘因子，目标中的历史样本权重和先验也随之改变，应重新写出目标和递推，不能把无遗忘版本的证明直接套用。删除样本的 downdate 需要对应的精确贡献和正定性检查。

### 3.3 不能平均任意节点权重

一般有

    mean_u [T_u (S_u + lambda_u I)^{-1}]
      != (sum_u T_u) (sum_u S_u + Lambda)^{-1}.

非 IID 节点各自只观测部分方向时尤其明显。应合并足够的统计，而非只合并最终矩阵。全局先验只加一次；把每个节点完整 lambda 都再次求和会改变正则强度。若节点存的是均值统计，合并前必须恢复样本数/权重和，否则相当于给不同数据量节点等权。

充分统计也不是自动的隐私保护：T_u 等矩阵包含与输出、输入相关的信息。是否可出节点，应由真实授权和数据治理决定；不能因为不上传原文就声称匿名或不可还原。

### 3.4 特征坐标一致性是必要条件

如果节点坐标为 phi_local = A_u phi_canonical，且 A_u 已知可逆，则

    S_local = A_u S_canonical A_u^T,
    T_local = T_canonical A_u^T.

合并前需要

    S_canonical = A_u^{-1} S_local A_u^{-T},
    T_canonical = T_local A_u^{-T}.

对正交旋转 R，变成 S_canonical=R^T S_local R、T_canonical=T_local R。非正交变化时，局部正则矩阵也必须变成 A_u Lambda A_u^T，才能保持同一个目标；各节点各自使用相同的 isotropic ridge 不一定等价。

同样的张量 shape、网络架构名和 HIA ABI 不证明坐标语义相同。若局部 encoder 自由演化，必须有固定 canonical feature 版本、已验证对齐映射，或者保留独立 Cell 由路由组合。不能把共享统计的名字当作共享表示的证据。

encoder、Reset、Clock 或特征维度变动后，旧 S/T 通常不再对应新特征。除非提供可验证的精确基变换，否则要在合法本地历史上重新提取，或开启新的谱系；不应混合不同版本的统计。

## 4. 保护空间与 Cell 分化

设受保护输入 A in R^(d x p)，编辑输入 K in R^(d x n)，期望残差 R=V-WK。要求 Delta A=0、Delta K=R。令 Q 的列为 null(A^T) 的正交基，X=Q^T K。所有保护可行扰动可写成 Delta=BQ^T。

于是存在精确解的充要条件是

    R = R X^dagger X.

在此条件下，最小 Frobenius 范数解为

    Delta* = R X^dagger Q^T.

**证明。** 问题化为 BX=R。可解当且仅当 R 的每一行位于 X 的行空间；行空间投影为 X^dagger X。最小范数 B 为 R X^dagger；乘以 Q^T 保持 Frobenius 范数。

这个条件不应被删除：如果编辑输入落在受保护空间里却要求改变原输出，则请求本身冲突。若受保护空间已满秩，唯一允许编辑为零。维度还未耗尽但 X 的最小非零奇异值很小时，求出的编辑也可能过大，需检查求解残差、条件数、参数域和实际执行收益。

对任何新输入 x，取 a 为其在 span(A) 上的投影，则

    ||Delta x||_2 <= ||Delta||_2 dist(x, span(A)).

因此保护是对子空间的精确保证，对偏离子空间的输入只能给出误差上界。多层编辑还必须确认上游变化没有改变被保护层的输入；逐层各自使用旧 anchor 不自动给出组合后的全网络保证。

建议分化触发条件为：精确约束不可行、有效秩耗尽、候选范数超界，或来源子群的任务需求发生不可兼容冲突。新 Cell 的引入仍需路由约束。形式上若 f_new(x)=f_old(x)+g(x)h(x)，且所有保护输入满足 g(x)=0，则那些输入上的输出严格保留；如何为未见输入判断 g，则需要新的覆盖证据。

用户数增加会带来更多可学习数据，也会增加冲突和保护约束。固定维度中不可能无限增加相互独立的精确写入约束；分化和路由是容量管理机制，不能仅靠继续向同一个矩阵打补丁。

## 5. 在线评估的可证明准入规则

### 5.1 候选、部署环境和独立样本

候选可以依赖所有先前训练数据和评估结果，但每次准入评估使用新的、与该候选选择过程隔离的 episode 批次。配对差值 D_j 应同时计入任务收益、实际推理/验证/通信成本以及失败代价。先固定有界效用定义，使 D_j in [-1,1]；若采用其他有界范围 [a,b]，使用范围长度 b-a 的版本。

同一 episode 内的 token、工具步骤、重复拷贝、同源改写通常有相关性。训练目标可以使用这些行，但它们不能未经证明就成为独立评估样本。请求去重、episode ID、来源划分和时间切分属于统计定义的一部分。

### 5.2 新鲜批次与多次候选的错误预算

对第 t 个候选，若评估有 G 个预先定义的来源子群，分配

    delta_(t,g) = 6 delta / (pi^2 t^2 G).

对每个子群的 n_(t,g) 个独立配对 episode，定义

    LCB_(t,g) = mean(D) - sqrt[2 log(1/delta_(t,g)) / n_(t,g)].

Hoeffding 不等式给出该下界超出真实均值的概率至多 delta_(t,g)。对 t 和 g 求并集，由 sum_(t>=1) 6/(pi^2 t^2)=1，所有候选的总误准入概率至多 delta。候选可按历史自适应产生，因为当前批次在条件于历史后仍独立。

这不允许反复查看当前批次后决定何时停止采样；样本数需预先确定，或改用严格的时间一致置信序列。也不允许把同一 holdout 反复用于调参后继续套单次区间。对真实部署分布发生变化的情况，这个界只指向当前评估分布，不能越过其覆盖范围。

如系统要求所有目标子群都受益，应让每一子群下界通过相应阈值，而不是仅用整体均值掩盖少数群体退化。工作奖励应依据验证后的新增效用与实际消费，不依据梯度是否为零、改了多少权重或提交了多少次。

### 5.3 测试后学习

在线 prequential 协议：先用截至 t-1 的模型对新 episode 产生预测和动作，记录结果，再把该 episode 纳入学习。这样能避免把“在当前样本上编辑到正确”当作事前泛化成功。若策略改变后所访问状态不同，还需在新策略实际会访问的状态上取得反馈；教师旧轨迹的低误差不是闭环控制的充分证据。

## 6. 已运行的合成实验

复现命令：

    OPENBLAS_NUM_THREADS=1 python wsp_federated_stat_experiment.py

产物：同目录 `wsp_federated_stat_experiment.json`。使用 NumPy；10 个固定 seed，输出全量逐 seed 数值。所有等价性和保护约束断言通过。

### 6.1 非 IID 节点与基变换

固定 8 维特征、3 维输出、4 个节点，每节点 48 条样本；各节点主要观测不同坐标，噪声标准差 0.05，global ridge lambda=8；独立 512 条测试样本。

| 检查或观测 | 结果 |
| --- | ---: |
| 充分统计合并相对集中 ridge 的最大 Frobenius 误差 | 4.5908e-15 |
| 各节点不同正交坐标、对齐后合并的最大误差 | 7.7338e-15 |
| 逐样本 RLS 相对集中 ridge 的最大误差 | 5.7541e-15 |
| 集中 ridge 测试 MSE 均值 | 0.0032849 |
| 直接平均局部权重的 MSE 均值 | 2.8146214 |
| 不对齐直接相加局部统计的 MSE 均值 | 28.2497698 |

这是故意构造的非 IID 反例，用来否定无条件平均和无条件统计合并；不是对任意联邦算法的排名，也不证明生产吞吐优势。

### 6.2 隐藏上下文冲突

两个来源对同一 x 分别要求 y=wx 和 y=-wx。等量混合且模型看不到来源时，最优共同线性读出为零。10 个 seed 的 pooled 测试 MSE 均值为 6.2850803；为路由明确提供来源符号、分别拟合后，MSE 为 0.00086756。

路由分支刻意拥有额外可观测上下文，因此这不是公平的优化器胜负比较。它验证的是表示中的信息缺失：没有可区分的上下文，增加用户或编辑次数无法恢复丢掉的条件变量。

### 6.3 保护容量

12 维输入、6 个通用新编辑方向，保护子空间秩为 0、3、6 时可精确满足全部新约束；秩为 9 或 12 时随机残差不可满足。所有情况下保护残差维持数值零。实现必须区分“成功编辑”“软折中”“请求不可行”，不能统一记录 success。

### 6.4 重复记录导致虚假有效样本

精确枚举 20 个独立零均值 Rademacher episode 差值，每个拷贝 100 次，标称 alpha=.05。采用上一节单次 Hoeffding 下界、要求 LCB>0：

| 用于置信界的样本数 | 阈值 | 零真实收益下的精确错误准入概率 |
| --- | ---: | ---: |
| 正确的 20 个独立 episode | 0.5473328 | 0.00590897 |
| 错误地把拷贝算成 2000 条独立记录 | 0.0547333 | 0.41190147 |

这个反例表明，仅修正 confidence 字段的数值范围还不够；独立评估单元、去重来源和样本量谱系也必须进入协议。

## 7. 对 Hepta/HIA 实现的具体建议

1. 在现有编辑器之上增加可加统计协议，而不是再造同一套基础线性编辑器。最小语义字段包括 canonical feature/version、output schema、先验版本、sample-weight convention、覆盖来源、样本去重 ID、统计 dtype/shape、父版本和贡献区间。
2. 将“统计合并”“无损基变换”“重新提取统计”分别设为不同操作；在公共 ABI 上要求可验证的输入语义，不能只比较 shape。
3. 同一共同基底的 Cell 可以用合并统计实现精确集中目标；没有共同坐标的 Cell 使用专门适配器和稀疏路由，不直接平均。
4. 候选图的连接收益使用可复现的删边/换路由对照估计。共激活只是候选边的发现信号，不等同于因果贡献。
5. 互联网边界适合任务/阶段级异步消息、低秩候选和统计增量；紧耦合的高频数值循环尽量在本机/近邻执行。限制每个任务激活的 Cell 数、消息量、队列和回路次数，使图增长有资源预算。
6. HIA 的潜在作用是统一表示/效果/执行预算/版本、编译数值内核、提供确定的 patch-verify-rollback 执行路径。HIA 本身不证明特征足够、路由正确或收益泛化。
7. 对比至少保留固定基底精确 ridge/RLS、现有 WSP、局部 BP/LoRA、未编辑基线和同预算随机低秩修改；同输入、同评估数据、同前向/硬件预算，计入 GPT 编辑器的成本。真实 HCSN Checkpoint 和在线 NDU 收益必须另行验证。

## 8. 不能在此次证据上关闭的事项

- 真实跨来源、跨类别的长期净收益和遗忘曲线；
- 自主 encoder 与状态表示演化后的坐标一致性；
- Cell 数量增长时的有效样本、容量、路由和网络成本联合扩展律；
- 真实授权轨迹接入及撤销后的全依赖重算；
- 独立运营商上真实消费与重复工作不重复奖励的闭环；
- 任何“全面替代 BP”“自动综合所有模型长处”或“已形成新 foundation model”的全局结论。

这些是需要新证据的研究目标，不应通过调低 admission 阈值、把同源记录当独立样本、把 toy 结果当真机收益或把现有测试 pass 数累加来关闭。
