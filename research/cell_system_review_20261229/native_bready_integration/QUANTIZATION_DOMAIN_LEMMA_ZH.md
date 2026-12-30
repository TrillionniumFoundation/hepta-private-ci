# Q24 仿射 stem 的整数定义域与有限时域误差

## 命题及适用范围

以下结论针对同一输入冻结后、两条递推共享的非负实数系数序列。实数系数可以是实际 float32 系数的精确二进有理解释。它不是整个多层网络的等价性结论，也不包含改变输入后重新生成系数所造成的差异。

令 \(S=2^{24}\)，参考递推为

\[
b_{t+1}=d_t b_t+g_t r_t+c_t,\qquad
r_{t+1}=a_t r_t+h_t,
\]

其中所有系数非负，初始状态在 \([0,1]^2\)。每个系数都向下量化，例如
\(D_t=\lfloor Sd_t\rfloor\)，\(G_t=\lfloor Sg_t\rfloor\)，其余为 \(C_t,A_t,H_t\)。要求的是**实际原生整数定义域**

\[
D_t+G_t+C_t\le S,\qquad A_t+H_t\le S.
\]

原生整数状态按

\[
B_{t+1}=\left\lfloor
\frac{D_tB_t+G_tR_t+C_tS}{S}\right\rfloor,\qquad
R_{t+1}=\left\lfloor\frac{A_tR_t+H_tS}{S}\right\rfloor
\]

演化，初始值取 \(B_0=\lfloor Sb_0\rfloor,R_0=\lfloor Sr_0\rfloor\)。

以上整数约束仍须由宿主与已验证 HIA 核按各自合同检查；本命题不授权改变 HIA 的前置条件。对于商见证 ABI，宿主提供商，原生核重算分子并检查
\(qS\le N\le(q+1)S-1\)，因此被接受的商唯一等于 \(\lfloor N/S\rfloor\)。
这不意味着宿主的商生成已经迁入 HIA。

## 1. 真正执行的整数状态保持合法

若 \(0\le B_t,R_t\le S\)，则

\[
0\le D_tB_t+G_tR_t+C_tS
 \le (D_t+G_t+C_t)S\le S^2.
\]

所以 \(0\le B_{t+1}\le S\)。ready 分量同理。由归纳，全部实际整数状态始终处于原生域。分子上界为 \(S^2=2^{48}\)，也处于该核使用的 u64 范围内。

这里不要求实数系数满足 \(d_t+g_t+c_t\le1\) 或 \(a_t+h_t\le1\)。浮点系数的实数行和略大于 1，可以与其向下量化后的整数行和不超过 \(S\) 同时成立。前者影响参考轨迹的范围，后者决定本核实际整数状态是否保持合法；两种条件不可混为一谈。

## 2. 分量误差界不需要实数轨迹保持在单位方块

记 \(\widehat b_t=B_t/S,\widehat r_t=R_t/S\)，以及

\[
e^b_t=b_t-\widehat b_t,\qquad
e^r_t=r_t-\widehat r_t.
\]

初始误差非负并小于 \(1/S\)。由系数非负、系数向下量化和最终取整，归纳得到两个误差始终非负。

以 b 分量为例，将误差写成

\[
\begin{aligned}
e^b_{t+1}
={}&d_t e^b_t+g_t e^r_t
 +(d_t-D_t/S)\widehat b_t\\
&+(g_t-G_t/S)\widehat r_t
 +(c_t-C_t/S)+\tau_t,
\end{aligned}
\]

其中 \(0\le\tau_t<1/S\) 是最后一次向下取整误差。关键是系数量化误差乘上了**实际整数轨迹** \(\widehat b_t,\widehat r_t\)，而不是可能略超过 1 的参考轨迹。第 1 节已经证明这两个乘数均在 \([0,1]\)。因此

\[
\boxed{
0\le e^b_{t+1}
 \le d_t e^b_t+g_t e^r_t+\frac4S,\qquad
0\le e^r_{t+1}
 \le a_t e^r_t+\frac3S.
}
\]

这个结论对满足整数定义域的非负系数序列和任意有限步数成立，不要求某个全局行范数严格小于 1。可以按精确有理数递推上下界，避免用浮点容差掩盖越界。

设
\[
M_t=\begin{pmatrix}d_t&g_t\\0&a_t\end{pmatrix},
\quad \varepsilon=(4/S,3/S)^\mathsf T.
\]
则以分量次序有
\[
e_T\le M_{T-1}\cdots M_0 e_0+
\sum_{k=0}^{T-1}M_{T-1}\cdots M_{k+1}\varepsilon.
\]
空积取单位阵；矩阵顺序不能交换。参考状态还自动满足
\(0\le b_t\le1+e^b_t\) 与 \(0\le r_t\le1+e^r_t\)，无需错误地宣布它始终处于 \([0,1]^2\)。

## 3. 长期统一界是一个额外命题

若所有步满足 \(d_t+g_t\le\rho<1\) 与 \(a_t\le\rho\)，普通最大范数给出

\[
\|e_T\|_\infty
 \le \rho^T\|e_0\|_\infty
 +\frac4S\frac{1-\rho^T}{1-\rho}.
\]

若普通行和不能给出收缩，但仍有
\(\overline d=\sup d_t<1,\overline a=\sup a_t<1\)
和有限 \(\overline g=\sup g_t>0\)，可以选

\[
w=\frac{1-\overline d}{2\overline g},\qquad
\|(x,y)\|_w=\max\{|x|,|y|/w\}.
\]

此时矩阵诱导范数不超过
\[
q=\max\{(1+\overline d)/2,\overline a\}<1,
\]
一步误差项不超过
\(\max\{4,3/w\}/S\)，所以得到对应的几何界。
当 \(\overline g=0\) 时取 \(w=1\)。

若这些严格裕量不存在，例如实际 float32 的衰减系数等于 1，本节不能用于宣称长期统一收缩；第 2 节有限时域递推仍成立。恢复更多合法系数点与证明所有场景的长期统一收敛不是同一个结论。

## 4. float32 执行、多层输入变化与证据

本命题比较的是定点执行与同一实际系数的精确实数递推。实际 float32 乘加还具有算术舍入项。若其按同一系数执行，可另写
\[
u_{t+1}=M_tu_t+\omega_t
\]
并对绝对值作非负矩阵递推，再与第 2 节误差相加。使用实际轨迹观察到的小误差不等于已经证明所有 float32 操作序列的统一误差界。

若第二层系数由第一层输出重新生成，而两条第一层轨迹已经不同，就不再共享同一系数序列。此时需要额外的系数扰动界或独立全网络分析；实际同权重多层 logit/argmax 对照可单独报告为实验结果，不能自动套用本命题。

本文件是数学推导，不生成实验、native proof、采纳权限或 RSI 结论。对应两版宿主检查、实际系数网格、完整轨迹与错误商拒绝应以各自冻结源码及原始运行回执为准。

