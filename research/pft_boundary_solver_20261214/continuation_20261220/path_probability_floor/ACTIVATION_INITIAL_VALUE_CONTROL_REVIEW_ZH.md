# 激活初值、深度控制与参数场边界：数学核对

2026-12-20（America/New_York）。本说明审查把输入编码视为激活初值的控制表述，以及一个可完全求解的标量例子。它是标准控制与加权最小范数原理的应用，没有运行新的模型或实验。

## 1. 激活是状态，权重是控制

可以取 $h(0)=\operatorname{Enc}(x)$ 为真正的初值，以深度或指定控制时间 $s\in[0,T]$ 组织
\[
\dot h_s=f(h_s,\Theta_s),\qquad
\operatorname{Dec}(h_T)=y,
\qquad
J(\Theta)=\frac12\int_0^T\|\Theta_s-\Theta_s^0\|_{Q_s}^2\,ds.
\]
这里 $\Theta_s^0$ 是选择目标中的先验参数场，与激活初值不是同一个对象。已知输入和输出仍需要指定编码器、解码器、动力学、可写控制空间、度量和先验，才能定义要选的参数场。

令 $Q_s$ 为与状态无关的正定度量，Hamiltonian 为
\[
\mathcal H_s=\tfrac12\|\Theta_s-\Theta_s^0\|_{Q_s}^2+p_s^\top f(h_s,\Theta_s).
\]
在状态/端点映射具有所需可微性、积分与解存在条件，并有正常乘子和适当端点约束资格时，内点控制的必要条件为
\[
\dot p_s=-D_hf(h_s,\Theta_s)^\top p_s,\quad
p_T=D\operatorname{Dec}(h_T)^\top\lambda,\quad
Q_s(\Theta_s-\Theta_s^0)+D_\Theta f(h_s,\Theta_s)^\top p_s=0.
\]
端点约束取 $\operatorname{Dec}(h_T)-y=0$，上述乘子符号与此一致。一般非线性问题中，这些条件不自动充分，也未必给出显式权重公式；状态、伴随、终端乘子和控制仍然耦合。若只能使用异常乘子，不能直接将目标乘子归一为 1。控制受限时，应使用相应的 Hamiltonian 最小化或法锥条件。若 $Q_s$ 依赖状态，或另有状态 running cost，则伴随方程必须加入这些项的状态导数。

## 2. 标量问题的完整条件

考虑
\[
\dot h_s=\theta_s h_s,\qquad h_0=x,\qquad h_T=y,
\qquad J=\frac12\int_0^T q(s)(\theta_s-\theta_s^0)^2\,ds.
\]
假定 $0<T<\infty$；$q$ 可测，$0<q(s)<\infty$ 几乎处处；
\[
0<A:=\int_0^T q(s)^{-1}\,ds<\infty;
\]
先验 $\theta^0\in L^1[0,T]$。可行控制空间定义为
\[
\delta:=\theta-\theta^0\in L^2(q(s)ds).
\]
不需要额外要求先验本身属于 $L^2(qds)$，因为目标只惩罚差值。加权 Cauchy–Schwarz 给出
\[
\int_0^T|\delta|\,ds
\le\left(\int_0^Tq\delta^2ds\right)^{1/2}A^{1/2}<\infty.
\]
因此每个允许控制都属于 $L^1$，状态方程有唯一绝对连续解
\[
h_s=x\exp\!\left(\int_0^s\theta_u\,du\right).
\]
这同时规定了不可达情形，避免用不允许的奇异控制跨越零点。

## 3. 同号非零端点的唯一最小能量解

若 $xy>0$，定义
\[
b=\log(y/x)-\int_0^T\theta_s^0\,ds.
\]
端点约束精确等价于 $\int_0^T\delta_sds=b$。再次应用 Cauchy–Schwarz：
\[
b^2\le A\int_0^Tq\delta^2ds.
\]
等号条件是 $\sqrt q\,\delta$ 与 $1/\sqrt q$ 成比例。因此
\[
\boxed{\theta_s^*=\theta_s^0+\frac{b}{Aq(s)}},\qquad
\boxed{J^*=\frac{b^2}{2A}}.
\]
该候选满足积分约束，属于 $L^2(qds)$ 的允许增量，且由 $q>0$ 的严格凸性，在几乎处处意义下唯一。这是整个标量控制问题的全局最优结论，并非仅凭驻点方程断言最优。

状态从不为零；其绝对值在有限区间有正下界。取
\[
p_s=-\frac{b}{A h_s^*},\qquad
\lambda=p_T=-\frac{b}{Ay}.
\]
则 $p_sh_s^*=-b/A$，$p$ 绝对连续，$\dot p=-\theta^*p$，且
\[
q(s)(\theta_s^*-\theta_s^0)+p_sh_s^*=0.
\]
这些式子给出了正确的伴随边界与符号。$b=0$ 时先验已经满足端点，最优增量、伴随和该乘子都为零。

## 4. 零点和符号边界

| 初末状态 | 在上述允许控制空间中的结论 |
|---|---|
| $x\ne0$ 且 $xy>0$ | 上述公式给出唯一最优参数场，几乎处处意义下唯一。 |
| $x\ne0,y=0$ | 不可达；有限 $L^1$ 控制的指数不等于零。 |
| $xy<0$ | 不可达；状态符号保持不变。 |
| $x=0,y\ne0$ | 不可达；唯一状态轨迹恒为零。 |
| $x=y=0$ | 所有允许控制满足状态端点，最优选择仍唯一为 $\theta^0$，能量为零；不可使用对数或含 $1/y$ 的公式。 |

非零端点例子中，若不指定最小能量选择目标，仅有 $x,y$ 只固定控制的一个积分，存在无穷多个控制场。加入先验和度量选出唯一代表，不等于恢复原先真实产生输出的历史权重。

## 5. 对当前研究的含义

用户所说的 input initial value 可以严谨地对应 $h_0=\operatorname{Enc}(x)$，无需把它误当作权重初值。上述标量例子也明确展示了输出边界如何确定一个乘子，再选择参数场。但一般 Transformer 的状态方程、层离散化、多轨迹约束和随机过程不会自动化约为一个积分约束；同样的闭式解不能直接外推。这个例子不改变既有真实模型、匹配读出对照或 HIA 的验收范围。
