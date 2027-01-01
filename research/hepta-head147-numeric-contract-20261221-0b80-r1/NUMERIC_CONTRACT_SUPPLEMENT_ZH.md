# 147 头 safe-anchor：实际 F64 误差、精确投影界与联合充分条件

本补充接续已保存的行动间隔证明与 `OPERATIONAL_PROPOSAL_V2`，不重复其 DAG 改进定理或投影范数证明。两份输入原字和 SHA 见 `PRIOR_INPUT_MANIFEST.json`。没有产生新的 147 参数候选、读取真实 hidden/Q、执行求解器、DP、模型或新世界；后附工程资格仅含固定的 Fraction / binary64 合成夹具。

## 1. 观察到的父间隔不等于精确内积间隔

固定同一允许状态、合法 mask、父动作 `a0` 和特征 `phi=(h,1)`。147 个可改坐标是三个 continuation 头各 48 个权重及 bias；Belief 与其余评分保持原合同。拼接 49 维只用于理想实数公式，实际 producer 仍是固定的 48 项 dot 后加 bias，不能换成另一种归约来冒充。

令 `theta_p`、`theta_c` 为**实际保存 F64 字**的精确实数解释，`delta=theta_c-theta_p` 也按该口径精确求差。把动作 a 的可改部分写成 `theta·psi_a`，不可改部分为固定 `k_a`，则

\[
q_p^*(a)=k_a+\theta_p^\top\psi_a,\qquad
q_c^*(a)=q_p^*(a)+\delta^\top\psi_a.
\]

实际数值程序的保存输出记为 `qhat_p(a), qhat_c(a)`；定义包含归约、乘加、bias 和相关执行差异的误差

\[
e_p(a)=\widehat q_p(a)-q_p^*(a),\qquad
e_c(a)=\widehat q_c(a)-q_c^*(a).
\]

这里不预设具体 BLAS 归约树、FMA、线程调度或未经证明的 gamma 常数。若特征、mask、固定评分或状态含义也变了，必须另加其差项，不能继续使用下式。

**观察父 gap `m` 定义为两个保存输出字的精确有理差**，而不是再做一次 F64 减法：

\[
m=\widehat q_p(a_0)-\widehat q_p(b).
\]

于是实际候选 gap 满足精确恒等式

\[
\widehat q_c(a_0)-\widehat q_c(b)
=m+\delta^\top(\psi_{a_0}-\psi_b)
+e_c(a_0)-e_c(b)-e_p(a_0)+e_p(b).
\]

如果已有字段 `mhat=RN(qhat_p(a0)-qhat_p(b))`，还要加入 `m-mhat`；不能把另一次相减的舍入漏掉。规划点 `delta_plan` 若尚未存储，则还要加入 `(delta_stored-delta_plan)·(psi_a0-psi_b)`。

因此，`m + exact delta·psi >= margin` 只证明观察父中心的线性代理限制。它本身不证明候选的实际动作安全。准入需二选一：

- 有独立绑定实际 producer 与整个声明域的误差界，从而对上述四项组合给出有效下界并保留 tie 所需正间隔；或
- 在完整声明的有限状态/费用域上，以实际存储参数和原 producer 取得真正赢家，逐项核其落在已验证安全集合内。

第二种门只覆盖确实枚举的域。开发 177 全状态不代表其余 128、未来世界或任意连续 hidden 空间。仅验证父 occupancy 正的状态也不覆盖候选可能打开的新路径。数值误差界和赢家枚举都没有由本次合成资格提供。

## 2. 一个完全显式的 binary64 反例

考虑 round-to-nearest, ties-to-even 的逐次 binary64 运算：

\[
\operatorname{fl}(\operatorname{fl}(1+2^{-53})-1)=0,
\qquad 1+2^{-53}-1=2^{-53}\quad\text{（精确实数）}.
\]

把它作为动作 0 的评分，动作 1 的评分固定为 `2^-54`。理想实数 argmax 为 0，实际上述逐次归约的 argmax 为 1，均无平局。实际父 anchor 若取 1，其观察间隔是 `2^-54>0`。

再用另一**显式 toy producer**先加 `1+(-1)` 再加 `2^-53`，同样的权重和输入得到动作 0 分数 `2^-53`，实际赢家翻为 0。此时 `delta=0`，但四项误差差为 `-2^-53`，实际 anchor gap 为 `-2^-54`，恰好满足上一恒等式。这只说明为何 producer/误差口径不能省略；不声称实际 checkpoint、NumPy 或 BLAS 正在采用其中任何一种归约。

工程资格只检查这些显式标量操作的结果字；运行平台若不呈现声明的 binary64 结果，则资格失败并保留，不改变舍入模式追求通过。

## 3. 安全投影的精确 primal/dual 核验

令 `d` 为已保存旧 `direct_q147` 相对于同一父参数的精确坐标差；真实事件必须绑定两套参数的原字、顺序、特征和 A/b 来源。本补充不读取那些参数。固定连续代理可行集

\[
C=\{\delta:A\delta\ge b\},\qquad
P(\delta)=\tfrac12\|\delta-d\|_2^2.
\]

在 C 非空时，该闭凸集上的强凸目标存在唯一投影最优点 `delta_*`。对 `lambda>=0`，拉格朗日函数使用约束方向 `lambda^T(b-A delta)`，其无约束极小点是 `d+A^T lambda`，故 dual 为

\[
D(\lambda)=\lambda^\top(b-Ad)-\tfrac12\|A^\top\lambda\|_2^2.
\]

对于**已独立验证** `A delta>=b` 且 `lambda>=0` 的任意保存点，精确 gap 恒等式为

