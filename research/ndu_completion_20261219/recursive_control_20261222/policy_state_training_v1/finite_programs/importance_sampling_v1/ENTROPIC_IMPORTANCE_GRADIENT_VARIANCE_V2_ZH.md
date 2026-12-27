# 固定 η 指数矩梯度的 importance 降方差：原目标、真实成本与逐候选风险

状态（V2）：本文是自包含的条件期望推导与实现合同，待 Root 全文审阅。本次仅补读固定的已发表组合梯度源，没有新增随机试验、模型调用、H、solver 或 Git 写入。已发生的训练与负结果不改写；HIA carry 的未知派发身份保持未知，不因本文而重试。第一版原文与完整 pin 另存于本 Page 的版本归档。

## 0. 来源与适用 profile

本文接合已完整读过的[归一化矩训练稿](https://chatgpt.com/space/page_080a8329a90081919cd94d8a3f9a0340)（ENTROPIC_MOMENT_TRAINING_ZH.md，10,256 B，SHA256 8938eed86844d5ebf685d67f81105719550e983215ca01593a5262981a93529c）与[完整联合 law 梯度稿](https://chatgpt.com/space/page_296d9e3bb1e48191912b3d25cc3edb6d)（ENTROPIC_JOINT_LAW_FULL_MODEL_GRADIENT_ZH.md，23,675 B，SHA256 041bba2c375def66c76572b489a8080093459f627cca2dc35f151e297e2329bd）。以下公式直接证明，不借用原稿的有限检查来声称新算法已运行。

固定 η>0、完整 episode 的 reward 单位、外部 assessment 和真实总 reward Rθ。费用、失败、停止及初始公共前缀都按原程序进入 Rθ。设整个声明参数域有共同有限界 a≤Rθ≤b，且本次更新期间 a、η 固定。本文只处理该 entropic profile；Riccati 递归、变化的 η 或不同起点不能直接套用。

```math
X_\theta(\omega)=e^{-\eta(R_\theta(\omega)-a)},\quad
\ell=e^{-\eta(b-a)},\quad \ell\le X_\theta\le1,
\qquad L(\theta)=\mathbb E_{P_\theta}X_\theta.
\qquad J(\theta)=a-\eta^{-1}\log L(\theta).
```

最小化正矩 L 与最大化 J 有相同全局排序；这不使随机矩梯度除以同批次随机矩成为无偏 CE 梯度，也不保证单次更新改善 J 或满足风险。

## 1. 先固定训练信息和完整梯度

令 𝒢t 为本批抽样之前训练器已知的信息，包含旧数据、当前参数 θt、模型与 sampler 版本及已冻结的 proposal 状态。它不同于单个部署 episode 的公开历史 Hᵒ：训练器可持有已授权标签，部署 actor 仍不得读取隐藏状态或未来 outcome。以下每个期望与方差均先条件于 𝒢t，再省略条件记号。

先取有限 Ω、共同正支持、可微的 pθ(ω) 与 Rθ(ω)。可恒为零的项须在邻域内保持零且导数为零；参数边界上 p=0 但 ∇p≠0 时不能用 score 的 0/0 写法，须回到直接的 ∇p 求和并另处理支持。用同一个全局 θ 包含所有实际要更新的模块，固定有限坐标求导得到：

```math
s_\theta(\omega)=\nabla_\theta\log p_\theta(\omega),\qquad
h_\theta(\omega)=X_\theta(\omega)
       [s_\theta(\omega)-\eta\nabla_\theta R_\theta(\omega)],
\qquad
\mu=\nabla_\theta L=\sum_\omega p_\theta(\omega)h_\theta(\omega).
```

证明是对有限和 ΣpθXθ 逐项求导，利用 ∇Xθ=−ηXθ∇Rθ。这里的 score 取完整真实抽样 law；reward 导数覆盖被训练模块真正改变的状态、生成、decoder、费用与 assessment 路径。若使用合法重参数化，应一致改写坐标，不重复计算同一个抽样变化的 score 与 pathwise 项。

共享 θ 的所有坐标构成同一个向量 h。根上只抽一次共享策略表，就只产生那一次真实抽样的 score；不能在每个访问节点再补一次。当前采样位置必须合法依赖公开历史；本推导不授予共享神经 actor 任意逐节点 Bellman 拼接的能力。

## 2. 可预测 proposal 下的无偏性

在抽当前批次前选定 𝒢t 可测的概率 law Q，记 q(ω)。要求每个 pθ(ω)>0 的完整轨迹都有 q(ω)>0，且实际能按 Q 抽样并计算对应的准确概率比。候选 θ 在整个批次中冻结。定义真实 importance weight w=pθ/q；改变 Q 是训练采样设计，不能同时暗改待优化的 Pθ。

```math
Y(\omega)=w(\omega)h_\theta(\omega),\qquad
\mathbb E_QY=\sum_\omega q_\omega
          \frac{p_{\theta,\omega}}{q_\omega}h_\theta(\omega)
          =\nabla L(\theta).
\qquad
\mathbb E_Q[wX_\theta]=L(\theta),\qquad
\mathbb E_Q[we_{j,\theta}]=\mathbb E_{P_\theta}e_{j,\theta}.
```

这三个恒等式分别保留矩梯度、原指数矩和每个物理输出风险。若把 Q 的动作分布直接部署为新 actor，实际程序 law 已改变，原风险与价值不随该恒等式自动继承。提议分布只是更多访问某些训练样本，不是更换环境概率或免费控制隐藏世界。

即使 q 本身用 θ 构造，以上固定 θ 的估计器仍成立。若用自动微分推导 E_Q[(p/q)X]，抽样 law 的 +∇log q 项与权重中的 −∇log q 项必须相消。实际实现可先正确计算 h，再乘不参与本次求导的数值 w；不能只对 (p/q)X 求导却漏掉 Q 的 score，也不能 detach 权重后只对 X 求导而漏掉 Pθ 的 score。

固定整数批大小 n，并在给定 𝒢t 下独立按同一 Q 抽样，则 ĝ=n⁻¹ΣYk 条件无偏，Cov(ĝ)=Cov(Y)/n。允许 episode 内按其公开历史使用已登记的 proposal kernel；这里冻结的是整套采样规则。若当前批内又根据已抽结果改 proposal，需另用逐步条件无偏和鞅协方差证明，不能直接引用本段 iid 公式。

## 3. 固定样本数的 trace-variance 最优 proposal

固定本批 θ，设 Ai=pi²∥hi∥²、S(q)=ΣAi/qi、V(q)=tr CovQ(Y)。范数是预先声明的整个参数向量的 Euclidean 范数。改变参数尺度或预条件器会改变这一方差准则，不能把逐 head 分别优化说成已优化同一个全梯度。

```math
V(q)=S(q)-\|\mu\|^2,\qquad
S(q)=\sum_i\frac{p_i^2\|h_i\|^2}{q_i}
 \ \ge\ \left(\sum_i p_i\|h_i\|\right)^2,
\qquad
q_i^*=\frac{p_i\|h_i\|}{\sum_kp_k\|h_k\|}.
```

证明：对 pi∥hi∥/√qi 与 √qi 用 Cauchy–Schwarz，利用 Σqi=1；等号要求 qi 与 pi∥hi∥ 成比例。μ 不随 Q 变化，所以最小 second moment 与最小 trace variance 在固定样本数问题中确实等价。原 P 抽样的 trace 方差与该最小值之差恰为 VarP(∥h∥)，但不同方向或符号造成的方差仍可能严格为正。

若全部 hi=0，梯度与方差皆零，可保留 Q=P，不使用 q∝0。若只有部分 hi=0，形式上的 q* 对这些项给零质量；它可达到纯梯度问题的最优值，却不满足同时估计原 moment/风险所需的全支持要求。严格正覆盖下可能只有下确界；实际方案用下一节的 floor。所有成本内点公式也只适用于所讨论的 Ai>0 项，零项与活跃约束另处理。

q* 是知道当前整条轨迹梯度范数后的 oracle 公式，通常不可直接在线抽样。它也不是单纯的 entropic tilted law pX：还含 ∥s−η∇R∥。若实际只能改变根分层 A 的抽样质量、层内保持 P(·|A)，同样的证明给 qA*∝P(A)√E[∥h∥²|A]；不能用 unrestricted 的轨迹级 q* 声称受限 sampler 已达最小值。

## 4. 全轨迹 floor、有限方差和实际混合权重

选定 0<ε≤1，要求对每条完整目标轨迹 q≥εp。则 w≤1/ε。若已证明 ∥h∥≤B，则 ∥Y∥≤B/ε；例如有统一 score 界 S0 和 reward 导数界 B0 时，由 X≤1 得 B=S0+ηB0。真实神经模型未给出这些界时，保留其未知状态。

```math
S(q)\le\frac1\epsilon\,\mathbb E_P\|h\|^2,\qquad
V(q)\le\frac1\epsilon\,\mathbb E_P\|h\|^2-\|\mu\|^2
       \le B^2/\epsilon.
\qquad
q_i^{\mathrm{floor}}
 =\max\!\left\{\epsilon p_i,\frac{p_i\|h_i\|}{\sqrt{\lambda}}\right\},
\quad \sum_iq_i^{\mathrm{floor}}=1.
```

前两个界由 pi²/qi≤pi/ε 逐项求和。最后一个式子是有 floor 的凸 second-moment 问题的 KKT 形式：非活跃项满足 −Ai/qi²+λ=0，活跃项留在 εpi；退化零梯度情形单独处理。floor 控制最坏权重，不保证任意 proposal 都比 P 方差小。

可实现的防御混合是 Q=εP+(1−ε)Qproxy。对本文的 marginal-Q 估计器，分母必须用实际完整混合概率 εp+(1−ε)qproxy，不能把选中的 component 概率冒充这个 Q 并套用 1/ε 界。若另在含 component 标签的增广空间定义权重，需要另证其支持与界；即使某个 component 权重方案无偏，也不自动具有上述统一界。防御混合一般不是 floor 约束下的精确最优解。

逐决策的 qa≥εpa 只给长度 T 轨迹的总体比值下界 εᵀ，而非 ε。完整程序一次混合可以直接给轨迹级 floor，但必须能计算完整混合密度。根上一次表抽样的概率比只计一次；未访问的服务或动作不能虚构为新的实际抽样因子。

## 5. second moment × cost 与 variance × cost 必须分开

令 ci>0 是本批条件下抽到 i 的预先定义的训练成本或条件期望成本；在本节比较的整个 proposal 类内，每个 ci 固定且不随 q 改变，C(q)=Σqici>0。它可以包含在这一前提下可准确归入 ci 的 sampler、实际 forward/backward、权重求值与维护，单位须固定。这是训练预算成本，不是替换 episode reward 中的物理费用。固定 n 个完整 iid 样本时，E[总成本]=nC，梯度均方误差 E∥ĝ−μ∥²=V/n，因此二者的乘积恰为 CV。

```math
C(q)S(q)
 =\left(\sum_iq_ic_i\right)\left(\sum_i\frac{A_i}{q_i}\right)
 \ge\left(\sum_i p_i\|h_i\|\sqrt{c_i}\right)^2,
\qquad
q_i^{\mathrm{cost\text{-}second}}
 \propto\frac{p_i\|h_i\|}{\sqrt{c_i}}.
\qquad C(q)V(q)=C(q)S(q)-C(q)\|\mu\|^2.
```

Cauchy–Schwarz 给出 cost-sqrt 规则最小化 CS；由于 C 随 q 改变，被减项 C∥μ∥²不是常数，不能据此称它最小化 CV。若 μ=0，两个准则一致；若所有 ci 相同，则 C 恒定。其他特殊情况须另证。硬总成本截止产生随机样本数、最后样本选择及删失；按截止前完成样本直接平均可能有停止偏差，CV 不是该制度下无需前件的精确 MSE。

```math
\partial_{q_i}(CV)=c_iV-C\,A_i/q_i^2.
\quad
c_iV-C\,A_i/q_i^2+\lambda=0.
\quad
\sum_iq_i(\cdot)=0\ \Longrightarrow\ \lambda=C\|\mu\|^2.
\quad
q_i=\frac{p_i\|h_i\|}
 {\sqrt{\|\mu\|^2+(V/C)c_i}}.
```

这是固定 ci、无活跃 floor、有效 Ai>0、C>0 的内点必要条件。V/C 仍依赖待求 q，不能当作已知常数；这里没有证明该非凸乘积问题的全局充分条件，也不发起新搜索。若 sampler 或维护成本本身随 q 改变，须使用真实 C(q) 与导数：一般内点条件是 V·∂iC−C·Ai/qi²+λ=0。若 C(q)=Σkqkck(q)，则 ∂iC=ci(q)+Σkqk∂ick(q)；额外批次成本也须计入。此时上一 cost-sqrt 规则、λ=C∥μ∥² 及据此得到的显式 KKT 形式均不直接适用。

以下纯有理数反例使用 p=(1/2,1/2)、h=(2,−1/2)、μ=3/4，并另行声明假想训练成本 c=(4,1)。这些成本不是实测 host 时长。第一行是 cost-sqrt 分布；第二行只是一个更小 CV 的合法分布，不声称全局最优。

| q | C | S | V=S−9/16 | CS | CV |
|---|---:|---:|---:|---:|---:|
| (2/3,1/3) | 3 | 27/16 | 9/8 | 81/16 | 27/8=648/192 |
| (3/4,1/4) | 13/4 | 19/12 | 49/48 | 247/48 | 637/192 |

第二行的 CS 比第一行大，但 CV 小 11/192，足以否定一般的“cost-sqrt 最小化真实 variance×cost”说法。实际方案先登记固定 n 的方差目标与训练成本计量，再决定是否需要更复杂的成本优化；不能事后用较快的一批替换目标。

## 6. 原 bad/good 例的精确降方差与风险边界

沿原矩训练稿：η=1，坏输出概率 pθ=1/2+θ，θ∈[−1/8,1/8]；坏 reward=−log4，好 reward=0，a=−log4。在 θ=0，Xbad=1、Xgood=1/4，score 分别为 2、−2，所以 h=(2,−1/2)，L=5/8、∇L=3/4。按第3节，q*=(4/5,1/5)。

| 抽样 law | bad / good 概率 | 对应权重 p/q | 返回梯度 Y | 均值 | 二阶矩 | 方差 |
|---|---|---|---|---:|---:|---:|
| 原 P | (1/2,1/2) | (1,1) | (2,−1/2) | 3/4 | 17/8 | 25/16 |
| Q* | (4/5,1/5) | (5/8,5/2) | (5/4,−5/4) | 3/4 | 25/16 | 1 |

均值不变，方差从 25/16 降到 1，减少 9/16；不同符号使最优方差仍不为零。这里 q*/p=(8/5,2/5)，所以它满足任何 ε≤2/5 的全支持 floor。这是解析等式，没有新采样或执行结果。

沿父例预固定 α=1/32，一次 Q* 更新给 θ′=−5/128 或 +5/128；两者均留在原参数区间，但冻结后的坏输出概率分别为 59/128 与 69/128。后一候选仍违反 1/2 的风险门槛，发生概率为 1/5。对训练随机性再平均的风险是 61/128，不能拿这个均值替后一冻结候选通过验收。

此处 L 对 θ 线性，Hessian 为零。保持相同无偏均值与步长时，降低梯度方差不会改变 E[L(θ′)] 的线性一阶下降量；它改变更新分布，不足以推出实际每次 CE 改善或风险可行。

## 7. EMA、历史 proposal 与数值实现

一个不需知道当前全库梯度的有限 bank 方案是：只用旧批次维护非负 uᵢ,t，当前批之前冻结它、θt 和 ε，令 qᵢ,t=εpᵢ,t+(1−ε)pᵢ,t uᵢ,t/Σkpₖ,t uₖ,t。若分母为零，定义 Q=P。旧 u 可以近似梯度范数；近似差只影响效率，不破坏以准确 p/q 和当前准确 h 得到的条件无偏性。

每次抽样须保存当时真正使用的 proposal 版本与概率。当前批计算完后再更新 EMA，供下一批使用；不能用更新后的 q 回填旧样本权重。若回放旧样本用于当前 θ，必须能在该旧 proposal 的支持上重算当前 pθ、当前 hθ，并处理分布与支持变化；旧 θ 的缓存梯度不因重加权自动变成新 θ 的梯度。

预批次可测的正缩放 st 若用于返回 ĝ/st，其条件均值是 μ/st，而非 μ。可以显式乘回或事先登记等价的有效步长，但不能把改变的向量仍称原梯度。用包含当前样本的随机 norm、当前批 EMA 或随机 L̂ 作分母，通常产生比值偏差。a 若跨批改变，也须记录其已知指数缩放及相应步长；固定 θ 的 J 不变不等于任意数值更新轨迹不变。

```math
\mathbb E_Q[\min(w,B_w)h]-\mu
 =-\mathbb E_Q[(w-B_w)_+h].
```

因此裁剪权重、梯度裁剪、自归一化 importance、按观测梯度拒绝样本或投影参数，都需各自的偏差或更新分析。log-domain 权重能帮助数值稳定，却不能把密度、exp、score、reward 导数的近似误差变成零。精确概率比和数值舍入应分别记账。

## 8. 最小实际接口与固定工作计划

本批输入应包含原目标/assessment 与模型版本、固定 a/η、θt、完整合法支持、目标概率或可合法消去的同环境 likelihood 因子、固定 proposal 规则及版本、ε、确定 n、步长和失败/停止语义。proposal 参数与部署参数必须分开标识；同一次训练中改 target kernel 就必须形成新的目标版本，不能只更新 sampler 名称。

每个样本保存实际抽样身份、公开路径、真实 P/Q 因子及 w、对应当前 θ 的完整 h、物理服务与训练计算调用数、已付费用、失败和停止状态。固定 n 是 n 条已定义的完整合法样本；provider 失联或截断不等于零 reward/零梯度，不能删去失败后仍报同一个 n。

固定执行顺序是：批前冻结 → 按真实 Q 抽样 → 对当前 θ 求完整 h 和实际 w → 取普通算术平均 → 按已登记更新生成候选 → 批后更新 proposal 的 EMA → 在独立评估样本之前冻结候选。若只有参数投影更新可行，就保留无偏梯度这一结论，另分析被投影的更新；不套第9节未投影下降量。

有限已保存 bank 可以用原 pins 和精确离散概率实施这套流程，但其目标只是该声明的经验 law。反复抽取同一 bank 不是新的独立 population episode；旧 CAL/TEST 曝光不能改名为新独立评估。若 encoder 或环境参数正在变化，旧缓存特征不能自动替代当前真实 forward 与当前 law 导数。

面向实际 episode 的可行 proposal 只能修改被允许的采样位置，并只能在在线规则允许的信息上条件化。相同、参数固定的环境因子可以在 P/Q 中消去；未知隐藏转移不可编造为已知密度。根共享表只记一次概率比。若未来梯度范数只有完成轨迹后才知道，轨迹级 q* 仍只是理论基准，不能免费预读它来实施在线抽样。

未公开过去 reward 时，原公开条件目标须保持过去与未来的联合指数矩，可沿[已固定的 E2 过滤接口](https://chatgpt.com/space/page_9d5878d1ac7481919bbd9a4b0687c900)保留物理 belief 与风险加权 ξ；更换训练 Q 不授权把物理 posterior 改成 proposal posterior。privileged 标签可以监督同一公开条件目标，但近似 critic、cross-fitting 或独立训练批本身不使其梯度精确无偏。

训练成本 c 要包括 proposal 维护、真实当前 h 的计算和权重求值。若未来把 learned gate/router 放进部署路径，它的实际时长和费用仍进入完整 episode，不能因训练时用了 importance sampling 而消失。目前真实模型的可微 Pθ、完整 reward 导数、可执行 Q、统一支持及可靠数值界尚须分别提供；已有 encoder bank、固定 counts、HIA 或 Reader 验收不自动补齐这些前件。

## 9. 接回含方差的期望 CE 改善

只对直接更新 θ′=θ−αĝ。要求整个声明参数域的 L 有有效的梯度 Lipschitz 常数 H≥0，而且每个实际随机更新线段都在该域内；共同 reward 界和固定 a/η 在这些线段上继续成立。给定旧 θ，固定 n 的条件无偏性与方差公式给出：

```math
\mathbb E[L(\theta')\mid\mathcal G_t]
 \le L(\theta)-\alpha\|\mu\|^2
    +\frac{H\alpha^2}{2}\left(\|\mu\|^2+\frac{V(Q)}n\right)
 =L(\theta)-d_Q,
\qquad
d_Q=\alpha\|\mu\|^2-\frac{H\alpha^2}{2}
          \left(\|\mu\|^2+\frac{V(Q)}n\right).
```

证明：对实际线段用 smoothness 上界，再取条件期望；E∥ĝ∥²=∥μ∥²+V/n。若 0<dQ<L(θ)，由 −log 的凸性和单调递减性得到：

```math
\mathbb E[J(\theta')\mid\mathcal G_t]
 \ge a-\eta^{-1}\log\mathbb E[L(\theta')\mid\mathcal G_t]
 \ge J(\theta)-\eta^{-1}\log\!\left(1-\frac{d_Q}{L(\theta)}\right)
 >J(\theta).
```

在同一个有效 H、可行线段、步长与固定 n 下，较小 V 改善这个保守充分界。它不是仅凭 variance 大小对实际 E[J′] 的完整排序，也不是逐候选改善或风险保证。若更新经过投影、裁剪、line search 或随机样本数截止，就不能沿用上述 dQ，必须分析真实更新。第6节的线性例 H=0 尤其不能声称 variance 项改善了原本为零的曲率惩罚。

## 10. 每个冻结候选的风险与独立评估

候选在评估抽样之前冻结。优先沿父稿用独立物理 Pθ episode 评估完整 reward 与每个输出风险。若另用已登记 Qeval，须重新确认 qeval≥εeval pθ；旧训练参数 θt 的 floor 不自动覆盖新 θ′。风险变量 ej∈[0,1] 始终按原物理 law 定义，不能改用 entropic tilted law 的错误率。

```math
U_{j,k}=\frac{p_\theta(\omega_k)}{q_{\rm eval}(\omega_k)}
              e_{j,\theta}(\omega_k)
 \in[0,\epsilon_{\rm eval}^{-1}],
\quad r_j=\mathbb E_QU_j.
\quad
r_j\le\min\!\left\{1,\bar U_j+
 \epsilon_{\rm eval}^{-1}
 \sqrt{\frac{\log(1/\delta_j)}{2m}}\right\}
```

给定冻结候选与 Qeval，m 条独立完整样本使上式以至少 1−δj 成立。证明直接对有界 Uj 用单侧 Hoeffding。与预算比较的是这个风险上界，而不是训练平均风险、某批梯度符号或 proposal 下未加权错误率。若连预算通过的候选都没有，就保留失败/未知，不以效用目标改善替代风险。

```math
T_k=w_kX_\theta(\omega_k)\in[0,\epsilon_{\rm eval}^{-1}],
\quad \mathbb E_QT_k=L(\theta),\quad
r_m=\epsilon_{\rm eval}^{-1}
       \sqrt{\frac{\log(2/\delta)}{2m}}.
\quad
[L_-,L_+]=[\bar T-r_m,\bar T+r_m]\cap[\ell,1].
```

当交集非空时，得到至少 1−δ 的矩区间，并按反向端点转成 [a−log L+/η, a−log L−/η]。空交集必须记录，不能补造区间通过。这里带权样本 T 可低于 ℓ或高于1，不能沿用物理 X 的范围长度 1−ℓ。也不能把随机 L̂ 的倒数当成真 1/L 来声称无偏 CE 梯度。

有限多个输出与多个候选需要事先分配错误概率，或使用适当的同时/序贯界。配对评估可在一对内共享随机数，但不同 pair 的独立性、目标各自的正确边缘 law、候选预先冻结仍须成立。用同一评估数据挑 proposal、挑候选再套单候选界会改变问题；旧已曝光 CAL/TEST 不提供这种独立性。

## 11. 当前可落地的结论和剩余输入

可立即登记的最小方案是：固定完整目标 Pθ 与 reward，固定 n、ε 和合法 sampler 类；用历史梯度范数 proxy 生成防御混合，精确保存实际 proposal 概率，计算当前全模型 h 并做普通加权平均，批后才更新 EMA，候选独立验收。先报告固定 n 的 V 与 C，各自保留；如确需成本优化，明确优化 CS 还是 CV，不把 cost-sqrt 换名。

本稿证明条件无偏性、固定样本 trace 最优性、floor 界、两个成本准则的严格区别、解析 bad/good 降方差以及含方差的期望 CE 充分条件。它没有执行新采样、没有指定未经验证的真实模型密度/导数，没有证明所有神经 actor 全局收敛，也没有把平均风险或训练效率当作某个已冻结候选可部署。

独立纯符号窄核已确认第5节两组有理数与内点 KKT 符号，并要求保留 ci>0、有效 Ai/支持、零梯度与 floor 边界以及硬成本停止的区别；这些限定已纳入。该窄核不等于审阅所有实现或执行新检查。后续实际方案仍须补齐当前模型/目标/采样 law 的准确版本、可计算 full-gradient、全部费用/失败、数值误差与预登记独立评估输入。

## 12. 接入稳定最优组合的模型联合训练

本节直接接合[已发表的组合模型与风险梯度稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/87536d13f3f45c1e6268b79f6e3c0d92e83c2679/research/ndu_completion_20261219/recursive_control_20261222/policy_state_training_v1/finite_programs/OPTIMAL_PORTFOLIO_MODEL_RISK_GRADIENT_ZH.md)，已全文读取 6,755 B / SHA256 b0018631588623319bdbe9f8df20aa0ad7dc254fa65cb96cb584605e0b227991，blob 357616b6546cc68477fde438b81058e71bf6f064。该源采用未归一化矩 Ck=E exp(−ηRk)；这里显式转换到本稿的 X，不混用对偶单位。

```math
s_0=e^{\eta a}>0,\quad
\bar C_k=s_0C_k=\mathbb E_{P_{\theta,k}}X_{\theta,k},
\quad r_{jk}=\mathbb E_{P_{\theta,k}}e_{j,\theta,k}.
\quad
V^*(\theta)=
\min_{\substack{w\ge0,\ {\bf1}^{\mathsf T}w=1\\r(\theta)w\le b(\theta)}}
          \bar C(\theta)^{\mathsf T}w=s_0M^*(\theta).
\quad J^*(\theta)=a-\eta^{-1}\log V^*(\theta).
```

程序身份集合、完整 law、费用、clock 与公共信息规则固定；每个程序已含真实 selector 和终止开销，LP 的线性组合不能暗含另一个随 w 变化却未计入的成本。采用源文的稳定最优基前件：C、r、b 可微；支持 I 固定且 wI>0；活跃风险行 A 固定且其 λA>0；归一化行与活跃风险行构成的支持子矩阵方阵可逆；非活跃风险有严格余量，非支持程序 reduced cost 严格为正。这些是在邻域内保持同基最优的充分前件，不是在任意基切换点声明可微。

```math
\nabla V^*
 =\sum_k w_k^*
       \left(\nabla\bar C_k+\sum_j\bar\lambda_j^*\nabla r_{jk}\right)
       -\sum_j\bar\lambda_j^*\nabla b_j,
\qquad
\nabla J^*=-\frac{\nabla V^*}{\eta V^*}.
```

证明：支持上的对偶紧条件为 C̄I+rA,Iᵀλ̄A=t̄1。归一化导数给 1ᵀdwI=0，活跃风险导数给 rA,I dwI=dbA−(drA,I)wI。在 dV*=(dC̄I)ᵀwI+C̄IᵀdwI 中代入，所有 dw 项化为 λ̄Aᵀ(drA,I)wI−λ̄AᵀdbA，恰得上式。w* 实际随 θ 变化；其导数已由最优性消去，不表示物理组合恒定。

```math
s_k(\omega)=\nabla_\theta\log p_{\theta,k}(\omega),\qquad
h_{\bar C,k}=X_{\theta,k}(s_k-\eta\nabla R_{\theta,k}),\qquad
h_{r_j,k}=e_{j,\theta,k}s_k+\nabla e_{j,\theta,k}.
\quad
H(k,\omega)=h_{\bar C,k}+\sum_j\bar\lambda_j^*h_{r_j,k}.
\quad
\Pi(k,\omega)=w_k^*p_{\theta,k}(\omega),\quad
k_b=\sum_j\bar\lambda_j^*\nabla b_j.
\quad
Y_{\rm port}=\frac{\Pi(k,\omega)}{Q(k,\omega)}H(k,\omega)-k_b,
\qquad \mathbb E_QY_{\rm port}=\nabla V^*.
```

每次模型更新先在当前 θ 求得准确的 w*、λ̄* 与基，并在该批次中 detach 它们。条件程序 score sk 只计程序内部真实抽样；不要再将 ∇log w*k 加到 score，同时又加上 envelope 风险项，否则双计组合权重的响应。Π/Q 是本手工梯度估计器使用的冻结数值权重，不再对它自动求导。风险样本公式要求相应的共同支持及可微/合法微分前件；参数相关硬阈值不能以逐样本指示函数导数为零代替真实风险导数。预算固定时 kb=0；否则预算导数须是原外部任务已声明的项，放在 importance 权重外确定性相减。

```math
\mu_H=\mathbb E_\Pi H,\qquad
\operatorname{tr}\operatorname{Cov}_Q(Y_{\rm port})
 =\sum_{k,\omega}
    \frac{\Pi(k,\omega)^2\|H(k,\omega)\|^2}{Q(k,\omega)}
       -\|\mu_H\|^2.
\qquad
Q^*(k,\omega)\propto\Pi(k,\omega)\|H(k,\omega)\|.
```

因此最优 proposal 的范数必须取完整随机拉格朗日项 H，而不是只取收益的 hC。kb 是权重外常量，方差减项是 ∥μH∥²，不能误换成 ∥∇V*∥²。若全部 H=0，保留 Q=Π；零项和全支持 floor 沿第3—4节处理。若实际只调根程序抽样、内部 law 保持 Pθ,k，受限最优质量是 qk∝w*k√E[∥H∥²|k]。这些仍是 oracle 基准，实际可用在当前批前冻结的完整 H 范数 proxy，不免费读取未来梯度。

归一化不能只缩放收益而不缩放风险价格。固定 s0=e^(ηa) 时，原 LP 与归一化 LP 有相同 w*，其对偶满足 λ̄*=s0λ*、t̄*=s0t*；hC̄、风险价格项与预算导数项共同乘 s0。于是正确完整 H 也整体缩放，纯 norm-optimal proposal 不变；若把原未归一化 λ 与 X 直接混用，就既改了估计目标，也改了 norm。若 a 或 η 随当前 θ 变化，此节的固定常数推导不适用，须加入并一致处理相应归一化导数。

最小实现合同：保存当前 θ/原程序身份、C/r/b 的单位和来源、原始/对偶可行性及稳定基余量；随后冻结 w*/λ̄*/proposal/ε/n，按条件程序构造完整 hC̄ 与各 hr，使用该样本真实 Π/Q，普通平均后再减 kb，最后才做登记的模型更新。只有根程序选择一次的真实 law 进入 Π；同一全局 θ 的 encoder、生成器、decoder 与风险导数仍按完整路径计入。取 q≥εΠ 时可用 ∥H∥≤BC+Σjλ̄*j Brj 控制权重后方差，但真实导数界与对偶大小必须有依据。这里 V* 明确是最优归一化指数矩；若直接估计 NDU 梯度，还须整体乘当前精确的 −1/(ηV*)，方差相应平方缩放，不能拿同批随机 V̂ 作分母仍声称无偏。

模型更新后须重新求或保守界定新 C/r/组合，并单独验收物理风险；旧 w* 不保证新 θ 的可行性。若使用的是估计 LP 的 ŵ、λ̂，即使当前采样完全无偏，也只无偏于其冻结拉格朗日向量，不自动等于真实 ∇V*；需要把系数与基识别误差另计。第9节若用于 V*，其 smoothness 常数必须覆盖真实优化后 value 的整个更新线段，不能借用固定旧权重 loss 的 H；基切换或硬风险不可微处需另行分析。没有新增模型、求解器或统计实验。
