# 分段 renewal 的指数风险与倾斜状态传播

本节接续 [常率计数公式](STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md) 与 [随机发放构造](STOCHASTIC_RENEWAL_LIFT_ZH.md)。目标是精确计算一个明确的非线性统计量，而不以期望计数代替随机计数。计数在这里是被评价的观测量；它是否代表能耗、错误或任务损失，须由具体应用另行定义。

## 1. 跨段需要保留哪个状态

设外生 hazard 在区间 k 内为常数 h_k，长度为 Δ_k，恢复率 ρ>0，初始 N=0、ready 概率为 a_0。各 h_k 与时间划分均确定，η≥0 固定。定义两个未归一的加权质量：

\[
v_R(t)=E[e^{\eta N_t}1_{R_t=1}],\qquad
v_I(t)=E[e^{\eta N_t}1_{R_t=0}].
\]

区间内精确满足

\[
\dot v=A_\eta(h_k)v,\qquad
A_\eta(h)=\begin{pmatrix}-h&\rho\\he^\eta&-\rho\end{pmatrix}.
\]

因而整个历史的 MGF 是有序乘积

\[
M_T(\eta)=(1,1)e^{\Delta_{n-1}A_\eta(h_{n-1})}\cdots
e^{\Delta_0A_\eta(h_0)}(a_0,1-a_0)^\top.
\]

式中已经计入相邻区间计数通过 ready 状态形成的相关性。把每段未加权初态代入局部 MGF 后直接相乘，一般不等于上述乘积；仅保存普通 ready 概率不足以递推这个非线性量。

## 2. 两个有限变量的稳定表示

保持 `ell=log(v_R+v_I)` 与 `a_tilt=v_R/(v_R+v_I)`。初值为 `(0,a_0)`。对每段，以 a=a_tilt 代入常率公式，令 s=h+ρ、δ=expm1(η)、D=sqrt(s²+4hρδ)、λ=2hρδ/(D+s)、q=hδ[a−2ρ/(D+s)]/D、w=1−exp(−DΔ)。则

\[
\ell' =\ell+\lambda\Delta+\log(1+qw),
\qquad
a_{\rm tilt}'=
\frac{a e^{-D\Delta}+(\rho+a\lambda)w/D}{1+qw}.
\]

分母大于 1/2。倾斜生成元的非对角元非负，所以有限区间的转移矩阵非负、总加权质量为正；上述比值在 [0,1]。这是加权质量的归一化，未删除计数尾部或重新定义目标。

η=0 时，ell 恒为零，a_tilt 恢复为普通 ready 概率；`∂_η ell|_{η=0}=E N_T`。η>0 时，最终指数风险为 ell/η。均值可由未倾斜的普通递推另行计算，不能以倾斜概率替换普通均值方程中的 a。

## 3. 总导数与梯度使用范围

记局部 log 增量为 l(h,a,Δ,η)，新倾斜 ready 为 r(h,a,Δ,η)。这里恢复率 ρ 固定，本轮实现取 ρ=1/2；对其余任一参数 θ，区间链式法则为

\[
\partial_\theta\ell' =\partial_\theta\ell
+l_a\partial_\theta a+l_h\partial_\theta h
+l_\Delta\partial_\theta\Delta+l_\eta\partial_\theta\eta,
\]
\[
\partial_\theta a'=r_a\partial_\theta a+r_h\partial_\theta h
+r_\Delta\partial_\theta\Delta+r_\eta\partial_\theta\eta.
\]

局部算子在声明实数域内部解析；h=0、Δ=0 等概率域端点使用相应单侧参数导数。实现必须传播旧 a 的总导数，不能把每段起点当作常数。固定 η>0 时，指数风险对 h、a_0、时长的导数是最终 logMGF 导数除以 η；η=0 的风险值使用均值极限，不能进行 0/0。若 η 本身可学习，则其风险导数为 `(η·∂_η ell−ell)/η²`，零点的右导数为 `Var(N_T)/2`；这些极限需单独进行数值处理。若恢复率也可学习，两个链式式子分别补上 `l_ρ·∂_θρ` 与 `r_ρ·∂_θρ`。

该导数是精确外生区间 law 下的期望目标导数，不是对单条随机发放轨迹求普通导数。如果 h 由本神经元的随机历史反馈决定，或控制改变观测、事件 law 和区间选择，上述两变量外生递推不自动闭合。需要扩大状态或重新推导受控生成元。

## 4. 风险界与数值范围

若各段 0≤h_k≤1，则整体仍由神经总时间 T=ΣΔ_k 的率 1 提案 Poisson 计数支配。因此 η>0 时，`E N_T≤ell/η≤T·expm1(η)/η`；独立分段并非这个界的前提。

数值实现采用有理化 λ、expm1/log1p 和小时间处理。单段零初始 ready 的一阶项相消，不能仅凭等价公式就宣称浮点全域稳定。新的 [实现与独立资格](../../tools/hcsn/renewal_risk_20261229/) 只报告预先限定的 F64 输入和误差门；理论上的任意有限 η 与 F64 可表示范围分别成立。

这个算子补上连续状态、重复随机计数和一种非线性风险之间的可计算接口。它没有将完整 HCSN 模型、一般非 entropic NDU、随机 B 与计数的联合任务效用或全模型直接权重求解变成两变量问题。
