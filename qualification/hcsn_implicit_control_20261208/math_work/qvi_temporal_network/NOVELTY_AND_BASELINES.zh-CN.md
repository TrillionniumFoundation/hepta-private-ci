# 新颖性边界与必要基线：解析 QVI、双通道与边界通信网络

核查日期：2026-12-08。本文仅以原始论文、出版社论文页和作者/作者机构保存的原文为依据；不重复此前 WSP 最新文献审计。这里区分“已有方法”“本次仓内新增的证明与实现”和“尚待学术优先权核查的贡献候选”。定向检索没有发现完全同名方案，不构成全球首创证据。

## 1. 结论与可使用的研究表述

目前最准确的表述是：**我们实现并验证了一种由解析 reset-QVI 局部价值驱动、保留每个单元 active/age 概率 law、通过连续边界跨单元通信的可训练原型；另外构造了有明确 source 语义的 smooth-risk 通道及带可行性证书的条件权重编译。**

不宜把以下事实写成首创：Brownian reset/impulse control、value matching 和 smooth fit、Lambert-W 阈值表达、带 refractory delay 的 renewal、population density 神经动力学、学习或自适应阈值、通过连续统计量训练 SNN、固定点隐式微分、已知状态下线性辨识权重。

更值得进一步检验的贡献候选，是这组**精确定义的组合**：同一个 generator/reset 合同中的 C/R 双通道；风险 source 的合法逆设计及共享 QVI/敏感度；实际演化的 active/age law 与边界通信的连接；控制域、概率正性、数值梯度和条件编译的共同验收。它们在本次工作中有明确代码、推导或实验，但不应仅凭本次检索宣布学术首创。

## 2. 构件逐项对照

| 当前构件 | 已核查的原始先例 | 本次可主张的范围与差异 |
|---|---|---|
| 金融 free boundary / equity smooth fit 启发 | He–Xiong 2012 [1] | 继承建模思路。当前 arithmetic Brownian、固定 reset、refractory 合同并非把原金融方程逐项保留；R 也不是原 JF put 或违约概率。 |
| 一维 diffusion、固定 reset、解析阈值控制 | Christensen–Salminen 2017 [2]；De Bruyne–Mori 2023 [5] | 当前 qx running reward、正 cost、固定 a、正 delay 的具体闭式和分支，是仓内新增的可验证 benchmark。最优阈值/解析 reset 控制作为方法早已有之。 |
| Lambert-W 闭式 | [2] 原文第 4.2 节已有 Lambert-W 表达例子 | 该文的具体例子为 power reward，与本合同不同；但“首次用 Lambert W 解 reset/free-boundary”不能成立。我们的分支选择、稳定求值、反向 cost 编译应作为具体结果描述。 |
| 正 refractory delay、renewal | Evans–Majumdar 2019 [4]；带 implementation delay 的 impulse control 见 [3] | [4] 主要采用随机 resetting 与随机 refractory；[3] 的执行延迟中过程如何演化也不同。它们不是本合同所有细节的同一模型，却足以排除“引入 delay/renewal 本身首创”。 |
| C1 risk source 逆设计、共享最优边界 | policy-preserving shaping [6]、inverse optimal stopping [7] 提供既有方法背景 | 本次特定 R 和共享 QVI 是明确证明的构造；应强调 source 依赖预先选择的 base b，不能将它称为任意任务 reward 自动产生的风险价值。 |
| 幂形状 `1-(1-h)^p`，含二次 `2h-h²` | Wang 1996 §5.2 的 dual-power distortion [18] 与之完全同式 | 形状本身有明确先例；本次新增是把它接到指定 generator/reset 的 source、归一、共享 QVI 和参数梯度验收，而非发明该函数。 |
| active density、阈值通量、reset、age/refractory 状态 | Brunel 2000 [8]、Gerstner 2000 [9] | population/renewal 描述已有成熟先例。本次增加的是与具体解析双通道、可训练 boundary scheduler、正性离散和独立 oracle 的连接。 |
| 可学习或动态阈值 | LTMD，NeurIPS 2022 [10] | 学阈值不是新概念。当前 b 同时具有局部最优 cost 合同解释，并成为跨单元传递量，是需要单独消融验证的具体设计。 |
| 普通梯度训练统计神经算子 | Qi 等 2025 的 moment neural network [12] | 对方使用矩闭包和均值/协方差等统计映射进行 BP，能将训练权重映回 SNN。当前保留各单元完整 active/age 边缘 law，不采用该矩闭包，但不能宣称连续统计神经算子可 BP 是首创。 |
| 避免普通时间积分的解析神经算子 | CfC，Nature Machine Intelligence 2022 [13] | CfC 从神经动力学闭式近似构造网络。本模型目前只是局部价格字段闭式，完整 population law 仍需数值推进，因此不能继承 CfC 的训练加速结论。 |
| option 与 neuron basis 的关系 | Lokeshwar 等 2019 预印本／2022 期刊 RLNN [14] | 已有将 ReLU 单元解释为期权 payoff，并解析评估相关条件期望的网络定价方法。它不是本次 C1 双 QVI 神经动力学，但“期权与神经元算子建立联系”不能作为宽泛首创。 |
| 隐式 BP / 不用 surrogate 的梯度 | DEQ 2019 [17]；EventProp 2021 [11] | 固定点隐式导数和 hard-threshold SNN 的事件梯度均已有先例。当前可验收点是自身离散法的精确 AD、连续价格字段和正性控制域。 |
| 给定内部 target 的权重辨识 | full-FORCE 2018 [15]、SINDy 2016 [16] | 目标驱动的 recurrent 权重拟合和对已知非线性 features 的线性系数辨识已有先例。本次的精确等式、最小变更、全域 contraction 验收与自主重演，是具体 compiler 的可验证增量。 |