\[
P(\delta)-D(\lambda)
=\tfrac12\|\delta-d-A^\top\lambda\|_2^2
+\lambda^\top(A\delta-b)\ge0.
\]

弱对偶已足够给出 `0<=P(delta)-P(delta_*)<=gap`。强凸性与受限最优点的一阶变分条件给出

\[
\|\delta-\delta_*\|_2^2\le 2\,\mathrm{gap},
\qquad \|\delta-\delta_*\|_2\le\sqrt{2\,\mathrm{gap}}.
\]

无需假定求解器返回的 lambda 已最优，非零 gap 仍是有效上界；但两个可行性门缺一不可。特别是空 C 或不可行 delta 也可能算出代数式为零，不能仅凭零 residual/gap 准入。负 lambda 也不能当成合法 dual 点。这里的距离只约束**连续代理的唯一最优参数**，不量化 argmax 稳定性、真实价值、独立 law、泛化或全局 NDU 最优性。

未来真实核验应从原 F64 字重新解码 A/b/d/delta/lambda，或从绑定的 exact-rational 记录恢复，使用 Fraction 检查全部约束及上述恒等式；不得把浮点 Gram、浮点 residual 或近似可行点当作同一精确问题。若源输入中本来已有有理 margin，就保留其原有理值。

## 4. 严格 tie 与存储半径是独立门

原 first-legal/严格大于比较下，若不安全 b 的索引小于父 a0，观察父 gap 必为正。取 `epsilon=m/2` 必须在 Fraction 中完成，始终严格大于零。最小正 subnormal 父 gap `m=2^-1074` 的一半是 `2^-1075`；将它量化到 binary64 会变成零。若因此将保护约束变成非严格平局允许，较小索引的不安全动作可能获胜。

对不安全 b>a0，允许 margin=0；上述线性代理的零编辑仍可行。若额外加入 producer 误差缓冲或促进行动限制，则不能无条件沿用 `0 in C`。

原“投影不增欧氏范数”只在同一 C、精确投影、`0 in C` 时成立。实际保存后的更新必须重新从父/候选 F64 字计算

\[
\sum_{j=1}^{147}(\theta_{c,j}-\theta_{p,j})^2\le\rho^2
\]

并按原半径定义解码 rho；不把近似 norm 或可容忍误差当作预算通过。本次一维 toy 取父权重 1、连续更新与半径均为 `3*2^-54`；连续点恰在球上，保存 `1+3*2^-54` 到 F64 后成为 `1+2^-52`，实际更新严格超球。它演示存储门的必要性，不是实际 147 候选的越界观察。

## 5. 固定调用计数与 pooled 父阈值的联合充分性

以下只补已有 DAG 定理的适用合同。设终止有限 DAG、同一概率律/父策略，全部与终端收益和决策有关的 history 及累计 fee 已进入状态；固定的调用计数 `k(s,a)` 是事前声明的可加计数，父剩余计数值为 `V_K^0(s)`。一步计数优势定义为

\[
A_K^0(s,a)=k(s,a)+\mathbb E[V_K^0(S')\mid s,a]-V_K^0(s).
\]

若候选在全部新可达状态只选 `A_K^0<=0`，逆拓扑归纳保证期望总调用计数不增。父动作满足零优势。仅有父根 calls 汇总不能代替所需的全状态 `V_K^0`；若未保存，构造它就是新增计算，必须另冻并计费。本次不构造这些值。计数不增不推出墙钟、能耗、GPU 占用、货币价格或物理效用不增。

对固定的 world/root 混合权重 `w_i>=0, sum w_i=1` 和 `0<tau<=1`，选**混合父损失分布**的共同最优阈值 eta0。所有 world、状态和累计 fee 都用同一个 eta0，终端 hinge 为 `G=(-R-eta0)_+`。若同一新策略在完整声明域同时满足

\[
A_R^0\ge0,\quad A_G^0\le0,\quad A_K^0\le0,
\]

则各 world 的均值和调用计数按各自方向不恶化；对共同 hinge 求混合期望，进一步得到

\[
\operatorname{CVaR}_{\tau}(L_{\pi,\mathrm{pool}})
\le\eta_0+\tau^{-1}\sum_iw_i\mathbb E_\pi G_i
\le\operatorname{CVaR}_{\tau}(L_{\pi_0,\mathrm{pool}}).
\]

每 world 独立最优 eta_i 只支持各自风险结论，不能替代共同 pooled eta0。若优化域只是 development177，这条证明只支持事前指定的 177 世界混合，不能称为 305 全体、未来抽样总体或生产全局分布保证。图中的 world 标签只用于证明分组，并不授权给模型增加不可观察环境信息。

上述是充分条件而非必要条件，沿用旧证明中父 eta 保守反例。也不自动给出 R3 floor、另一 law 或额外硬约束。原 305 与 safe-anchor 科学协议全部不变；本补充没有注册新的物理成本或风险系数。

## 6. 一次微型工程资格的边界

拟议资格以 12 个固定合成检查覆盖：顺序和/argmax、误差恒等式、观察 gap 的额外舍入、subnormal 严格 margin、存储半径，以及 7 个至多二维的 primal/dual 正负夹具。输入全为公开常数和两份已保存文稿，未读取真实 checkpoint、世界、hidden、Q、teacher 或独立 law。

只用 Python 标准库 Fraction/struct 与显式标量 binary64 运算；不调用 optimizer、不迭代求解、不跑 BLAS、模型、DP 或随机抽样。数值资格证明的是这些固定例子与核验器拒绝逻辑，不证明实际 producer 的误差界或真实候选安全。正式执行要等协议、全部源与输入 hash 冻结后的一次授权；任何失败或 UNKNOWN 原样保留，不换 key 重跑。
