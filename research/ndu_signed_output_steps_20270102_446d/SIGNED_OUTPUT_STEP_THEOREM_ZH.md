# 固定 OOF 输出的有号小步与实际费用准入界

日期：2027-01-02。固定来源：hepta-private-ci commit `3f5d53f69a584709cfc268a554e249d1ee4c7c1c`。本增量读取原负责人 `ndu-oof-output-directions-288d085a-stdlib-v1` 的原始结果和独立读回 V3；不重放原科学计算，不重新训练或调用模型。

## 1. 从非负组合的排除结论到有号输出族

原四个 OOF 方向的严格上界均小于零。因此，既有凹性定理排除了包含零输出的非负单纯形中的正收益，并给出该集合内零输出的唯一最优性。这个集合边界并不排除有号输出。

令每个有效目标坐标和四份保存预测满足 `|t_ij| ≤ 1`、`|r_ikj| ≤ 1`。引入输出组合

\[
\mathcal W_{\pm}=\{w\in\mathbb R^4:\|w\|_1\le1\},\qquad
p_i(w)=\sum_{k=1}^4 w_k r_{ik},\qquad
Y_i(w)=-\frac14-\frac1{2L_i}\|p_i(w)-t_i\|^2.
\]

于是 `|p_ij(w)| ≤ 1`，speech 质量始终在 `[-9/4,-1/4]`；image 原子保持原值及支持 `[-4,0]`。沿用原共同分布：64 个 speech 原子各重 `1/128`，image 总质量为 `1/2`。记

\[
F(Y)=\mu-\beta\bigl(\sqrt{1+v}-1\bigr),\qquad
\mu=\mathbb E_pY,\quad v=\operatorname{Var}_p(Y),\quad
\beta=\operatorname{F64}(0.1).
\]

常数 `+β` 采用原目标勘误后的正确表达。这里 β 固定；没有把对输出的方向结论扩展成对 β 的总导数结论。

**引理。** `G(w)=F(Y(w))` 在 `W_±` 上凹。证明：`sqrt(1+Var_p(Y))` 是仿射映射 `(1, diag(sqrt(p)) C_pY)` 的欧氏范数，故 F 凹。盒域上

\[
\frac{\partial F}{\partial Y_i}
=p_i\left[1-\frac{\beta(Y_i-\mu)}{\sqrt{1+v}}\right]
\in[p_i(1-4\beta),p_i(1+4\beta)].
\]

原 β 严格小于 `1/4`，所以 F 坐标单调；每个 `Y_i(w)` 是凹二次函数。先用坐标单调性、再用 F 的凹性，即得复合凹性。这个证明对整个 `l1` 球成立，包括负坐标。

## 2. 统一严格正方向与有限步长

固定第 k 份保存输出，令 `p_i(α)=-α r_ik`，`0≤α≤1`。原始逐行统计为

\[
c_i=L_i^{-1}\sum_jt_{ij}^2,\qquad
a_i=L_i^{-1}\sum_jt_{ij}r_{ikj},\qquad
q_i=L_i^{-1}\sum_jr_{ikj}^2.
\]

有号路径满足

\[
Y_i(\alpha)=-\frac14-\frac12c_i-\alpha a_i-\frac12\alpha^2q_i,
\quad Y_i'=-a_i-\alpha q_i,\quad Y_i''=-q_i.
\]

原结果给出正向输出路径在零点的统一方向区间 `[l_k,u_k]`，对支持内每个准入的固定 image 分布成立。若 `u_k<0`，则有号路径在零点的方向至少为 `γ_k=-u_k>0`。这直接使用已保存的严格上界，不拟合 image 矩。

令 `qbar_k=(1/128)Σ_i q_i`、`A_k=(1/128)Σ_i a_i`。image 的路径导数及 q 为零。由 Cauchy–Schwarz，`|a_i|≤sqrt(q_i)`、`q_i≤1`，故在整个区间上

\[
|Y_i'|^2\le(\sqrt{q_i}+q_i)^2\le4q_i.
\]

写 `s=sqrt(1+v)`，直接微分得到