## 3. 为什么 Brownian 闭式应定位为具体 benchmark

无 delay 时，可用未控制过程的 resolvent

\[
F(x)=\frac{q}{r}x+\frac{q\mu}{r^2},\qquad (r-\mathcal L)F=qx
\]

把 running reward 扣除为基准值。每次从 x 重置到 a 的剩余 impulse reward 是

\[
F(a)-F(x)-c=\frac qr(a-x)-c.
\]

经反射和平移，就是固定基点 reset 的线性 impulse-reward 控制问题。这是我们对合同的直接代数归约；[2] 已明确说明 running reward 可借助 resolvent 转成 impulse reward。因此不能因为当前从 qx running reward 出发就认定它开辟了全新控制理论。

正 delay 的本合同有清楚的额外约定：等待时不赚 running reward；每次结束后从固定 a 恢复；若 a 已在停止区则下一次事件仍经过完整正 delay。具体闭式、release-into-stop 分支和 cost↔boundary 反编译值得保留，但本次没有证据证明这整套特例在更早的 impulse-control、maintenance/harvesting、refraction-time optimal stopping 文献中从未出现。

## 4. smooth-risk 的准确贡献范围

当前构造为

\[
H=e^{-\kappa(x-b)_+},\quad
\psi=2H-H^2,\quad
R=\frac{\psi}{1-\delta\psi(a)},\quad
g_R=\frac{(r+\sigma^2\kappa^2)H^2}{1-\delta\psi(a)}.
\]

它是固定阈值 policy 下的**折现事件计数加非负 running risk reward**，而非 first-hit transform。真实 renewal 的系数仍为 `delta H(a)`。未归一 source 会破坏希望得到的 smooth fit；现有独立 Green/FPT oracle 和负对照已经检验这一点。

共享 QVI 中

\[
W_\lambda=U-\lambda R,
\quad f_\lambda=qx-\lambda g_R,
\quad c_\lambda=c+\lambda,
\quad\lambda\ge0.
\]

保持同一最优 b，且固定 base 合同与 source 时
`partial_lambda W*=-R`。这改变 event cost 和 running penalty 两者，不能替换成单独原始 cost 的导数。

从 reward-shaping 角度，它可以理解为一个 **potential 变换加额外非负的偏离策略惩罚**。在 continuation 内，增加 `lambda(L-r)R`；若提前在 x>b 干预，相比纯 potential 变换额外扣去 `lambda[R(b)-R(x)]`；若在停止区继续等待，则额外扣去 `lambda A sigma^2 kappa^2`。这些惩罚在已声明的最优 threshold policy 上消失。这是本次从公式得到的解释，不能把 [6] 的离散 MDP 定理不加验证地移植成全部连续 impulse 问题的证明。

