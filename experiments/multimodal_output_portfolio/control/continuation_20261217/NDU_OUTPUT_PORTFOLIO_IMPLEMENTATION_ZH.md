# 从当前 NDU 主线到多模态输出组合控制：源码映射与实现合同

本页数学模块固定主线 67a1b2ad50ae25c87a956fc859de7487fde573db；后续8e49e8b6d8ce994d898e19e336b2aa9c6884374c的调用接线审计见同目录 MAIN_CELL_NDU_INTEGRATION_8e49_ZH.md，其中hepta-ndu没有净变更。本页补充此前模态接口与研究分支审计。新增全文读取 6 个文件：recursive、conditional_moments、covariance、coefficient_profile、evaluator 与 NDU_FBSDE_SPEC；另核读 PAPER_TRACEABILITY 中三个 NDU 相关条目及其 source_lock。结论只覆盖这些源及明确列出的既有证据，不把目录枚举计为全部逐行审计。

**可行的研究对象是有资源约束的联合生成控制系统。** Encoder 提供初始条件与条件信息；Hepta Neuron 提供可控制的状态转移；NDU 定义跨时间的全局效用；策略选择生成、分配、继续和停止。Merton 的贡献是动态控制结构和局部配置公式。要把它变成全模态训练与推理，需要补齐状态充分性、联合转移、终端质量、控制求解和真实模型执行之间的接口。

## 1. 当前源码到底实现了什么

下表的路径均相对于固定主线，可用对应 blob 独立复查。

| 源文件 | blob | 已实现行为 | 距输出组合控制的接口缺口 |
|---|---|---|---|
| codex-rs/hepta-ndu/src/recursive.rs | e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d | 最多512步的 Q32 逆向递推；每步 instant + discount × continuation 后投影；discount∈[0,1]；输入给定终端效用 | 不计算条件分布、联合生成转移或控制最优值；投影是该离散模型的一部分 |
| codex-rs/hepta-ndu/src/conditional_moments.rs | b0ab72d328508013f07aa915e7ab258924d43d7e | 同一外部 conditioning digest/duration 的2..512样本；在线中心化协方差和交叉矩，除数n | digest相同不能证明分层可识别、无未来信息或状态Markov充分 |
| codex-rs/hepta-ndu/src/covariance.rs | 985df3333fc8b7664ac867c53a9f7111e6dd999f | 缩放Cholesky解 ZΣ=C_cross；rate convention 解 ZQ=C_cross/dt；条件数、残差、系数界检查 | 得到随机增量敏感度；没有得到网络参数梯度、控制策略或完整BSDE解 |
| codex-rs/hepta-ndu/src/coefficient_profile.rs | 6643f52aee0c689142323d967f976b76395c7c8b | 绑定covariance/Z坐标、单位、尺寸、有效期并转换Q24 | 外部真实artifact来源与数据/模型误差仍需消费者验证 |
| codex-rs/hepta-ndu/src/evaluator.rs | 072b84f7abd0cd4276092b0afd24af22a49f4032 | 聚合调用者给定的contributions，检查硬约束，求Pareto集合/已注册scalarization；强制abstain候选 | 没有调用encoder/decoder，也没有从physical kernel生成候选Q；建议本身不执行动作 |
| docs/learning/NDU_FBSDE_SPEC.md | d7ecc62df03eb1cf9456787b5cc7d916c414b258 | 已规定前后向模型、联合控制、时间/单位、不同martingale drivers、参数更新和未来评估边界 | 文件自身明确 specification closed 不等于 implementation closed |
| docs/learning/PAPER_TRACEABILITY.json | 58fc422b753dce1992bb95b80a79adeea72d486e | 三篇NDU论文的身份、摘要锁与命题范围 | 当前三条sourceLock都是publisher_abstract_statement_only；不能据此称全文定理已验证 |

这些实现可以复用。新增控制器应消费真实 encoder/state/kernel/decoder 的结果，再向现有 evaluation/owner 通道提交明确语义的值。不能把已有支持摘要、协方差回归成功或函数导出数量换算成全模态模型完成度。

