# HCSN 训练方法、权重编辑与比较基线

日期：**2026-12-22**（America/New_York）。证据范围：**只限已核实文献与数学推导**。
本节整理本轮已经读取的正式发表原始来源和作者代码，没有执行新的训练、计时或能耗实验；
论文作者的结果不计为 Hepta 的结果。仓库实现与历史实验的范围见
[REPOSITORY_REVIEW_ZH.md](REPOSITORY_REVIEW_ZH.md)。

## 1. 可以成立的训练主张

**解析自由边界算子能够简化单元内部求值与求导；它本身不能消除表征学习和跨时间信用分配。**
目前最清楚、可直接实现的无反向传播路线，是冻结解析特征或储备池，只训练线性读出，
采用带正则与锚点的最小二乘或递归最小二乘（RLS）。其精确性来自固定特征上的二次目标。
若要联合学习边界、通道参数、模态编码器和循环耦合，就必须另行解决这些参数的任务优化。

这里的 Call／Risk 指仓库构造的反射／重置特征，并非把
[He–Xiong 原文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)
直接改名为一对对称期权。原文以外生债券市场流动性影响 rollover 损益和内生违约，
其 equity 的零值／零斜率边界不提供一个同样匹配的独立 vanilla Put，也不直接定义协调性挤兑动力学。
仓库 Call 是已验证控制价值减去干预常值后的特征；Risk 则由折现首达变换构造为带源项观察量。
现有 [固定环境验证](../../tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md)
只验证了指定 Call 对应的控制目标，未同时验证 Risk 的独立最优控制目标。
将这些场称为“恢复力”或“再生力”之前，仍须定义反馈方程、符号、单位与耦合。

“权重编辑”需要区分三种工作：向已有表征写入目标、训练一个能够生成更新的编辑器，
以及从原始多模态数据预训练整个网络。下述正式编辑文献没有使这三者等价。
因此可检验的研究假设是：**自由边界特征是否提供更容易编辑、较稳定且有效的循环表征，
使受约束的低秩更新在给定质量与保留要求下更便宜。** 训练时间优势需要完整成本实测。

## 2. 已核实的权重编辑文献

以下均使用正式出版页面或作者原始代码，不把预印本作为已发表成果。