\[
G_k''=\mathbb E_p\!\left[\left(1-\frac{\beta(Y-\mu)}s\right)Y''\right]
-\beta\left\{\frac{\operatorname{Var}_p(Y')}s
-\frac{\operatorname{Cov}_p(Y,Y')^2}{s^3}\right\}
\ge -(1+8\beta)\bar q_k=:-L_k.
\]

最后一个下界使用盒域导数上界、`s≥1`、`Var(Y')≤E[(Y')²]`，并保留非负的 covariance 平方项。因此

\[
G_k(\alpha)-G_k(0)
\ge \alpha\gamma_k-\tfrac12L_k\alpha^2=:B_k(\alpha).
\]

当 `qbar_k>0`，任意 `0<α≤min(1,γ_k/L_k)` 都有 `B_k(α)≥αγ_k/2>0`。原四份保存结果的 `A_k` 还均严格为负。增加约束 `α≤-A_k/qbar_k` 后，64 个 speech 行的平均 MSE 降幅恰为

\[
D_{\mathrm{MSE},k}(\alpha)=-4\alpha A_k-2\alpha^2\bar q_k
\ge-2\alpha A_k>0.
\]

这里的系数 4 和 2 来自 speech 总质量 `1/2`；不能把共同分布加权矩误当成 speech 内部均值。

本次每条射线单独生成一个可表示的数学候选：取不超过

\[
m_k=\min\{1,\gamma_k/L_k,-A_k/\bar q_k\}
\]

的最大二进制幂 `α_k=2^{-n_k}`。运算全用已保存分数；若 `m_k` 小于最小正 binary64 值，应拒绝生成候选，而不能向上舍入。这里的二进制步长可表示性不等于整个浮点前向或 reduction 已通过验证。

原严格递增 NDU 外层为 `H(U)=a_H U+λ log(cosh(U))`，其中 `a_H=F64(1.02)`、`λ=F64(0.005)`。因为本盒域的 `F≤0`，对应 `U≤0`，故 `0<H'(U)≤a_H`。在原工作域资格成立时，理想实数 NDU 增益至少为 `B_k(α_k)/a_H`。本次不计算逆根或绝对 U。

## 3. 费用和数值误差必须消耗同一收益余量

上述增益保留了原有固定费用。对部署新增的、已换算到同一质量单位的非负逐行扣减 `d_i`，设扣减前后质量都位于原盒域，令 `C=E_p d`。由上一节的坐标导数界沿线段积分，

\[
F(Y-d)-F(Y_0)\ge B_k-(1+4\beta)C.
\]

因此，由此保守下界保证严格正收益的一个充分条件是 `C < B_k/(1+4β)`；这不是实际正收益的必要条件。若还需给执行舍入、reduction 和后续费用误差保留 F 单位的已验证总余量 `R`，应使用

\[
(1+4\beta)C+R<B_k.
\]

`R` 是最终增益比较的总误差预算，须覆盖基线端与候选端以及所纳入的后续误差之和，不能把每一端的误差都单独占用同一个 `R`。`C≤B_k/[2(1+4β)]` 且 `R≤B_k/4` 是一个具体充分条件，剩余净 F 增益至少 `B_k/4`。这些是待实际费用和误差代入的准入界；没有假设新增输出操作或状态验证免费，也没有把运行秒数直接等同于质量单位。

## 4. 实际产物与下一步闭合条件

`evaluate_signed_steps.py` 只读取公开保存结果中的四份严格方向区间，以及独立读回 V3 中的四个 A、qbar 聚合值，输出四条有号射线的精确步长和下界。它不读取原始坐标，不重复点积或逐行聚合，不调用模型、tanh、拟合、逆根，不写出预测数组或模型权重。

此时四组 OOF 数据已经是被使用过的开发数据。正增益结论限定于这些保存字定义的固定经验目标，并统一覆盖原支持内固定 image 分布。它没有建立新来源、speaker 或真实消费上的采用资格。image 输出没有改动，不能称为每个模态都取得严格正收益。

下一步需要冻结新的输出接口与四个候选，完成实际乘法、MSE/reduction 和费用映射的数值验证，再使用新的独立数据或严格嵌套评估检验采用。原 fullfit 在原 validation 上未通过的结论保持不变。

## 固定原件

- 原 RESULT：Git blob `51c09146cc443220b1a71d0e3d5557a84db30c27`，96,878 B，SHA256 `9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc`。
- 原独立读回 V3：Git blob `727d46ebfd2a5fb88d5fb20bbcc71af164611d9b`，30,101 B，SHA256 `2cc29acd1da433c803f7c6f3389ff89405795b432d54b8fd0320262b26ba9d9b`；原读回 81 项检查通过，本任务没有重复执行这 81 项。
- 既有非负组合凹性及步长定理：Git blob `3738585691d84ec36c4125c10189bed3b888d1da`。
- 原目标常数勘误：Git blob `cef63bbf8c7825aaabc061b12eb91901709b6341`。