这里有两个容易混淆的量：BSDE中的 Z 是噪声敏感度；研究分支中指数变换后的正值 partition 是另一个对象。下文分别写 Z^BSDE 与 L，避免用同名字段直接相接。

## 2. “Output portfolio”须有可执行的动作语义

| 控制对象 | 动作变量 | 真实执行含义 |
|---|---|---|
| 从多个输出候选中选一个 | 类别动作或其随机化概率 p | 本次只执行一个动作；p是控制随机性，不是并发算力占比 |
| 同时生成文字、声音、图像、视频 | 生成速率/步数/精度/路由 r，以及各流状态 | 多个过程同时或交错推进；共享噪声、缓存、编码器和跨模态约束进入同一状态/转移 |
| 交付一组相互一致的输出 | 输出集合 A、各流终止时间、最终联合decoder | 对完整输出组评估效用；不能将四个单模态分数独立最大化后拼接 |

已有五动作 T/A/I/V/STOP 教师是第一种离散控制的研究实例。若直接把其 softmax 概率当成四条生成流的并发资源占比，运行语义已经变了，原证明与实验不再自动适用。

资源也要区分：MAC/能量可按实际物理操作累加；并行墙钟延迟由调度与关键路径决定。共享 encoder 只能按一次真实调用记成本。预算状态应保留向量 B=(compute, latency, memory, energy, ...)，再由事先固定的效用剖面决定标量化。门限、输出必需模态和解码保留预算保持显式。

## 3. Encoder 初始化的是完整受控状态

对观测模态子集 O，令 c=E_phi(x_O,mask_O)。可采用

\[
 S_0=(c,z_0^T,z_0^A,z_0^I,z_0^V,h_0,p_0,B_0,J,\theta),
 \qquad z_0^m\sim q_\phi(\cdot\mid x_O).
\]

J是固定任务与联合质量定义；p是偏好状态；h含必要历史/记忆；theta是本次运行选定参数。未观测模态的随机初始状态和已观测条件均须保留。对flow/diffusion，这允许条件信息c与随机生成初值共存，而非要求encoder把全部生成不确定性压成一个确定向量。

在事件边界用联合kernel表达

\[
 (S_{k+1},C_k,\Delta t_k)\sim
 K_\theta(\cdot\mid S_k,a_k),\qquad
 B_{k+1}=B_k-C_k .
\]

Hepta的first-passage/reset、最近count覆盖、Call/Put、Belief与Continuation状态，可组成该kernel的机制。原研究教师只在已冻结的具体状态/参数/动作集上具备解析包络；一般全模态kernel需要独立建立。

足够状态的要求是：对于同一编码状态、同一合法控制，后续质量/成本的条件分布不再依赖被丢弃历史。若只能近似满足，必须把误差带入控制收益界。两个不同输入被encoder映成同一状态、却要求不同最优输出时，任何只看该状态的控制器都会受信息损失限制；更精确地解Merton型方程无法恢复被丢弃的信息。

逐步净收益/费用在下一决策前应已观察并记账，才可直接使用后文的普通未来收益CE递推。完整可观测history可以作为未压缩控制状态；但当隐藏的过去费用与未来结果相关时，仅保留普通预测posterior/未来kernel会丢掉隐藏累计费用的指数权重及其相关性。需要从history构造正确的risk-weighted filter，或保留相应联合分布与控制算子。终端质量可以到终止才揭示，不应提前泄漏给策略。

预算、合法动作、输出承诺和已支付费用不应通过近似embedding恢复。将这些量保留为精确外部字段，可以避免状态近似把不合法动作误当成可行解。

## 4. 一般NDU与可先实现的指数效用剖面

本节U、V指事先固定的标量外部目标。主线允许多维utility，并不自动给出向量的sup或比较原理；多输出的模态数也不等于效用维数。多维目标需要先固定scalarization/偏序与约束语义。

一般连续时间表述可写为