| 方法与正式来源 | 对 Hepta 有用的结构 | 不能由该文献推出的结论 |
| --- | --- | --- |
| [ROME，NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html) | 对已有关联线性映射作受约束低秩写入 | 无梯度地从零学会多模态表征 |
| [MEMIT，ICLR 2023](https://openreview.net/pdf?id=MkbcAHIYgyS) | 将成批目标写入多个既有层 | 任意非线性网络都存在精确多层逆解；目标构造无需梯度 |
| [EMMET，Findings of EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/) | 等式约束的批量记忆与保留框架 | 冲突编辑总有可行解；全部未见行为都被保留 |
| [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 将更新投影到保留键的零空间 | 保留约束满秩时仍存在非零编辑方向；全局行为完全不变 |
| [RLEdit，ICML 2025](https://proceedings.mlr.press/v267/li25an.html) | 学习考虑连续编辑后模型状态的编辑器 | 编辑器本身无需训练，或能替代基础模型预训练 |
| [StableEdit，ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | 面向长期编辑的统计归一化、白化与正则更新 | 全流程无梯度；其机制包含 value gradient 的归一化 |
| [RLSEdit，IJCAI 2026](https://ijcai.org/proceedings/2026/265) | 带锚点和初始权重惩罚的在线二次拟合与递推 | 自动解决任意非线性上游的信用分配 |
| [GLIME，EMNLP 2026](https://aclanthology.org/2026.emnlp-main.170/) | 面向泛化的编辑、回放与偏好目标 | 无梯度学习；其方法包含梯度约束 |

“闭式写入”等于“没有 backward”这一说法可直接用作者代码排除。
[ROME 的 compute_v.py](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)
与 [MEMIT 的 compute_z.py](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py)
都先建立可求导的 latent delta，用 Adam 和 `loss.backward()` 优化目标值，再形成权重写入。
本轮读取时的 Git blob 分别为
`7bd8e22c8c8c576822d2850963181884620b0c2f` 和
`9aceb7c4a4b7fde9d66965c7d234fe262abb9fdd`；上述 `main` 页面之后可能改变。
比较编辑时间必须包含目标值生成、特征提取、统计量构建、分解、写入与保留评估。

## 3. 固定特征下可精确求解的无 BP 子问题

设冻结的自由边界特征按行组成 \(H\in\mathbb R^{n\times d}\)，
给定监督目标 \(Y\in\mathbb R^{n\times p}\)，只训练读出
\(W\in\mathbb R^{d\times p}\)。给定先验权重 \(W_0\)、
锚点特征 \(A\in\mathbb R^{m\times d}\) 与锚点输出 \(B\)，取
\(\lambda>0,\mu\geq0\)：

\[
J(W)=\|HW-Y\|_F^2+\lambda\|W-W_0\|_F^2
     +\mu\|AW-B\|_F^2.
\]

定义

\[
S=H^\top H+\lambda I+\mu A^\top A,\qquad
T=H^\top Y+\lambda W_0+\mu A^\top B.
\]

因为 \(S\succeq\lambda I\succ0\)，目标严格凸，唯一解为
\(W_\star=\operatorname{solve}(S,T)\)。当 \(B=AW_0\) 时，还可写成

\[
W_\star=W_0+\operatorname{solve}\!\left(S,H^\top(Y-HW_0)\right).
\]

这是给定目标下的推导，不是对非线性全网络的闭式解。软锚点惩罚通常只减少漂移，
不会使 \(AW_\star=B\) 精确成立。数值实现使用适当的 Cholesky、QR 或 SVD 求解，
避免为一次乘法显式形成逆矩阵；特征标准化仅拟合训练集。

### 3.1 在线 RLS 与正确初始化

固定先验和锚点，先设

\[
S_0=\lambda I+\mu A^\top A,\quad
T_0=\lambda W_0+\mu A^\top B,\quad
P_0=S_0^{-1},\quad \widehat W_0=\operatorname{solve}(S_0,T_0).
\]

只有在 \(B=AW_0\) 等相容情况下，才能直接令 \(\widehat W_0=W_0\)。
对随后到达的特征块 \(X_t\in\mathbb R^{b\times d}\) 与目标 \(Y_t\)，
Woodbury 恒等式给出

\[
\begin{aligned}
G_t&=P_{t-1}X_t^\top(I_b+X_tP_{t-1}X_t^\top)^{-1},\\
\widehat W_t&=\widehat W_{t-1}
             +G_t(Y_t-X_t\widehat W_{t-1}),\\
P_t&=P_{t-1}-G_tX_tP_{t-1}.
\end{aligned}
\]

实际计算分解小块系统并求解，不直接求其逆。固定特征、固定目标、无遗忘因子的精确算术下，
递推结果与累计数据的上述批量目标相同。有限精度长序列可采用平方根形式维持数值稳定；
加入遗忘因子、截断或低秩近似后必须重新说明目标与精确性。

每个大小为 \(b\) 的稠密块，计算量为
\(O(d^2b+db^2+b^3+dbp)\)，持久状态至少为 \(O(d^2+dp)\)，
另需当前块及小系统空间。批量构建和求解约需
\(O((n+m)d^2+(n+m)dp+d^3+d^2p)\)。
在线成本不随既往块数线性增长，但仍依赖特征维度的平方；不能据此宣称大宽度基础模型训练为常数成本。

### 3.2 精确保留选定锚点

若要求保留 \(AW_0\)，令 \(U\in\mathbb R^{d\times k}\) 的列为
\(\ker A\) 的一组标准正交基，写 \(\Delta W=UZ\)。对编辑特征 \(E\)
和目标 \(Y_E\)，取 \(R=Y_E-EW_0\)，则

\[
Z_\star=\operatorname{solve}\!\left(
 (EU)^\top(EU)+\lambda I_k,(EU)^\top R\right),\qquad
W_\star=W_0+UZ_\star.
\]

它是 \(\|E\Delta W-R\|_F^2+\lambda\|\Delta W\|_F^2\)
在约束 \(A\Delta W=0\) 下的唯一解，因而精确保留选定线性锚点输出。
这不保证全部未见输入或下游非线性网络行为保持不变。
若 \(A\) 满列秩，则 \(k=0\)，唯一保留更新为零；编辑键位于被保留行空间内时，
冲突新目标不能在保持这些锚点的同时写入。该不可行情形应作为编辑实验的负对照。

### 3.3 精确性的终点

只要边界参数、通道参数或上游编码器被更新，旧样本的特征通常随之改变，
旧 \(H^\top H,H^\top Y\) 就不再是新问题的充分统计量。
必须冻结特征、重新提取并重建统计，或明确采用过时特征近似。
读出更新不改内部状态动力学；若编辑循环耦合，则还需约束收缩性、参数合法域与状态有界性。
把无约束最小二乘解再投影到合法域，一般不再是原二次目标的精确最优解。

## 4. BP 可以使用的条件与替代路线

对于由 \(F(b,\theta)=0\) 定义的边界，若局部处于同一解分支，
\(F\) 可微且边界 Jacobian 可逆，隐函数定理给出

\[
\frac{\partial b}{\partial\theta}
=-\left(\frac{\partial F}{\partial b}\right)^{-1}
  \frac{\partial F}{\partial\theta}.
\]

这支持解析或隐式 VJP，避免逐步反传内部求解迭代。
但边界连续不自动意味着整个网络全局光滑：解分支切换、退化 Jacobian、
停止区切换和 reset 仍需分别处理；临近退化处梯度可能放大。
全网络还需要跨层、跨时间链式法则和可控数值条件。单元内 value matching 与 smooth pasting
不能替代这些检查，平滑连续输出也不能单独证明网络保留了有用的脉冲事件机制。

传统 SNN 并非无法使用 BP。
[EventProp，Scientific Reports 2021](https://www.nature.com/articles/s41598-021-91786-z)
在相应连续时间 LIF 模型的非临界参数处，通过伴随跳跃条件给出精确事件梯度。
膜电位擦碰阈值、脉冲出现或消失的临界参数仍可导致不可微或梯度发散，不能将“精确”解释为全局光滑。
HCSN 的潜在收益应表述为其梯度表达、条件数或计算路径是否更合适，而不是首次使脉冲网络可训练。

| 路线与正式来源 | 适合测试的位置 | 保留的成本或限制 |
| --- | --- | --- |
| 解析／隐式 BP：上述局部推导 | 学习边界、耦合与编码器 | 仍有全局信用分配；需验证 Jacobian 和分支条件 |
| 固定特征 ridge／RLS：第 3 节推导 | 读出与快速线性记忆 | 不学习冻结表征；二次协方差存储 |
| [e-prop，Nature Communications 2020](https://www.nature.com/articles/s41467-020-17236-y) | 循环网络的在线 eligibility trace | 实用学习信号对未来／全局信用分配作近似 |
| [MeZO，NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/a627810151be4d13f907ac898ff7e948-Abstract-Conference.html) | 低维边界或 adapter 参数的省反向状态更新 | 方差与额外前向成本；文献结果属于微调 |
| [TTT layers，ICML 2025](https://proceedings.mlr.press/v267/sun25h.html) | 循环内部的可学习快速记忆 | 测试时更新没有消除外层表征训练 |

对低维参数 \(a\)，可实现两点零阶估计

\[
\widehat g=\frac{L(a+\varepsilon u)-L(a-\varepsilon u)}{2\varepsilon}u,
\quad u\sim\mathcal N(0,I),\qquad a^+=a-\eta\widehat g.
\]

在常规可积条件下，其期望对应 Gaussian 平滑目标的梯度，与原目标存在平滑差异；
单次估计也有随机方差。两次求值使用同一批数据与共同随机数，完整计入两次前向成本。
将其用于小维度边界或适配器比直接用于全部基础模型参数更值得先验证，仍不预先承诺时间收益。

## 5. 必须覆盖的网络比较对象

| 对象与正式来源 | 对 HCSN 比较的意义 |
| --- | --- |
| [CfC，Nature Machine Intelligence 2022](https://www.nature.com/articles/s42256-022-00556-7) | 已有基于液态时间常数动力学近似构造的闭式单元；不能将“用解析表达避免内部微分方程求解器”单独视为 HCSN 的新贡献，也不应把 CfC 视为任意非线性 ODE 的精确闭式解 |
| [STEP，NeurIPS 2025](https://proceedings.nips.cc/paper_files/paper/2025/hash/e9fece10c0f4ffdcf015ab676f370fbd-Abstract-Datasets_and_Benchmarks_Track.html) | 标准化 spiking-transformer 比较，关注稀疏度、位宽与内存访问；提醒能耗比较应包含量化 ANN |
| [SMM Transformer，ICML 2026](https://proceedings.mlr.press/v306/liang26i.html) | 现代多模态脉冲基线；其注意力模块 MAC／AC 能耗估计不能当作整机实测电耗 |
| [Mamba-2，ICML 2024](https://proceedings.mlr.press/v235/dao24a.html) | 结构化状态空间对偶与硬件感知算法，应比较真实训练／推理执行路径 |
| [Gated DeltaNet，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html) | 门控与定向 delta 记忆更新，是可编辑循环记忆的直接比较对象 |
| [Mamba-3，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html) | 新的离散化、复数状态与 MIMO 更新；比较范围不应只剩小型 vanilla Transformer |

这些文献支持更严格的比较设计，尚未提供 HCSN 优势的直接证据。
连续浮点边界消息不会自动继承二值稀疏事件的硬件节能性质。
每步存在闭式表达，也不意味着非线性状态相关递推具有可结合的并行 scan；
若耦合边界仍需固定点迭代，必须计入内循环。解析、连续、常数状态和 GPU 高吞吐是不同性质。
稠密注意力提供内容相关访问；HCSN 是否能以足够的状态容量支持类似检索，需要任务验证。

## 6. 架构建议与公平实验

建议先保留模态编码器、残差通路和明确的读出接口，插入自由边界时序块。
传递归一化安全裕量与通道值，或证明仅边界标量足以承载目标信息；
静态边界可以与当前状态无关，仅传边界可能丢失信息。
分别建立冻结特征＋RLS、同特征可学习＋解析／隐式 BP、合法域内低秩循环适配三个变体。
与 attention 或现代 SSM 混合是可先验证的方案；全面替换应由质量与成本证据决定。

公平比较分开回答以下问题，避免把减少可训练参数的收益归因于神经元公式：

1. **同特征、不同求解器。** 在相同平方损失、正则、训练样本与固定特征上比较 ridge、
   流式 RLS、Adam；检查累计批量解与递推解一致。该实验只回答读出求解成本。
2. **同求解器、不同特征。** 固定特征维度与 ridge 规则，比较自由边界、tanh／GELU、
   RBF／随机 Fourier／储备池特征，加入原始输入读出、单通道和双通道消融。
3. **端到端比较。** 相同划分、输入处理、参数预算和调参预算，覆盖 CfC、GRU、
   surrogate-LIF、Transformer；具备可用内核后加入 Mamba／Gated DeltaNet。
   分别报告相同更新数／样本暴露量与相同墙钟预算结果，不能要求这些预算天然同时相等。
4. **分离能力。** 用延迟信号、变长关联检索、不规则采样重建区分记忆、内容检索和连续时间建模；
   再使用固定公开划分的图像／音频／时序 encoder 任务。合成任务不能代表全模态大模型性能。
5. **编辑与保留。** 记录新目标误差、旧任务保留、未见输入迁移、边界合法性和状态稳定性；
   包括锚点满秩与冲突编辑，保留失败结果。最终比较至少使用五个种子，验证集负责选择。
6. **完整资源账。** 分列特征和目标生成、统计构建、分解、候选前向、VJP、预热／编译与评估；
   报告精度、总／可训练参数、峰值内存、吞吐和达到目标质量的时间。
   GPU 计时同步，记录硬件与精度；没有物理功率测量时，能耗只能标为估计。

已有 [Colab 三臂原实验](../../tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md)
是同一 warm start 的单 seed upper32 更新：134 个 raw 参数冻结，其中包括 90 个读出参数。
因此该 Direct 路线与本文建议的固定特征 RLS 读出不是同一算法。原实验没有显示 Direct 的质量或速度优势；
BP-search 与 Plain BP 的更新轨迹一致，后者固定使用 tau=1、没有八点候选搜索。
本轮新增归一化入口的 8 项通过记录属于 source-only 构建／逻辑资格，没有调用科学训练臂；
首次远端合并构建／训练请求的状态仍待恢复，不能由缺失产物判定成功或失败。
具体状态见 [计算观察](COMPUTE_OBSERVATION.json)；本节不把历史计时或当前资格测试重命名为新训练。
拟议的冻结特征读出路线与全量训练 Transformer 可以比较部署权衡，
但不能单靠这一比较识别自由边界公式的因果贡献。

## 7. HIA 的具体作用与边界

HIA 可以承担的工程工作是：定义通道／边界算子的状态和 reset 契约；融合裕量、指数函数和通道求值；
实现参数域检查、隐式 VJP、批量递推和稳定小矩阵求解；统一内存布局、精度和跨后端数值验证。
若这些路径确实原生实现并有效融合，才有机会降低解释器和调度开销。

语言或编译器名称本身不能证明加速。调用 Python／PyTorch 的包装不等于原生融合内核，
CPU 标量计时也不能推导 GPU 吞吐。应展示实际 lowering、数学函数、向量化、反向规则、
状态布局和数值对齐，再把所测收益归因于 HIA。
本轮仓库复核区分了 QVI／reflected 研究实现与 PEN 产品消费路径；不能把既有 PEN 接入
当作完整 HCSN 执行链已经落地的证据，具体源码依据见
[REPOSITORY_REVIEW_ZH.md](REPOSITORY_REVIEW_ZH.md)。

本节支持的后续顺序是：固定模型与算子契约，建立同特征的求解器对照，
再验证端到端表征和真实运行成本。它没有宣称编辑替代预训练，也没有宣称已经获得训练时间、
全模态质量或 HIA 硬件优势。
