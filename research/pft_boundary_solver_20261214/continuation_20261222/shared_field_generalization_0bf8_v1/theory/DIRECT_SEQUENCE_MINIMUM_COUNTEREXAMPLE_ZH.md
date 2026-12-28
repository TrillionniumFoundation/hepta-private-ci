# 两时点反例：逐列最小 logit 扰动不等于最小头变化

日期：2026-12-22。本文是 [DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md](DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md) 第5节的显式代数反例。没有执行实验。

取两个词、两个 hidden 坐标、两个时点，无保护约束：

\[
H=U=\begin{pmatrix}1&1\\0&1\end{pmatrix},
\qquad
W_0=\begin{pmatrix}0&.45\\0&-.45\end{pmatrix}.
\]

两时点目标都是词1，要求 margin κ=1。父模型的两列 logits 分别为 (0,0)ᵀ 和 (.45,−.45)ᵀ；目标相对词2的 margin 分别是0和.9。

逐列 water filling 的唯一最小 logit 增量为

\[
D=\begin{pmatrix}.5&.05\\-.5&-.05\end{pmatrix}.
\]

U 满秩，因此满足这个固定 D 的唯一增量为

\[
A_{\rm fixed}=DU^{-1}
=\begin{pmatrix}.5&-.45\\-.5&.45\end{pmatrix},
\qquad
\|A_{\rm fixed}\|_F^2=.905.
\]

但选择

\[
A_{\rm margin}=\begin{pmatrix}.5&0\\-.5&0\end{pmatrix}
\]

会使最终两个 margin 分别为1和1.9，二者都合格，而其 Frobenius 范数平方仅 .5。

这也确实是联合 margin 问题的全局最小解：令增量两行之差为 w=(w₁,w₂)。约束为 w₁≥1、w₁+w₂≥.1。固定 w 时，最小头范数由两行分别取 w/2、−w/2 达到，Frobenius 范数平方为 ‖w‖²/2。w₁≥1 给范数平方下界 .5，而 w=(1,0) 可行并达到下界。

因此，即便 U 满秩且所有等式精确成立，“每列最小 logit 扰动 + 端点最小范数伪逆”仍可能严格大于联合 margin-QP 的最小头变化。固定端点等式解的最优性完全正确；把该最优性扩大到所有满足文本 margin 的端点则是错误的。

这个反例不涉及未见数据，也不表明任何已运行案例一定存在同样的差距。它只排除不加条件的全局最小头变化主张。