\[
 dS_t=b_\theta(t,S_t,a_t)dt+\sigma_\theta(t,S_t,a_t)dW_t,
\quad
 dU_t=-f_\psi(t,S_t,a_t,U_t,Z_t^{BSDE})dt
             +Z_t^{BSDE}dW_t,\quad U_\tau=G_J(Y_\tau,S_\tau).
\]

这里暂用同一个Brownian filtration写光滑Markov特例；若采用不同或一般martingale drivers，必须保留其联合约定与可能的正交martingale项。主线spec已明确这一条件。跳跃/reset过程需增加相应非局部生成元或边界条件，不能直接套纯扩散PDE。

在已存在足够正则值函数、动态规划与比较原理适用的条件下，连续区域的控制方程为

\[
 0=V_t+\sup_{a\in\mathcal A(t,s)}
 \{b_\theta\cdot\nabla V+\tfrac12
     \operatorname{tr}(\sigma_\theta\sigma_\theta^\top\nabla^2V)
       +f_\psi(t,s,a,V,\sigma_\theta^\top\nabla V)\}.
\]

停止payoff应包含真实decoder成本和解码结果的条件价值；若终止解码仍随机，应先用其terminal action kernel形成有效停止值G_stop。已完成解码且费用已计入时，G_stop才可直接由终端G_J表示。允许停止时，用障碍形式

\[
 \max\{G_{stop}(s)-V(t,s),\,
 V_t+\sup_a[\mathcal L^aV+
 f_\psi(t,s,a,V,\sigma_a^\top\nabla V)]\}=0.
\]

这些式子给出要实现的对象；一般高维神经f和耦合系统的存在性、唯一性、全局最优性需要实际假设，不能由“神经网络可逼近”自动推出。投影、离散事件和有限精度还形成不同的数值模型。

目前研究分支优先处理一个可明确验算的剖面：固定eta>0的条件指数确定性等价

\[
 \mathcal C_\eta(X\mid\mathcal F)
 =-\eta^{-1}\log E[e^{-\eta X}\mid\mathcal F].
\]

在固定目标、相同eta、已记账过去收益、正确联合kernel及有限horizon下，先定义
\[
 q_{k,a}(s)=E[\exp\{-\eta(r_k+V_{k+1})\}\mid s,a].
\]
对事先声明的可行控制分布集合U_k(s)，递推为
\[
 V_k(s)=\sup_{p\in U_k(s)}
   \left[-\eta^{-1}\log\sum_{a\in\mathcal A(s)}p_aq_{k,a}(s)\right],
 \qquad V_H=G_J.
\]
这里V_H=G_J限定于terminal已完成decoder且费用已计入；若horizon仍需随机FINISH/decoder，边界必须使用同一terminal kernel产生的有效G_stop。
只有U允许选确定动作（如完整simplex）时，才可化为逐动作CE的最大值；
一般bounded-odds控制既不等于该最大值，也不等于各动作CE的加权平均。
逐状态Bellman还需要可拼接的策略类。共享85维参数产生的全局策略类通常不具该性质；
放宽到逐状态odds集合得到的是松弛值，实施性和class gap需单独处理。

STOP作为具有明确解码成本与终端质量的合法动作进入同一递推。随机成本与后续状态必须联合积分。令 L_k=exp(-eta V_k)，最大化效用等价于最小化正值期望；已完成的预算势变换、概率质量树和有理赔率选择器属于这个剖面。

同一eta下有条件tower identity：
\[
 \mathcal C_\eta(\mathcal C_\eta(X\mid\mathcal F_{k+1})
                         \mid\mathcal F_k)
 =\mathcal C_\eta(X\mid\mathcal F_k).
\]
配合已观察的费用平移，这解释了该剖面的时间一致性。一般神经aggregator仍需自己的flow/comparison条件；
有折扣的root目标若不预先缩放每步收益，需要相应时间变化的局部风险参数。

一般递归NDU不必等于此指数形式；状态依赖风险参数、一般generator或偏好动力学不能无条件继承本剖面的乘积/平移性质。未来扩展应保留profile身份和旧结果的原语义。

## 5. Merton型解析配置在何处成立

若某个局部Hamiltonian确实化为

