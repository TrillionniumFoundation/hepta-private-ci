# 非退化噪声下的终端硬约束：一个可解析的随机 LQ 例子

日期：2026-12-19。结论仅针对下述标量系统与适应平方可积控制；这是标准随机控制结构的具体推导，不是新的普适 PFT 定理。

## 1. 模型、信息与约束必须先确定

令 \(W\) 是相对于过滤 \((\mathcal F_t)\) 的标准 Brownian motion，\(T>0\)、\(a\in\mathbb R\)、\(\sigma\ne0\) 为确定常数：

\[
dX_t=u_t\,dt+\sigma\,dW_t,\qquad X_0=0,
\qquad u\text{ 渐进可测},\quad \mathbb E\!\int_0^T u_t^2\,dt<\infty.
\]

“期望命中” \(\mathbb E X_T=a\)、“几乎必然命中” \(X_T=a\) a.s. 与有限终端罚项是三个不同问题。知道目标数值并没有使第二种约束自动可行。

## 2. 有限能量不能实现确定的随机终点

假设存在上述控制使 \(X_T=a\) a.s.。固定 \(t<T\)，记 \(h=T-t\)。适应性与 Brownian 增量独立性给出

\[
0=\mathbb E[X_T(W_T-W_t)]
=\int_t^T\mathbb E[u_s(W_s-W_t)]\,ds+\sigma h.
\]

对 \(s<t\)，控制与未来增量的乘积期望为零；对 \(s\ge t\)，\(W_T-W_s\) 的条件期望为零。这些交换由控制的平方可积性与 Cauchy–Schwarz 保证。再在 \([t,T]\times\Omega\) 上使用 Cauchy–Schwarz，

\[
|\sigma|h\le
\left(\mathbb E\!\int_t^T u_s^2\,ds\right)^{1/2}
\left(\int_t^T(s-t)\,ds\right)^{1/2}
=\frac h{\sqrt2}\left(\mathbb E\!\int_t^T u_s^2\,ds\right)^{1/2}.
\]

因此每个 \(t<T\) 都必须满足 \(\mathbb E\int_t^T u_s^2ds\ge2\sigma^2\)。然而总能量有限意味着此尾积分在 \(t\uparrow T\) 时趋零，矛盾。证明只用了适应性、独立增量与平方可积性，**不需要 Girsanov 或额外指数可积假设**。

## 3. 期望约束与桥控制

仅约束 \(\mathbb E X_T=a\) 时，

\[
\frac12\mathbb E\!\int_0^T u_t^2dt\ge\frac{a^2}{2T},
\qquad u_t=\frac aT
\]

达到等号，但其 \(\operatorname{Var}(X_T)=\sigma^2T\)。所以有限的期望匹配成本并不提供逐样本终点保证。

形式上的桥控制为 \(u_t=(a-X_t)/(T-t)\)，\(t<T\)。显式解给出

\[
X_t=\frac{at}{T}+\sigma(T-t)\int_0^t\frac{dW_s}{T-s},\quad
\mathbb E u_t^2=\frac{a^2}{T^2}+\frac{\sigma^2t}{T(T-t)}.
\]

由此，对 \(0<\varepsilon<T\)，截至 \(T-\varepsilon\) 的期望运行能量恰为

\[
\frac12\mathbb E\!\int_0^{T-\varepsilon}u_t^2dt
=\frac{a^2(T-\varepsilon)}{2T^2}
+\frac{\sigma^2}{2}\left[\log\frac T\varepsilon-1+\frac\varepsilon T\right]
\longrightarrow\infty.
\]

桥的终点误差可以在极限消失，整个区间的控制却不属于前述有限能量类；这与第2节不矛盾。

## 4. 有限罚项：值函数与 FBSDE 都能显式求出

对 \(\kappa>0\)，考虑

\[
\inf_u\;\mathbb E\left[\frac12\int_0^T u_t^2dt+
\frac\kappa2(X_T-a)^2\right].
\]

令 \(D_t=1+\kappa(T-t)\)、\(P_t=\kappa/D_t\)，则

\[
P'_t=P_t^2,\quad P_T=\kappa,\qquad
V(t,x)=\frac12P_t(x-a)^2+\frac{\sigma^2}{2}\log D_t,
\qquad u_t^*=-P_t(X_t-a).
\]

代入 HJB 可逐项抵消；等价地，对任一可容许控制用 Itô 公式并取期望，得到精确完成平方恒等式

