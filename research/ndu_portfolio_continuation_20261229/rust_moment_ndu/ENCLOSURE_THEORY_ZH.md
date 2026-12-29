# 隐式 NDU 的完整数值后验界

## 当前状态和数学对象

这是独立源码候选，尚未编译或运行；已有 point solver 和历史结果保持不变。目标是对指定有限计数 law、浮点输入代表的精确实数，给出完整求根误差界。它不包含训练误差、encoder 信息损失、统计估计或离散时间近似误差。

固定 p_i=n_i/Σn_i，Y_i∈[-M,0]，r∈[-R,0]，m=Σp_iY_i，v=Σp_i(Y_i−m)²。需解

\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u
=m+\Delta r-\frac{\beta v}{\sqrt{1+v/\Delta}+1}=:q.
\]

参数重新通过 new_monotone_range_v2 的精确 βM≤1 和保守不变域检查，并要求 M≤4。原 V1 profile 也可以送入，但必须独立通过这次检查；返回原 profile/law digest 和新 validated profile digest，不默换输入身份。V2 保证唯一根位于 [-M,0]，且 C_up 是 1/[1+Δ(ρ−λ)] 的上界。任意送入的点 û∈[-M,0] 都可以检查，不要求来自某个求根器。

## 基本算术前提

使用 ordinary binary64 四则运算、渐进下溢、Rust sqrt、next_down 和 next_up，不使用 algebraic/relaxed 运算，不改变运行时浮点环境。每次基本运算后向两侧各外扩一个相邻浮点数。乘除取四个端点组合的最小值与最大值；除数区间严格正；平方跨零时下界为零。计数≤10^9，转 binary64 精确。限定输入使中间量远离 overflow；最终还拒绝非有限或倒置区间。

Rust 官方规定 sqrt 是 IEEE squareRoot 的正确舍入结果，exp、ln、powi 没有固定精度保证，见 [f64 文档](https://doc.rust-lang.org/std/primitive.f64.html#method.sqrt)。检查器不调用后三者，也不把 point solver 的残差当完整误差，而是重新包围方程两边。正常浮点环境仍是算术前提；这不是对任意编译器变换或硬件故障的证明。

## log cosh 的显式包围

对 |x|≤4，令 a_k=x^(2k)/(2k)!。按正项递推累加 a_0,…,a_32。第一遗漏项为 a_33，后续相邻比率≤q_c=x²/(67·68)<1，因此

\[
\sum_{k=0}^{32}a_k\le\cosh x\le\sum_{k=0}^{32}a_k+\frac{a_{33}}{1-q_c}.
\]

所有项和余项均用向外区间算术。令 t=(cosh x−1)/(cosh x+1)∈[0,1)，再使用

\[
\log\cosh x=2\sum_{k=0}^{255}\frac{t^{2k+1}}{2k+1}+R,
\qquad0\le R\le\frac{2t^{513}}{513(1-t^2)}.
\]

候选计算这 256 项与完整几何尾界。|x|≤4 用于给出有限固定成本与有用精度，不将此实现宣称为任意实数通用 log 算子。x=0 使用精确值零。

## 方程到根的传播

真实均值在 [-M,0]，真实方差在 [0,M²/4]。计算计数概率、均值、中心方差的向外区间后，与这两个已证范围求交合法。由此得到 q∈[q_l,q_h]、H(û)∈[h_l,h_h]，残差区间 J=[h_l−q_h,h_h−q_l] 的端点也向外扩。

对所有实 u，H′(u)≥1+Δ(ρ−λ)>0。平均值定理给出

\[
|\hat u-u^*|\le C_{up}\max(|J_l|,|J_h|)=:\varepsilon_{up}.
\]

最终乘积向上外扩；根区间为 [û−ε_up,û+ε_up] 的向外包围与 [-M,0] 的交。故意偏移的坏点也有有效界，但会变宽。点算法的 libm 误差由独立计算真实方程的区间吸收。旧 MomentNduEstimateV1 的 numerical_error_bound=None 不追溯改写。

## 有限状态控制的后续接法

本阶段实现单个动作的点后验界。对有限 MDP 的同一 V，对每个状态、每个动作取得真实 backup 区间 [l_sa,h_sa]。令 L_s=max_a l_sa、U_s=max_a h_sa，向上计算 D=max_s max(|L_s−V_s|,|U_s−V_s|)，则真实 Bellman 残差≤D，且 ||V−V*||∞≤D/(1−C_up)。

对同一批中的选中策略 π，令 g=max_s(U_s−l_sπ)≥0。利用 Tπ、T 的共同收缩常数，得到

\[
\|V^*-V^\pi\|_\infty\le\frac{2C_{up}D+g}{1-C_{up}}.
\]

证明：||V*−TV||≤CD/(1−C)，||Vπ−TπV||≤C(D+g)/(1−C)，两中心距离≤g，三项相加即可。实现时还必须向外计算 D、g 和分式，并共享整个检查过程的工作预算。这一整模型推论尚未实现或执行，不能由单动作实验直接声称完成。
