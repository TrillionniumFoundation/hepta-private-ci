# 有限校准惩罚的条件速率及一个无乘子反例

本节补充 EXACT_CALIBRATION_AND_TRANSFER_ZH.md 的惩罚极限。仅做解析推导；没有加载模型、读取数组成员、运行求解器或修改四个 κ 的实际协议。

## 1. 适用条件与记号

沿用 U∈R^{d×q}、E(U)=tr(UᵀQU)/2、Q≻0，C 为非空闭凸可行集。
令 U∞ 是 C∩ker R 上的最小能量解，Uκ 是 C 上 E+κK 的极小点。
假定硬保留可行。父 logits 有限，可写集合 S 是非空真子集，校准行数 m≥1。

原推导给出能量球 E(Uκ)≤E∞，以及在该球相应 logit 线段上成立的 Hessian 下界常数 c>0。
具体可取

\[
c=\min_i\left[p_{i,F}^0\min_{s\in S}p_{i,s}^0
\exp\!\left(-3\|r_iL^{-T}\|_2\sqrt{2E_\infty}\right)\right],
\qquad Q=LL^\top.
\]

这里 c 可非常小。下列速率是有明确常数和额外假设的定理，不是对当前实验收敛速度的测量。

额外假设：存在有限矩阵 Λ 和 n∞∈N_C(U∞)，使

\[
QU_\infty+R^\top\Lambda+n_\infty=0.
\tag{1}
\]

采用法锥约定
\(N_C(U)=\{n:\langle n,V-U\rangle_F\le0,\ V\in C\}\)。
(1) 是把 RU=0 当作单独等式时的有限拉格朗日乘子条件。
它不由“C 闭凸且硬可行”自动推出。适当的相对 Slater 条件是保证乘子存在的一种额外条件。

## 2. 关键变分不等式

记 Dκ=Uκ−U∞、Vκ=RUκ。
从沿线段积分校准 KL 的 Hessian，且 RU∞=0，得到

\[
\langle\nabla K(U_\kappa),D_\kappa\rangle_F
\ge\frac c m\|V_\kappa\|_F^2.
\tag{2}
\]

因为 E+κK 在全空间可微，Uκ 的最优性给出某个 nκ∈N_C(Uκ)，满足

\[
QU_\kappa+\kappa\nabla K(U_\kappa)+n_\kappa=0.
\]

将它与 (1) 相减、和 Dκ 做内积，并用法锥的单调性
\(\langle n_\kappa-n_\infty,D_\kappa\rangle_F\ge0\)，得

\[
\boxed{
\|D_\kappa\|_Q^2+
\frac{\kappa c}{m}\|V_\kappa\|_F^2
\le \langle\Lambda,V_\kappa\rangle_F
\le\|\Lambda\|_F\|V_\kappa\|_F .
}
\tag{3}
\]

符号由 (1) 的乘子定义固定。此结论没有把有限 κ 的 Uκ 误当作硬可行解。

## 3. 明确的有限 κ 上界

对 κ>0，由 (3) 直接得到

\[
\boxed{\quad
\|RU_\kappa\|_F\le
\frac{m\|\Lambda\|_F}{c\kappa},\qquad
\|U_\kappa-U_\infty\|_Q^2
\le\frac{m\|\Lambda\|_F^2}{4c\kappa}.
\quad}
\tag{4}
\]

第一项是校准 logit 残差 O(κ⁻¹)，第二项只给出参数距离 O(κ⁻¹/²)。
不能把后一项直接改写成参数距离 O(κ⁻¹)。

对完整 softmax 的 Hessian，有全局谱上界 1/2：
对任意完整 logit 方向 v，
\(\operatorname{Var}_p(v)\le\operatorname{osc}(v)^2/4
\le\|v\|_2^2/2\)。
只在 S 上有非零分量时同样成立。因此

\[
K(U)\le\frac1{4m}\|RU\|_F^2,
\]

从而

\[
\boxed{\quad
K(U_\kappa)\le
\frac{m\|\Lambda\|_F^2}{4c^2\kappa^2},
\qquad
\kappa K(U_\kappa)\le
\frac{m\|\Lambda\|_F^2}{4c^2\kappa}.
\quad}
\tag{5}
\]

另由 E 的精确二次展开及 n∞ 的法锥不等式，

\[
E_\infty-E(U_\kappa)
\le \langle\Lambda,RU_\kappa\rangle_F
-\frac12\|U_\kappa-U_\infty\|_Q^2
\le \frac{m\|\Lambda\|_F^2}{c\kappa}.
\tag{6}
\]

原先无需有限乘子的
\(U_\kappa\to U_\infty\)、\(\kappa K(U_\kappa)\to0\)
仍然成立；(4)–(6) 则明确依赖 (1)。
Λ 未取得有效界时，这些式子不能当成可执行的 κ 预算。

## 4. 去掉有限乘子条件，速率确实可以变慢

下面只构造一个一般闭凸问题，说明额外条件的必要区别。它不是本次固定路径 L 的实例，也没有涉及实际 Transformer。

令 U=(x,y)，Q=I₂，

\[
C=\{(x,y):y\ge(x-1)^2\},\qquad R=(0,1).
\]

硬约束 y=0 强制 U∞=(1,0)，故 E∞=1/2。
取二元词表、父分布 (1/2,1/2)、只编辑其中一个 token 的 logit，位移是 y。
这时完整分布 KL 恰好为

\[
K(x,y)=\log\cosh(y/2).
\tag{7}
\]

在 (1,0) 处，法锥与 RᵀΛ 都只有竖直分量，而 QU∞=(1,0) 有非零水平分量。
所以 (1) 中的有限乘子不存在。

因为 y≥0 时 E+κK 随 y 严格增加，极小点满足
\(y=(x-1)^2\)。
写 δκ=1−xκ，则唯一极小点有 0<δκ<1，并满足

\[
-1+\delta_\kappa+2\delta_\kappa^3+
\kappa\delta_\kappa\tanh(\delta_\kappa^2/2)=0.
\tag{8}
\]

硬可行比较给出 δκ→0；又
\(\tanh(\delta_\kappa^2/2)\sim\delta_\kappa^2/2\)，所以

\[
\delta_\kappa\sim(2/\kappa)^{1/3},\qquad
\|RU_\kappa\|_F=y_\kappa
\sim(2/\kappa)^{2/3}.
\tag{9}
\]

进而

\[
K(U_\kappa)\sim
\frac{2^{4/3}}{8}\kappa^{-4/3},\qquad
\kappa K(U_\kappa)\sim
\frac{2^{4/3}}8\kappa^{-1/3}\to0.
\tag{10}
\]

参数距离为 Θ(κ⁻¹/³)，校准位移为 Θ(κ⁻²/³)。
它们分别慢于 (4) 中的 κ⁻¹/² 与 κ⁻¹，但仍满足无乘子的原极限定理。
这个例子排除了仅凭闭凸、强凸运行能量与硬可行，就无条件声称 (4)–(6) 的做法。

## 5. 对本轮研究的使用边界

四个有限 κ 的实测值只能报告各自真实的能量、校准 KL、标签 NLL、保护残差和求解残差。
要援引本节的更强速率，还需核验有限乘子条件，给出有效 Λ 和 c 的界，并核验相应固定特征假设。
即便这些条件全满足，它们也只控制指定固定校准面板；新特征仍需原文的投影残差项。
本节不证明全模型权重可从一组输入输出唯一恢复，也不提供去中心化训练速度或通信成本的实测证据。