\[
 H(w)=m^\top w-\frac{\gamma}{2}w^\top\Sigma w,\quad
 w\ge0,\quad\mathbf1^\top w=1,\quad\gamma>0,
\]

且Sigma正定，则它是一个有唯一解的严格凹二次问题。若最优点在内部，

\[
 w^\star=\gamma^{-1}\Sigma^{-1}(m-\lambda\mathbf1),
\quad
 \lambda={\mathbf1^\top\Sigma^{-1}m-\gamma
                    \over\mathbf1^\top\Sigma^{-1}\mathbf1}.
\]

非负约束活跃时须解相应KKT/活动集问题。实现应使用稳定线性求解，公式中的逆矩阵只是记号；在Sigma度量下投影，而非对各坐标简单clip后归一化。其他预算约束引入其真实影子价格。

此处m来自效用梯度作用下的边际进展及成本，gamma来自明确效用/价值曲率或经声明的局部近似；不能把输出文本的embedding均值和经验协方差直接代入后声称它就是最优生成策略。

若动作改变条件语义、first-passage边界、decoder、不同流的噪声结构，或终端质量是非线性的跨模态一致性函数，H通常不再是上述二次式。Merton结构仍有助于组织动态预算、相关风险和最优停止，但一般解应由Bellman/HJB/BSDE控制器求得。

仅知道每个输出的均值、方差与两两协方差，对指数效用通常不够；还需要联合分布或带误差的替代模型。该缺口在共享潜变量、多模态一致性和共同失效事件中尤其直接。

## 6. 训练必须对完整目标求导

令一次完整生成轨迹为tau，R_theta(tau)是固定外部任务下的联合质量减一次真实成本，轨迹密度为p_theta。在共同支持、可交换微分与积分、有限指数矩等条件下，

\[
 J(\theta)=-\eta^{-1}\log
       \int p_\theta(\tau)e^{-\eta R_\theta(\tau)}d\tau,
\]

\[
 \nabla J=
 E_{\widetilde p_\theta}\left[
 \nabla R_\theta-\eta^{-1}\nabla\log p_\theta\right],
\quad
 \widetilde p_\theta=
 {p_\theta e^{-\eta R_\theta}\over
           E_{p_\theta}e^{-\eta R_\theta}}.
\]

这里的R导数是在所选共同轨迹坐标下的显式导数；若采用重参数化路径，则状态/decoder的链式导数应一致地纳入，不能同时重复加入同一随机变化的score项。预算改变支持、离散停止或不可微外部效果需要相应估计器。

仅训练行为策略、环境kernel固定时，
nabla log p=sum_k S_k，其中 S_k=nabla log pi_theta(a_k|history_k)。
以原p分布估计partition梯度的score项可写成
\[
 E_p\sum_k(e^{-\eta R}-b_k(\mathcal F_{k-}))S_k .
\]
每个pre-action可测baseline只配本步score；不能用包含后续历史的baseline乘整条轨迹score，
也不能在倾斜分布下任意减baseline并假定期望为零。
归一化的同batch倾斜比值估计一般有有限样本偏差，解析恒等式本身没有给出无偏训练算法。
Z^BSDE既不是这个score，也不是nabla_theta J。

据此分开三个学习环节：

1. encoder/decoder及生成kernel拟合：保持重构、适当预测监督、缺失模态与跨模态一致性，检查状态信息保留。
2. NDU continuation/控制拟合：在冻结的模型/效用profile下学习条件partition或一般BSDE值；批量critic标签与actor更新采用明确的联合条件分布。
3. 联合改进与蒸馏：在新的参数快照上优化完整外部目标；将求解器策略蒸馏到低延迟Hepta cell；以独立后续结果比较质量、成本、保留能力和校准。

解析Hepta算子可以降低局部积分、状态转移和某些导数的代价。它不使任意encoder/decoder权重从单个input/output唯一可识别，也不使外部不连续效果可微。直接权重编辑应作为受限候选更新，通过同一全局目标和保留任务检验。

## 7. HIA能够承担的具体工作