二次形状本身也不应承担过宽的新颖性主张。由 generator 链式法则可见，对于递增凹 f，若 `f(0)=0,f(1)=1,f'(1)=0`，则

\[
(r-\mathcal L)f(H)
=r[f(H)-Hf'(H)]-\tfrac12\sigma^2\kappa^2H^2f''(H)\ge0.
\]

因此二次 ψ 属于更一般的 source 逆设计思路。`../smooth_risk_family/README.zh-CN.md` 已给出条件、共享 QVI 和导数证明，并以 p=2、2.5、3、5 完成独立 FPT/Green 积分验收。形状 `1-(1-h)^p` 本身精确对应 Wang 1996 §5.2 的 dual-power distortion [18]，已有明确原始先例，不能作为函数首创。可验证增量是这里声明的 source/reset 契约与组合；当前已上传时序网络仍是 p=2 版本。还须保留 p=2 处 source 关于形状参数的边界跳变，不能把值 C1 外推为 source 全域 C1。

**研究贡献候选应落在：**这个受约束族如何提供有明确概率/控制含义的平滑局部算子，能否在保持合法 law、控制域和计算预算的情况下带来稳定且可重复的学习收益。仅把某个光滑函数称为“put”不能支持贡献。

## 5. boundary-only 和条件编译的实际范围

当前“full law”指每个单元的完整 active/age **边缘**分布，不是全部单元的联合概率分布。MNN [12] 显式处理成对相关统计量，因此不能把两者的状态描述简单排序为谁更“完整”。当前结构的明确差异，是跨单元只传 b、局部保留自己的概率 law 和 C/R 观测。切边检查能证明代码遵守该拓扑，不能证明 b 是任意输入历史的充分统计量，也不证明这种瓶颈适合所有模态。

条件编译利用已知内部 targets，把例如

\[
u=U\tanh((d+w_C\langle C(u)\rangle+w_R\langle R(u)\rangle)/U)
\]

改写成 target 处的线性等式。全域 contraction 和验收/回滚给它比单纯最小二乘更强的可执行合同；但仍需目标控制、对应 law 和价格字段。full-FORCE [15] 已说明内部 target 对 recurrent 学习的重要性；SINDy [16] 已利用已知非线性 features 做系数辨识。因此不能把这种条件编译说成已解决从原始多模态标签到全部隐藏权重的 credit assignment。

同样，普通 BP 可用不等于比现代 SNN 有独占优势：EventProp [11] 已能在适当事件拓扑/正则条件下计算 hard-threshold SNN 梯度。我们的明确优势候选是**该有限离散的平滑计算图**，代价是推进完整概率状态以及数值误差。

## 6. 最少但能回答问题的基线

| 要检验的主张 | 必要对照 | 需要一起报告的成本与限制 |
|---|---|---|
| 动态解析 C/R 对任务有用 | 当前 qvi / frozen / memory 三 arm；同数据、相同 seeds、训练预算及选择规则 | frozen 保留同 law，更能隔离字段价值；memory 有更少动态状态，不能仅凭相同参数量宣称同算力。 |
| source-designed R 比普通 smooth activation 更有用 | 同 law、同 boundary-only 拓扑，把 R 换成受相同范围/导数约束的简单单调函数；再考虑 p-family | 不得同时增加宽度、训练时长或内部状态后归因于“金融语义”。p-family 若增加 shape 参数，要单独披露。 |
| 新结构优于连续时间统计模型 | CfC [13]；与目标匹配的 MNN [12] 或相应统计 SNN | 匹配实际序列任务和资源；MNN 的 covariance 语义不同，不能只改一个 activation 名称即算复现。 |
| 比传统 SNN 易训练或更快 | 可学习阈值 SNN [10]；需要时 EventProp [11]；具有相近状态/参数预算的 GRU/MLP | 同 accuracy gate 的 wall time、样本数、显存、前反向成本；没有事件稀疏计算就不继承 SNN 的能耗收益。 |
| 解析编译替代迭代优化有价值 | 当前同 target、同解析 rewrite 的优化器；需要更强任务时 target-driven RLS/full-FORCE | target 获取、价格构造、编译、合法性核验、自主重演成本都计入；未知 target 的搜索成本不能消失。 |

当前 8 单元原型虽然仅有 166 个 trainable 参数，但每个单元还保留 40 个 active cell 和 8 个 age cell；共有 384 个概率状态，加 8 个边界状态，另有 escape ledger 与 readout 累积量。memory arm 的两种记忆共 16 个状态，加 8 个边界。这个差别应和参数量一起报告。它不否定原型的价值，但会影响“更高效”的解释。

尚未进行的外部基线不应写成完成结果；新颖性核查也不替代严格任务比较。本文件不给任何基线虚构成绩。

## 7. 原始来源与检索定位

以下来源支持的是上面标明的具体构件，不被用来证明“别人没有做过完整组合”。

1. **He, Z.; Xiong, W. (2012).** *Rollover Risk and Credit Risk*. Journal of Finance 67(2), 391–430. [作者原文](https://www.princeton.edu/~wxiong/papers/rollover.pdf)；[期刊 DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。原金融模型是建模启发与需要正确区分的对象。
2. **Christensen, S.; Salminen, P. (2017).** *Impulse control and expected suprema*. Advances in Applied Probability. [出版社](https://www.cambridge.org/core/journals/advances-in-applied-probability/article/abs/impulse-control-and-expected-suprema/E0590BFAB2E8DCEFC32EF400353F512C)；[作者预印本全文](https://arxiv.org/pdf/1503.01253)。原文第 2–3 页讨论固定 reset 和 running reward 的 resolvent 归约；第 4.2 节包含 Lambert-W 例子。预印本号始于 2015，期刊发表于 2017；不把网页抓取/排版日期当发表日期。
3. **Bayraktar, E.; Egami, M. (2007).** *The Effects of Implementation Delay on Decision-Making Under Uncertainty*. Stochastic Processes and their Applications 117(3), 333–358. [作者原文](https://www.econ.kyoto-u.ac.jp/~egami/delay.pdf)；[出版社](https://www.sciencedirect.com/science/article/pii/S0304414906001177)。执行延迟的既有控制框架，非本模型 quiescent age phase 的直接同一合同。
4. **Evans, M. R.; Majumdar, S. N. (2019).** *Effects of refractory period on stochastic resetting*. Journal of Physics A 52, 01LT01. [作者预印本](https://arxiv.org/abs/1809.01551)；[DOI](https://doi.org/10.1088/1751-8121/aaf080)。预印本 2018，期刊卷年 2019。
5. **De Bruyne, B.; Mori, F. (2023).** *Resetting in stochastic optimal control*. Physical Review Research 5, 013122. [出版社](https://journals.aps.org/prresearch/abstract/10.1103/PhysRevResearch.5.013122)；[全文](https://arxiv.org/pdf/2112.11416)。reset 的优化控制/自由边界思想已有明确先例。
6. **Ng, A. Y.; Harada, D.; Russell, S. (1999).** *Policy invariance under reward transformations: Theory and application to reward shaping*. ICML. [作者论文列表](https://www.robotics.stanford.edu/~ang/papers.html)；[原始论文](https://people.eecs.berkeley.edu/~pabbeel/cs287-fa09/readings/NgHaradaRussell-shaping-ICML1999.pdf)。potential-based policy invariance；本文的连续 impulse 分解另行推导。
7. **Klimmek, M. (2014).** *Parameter dependent optimal thresholds, indifference levels and inverse optimal stopping problems*. Journal of Applied Probability 51, 492–511. [DOI](https://doi.org/10.1239/jap/1402578639)。含 running reward 的 inverse optimal stopping 背景，不声称其具体定理就是我们的 reset-source 构造。
8. **Brunel, N. (2000).** *Dynamics of Sparsely Connected Networks of Excitatory and Inhibitory Spiking Neurons*. Journal of Computational Neuroscience 8, 183–208. [作者原文](https://webhome.phy.duke.edu/~nb170/pdfs/brunel00JCNS.pdf)。扩散/population 神经动力学的原始研究。
9. **Gerstner, W. (2000).** *Population Dynamics of Spiking Neurons: Fast Transients, Asynchronous States, and Locking*. Neural Computation 12, 43–89. [作者原文](https://lcnwww.epfl.ch/gerstner/PUBLICATIONS/Gerstner00.pdf)。population integral/renewal 与 refractory 结构。
10. **Wang, S.; Cheng, T. H.; Lim, M.-H. (2022).** *LTMD: Learning Improvement of Spiking Neural Networks with Learnable Thresholding Neurons and Moderate Dropout*. [NeurIPS 原文入口](https://proceedings.neurips.cc/paper_files/paper/2022/hash/b5fd95d6b16d3172e307103a97f19e1b-Abstract-Conference.html)。学习阈值的直接先例。
11. **Wunderlich, T.; Pehle, C. (2021).** *Event-based backpropagation can compute exact gradients for spiking neural networks*. [Scientific Reports 原文](https://www.nature.com/articles/s41598-021-91786-z)。hard-threshold SNN 梯度已有方法；其事件临界点条件也不能被略去。
12. **Qi, Y. et al. (2025-10-10).** *Learning and inference with correlated neural variability*. PNAS Nexus 4(10), pgaf284. [出版社](https://academic.oup.com/pnasnexus/article/4/10/pgaf284/8280284)；[出版社 PDF](https://academic.oup.com/pnasnexus/article-pdf/4/10/pgaf284/64604911/pgaf284.pdf)；[作者机构存档及日期](https://ora.ox.ac.uk/objects/uuid%3A0bc931fc-5812-479d-b816-9c235761aaa2)。矩激活、BP、训练权重回映 SNN，是重要的近邻工作。
13. **Hasani, R. et al. (2022).** *Closed-form continuous-time neural networks*. Nature Machine Intelligence 4, 992–1003. [原文](https://www.nature.com/articles/s42256-022-00556-7)。闭式近似神经动力学的直接先例；其性能结果不转移给本模型。
14. **Lokeshwar, V.; Bharadwaj, V.; Jain, S. (2022).** *Explainable neural network for pricing and universal static hedging of contingent claims*. Applied Mathematics and Computation 417. [出版社](https://www.sciencedirect.com/science/article/pii/S0096300321008572)；[2019 作者预印本](https://arxiv.org/pdf/1911.11362)。ReLU/期权 payoff 与解析 conditional expectation 的近邻，非本次双 QVI activation 的同一构造。
15. **DePasquale, B.; Cueva, C. J.; Rajan, K.; Escola, G. S.; Abbott, L. F. (2018).** *full-FORCE: A target-based method for training recurrent networks*. [PLOS ONE 原文](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0191527)。内部 teacher dynamics、完整 recurrent connectivity 的目标拟合。
16. **Brunton, S. L.; Proctor, J. L.; Kutz, J. N. (2016).** *Discovering governing equations from data by sparse identification of nonlinear dynamical systems*. [PNAS 原文](https://doi.org/10.1073/pnas.1517384113)；[作者预印本](https://arxiv.org/abs/1509.03580)。条件于 features 的线性/稀疏系统辨识。
17. **Bai, S.; Kolter, J. Z.; Koltun, V. (2019).** *Deep Equilibrium Models*. [NeurIPS 原文入口](https://proceedings.neurips.cc/paper/2019/hash/01386bd6d8e091c2ab4c7c7de644d37b-Abstract.html)。固定点求解及 implicit differentiation。
18. **Wang, S. (1996).** *Premium Calculation by Transforming the Layer Premium Density*. ASTIN Bulletin 26(1), 71–92. [原始论文](https://www.casact.org/sites/default/files/database/astin_vol26no1_71.pdf)；[出版社](https://www.cambridge.org/core/journals/astin-bulletin-journal-of-the-iaa/article/premium-calculation-by-transforming-the-layer-premium-density/BB0A337E5F9134AE0429A6CB47D17F7E)。§5.2、印刷第 82 页已给出完全同式的 dual-power 函数。1996 是期刊出版年；2014 是出版社页面的上线日期。

检索覆盖了 fixed-reset impulse control、Brownian/Lambert-W/linear running reward、refractory renewal、population density/age neurons、trainable threshold、option/activation/regress-later、inverse reward/shaping、target-based recurrent training 等邻近关键词，并核对了上述原始来源的范围。进一步学术优先权判断应围绕明确 theorem/architecture claims 做引用链和同式检索，而不是继续扩大“全新”这一形容词。
