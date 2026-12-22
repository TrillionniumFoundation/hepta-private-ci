# HCSN 权重编辑与 reset 学习：当前证据后的研究审查

研究日期：2026-12-04，美东时间。本文为本轮独立文献核验、数学审查和实验设计意见。本文没有运行大型模型训练，也没有把仓库既有结果重新计为本轮实验。

## 1. 现在真正需要解决的问题

HCSN 已有原 He–Xiong 价格、首次到壁、复位、混合系统梯度和多种直接学习的实现。继续证明冻结特征岭回归有闭式解，或重新实现固定曲率的多项分类 MM，不能推进当前科学瓶颈。

本轮通过 GitHub 重新读取的关键证据如下。

| 固定证据 | 结论及其研究含义 |
|---|---|
| [PR #7996](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7996)，head `3923bd6925ffe74e63c16544f7bc9811ef031919` | 原 PenDigits 读出 82.3328%，岭 85.3345%，同目标 MSE L-BFGS 85.3631%，CE L-BFGS 92.8245%，LDA 86.1063%。不同损失的直接求解不能用求解速度代替同质量比较。既有完整实数输出保持的秩阻塞已有证明。 |
| [PR #7378](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7378)，head `0aaf0136d4f126474a3b3bdf5f3320ebdb909179` | 现有嵌入导出的 16 个编辑方向仅覆盖真实任务梯度能量的 .144%/.319%/.390%；完整头 BP 在原内部门上通过 2/3，直接编辑 0/3。改变线性求解器不能修复任务方向缺失。 |
| [PR #7959](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7959)，head `5445e80d0e35313f8243a807fa433a8b060b81d1` | 54 个同信息、同 CE 的固定语言头条件已比较 MM、Adam、L-BFGS。MM 对强 L-BFGS 的质量与测量阶段速度联合门为 0/6；五个达到质量的 MM 运行均比配对 Adam 慢。 |
| [PR #8002](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8002)，head `dc925c2fc94c3e865401669b845108022579c126` | 207 个 CE 候选按统一规则继续求解；主要选择保持原 lambda。优化更充分后更改了预测，但总正确数未上升。不同统计目标、表征和正则化必须分别讨论。 |
| [PR #8006](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8006)，head `6a7633a0a1311ad04a46933959a1d4d9d26097ff` | 十二个预定原生 CE 读出的固定特征目标距全局最优的上界小于 2.714e-10，具有独立区间复核。它排除了这些头在同一目标上尚有大量优化空间的解释；并未证明最优测试准确率或最优编码器。 |

这些证据要求下一步改变或识别真正承载任务信息的状态、动态律、观测和可编辑方向。金融解析前向并不会使任意终端任务标签自动转化为每个隐藏神经元的可达目标。

## 2. 最新正式文献核验

所有条目均从出版机构、会议论文集或作者机构原文核验。以下摘要只说明与当前研究直接有关的事项，不能被当作跨任务性能保证。

| 方法及正式出处 | 与 HCSN 的关系 |
|---|---|
| [ROME，NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html)；[MEMIT，ICLR 2023 作者页](https://memit.baulab.info/) | 修改已经预训练的事实关联。局部矩阵写入有解析结构，预训练表征、定位和目标构造仍是前提。 |
| [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)；[BetaEdit，IJCAI 2026](https://ijcai.org/proceedings/2026/508) | 保护既有表示、长期连续编辑。BetaEdit 明确研究近似零空间的知识泄漏。有限保护样本与近似投影不能推出所有输入和有限精度执行的完全保持。 |
| [DiKE，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/835ced593e668e39f19c9ad2f4ee5683-Abstract-Conference.html) | 对同主体的不同关系作表示分解，得到秩一写入。它针对已经具有事实表示的 LLM，未给出从零编码器训练的闭式求解。 |
| [LocFT-BF，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html) | 修正逐样本训练至收敛的弱微调协议；mini-batch、跨样本迭代和位置选择是强对照应具备的要素。 |
| [StableEdit，ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | 研究长期归一化、岭回归和更新稳定性，强调长期知识保持。稳定性研究不等于无预训练地学习全部隐藏特征。 |
| [CrispEdit，ICML 2026](https://proceedings.mlr.press/v306/ikram26a.html) | 用能力损失的低曲率方向约束编辑，并采用 K-FAC 和结构化投影降低计算量。其二阶信息和缓存成本仍应计入。 |
| [MobiEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2b35d186908df6fa14a51ba1cae9dc4e-Abstract-Conference.html) | 量化前向梯度估计可利用移动 NPU；属于不经反向模式的梯度估计。设备适配收益不能等同于无梯度训练或 GPU 上普遍更快。 |
| [Forward Projection，Nature Communications 2026](https://www.nature.com/articles/s41467-026-69161-1) | 用输入和标签的随机非线性投影产生局部目标，再逐层解回归。它是真正相关的从零局部训练对照；任务目标与局部目标的一致性仍需验证。 |
| [Train Like a (Var)Pro，SIAM Journal on Mathematics of Data Science 2021](https://epubs.siam.org/doi/10.1137/20M1359511) | 已把变量消元推广到含 CE 的神经网络训练。HCSN 可以利用这个思想，但不能把消元本身当新算法。 |

对网络优势的对照还应包括 [Mamba-3，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html)、[Gated DeltaNet，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html) 和 [TTT，ICML 2025](https://proceedings.mlr.press/v267/sun25h.html)。它们已研究固定状态、定向记忆更新和有效硬件实现。TTT 的测试时隐藏模型更新不消除外层预训练。

硬阈值 SNN 也已有 [EventProp](https://www.nature.com/articles/s41598-021-91786-z) 的事件梯度；2026 年的 [PIT](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0ac46bb0a72a7afe311d9b48b5088df8-Abstract-Conference.html) 研究增强脉冲表示，[无损 SNN 训练压缩](https://proceedings.iclr.cc/paper_files/paper/2026/hash/6d44b1617ca7001a5ba7ea4f28039d41-Abstract-Conference.html) 研究 BPTT 内存。可微性、连续值和线性序列成本分别都不是 HCSN 独有性质。

## 3. 方向缺失的定量解释

设当前任务梯度为 g，允许的参数更新属于正交列矩阵 Q 张成的空间，且范数不超过 rho。一阶近似下，完整参数空间与限制空间的最优变化分别为

\[
\min_{\|d\|\le\rho}g^Td=-\rho\|g\|,
\qquad
\min_{d\in\operatorname{im}Q,\|d\|\le\rho}g^Td
=-\rho\|Q^Tg\|.
\]

令 eta=||Q^Tg||²/||g||²，则相同更新范数下，限制空间的最优一阶改善比例为 sqrt(eta)。PR #7378 的三个数对应约 3.795%、5.648%、6.245%。这是已有诊断量的解析含义，不是新增训练结果。有限步长还受二阶项影响，不能把该比例当作最终准确率界。

因此需先测定新方向是否包含任务相关变化，再比较解析求解与优化器成本。若方向由真实梯度的 SVD 生成，应把生成梯度的计算诚实计入，不能把这种方法称为完全无梯度。若采用前向有限差分或切向传播，需要计入所有方向探测次数以及估计误差。

## 4. 消去已近最优的头之后，隐藏学习仍存在

定义特征 phi_theta(x)，读出 logits z_i=W phi_theta(x_i)+b，及

\[
F(W,b;\theta)=\frac1n\sum_i\operatorname{CE}(z_i,y_i)
+\frac\lambda2\|W-W_0\|_F^2,
\qquad J(\theta)=\min_{W,b}F(W,b;\theta).
\]

这里 lambda>0，W0 固定且不随 theta 变化。在有限最优读出存在、概率和特征可微、适当固定 softmax 的平移自由度且满足通常包络条件时，

\[
\nabla_\theta J
=\frac1n\sum_i D_\theta\phi_i^T
 W_*^T(p_i^*-y_i).
\]

不需要对最优读出参数本身的 theta 依赖反传，但仍需隐藏状态对参数的导数，或对同一外层目标的有效无导数搜索。价格算子有解析导数可以减少局部数值开销；它不消除跨时间与跨层的信用分配。

还可将现有目标差界转化为适当的梯度误差控制。取精确最优读出 (W*,b*) 和近似读出 (What,bhat)，令 eps=Fhat−F*。由于最优处的一阶条件，

\[
\varepsilon=\frac1n\sum_iD_{\rm KL}(p_i^*\Vert\hat p_i)
+\frac\lambda2\|\hat W-W_*\|_F^2.
\]

这条恒等式允许不惩罚 bias；不能据此声称 bias 参数本身受 lambda 强凸控制。由 Pinsker 不等式及 ||p−y||₂≤sqrt(2)，未乘样本平均因子的特征梯度差满足

\[
\left(\frac1n\sum_i
\|\hat W^T(\hat p_i-y_i)-W_*^T(p_i^*-y_i)\|^2\right)^{1/2}
\le 2\sqrt{\varepsilon/\lambda}
+\|W_*\|_2\sqrt{2\varepsilon}.
\]

若各样本特征 Jacobian 算子范数均不超过 M，则外层平均梯度误差不超过右侧乘 M。未知的 ||W*||₂ 可以用 ||What||₂+sqrt(2eps/lambda) 替代，得到可计算的读出部分上界。接近擦边触发或错误相位坐标时 M 可以很大，故小头目标差并不自动给出全网络稳定性。上述是推导，不是已测定真实 HCSN 的 M。

## 5. 本轮 reset-law 学习的科学定位

建议把当前待验证模块准确称为：在已知首次到壁核与固定复位支撑点下，从事件时间及行政删失学习潜在复位混合律。它直接改变动力学，适合对接既有 reset 失配诊断。

该模块不应把以下成熟结构宣称为全新发现：固定核混合分布的凸最大似然、EM 对混合权重的闭式 M 步、首次到壁似然、更新过程的区间分解。相关正式来源包括：

- [Koenker and Mizera (2014), JASA, Convex Optimization, Shape Constraints, Compound Decisions, and Empirical Bayes Rules](https://doi.org/10.1080/01621459.2013.869224)：混合分布的凸优化及其相对 EM 的计算价值。
- [Dong et al. (2011), Neural Computation, Parameter estimation of history-dependent leaky integrate-and-fire neurons using maximum-likelihood methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC3513351/)：首达似然、复位和历史依赖；扩展状态后凸性不再自动成立。
- [Liu et al. (2026), Statistics and Computing, Efficient inference in first passage time models](https://doi.org/10.1007/s11222-026-10854-4)：更一般时变首达模型的高效似然数值方法。

HCSN 的可能研究增量在于：识别当前金融边界网络真实错误的复位律，说明何种观测足以修复，给出稳定的训练与保留条件，并在原完整动态执行器上验证改善。

### 5.1 正确的似然与凸性范围

设固定支撑点 r_j>0，已知漂移 mu 和噪声 sigma>0。每次已观测触发后独立按 w_j 抽取复位状态。对起始距离 r 的常系数过程 X_t=r+mu t+sigma B_t，首达密度为

\[
f_r(t)=\frac r{\sigma\sqrt{2\pi t^3}}
\exp\{-\frac{(r+\mu t)^2}{2\sigma^2t}\}.
\]

事件记录的 kernel 行为 f_{r_j}(t_i)，行政右删失记录为 S_{r_j}(c_i)。删失机制与潜在事件时间条件独立，且 censor times 是已知设计量。令这些已知 kernel 组成 A，则

\[
\ell(w)=-\frac1n\sum_i\log(A_iw),\quad
w\ge0,\quad 1^Tw=1.
\]

其 Hessian 为 Aᵀdiag((Aw)⁻²)A/n，故凸。在 simplex 切空间上没有 A 的非零零向量时严格凸。若存在 d≠0、1ᵀd=0、Ad=0，则可行范围内所有 w+td 产生同一个样本似然，不能要求算法恢复唯一混合权重。

完整、可观察的 spike 时间可以拆成各 renewal interval 的这类项，并保留最后一个删失区间。若只看任意中间时刻后的终态、漏掉中间 spikes、隐藏复位次数或使用依赖 w 的条件分布，则 likelihood 往往包含 renewal sums、乘积或参数相关分母。此时上述凸性不能照搬。

### 5.2 共同最优性门

对 s_j(w)=mean_i A_ij/(A_iw)，有 wᵀs=1。凸性给出

\[
0\le\ell(w)-\ell(w_*)\le\max_j s_j(w)-1.
\]

可用这个相同的 simplex 一阶最优性差值比较 Newton、EM、Adam 和 L-BFGS。浮点计算所得数值仍须计入舍入误差；未使用外向区间时，应称数值最优性诊断，不称严格浮点执行证明。

EM 更新为 w_j←w_j s_j(w)，保留 simplex；从零权重开始会永久失去相应分量，应统一从严格正初始化开始。解析 Newton 使用真正梯度与 Hessian，因此是无需神经网络反向图的解析优化。EM 每一步对权重有闭式更新，但最终混合 MLE 一般没有单步闭式表达。

### 5.3 可识别性与必要反例

固定 mu、sigma 和不同的正 r_j 时，密度可写成共同 t 因子乘

\[
r_j\exp(-\mu r_j/\sigma^2)
\exp[-r_j^2/(2\sigma^2t)].
\]

不同指数在任一非空时间区间上线性独立。因此连续事件时间的总体模型可以识别混合权重。有限样本与短 censor clock 可使信息极小；重复或相近支撑点分别产生精确或近似不可识别。

若只保留单个固定截止钟前是否命中的 0/1 标记，则只观测一个概率 F_w(c)=sum_j w_jF_j(c)。J≥3 时不能一般识别 J−1 维的权重。这应作为设计中的信息负对照，而非优化失败。更多互异 censor clocks 至多增加相应的独立概率方向，必须检查实际秩与条件数。

潜在 reset 分量的生成标签必须从训练输入中移除；否则权重的完全数据 MLE 就是分量频率，实验没有检验隐藏复位律反演。

### 5.4 与旧行为保持的兼容性

若旧任务通过一个预先固定、列归一化的观测核 B 产生概率，|B(w−w0)|≤epsilon 是凸线性约束；D_KL(p_old||Bw)≤epsilon 也是凸约束。可以把它们加入同一 reset-law 学习问题。若要求 epsilon=0 且 B 在 simplex 切空间上满秩，就只剩 w=w0，正确结果是零更新。

样本外旧行为并不因有限 B 得到普遍保持；需在独立旧任务和真正完整复位转移上回放。尤其不能用错误但拟合良好的单间隔 kernel 来证明原 full transition 已修复。

## 6. 实验标准与诚实的成本归属

1. 固定已知漂移、噪声、reset support、refractory、censor design、损失、初始化和停止阈值。所有方法得到相同观测，真实潜在分量和真实混合权重仅供生成和评分。
2. 同时报告目标差、simplex 最优性差、held-out 事件/删失 NLL、时间分布误差和权重误差。近不可识别情形下，权重距离不是唯一合理质量指标。
3. 加入重复/近重合支撑、单钟二元标记、极短时钟、零真权重、漂移/噪声失配、漏检 spike 等预先固定条件。失败保留原值。
4. softmax 权重参数化不能在有限 logits 精确到达 simplex 边界。边界真值条件下加入直接 simplex 的标准约束优化器，区分参数化、优化器与解析核的贡献。
5. 分开计时 kernel 构造、设备转移、拟合、模型序列化、独立完整动态回放和首次使用。已缓存 A 的速度只能称 solver 阶段速度。小维 CPU 头与大型 GPU 并行模型不能通过省略启动成本直接比较。
6. 采用固定重复次数和交错随机方法次序，硬件同步后计时。预热共享或分别计入应预先声明。未达质量的运行按删失/失败报告，不用最快一次代替分布。
7. 学到 w 后，用同一参数在原完整 reset 执行器评估 transition NLL/TV 与旧任务。仅合成单间隔拟合通过不能关闭完整 HCSN 机制修复门。

## 7. 最终判断

权重编辑可以替代特定可识别模块中的反向模式优化；现有仓库已给出受限正例和负例。它不能仅凭价格算子解析，就保证从原始多模态输入与最终标签一步求得全部隐藏权重。当前最有价值的推进是把正确的观测信息、可编辑动态模块和独立实际执行闭环接起来，并让同质量的总成本决定是否采用。