现在最接近可直接复用的部分是小型、确定、边界明确的数值与控制算子：

- 合法动作mask、精确预算/费用和STOP/decoder保留预算。
- 固定点/有理数操作、有界排序、交叉相乘比较和确定tie处理。
- 已验证小算子的原生批量调用、状态打包与执行trace。
- 将高层求解器给出的有向Q区间落实为可复查的选择结果。

当前R20/R21真实native/VM通过只覆盖固定cohort；新20085/1000、20086/1000赔率算子另有自己的实际门。它们不负责产生真实encoder、联合kernel、完整Bellman区间、exp/log/CDF或媒体解码。

主线现有Z回归包含f64/Cholesky；现有NDU评估采用Q32。HIA u64赔率选择器使用的正partition量化是第三套语义。转换必须显式绑定单位、范围、方向和误差，不能仅按整数位宽兼容就直接互连。

上游已审的机器码证明范围是特定小型u32叶函数；173操作u64选择器、tensor/GPU kernels和完整Runtime采用仍有各自缺口。HIA的价值应以实际总成本、数值误差和可维护性衡量；语言迁移本身不产生全局效用优势。

## 8. 接下来最小而完整的垂直实现

一个可交付的控制循环必须同时具备以下七项，而不是仅增加接口名：

| 环节 | 输入/输出 | 完成依据 |
|---|---|---|
| 真实初值 | 原始模态+mask → encoder条件/随机初值+明确硬状态 | 实际模型forward及输入/输出身份，信息保留/缺模态评估 |
| 联合转移 | 状态+合法控制 → 联合nextstate/cost/duration | 实际Hepta/生成器调用，joint noise与reset语义，模型误差界或声明的经验范围 |
| 联合终端质量 | 完整输出组 → 固定外部G_J | 原始输出可恢复，独立任务正确性与跨模态一致性，成本只记一次 |
| 值与控制 | joint law+profile → continuation区间/策略 | Bellman/BSDE residual、可达状态覆盖、数值误差与候选选择误差 |
| 原生执行 | 冻结状态/Q/预算 → 实际动作 | HIA/参考一致性、溢出/单位/合法集检查及完整执行原件 |
| 训练更新 | 固定目标+轨迹 → 候选参数快照 | 正确全目标梯度/编辑估计器，保留旧任务，独立评估后接入 |
| 端到端比较 | 同输入、同资源 → 动态控制/固定分配/STOP | 实际质量—成本曲线、失败和全部原件，统一统计方案 |

当前自然图片特征试验能推进第一项的一部分及生成轨迹质量诊断；它没有视频、原始音频/文本联合输出或全模态训练证据。当前解析教师能推进第二、四、五项的有界研究特例。需要把两条链真正接到同一个固定任务，才能检验用户提出的完整方案。

## 9. 本页的验证状态与引用

本页新增源码结论来自表中六个固定blob的全文静审，以及 PAPER_TRACEABILITY 中三个 NDU 相关条目与 source_lock 的核读；连续时间公式、局部KKT和梯度恒等式是条件化推导。未在本页运行新训练、模型、策略搜索或修改生产主线。研究分支后续的实际回执保持各自独立身份。

原始理论参考：

- R. C. Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model”, Journal of Economic Theory 3(4), 1971, 373–413, DOI: https://doi.org/10.1016/0022-0531(71)90038-X 。作者机构保留的前版：https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484 。
- D. Duffie and L. G. Epstein, “Stochastic Differential Utility”, Econometrica 60(2), 1992, 353–394。作者出版目录：https://web.stanford.edu/~duffie/pubs.htm ；作者机构研究摘要：https://www.gsb.stanford.edu/faculty-research/working-papers/stochastic-differential-utility-asset-pricing 。
- MUNI作者项目页：https://muni-proj.github.io/ 。这里只引用其模态encoder/decoder、共享latent与prior的架构动机；公开模型表现不作为本仓实现或本试验结果。

固定主线源码入口：https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67a1b2ad50ae25c87a956fc859de7487fde573db/codex-rs/hepta-ndu/src
