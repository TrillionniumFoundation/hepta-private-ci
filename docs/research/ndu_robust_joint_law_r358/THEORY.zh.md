# R358：最坏联合律的凸结构与鲁棒输出组合

状态：Root推导已完成独立逐式复核；本稿没有运行新模型、SOCP、actor或数值参考。它解决R356已展示的具体障碍：概率集合的顶点枚举不能一般给出scaled-sqrt NDU的最坏联合律。

## 1. 固定问题与概率方的凸性

固定 $\delta>0,\beta\ge0$，有限场景的continuation值 $y_i\in[-B,0]$，完整概率向量 $p\in\Delta_n$。令
\[
\mu(p)=\sum_i p_i y_i,\quad \nu(p)=\sum_i p_i y_i^2,\quad
r(p)=\sqrt{1+(\nu(p)-\mu(p)^2)/\delta},
\]
\[
R(p)=\mu(p)-\delta\beta(r(p)-1).
\]
不确定集 $\mathcal P\subseteq\Delta_n$ 非空、紧、凸，并在本轮控制选择之前固定。这里的矩是continuation随机变量的矩；它们不是任意非线性continuation下可由原四模态边际均值/协方差替代的对象。

**命题L1。** $R$ 关于 $p$ 凸，因此在 $\mathcal P$ 上的最小值可在内部取得。

证明：对 $p_\theta=\theta p+(1-\theta)q$，
\[
\operatorname{Var}_{p_\theta}(y)
=\theta\operatorname{Var}_p(y)+(1-\theta)\operatorname{Var}_q(y)
+\theta(1-\theta)(\mu_p-\mu_q)^2.
\]
方差对概率是凹函数；平方根递增且凹，故 $r(p)$ 凹。线性均值减去非负倍数的凹函数给凸的 $R$。这解释了R356三点反例中端点风险相同而中点更低的现象；不能沿用“最坏情况必在顶点”的规则。

**命题L2。** 当 $\beta>0$，最优continuation一阶/二阶矩对 $(\mu_*,\nu_*)$ 唯一，但最优 $p$ 不必唯一。

证明：在凸开域 $\nu+\delta>\mu^2$ 上，写 $f(\mu,\nu)=\mu-\delta\beta(\sqrt{1+(\nu-\mu^2)/\delta}-1)$，有
\[
\nabla^2 f
=\beta\begin{pmatrix}
r^{-1}+\mu^2/(\delta r^3)&-\mu/(2\delta r^3)\\
-\mu/(2\delta r^3)&1/(4\delta r^3)
\end{pmatrix},
\quad
\det\nabla^2f=\frac{\beta^2}{4\delta r^4}>0.
\]
第一主子式也正，因此 $f$ 严格凸。$\mathcal P$ 的线性矩像是紧凸集，且实际方差非负，始终在该开域内；存在唯一最优矩对。多个概率可以有同一矩对，不能由此声称物理law可识别。$\beta=0$ 时退化为均值的线性最小化，本唯一性结论不适用。

## 2. 完整联合律上的锥规划表达

若 $\mathcal P$ 用线性等式/不等式描述，则下式是精确的凸锥规划重写：
\[
\begin{aligned}
\min_{p,\mu,\nu,s}\quad &\mu+\delta\beta-\delta\beta s\\
\text{s.t.}\quad &p\in\mathcal P,\quad
\mu=y^\top p,\quad \nu=(y\odot y)^\top p,\\
&s\ge0,\quad \mu^2+\delta s^2\le\delta+\nu .
\end{aligned} \tag{L3}
\]
最后一条可写为旋转二阶锥
\[
((\delta+\nu)/2,\ 1,\ (\mu,\sqrt{\delta}s))\in\mathcal Q_r,
\quad
\mathcal Q_r=\{(a,b,z):a,b\ge0,\ 2ab\ge\|z\|^2\}.
\]
对固定 $p$，可行 $s$ 的最大值是 $r(p)$；当 $\beta>0$，目标必在该最大值达到。当 $\beta=0$，目标不依赖 $s$，取 $s=0$ 总可行，最优值仍相同。这是精确实数重写；浮点锥求解器的成功状态不能直接替代数值误差上界。

