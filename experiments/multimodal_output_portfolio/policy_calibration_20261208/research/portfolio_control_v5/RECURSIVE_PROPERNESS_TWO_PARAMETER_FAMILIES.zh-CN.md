# 两个递归 properness 通式：结果层与生成粒子层的偏差方向相反

本附录延伸前两个精确反例，不修改已交审的证明、任何实验源或目标。取 harmonic inverse 聚合

\[
g(z)=\frac{z}{\beta+iz},\qquad
g'(z)=\frac{\beta}{(\beta+iz)^2},
\quad \beta>0,\quad i\ge0.
\]

当 i>0 时，g 严格递增且严格凹。以下所有报告都在目标 Y 揭示前提交；区别在于非线性 g 作用在哪个条件风险层。

## 1. 结果已揭示：Brier 与 log score 的局部模式偏差

令 Y∼Bernoulli(q)，0<q<1，报告 p∈(0,1)。采用正值、按比例缩放的 Brier terminal：

\[
G(p,Y)=\frac{s}{c+(p-Y)^2},\qquad c>0,\ s>0.
\]

单层 inverse expectation 的唯一最优是 p=q。若中间信息先揭示 Y，再应用非线性，则根前风险为

\[
J(p)=q\,g\!\left(\frac{c+(p-1)^2}{s}\right)
+(1-q)g\!\left(\frac{c+p^2}{s}\right).
\]

直接求导并代入 p=q：

\[
\boxed{
J'(q)=\frac{2q(1-q)}s
\left[
g'\!\left(\frac{c+q^2}{s}\right)
-g'\!\left(\frac{c+(1-q)^2}{s}\right)
\right].}
\tag{1}
\]

若 i>0、q>1/2，则第一个 g′ 的自变量较大，故 J′(q)<0。最小化 inverse 风险时，增加 p 会在真实 q 附近改善目标。若 q<1/2，则 J′(q)>0，减少 p 会改善目标。这是明确的局部模式偏差；它不声称全局最优必为点质量，也不把所有递归评分目标归为同一方向。

对前文的 log-score terminal G=s/(c−log p_Y)，同样有

\[
J'(q)=\frac1s
\left[
g'\!\left(\frac{c-\log(1-q)}s\right)
-g'\!\left(\frac{c-\log q}s\right)
\right].
\tag{2}
\]

利用 log 的单调性可得相同符号。因此该问题并不是 Brier 的特殊缺陷，原单层 log-score NDU 正面构造也不能未经条件时序证明就这样嵌套。

若 i=0，g 是正线性映射，正确的原 proper optimum 保留。若 q=1/2，式 (1) 的导数为零，但这只是该一阶反例不再提供区分，不能据此断言任意系数都 proper。例如 c=β=1/10、i=s=1 时，q=1/2：

\[
J(1/2)=7/9,\qquad J(0)=J(1)=17/24<7/9.
\]

在 q=0 或 1 的边界，真实确定性目标单独使 Brier loss 最小，递增 g 保留该最小值。这与内部 q 的一阶结论分开处理。

## 2. 目标仍不可见：两个独立生成粒子造成向均匀分布的偏差

仍有 Y∼Bernoulli(q)，但在中间时刻只观察两个独立生成粒子 Z₁,Z₂∼Bernoulli(p)，Y 最后才揭示。令

\[
\widehat S=
\mathbf1\{Z_1=Z_2\}
-\mathbf1\{Z_1=Y\}
-\mathbf1\{Z_2=Y\},
\qquad G=\frac{s}{c+\widehat S},
\quad c>1,\ s>0.
\]

原单层 inverse expectation 严格 proper。令 u=(c−1)/s，三种中间条件值为

\[
a=g\!\left(u+\frac{2q}s\right),\quad
b=g(u),\quad
d=g\!\left(u+\frac{2(1-q)}s\right).
\]

根前期望为

\[
J(p)=a(1-p)^2+2bp(1-p)+dp^2.
\]

对于所有 q∈[0,1]，a−2b+d=(a−b)+(d−b)>0，因而是严格凸二次式。利用

\[
g(x)-g(u)=
\frac{\beta(x-u)}{(\beta+ix)(\beta+iu)}
\]

并记 A=β+iu>0、B=2i/s≥0，可得唯一全局最优

\[
\boxed{
p^*=\frac{Aq+Bq(1-q)}{A+2Bq(1-q)}.}
\tag{3}
\]

因此

\[
\boxed{
p^*-q=
\frac{Bq(1-q)(1-2q)}{A+2Bq(1-q)}.}
\tag{4}
\]

当 i>0、0<q<1 且 q≠1/2，p* 严格位于 q 与 1/2 之间。证明方向由式 (4) 得到，再计算

\[
p^*-\frac12
=\frac{A(q-1/2)}{A+2Bq(1-q)}
\]

即可证明不会越过 1/2。这一偏差反而趋向均匀分布。i=0、q=1/2 或 q∈{0,1} 时 p*=q；本族的二次严格凸性还保证这些情形确实全局最优。

后续若再加一个递增的根 g，不会改变 p*。因此式 (3) 直接包含当前 bridge 常数下的见证：q=3/4、i=1/4、β=3/4、c=3、s=4 时 A=7/8、B=1/8，得到 p*=87/118，且 G∈[1,2]。

## 3. 为什么不能把两种结论合成“非线性必然 mode collapse”

结果层的例子把非线性作用到目标已揭示的分项风险；粒子层的例子保持目标隐藏，却改变了生成粒子可见后条件平均的非线性位置。两者均是合法的、可严格定义的递归偏好，校准偏移方向却不同。

这恰好说明必须声明报告时刻与 filtration。完整条件核、独立粒子、正确 score／transport 梯度和更精确的优化器，可以更好地优化实际声明的递归目标，但不能把这个目标自动变成原 flat proper risk。基础分布的校准要求仍须由 proper objective 或明确的校准硬约束承担。

前一篇充分条件中的“严格差传到对应根值”按条件根解释：对指定 F₀ 信息，必须有正的条件概率到达下游严格差事件。若 F₀ 非平凡，仅有无条件正概率不能推出每个根状态都严格；条件概率为零的根至多保留不严格的顺序。此处所有反例的根信息平凡，不受这个限定影响。

## 4. 有限参数族检查

独立脚本 portfolio_math/verify_recursive_properness_parameter_families_v1.py 固定如下有理数人口：9 个 q（0 到 1，步长 1/8）、3 个 i（0、1/4、1）、3 个 β（1/2、3/4、1）、3 个 c（2、3、5）和 2 个 s（1、4），合计 486 组。

每组直接求两个 Brier 结果项的导数并核对式 (1)；另从全部 8 个 pair／target 条件项重建生成粒子的三个值，核对式 (3)、式 (4) 与严格正二次项。对各组多个固定候选 p，直接枚举值与最优值之差都精确等于二次项乘 (p−p*)²，因此不是仅在网格上猜最优。另单独检查 q=1/2 的零导数并不充分的反例。

回执为 portfolio_math/RECURSIVE_PROPERNESS_PARAMETER_FAMILIES_EXACT_V1.json。数值部分只用 Fraction；log-score 的符号使用式 (2) 的解析单调性证明，不冒称进行了 Fraction 对数计算。零 Torch、神经、随机抽样、autograd 和 optimizer，原实验源完全未动。
