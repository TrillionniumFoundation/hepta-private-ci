# R356：以可交付质量为基准的 NDU Bellman 递推

状态：条件化推导已完成独立逐式复核，并显式补入风险参数非负域；没有替换旧 R349–R355 实验，也没有新增模型执行。

## 1. 负值贴现与精确等待费用

设当前立即交付质量 $G\in[-B,0]$，$\delta>0,\rho>\lambda\ge0$，
\[
H(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u.
\]
当 $G<0$，$H(G)<G$，所以没有真实改进、没有成本的确定性等待给出 $H^{-1}(G)>G$。这来自负值贴现，不能当成输出改进。

固定 $G$ 下，等待不优于交付的充要条件是
\[
H^{-1}(G-c)\le G
\iff c\ge-\delta\rho G-\delta\lambda\log\cosh G.
\]
令 $x=-G$，右式为 $\delta(\rho x-\lambda\log\cosh x)$，导数严格正。因此要对全部 $[-B,0]$ 同时成立，固定费用至少为
\[
c_{\rm idle}=\delta(\rho B-\lambda\log\cosh B).
\]
$\lambda>0,B>0$ 时，它大于原保守费用上界 $\delta(\rho-\lambda)B$。这不等于所有费用修补均不可能：若风险算子单调，$c=c_{\rm idle}$ 恰好满足 $-B-c=H(-B)$，仍可保持精确区间。该时间价格必须外生规定，不能冒充实测算力成本或看过结果后调整。

下面定义一个新偏好：贴现尚未获得的改进，保留当前可交付质量基准。

## 2. 状态与新算子

有限状态 $s$ 含当前真正可交付且满足硬约束的输出、内容状态、预算、时间及条件转移所需信息。外生固定评价 $g(s)\in[-B,0]$ 是立即 STOP 质量。未满足必需输出的状态不能免费 STOP；定理适用于已有可行 incumbent 的状态空间，生成前段需另行保证可行停止边界。

风险参数固定 $\beta\ge0$。行动有限，持续时间 $\delta(s,a)\ge\delta_{\min}>0$，全部成本 $c(s,a)\ge0$。质量单位、价格和评价标尺不能由被评价策略改动。设
\[
R_{\delta,P}(X)=\mathbb E_PX-\delta\beta\{\sqrt{1+\operatorname{Var}_P(X)/\delta}-1\}.
\]
固定核取单元素集合；鲁棒核集合 $\mathcal P(s,a)$ 非空紧，并对跨时间条件选择满足 rectangular。跨轨迹共享未知参数不会仅因写成 posterior state 就自动获得此性质。

在 $\mathcal D=\{V:g\le V\le0\}$ 上定义
\[
(TV)(s)=g(s)+\max\{0,\sup_a\inf_{P\in\mathcal P(s,a)}
H_{\delta(s,a)}^{-1}(R_{\delta(s,a),P}[V(S')-g(s)]-c(s,a))\}.
\]
令 $A=V-g$，括号里的 continuation 为 $A(S')+g(S')-g(s)$：实际质量改进加下一状态剩余改进价值。这是新的递归偏好，通常不是旧绝对值递推的代数改写，也不是普通期望累计奖励。

确定性平移满足 $R(X+b)=R(X)+b$，故风险项等于 $R[V(S')]-g(s)$。

## 3. 区间保持与无成本上界

记 $\psi_\delta(x)=\max\{0,H_\delta^{-1}(x)\}$。当 $x>0$，$0\le H_\delta^{-1}(x)\le x$；当 $x\le0$，$\psi_\delta(x)=0$。

若 $V\in\mathcal D$，因 $V(S')\le0$ 且风险惩罚、成本非负，
\[
R[V(S')-g(s)]-c\le-g(s),\qquad g(s)\le(TV)(s)\le0.
\]
所以 $T\mathcal D\subseteq\mathcal D$，只需真实成本非负，不需人为费用上界。较大成本使 STOP 更有吸引力。

## 4. 单调性与严格收缩

假设 $0\le\beta B\le1$。对固定 $p_i$ 和 $x_i\in[-B,0]$，记 $\mu=\sum_i p_ix_i$，$r=\sqrt{1+\operatorname{Var}(x)/\delta}$：
\[
\frac{\partial R}{\partial x_i}=p_i[1-\beta(x_i-\mu)/r]\ge0,\qquad
\sum_i\frac{\partial R}{\partial x_i}=1.
\]
故 $R$ 单调且在该盒上为 sup 范数的 1-Lipschitz 映射；沿两个向量的线段积分即可证明，线段保持在同一宽度 $B$ 的盒内。

固定 $s$ 的平移区间是 $[-B-g(s),-g(s)]$，宽度仍为 $B$。不同 $s$ 合并后覆盖 $[-B,B]$ 不要求把单调性条件误改为 $2\beta B\le1$。

当 $x>0,u=H_\delta^{-1}(x)>0$，$H_\delta'(u)\ge1+\delta\rho$。结合零处的连续截断，$\psi_\delta$ 在整个实轴上为 $1/(1+\delta\rho)$-Lipschitz。有限行动、紧核集合与连续风险值保证极值取得；单调连续的 $\psi_\delta$ 可与这些极值交换。于是
\[
\alpha=(1+\delta_{\min}\rho)^{-1}<1,\qquad
\|TV-TW\|_\infty\le\alpha\|V-W\|_\infty.
\]
$T$ 同时保持点态次序。紧连续行动的扩展还需转移、成本、持续时间与核集合映射的连续性条件；不由有限行动证明自动获得。

## 5. 有限期、无限期和误差界

有限期以 $V_T=g$ 为终端边界，逐步后向应用 $T_t$。单调性允许替换 continuation，rectangular 允许各节点最坏核拼接，因此有限状态/行动、紧核集合下后向归纳取得该递归偏好的全局最优策略。

时间齐次无限期中，$\mathcal D$ 在 sup 范数下完备。收缩映射给出唯一 $V^\star=TV^\star$，且
\[
\|T^nV_0-V^\star\|_\infty\le\alpha^n\|V_0-V^\star\|_\infty.
\]
从 $L_0=g,U_0=0$ 迭代，有
\[
L_n\le L_{n+1}\le V^\star\le U_{n+1}\le U_n,\qquad
\|U_n-L_n\|_\infty\le\alpha^nB.
\]
对任意 $V\in\mathcal D$，
\[
\|V-V^\star\|_\infty\le\|TV-V\|_\infty/(1-\alpha).
\]
若实现保持 $\mathcal D$ 且满足统一误差 $\|\widehat TV-TV\|_\infty\le\varepsilon$，
\[
\|\widehat T^nV_0-V^\star\|_\infty
\le\alpha^n\|V_0-V^\star\|_\infty+
\varepsilon(1-\alpha^n)/(1-\alpha).
\]
数值误差应覆盖转移估计、内层极值、风险值与逆函数；浮点 residual 本身不足以给出这一统一误差。

## 6. 纯等待不会制造价值

若行动确定性保持完整状态 $S'=s$，质量与信息不变，成本非负，则其候选为
\[
g(s)+\psi_\delta(A(s)-c)\le g(s)+A(s)=V(s).
\]
当 $A(s)>0$ 时，$\rho>0$ 使无成本纯等待也严格折减剩余优势；$A=0,c=0$ 时与 STOP 相等。时间流逝带来外部信息、预算、质量或转移变化的行动不属于恒等状态假设，它们可以有真实等待价值。

## 7. 与全模态系统的接口

encoder 提供 forward 初态；状态另带可交付 incumbent、可信质量、预算和条件信息。HIA 可执行有界状态更新、风险算子、逆函数与上下界传播。零持续时间极限不在本收缩结论内，需要独立连续时间分析。

活跃集公式仅覆盖固定联合线性暴露、线性成本的内层问题。行动改变非线性 decoder 或 $V(S')$ 时，需要完整条件联合转移，两个矩通常不足。R355 的单批图像/语音固定步长不建立这种转移，也不证明无限期控制已训练完成。

背景：Duffie and Epstein (1992), “Stochastic Differential Utility”, Econometrica 60(2):353–394，[作者版](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。STOP 锚定离散递推及其收缩证明为本轮单独构造。