## 3. 不依赖最优解精确取得的全局界

在任意可行 $p$ 处，
\[
d_i=\partial_{p_i}R(p)
=y_i-\frac{\beta}{2r(p)}(y_i^2-2\mu(p)y_i).
\]
这是沿单纯形切空间有效的一个ambient梯度；加同一常数不改变以下gap。令
\[
G_P(p)=d^\top p-\min_{q\in\mathcal P}d^\top q\ge0.
\]
凸函数的一阶支撑不等式立即给
\[
R(p)-G_P(p)\le\min_{q\in\mathcal P}R(q)\le R(p). \tag{L4}
\]
所以最坏律可用凸优化产生提案，再由一个线性优化子问题给出全局误差界，不需要相信局部迭代停止标签。

若 $\mathcal P=\{p:\ell_i\le p_i\le u_i,\sum_i p_i=1\}$，先核 $0\le\ell\le u$、$\sum\ell\le1\le\sum u$。线性子问题从 $\ell$ 出发，将剩余质量按 $d_i$ 由小到大分配，每项不超过 $u_i-\ell_i$。交换论证证明最优：若较贵项仍可向较便宜且未满项转移正质量，目标严格下降；无可交换对即满足最优条件。梯度并列不影响值。若另有共同边际或跨场景线性约束，须求对应完整LP；不能继续使用仅box-simplex的贪心。


## 4. 固定共同场景下的鲁棒输出组合

给定 $Q_i\in[-B,0]^d$，输出组合 $w$ 属于非空紧凸集 $\mathcal W\subseteq\Delta_d$，实际场景值严格按 $y_i(w)=Q_i^\top w$ 定义。费用 $c(w)$ 连续凸，且不由概率方选择。共同不确定集 $\mathcal P$ 不依赖 $w$。定义
\[
F(w,p)=E_p[y(w)]-\delta\beta
\left(\sqrt{1+\operatorname{Var}_p[y(w)]/\delta}-1\right)-c(w).
\]
这些条件是实质前件。它们允许affine费用及凸资源限制，但不把任意生成器、非线性质量评估或决策相关law自动视作该模型。

**命题L5。** $F$ 对 $w$ 凹、对 $p$ 凸，连续；存在鞍点，并且
\[
\max_{w\in\mathcal W}\min_{p\in\mathcal P}F(w,p)
=\min_{p\in\mathcal P}\max_{w\in\mathcal W}F(w,p)
=:v_{\rm rob}. \tag{L5}
\]

证明：对固定 $p$，令 $m_p=E_pQ,\Sigma_p=\operatorname{Cov}_p(Q)\succeq0$。有
\[
F(w,p)=m_p^\top w-\delta\beta
(\sqrt{1+w^\top\Sigma_pw/\delta}-1)-c(w).
\]
平方根项是增广向量 $(1,\Sigma_p^{1/2}w/\sqrt\delta)$ 的欧氏范数，故凸；其负数加线性项及 $-c$ 为凹函数。固定 $w$ 时，命题L1给概率方凸性。紧凸乘积域和连续性满足Sion原文Theorem3.4的条件，得到minimax等式。[Sion] 两侧最优值均取得；各自取最优 $w_*,p_*$，有
\[
F(w,p_*)\le v_{\rm rob}=F(w_*,p_*)\le F(w_*,p)
\quad(\forall w,p),
\]
即鞍点。$\Sigma_p$ 可以奇异，不需要人为添加ridge改变问题。

这里的 $p_*$ 是评估已冻结联合律不确定性的最坏方；actor只选择 $w$。不能把该最坏律解释为actor有权更改自然数据概率。

