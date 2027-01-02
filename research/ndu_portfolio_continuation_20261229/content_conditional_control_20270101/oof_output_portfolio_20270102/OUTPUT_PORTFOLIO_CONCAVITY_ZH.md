# 固定 OOF 输出组合的共同 NDU：凹性、全凸包排除与有限步长

日期：2027-01-02。对象是 e470 原始四组折外输出及其冻结经验质量分布。
原目标系数保持为 β = F64(0.1) = 3602879701896397 / 2^55。
一般充分条件 β ≤ 1/4 不是把原 β 改成 1/4。
沿用既有 [WSP 仿射输出凸编辑](../../../wsp_checkpoint_bridge_20261229_c072/NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md)及[盒域单调性](../../../wsp_checkpoint_bridge_20261229_c072/NDU_SHARP_BOX_MONOTONICITY_ZH.md)。本文增量是原 OOF 输出族、精确系数接口和显式有限步长界的绑定。

## 1. 状态、动作与质量函数

设四个已保存的折外预测为 r_ik，目标为 t_i，行长为 L_i。
每个有效坐标满足 |r_ikj|≤1、|t_ij|≤1；长度掩码、样本顺序和来源必须独立绑定。
动作属于包含零输出的闭单纯形：

\[
\mathcal W=\{w\in\mathbb R^4:w_k\ge0,\ \sum_kw_k\le1\},\quad
p_i(w)=\sum_kw_kr_{ik},\quad
Y_i(w)=-\frac14-\frac1{2L_i}\|p_i(w)-t_i\|^2 .
\]

未用质量 1−Σw_k 对应零输出。动作是输出层组合，不是 tanh 内 head 权重缩放。
所有可行 w 满足 −9/4≤Y_i(w)≤−1/4；固定 image 原子属于原支持 [−4,0]。
沿用原共同分布：speech 总质量 1/2，64 行各 1/128；image 总质量 1/2。
这是原模式混合分布，不另行引入成对多模态联合收益。
令 p 为固定原子概率，μ=E_pY、v=Var_pY，

\[
F(Y)=\mu-\beta\{\sqrt{1+v}-1\},\qquad G(w)=F(Y(w)).
\]

共同 NDU 外层沿用原严格递增 H^{-1}，其斜率和工作域须由原实现资格保证。
在该工作域内，F 的排序就是共同 NDU 的排序。

## 2. 引理：F 在原支持盒上凹且坐标单调

记 C_pY=Y−E_pY，则 √(1+Var_pY)=||(1,diag(√p)C_pY)||₂，是仿射映射的欧氏范数。
所以 β≥0 时 F 凹。对概率 p_i>0 的原子，

\[
\frac{\partial F}{\partial Y_i}
=p_i\left(1-\frac{\beta(Y_i-\mu)}{\sqrt{1+v}}\right)
\ge p_i(1-4\beta)\ge0 .
\]

最后两步使用 Y∈[−4,0]^n、√(1+v)≥1 及 β≤1/4。
沿盒内有序向量之间的线段积分，得到坐标单调性；实际 β=F64(0.1) 的下界严格为正。

每个 Y_i(w) 是负平方范数加常数，故对 w 凹。于是逐坐标有
Y(θw+(1−θ)z)≥θY(w)+(1−θ)Y(z)。
先用 F 的单调性，再用 F 的凹性，得到

\[
G(\theta w+(1-\theta)z)\ge\theta G(w)+(1-\theta)G(z).
\]

因此 G 在整个 \mathcal W 上凹，而不只是沿四条轴凹。

## 3. 定理：四个原点方向足以排除整个非负凸组合

记 g_k=∂_kG(0)。凹函数的支撑超平面给出

\[
G(w)\le G(0)+\sum_kw_kg_k,\qquad w\in\mathcal W.
\]

若四个严格包围的方向上界 u_k≤0，则零输出是整个固定 OOF 凸包的全局最优解。
若全部 u_k<0，则每个非零 w 的值都严格低于 G(0)，零权重是唯一最优权重。

image 分布只知支持 [−4,0] 时，方向包围必须对该支持内所有准入的固定 image 分布同时成立。
满足这一前提，结论对每个这样的固定分布分别成立。
跨零的包围不能据此排除；任何严格正方向都表明零输出不是最优。
本定理不预先断言四份真实 OOF 数据的方向符号。

## 4. 正方向的输出路径有限步长

固定一份保存预测 r_i，令 p_i(α)=αr_i、0≤α≤1，并定义

\[
c_i=L_i^{-1}\sum_jt_{ij}^2,\quad
a_i=L_i^{-1}\sum_jt_{ij}r_{ij},\quad
q_i=L_i^{-1}\sum_jr_{ij}^2.
\]

则 MSE_i(α)=c_i−2a_iα+q_iα²，而原质量恰为

\[
Y_i(\alpha)=-\tfrac14-\tfrac12c_i+\alpha a_i-\tfrac12\alpha^2q_i,\quad
Y_i'=a_i-\alpha q_i,\quad Y_i''=-q_i .
\]

image 的两个导数和 q 均为零。记 s=√(1+v)，直接微分得到

\[
G''=E_p\!\left[\left(1-\frac{\beta(Y-\mu)}s\right)Y''\right]
-\beta\left\{\frac{\operatorname{Var}_p(Y')}s
-\frac{\operatorname{Cov}_p(Y,Y')^2}{s^3}\right\}.
\]

原支持给出第一项的系数不超过 1+4β。
Cauchy–Schwarz 给出 |a_i|≤√q_i，且 q_i≤1，
所以在 [0,1] 上 |a_i−αq_i|²≤(√q_i+q_i)²≤4q_i。
由此

\[
G''(\alpha)\ge-(1+4\beta)E_pq-\beta E_p[(Y')^2]
\ge-(1+8\beta)E_pq=:-L .
\]

若独立方向包围给出 g_->0，且 L>0，则任意
0<α≤min(1,g_-/L) 都满足

\[
G(\alpha)-G(0)\ge\alpha g_- -\tfrac12L\alpha^2
\ge\tfrac12\alpha g_->0.
\]

这是输出路径的曲率界，不复用 tanh-head 路径的常数。
E_pq=0 时全部有效输出为零、方向为零，不进入正方向分支。
若原工作域内 0<H'(u)≤a_H，则另有 ΔNDU≥ΔF/a_H。
本例 F≤0，H(0)=0 且 H 严格递增，所以 U≤0；λ≥0 时原 H'(U)=a_H+λ tanh(U)≤a_H。
实际 e470 的 a_H 是单独保存的 F64(1.02)，不能换成 1+F64(0.02)。

## 5. 实现与统计接口

输入 binary64 字和 PCM 整数解释为其精确有理值。
c、a、q、共同矩、方向包围与 L 均可用整数及有理运算构造。
二进制步长须满足上界；若界内不存在准入格式可表示的正数，则报告不可表示，不能向上舍入后仍声称满足界。
部署时逐坐标浮点乘加及 MSE/reduction 的误差还须单独包围，并从收益裕量扣除。

本任务固定四组 OOF 输出，不从反 tanh 重建未保存的原 logits，也不声称已恢复折内 head。
只计算四个预声明方向，不使用 validation/test 再选 λ 或步长。
未来若用这些 OOF 数据选择组合，选择后的泛化须由新独立数据或严格嵌套评估支持。
原四折 held-out 行不能重新命名为独立新测试集。
本定理对应固定经验质量函数；执行成本、参数变更、递归条件效用和生产 owner 采用各需其实际接口。