\[
\mathbb E\left[\frac12\int_0^T u_t^2dt+\frac\kappa2(X_T-a)^2\right]
=V(0,0)+\frac12\mathbb E\!\int_0^T[u_t+P_t(X_t-a)]^2dt.
\]

有限 \(\kappa\) 下 \(P\) 有界，显式最优控制平方可积，故确实达到全局最小值。取 Hamiltonian 的运行成本加伴随乘 drift 约定，对应 FBSDE 是

\[
dX_t=-p_t\,dt+\sigma\,dW_t,\quad X_0=0,\qquad
dp_t=z_t\,dW_t,\quad p_T=\kappa(X_T-a),
\qquad p_t=P_t(X_t-a),\quad z_t=P_t\sigma.
\]

这已包含已知动力学、代价、过滤信息与指定终端函数。伴随的 \(z_t\) 不等于值过程的鞅系数：后者为 \(Z_t=\sigma V_x=\sigma p_t\)。这些关系没有把未知参数场的辨识问题自动解掉。[随机最大值原理的原始工作][Peng] 提供一般伴随框架；此处各式由本例直接推导，不将本例的不可达性归作该论文的原文定理。

## 5. 终端统计、能量与奇异极限

最优过程满足

\[
X_t-a=D_t\left[-\frac a{D_0}+\sigma\int_0^t\frac{dW_s}{D_s}\right].
\]

记 \(d=1+\kappa T\)，可直接算出

\[
b_\kappa:=\mathbb E(X_T-a)=-\frac ad,\quad
v_\kappa:=\operatorname{Var}(X_T)=\frac{\sigma^2T}{d},\quad
\mathbb E(X_T-a)^2=\frac{a^2}{d^2}+\frac{\sigma^2T}{d}.
\]

相应运行能量、罚项及总成本分别为

\[
E_\kappa=\frac{a^2\kappa^2T}{2d^2}
+\frac{\sigma^2}{2}\left[\log d-\frac{\kappa T}{d}\right],\qquad
B_\kappa=\frac\kappa2(b_\kappa^2+v_\kappa),
\]

\[
E_\kappa+B_\kappa=V(0,0)
=\frac{a^2\kappa}{2d}+\frac{\sigma^2}{2}\log d.
\]

当 \(\kappa\to\infty\)，终点 MSE 趋零，但 \(E_\kappa\) 与总成本对数发散，且

\[
\mathbb E p_T=-\frac{a\kappa}{d}\longrightarrow-\frac aT,\qquad
\operatorname{Var}(p_T)=\frac{\sigma^2\kappa^2T}{d}\longrightarrow\infty.
\]

因此残差趋零既不推出伴随趋零，也不提供一个平方可积的硬约束控制极限。罚项自身趋于 \(\sigma^2/2\)，发散来自运行能量。有限 \(\kappa\) 的 FBSDE 有显式解，与其硬终端极限在指定可容许类中不可行可以同时成立。

## 6. 固定闭式求值及适用边界

预先固定 \(a=T=\sigma=1\)、\(\kappa\in\{1,4,16,256,4096,65536\}\)。同目录 `check_stochastic_terminal_constraint.py` 只用 Python 标准库求上述闭式值，并以 \(5\times10^{-14}\max(1,|V(0,0)|)\) 的门核对运行能量加罚项等于总成本。数值表与计算源、本文 SHA 保存在 `STOCHASTIC_TERMINAL_CONSTRAINT_VALUES.json`。这是六点闭式代数检查，没有随机路径模拟、模型前向、训练、云任务或新实验数据；数值表不替代上面的证明。

该不可行性依赖持续到终点的非零常数扩散、线性标量动力学、适应性与期望有限平方能量。它不覆盖噪声衰减、控制扩散、重置或脉冲控制，也不否定确定性参数编辑及本轮确定性模型前向实验。与已审阅的 [PFT 控制正文][PFT-control] 相连时，应先指定控制对象和随机性，再区分目标观测、终端代价、伴随与可达性，不能仅由已知输入／输出直接写出一个可行的随机硬边界。

[Peng]: https://epubs.siam.org/doi/abs/10.1137/0328054
[PFT-control]: https://github.com/TrillionniumFoundation/hepta-papers/blob/9c214f2933d48e2bddb15534040437ea9d6b1990/papers/LLM_theory/source/sections/05_feedback_control.tex