## 5. 两个线性子问题给全局组合gap

先设 $c$ 可微。对任意可行 $(w,p)$，写 $r=\sqrt{1+w^\top\Sigma_pw/\delta}$，
\[
a=\nabla_wF=m_p-\beta\Sigma_pw/r-\nabla c(w),
\]
\[
d_i=\partial_{p_i}F
=y_i(w)-\frac{\beta}{2r}(y_i(w)^2-2\mu\,y_i(w)).
\]
令
\[
G_W=\max_{v\in\mathcal W}a^\top(v-w),\qquad
G_P=d^\top p-\min_{q\in\mathcal P}d^\top q.
\]
两者非负。一阶凹支撑和凸支撑分别给
\[
\max_vF(v,p)\le F(w,p)+G_W,\qquad
\min_qF(w,q)\ge F(w,p)-G_P.
\]
因此
\[
F(w,p)-G_P\le v_{\rm rob}\le F(w,p)+G_W,\qquad
v_{\rm rob}-\min_qF(w,q)\le G_W+G_P. \tag{L6}
\]
这是全局组合误差界。算法可以输出任何可行提案；即使没有达到精确鞍点，两个线性子问题仍能界定它离全局最优还有多远。单纯形 $\mathcal W=\Delta_d$ 时，$G_W=\max_j a_j-a^\top w$；额外资源约束要用实际 $\mathcal W$ 的线性oracle。不可微凸费用可用任意合法费用次梯度替换，凹支撑论证不变。

若状态incumbent为 $g$，使用R356的
\[
H_\delta(A)=(1+\delta\rho)A+\delta\lambda\log\cosh A,\quad
\psi_\delta(s)=\max(0,H_\delta^{-1}(s)),\quad \rho>\lambda\ge0,
\]
则该状态的STOP锚定backup为 $g+\psi_\delta(v_{\rm rob}-g)$。在非负优势上 $H_\delta'\ge1+\delta\rho$，故整个clipped函数 $\psi_\delta$ 是 $(1+\delta\rho)^{-1}$-Lipschitz：
\[
0\le
\psi_\delta(v_{\rm rob}-g)-\psi_\delta(\min_qF(w,q)-g)
\le\frac{G_W+G_P}{1+\delta\rho}. \tag{L7}
\]
即使两个score跨过STOP阈值，该式仍成立。它比较的是保留STOP选择的候选组合价值，不授权在优势为零时继续无限计算。

## 6. 有向浮点区间实现

若独立内核只给 $F\in[F_L,F_U]$、$a\in[a_L,a_U]$、$d\in[d_L,d_U]$，且可行性已独立核对，由 $w,p$ 及两可行集的坐标非负，
\[
\overline G_W=\max_{v\in\mathcal W}a_U^\top v-a_L^\top w,\quad
\overline G_P=d_U^\top p-\min_{q\in\mathcal P}d_L^\top q
\]
是保守gap上界。两式非负；用当前可行点代入相应线性oracle即可看到这一点。于是
\[
F_L-\overline G_P\le v_{\rm rob}
\le F_U+\overline G_W,\quad
v_{\rm rob}-\min_qF(w,q)
\le(F_U-F_L)+\overline G_W+\overline G_P. \tag{L8}
\]
若两组梯度区间对应同一真实 $F$ 与同一可行点，还可直接由L6加强为
\[
v_{\rm rob}-\min_qF(w,q)\le\overline G_W+\overline G_P.
\]
这里真实 $F(w,p)$ 在两侧相消，所以不必再加 $F_U-F_L$；上面的较宽式仍成立。若梯度来自不同模型或参数点，必须另计其误差，不能用该相消掩盖。

对box-simplex，不必对有重叠的梯度区间猜真实排序；对明确的下端系数解线性最小化即可。若线性oracle本身近似，必须给其相应方向的合法界，不能把一个可行LP点的目标值当最小值下界。

要用于多步Bellman误差传播，该局部保证必须覆盖每个允许状态和整个合法continuation类，且算子保持值域与单调性。只核某一次候选的gap，不能直接填入R357的uniform operator error定理。完整概率置信集合的覆盖、校准及跨状态矩形性仍是独立统计前件。


## 7. 解析内部最坏律与退化协方差检查例

沿用R356反例，$\delta=\beta=1$，$y=(-1,-10/17,0)$，
\[
P_0=(0,1,0),\quad P_1=(8/17,0,9/17),\quad
p_t=(1-t)P_0+tP_1,\quad0\le t\le1.
\]
有 $\mu_t=(-10+2t)/17$、$\operatorname{Var}_t=(76t-4t^2)/289$，两端点风险均为 $-10/17$。导数为零等价于
\[
\sqrt{1+(76t-4t^2)/289}=(19-2t)/17,\quad t^2-19t+9=0.
\]
右端在整个区间为正，平方无符号伪解。唯一内解及最小值是
\[
t_*=(19-5\sqrt{13})/2,\qquad
\min_{0\le t\le1}R(p_t)=(26-10\sqrt{13})/17.
\]
矩随 $t$ 非常数，L2的严格凸性给全局唯一最小点；该值严格低于两顶点值。这是本轮推导，尚未作为新的数值实验执行。

另一全局鞍点例取 $Q_1=(-1,0),Q_2=(0,-1)$，$\mathcal W=\Delta_2,\mathcal P=\Delta_2,c=0,\delta=\beta=1$。在 $w=p=(1/2,1/2)$，两个场景值都为 $-1/2$、$r=1$，两个线性gap都为0，故 $v_{\rm rob}=-1/2$。其协方差奇异，仍适用L5–L8；它检验实现没有依赖不必要的矩阵可逆性。

## 8. 实现与原目标的边界

先固定共同场景、完整概率约束、可行组合和费用单位，再分别产生提案与独立核验gap。固定 $p$ 时，R356支撑公式可提供 $w$ 提案；固定 $w$ 时，L3或凸迭代可提供 $p$ 提案。L6/L8量化每次提案离全局值的距离；预算耗尽而gap过大时仍为未完成，不能将优化器停止标签当成最优。

四输出、至多13共同原子的已声明接口中，矩/协方差直接工作为 $O(nd^2)$，单纯形组合oracle为 $O(d)$，box-simplex概率oracle为 $O(n\log n)$。这是条件数值核的工作量，不包括生成场景的encoder/body/decoder、评价和数据采集费用。HIA适合实现有界数组、共同原子矩、平方根包围、线性oracle与gap传播；原生二进制和浮点语义仍须分别验证。

以下情形不自动满足本稿前件：非线性decoder或模态互补使实际 $y_i(w)$ 非仿射；不确定集依赖控制而不再是固定乘积域；费用或资源约束非凸/离散；动作使用不同clock/profile；概率和质量只是模型自评而未校准；优化变量包括非凸的encoder、HCSN主体或decoder参数。

因此本稿给出可全局求解并量化误差的条件输出组合子问题。完整全模态训练仍须接合encoder充分性、受控law学习、真实质量与全成本，以及与组合子问题一致的全局参数更新。

## 原始来源

[Sion] Maurice Sion, “On general minimax theorems,” *Pacific Journal of Mathematics* 8(1), 171–176 (1958). DOI：https://doi.org/10.2140/pjm.1958.8.171 。出版方原文：https://msp.org/pjm/1958/8-1/pjm-v8-n1-p14-p.pdf 。

Root已打开原文并读取Theorem3.4及其条件。该文提供一般minimax定理；L1–L4、特定NDU条件接合、全局gap、STOP转换、区间实现和内部最坏律解析式是本稿逐式推导。独立复核已完成；报告与原稿/可选加强patch一并保留。
