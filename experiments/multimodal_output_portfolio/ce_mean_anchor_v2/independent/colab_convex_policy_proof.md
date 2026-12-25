# 旧 CE critic 的全区间动作排序：独立 proof

本次只读取 Colab 归档的四份 `*_PRODUCTION.json`、`RESULT.json`、冻结 protocol 与实现；未导入原科学源，未重跑求解器、训练、RNG 或媒体过程。相邻 JSON 保存所有输入 SHA-256、原 IEEE 系数对应的精确 Fraction、多项式 proof 与正根的有理区间。归档 reference 残差仅作为已有数值证据，未提升为新的形式化误差证明。

## 1. 两个旧 entropic 模型在整个区间都选 safe

原特征是两个独立 action block 的三次多项式，坐标 $x=\eta/2\in[0,1]$。直接由原 `coefficient_hex` 精确解码，令 $D(x)=q_{safe}(x)-q_{risky}(x)$。degree-3 Bernstein 表示为

$$
D(x)=b_0(1-x)^3+3b_1x(1-x)^2+3b_2x^2(1-x)+b_3x^3.
$$

其四个基函数非负且和为一，故 $D(x)\ge\min_i b_i$。两组 $b_i$ 全部严格正：

| fit | Bernstein 系数，以下仅为十进制近似 | 精确下界 |
|---|---|---|
| entropic_r64 | (0.2263546808627192, 0.4627559845048103, 0.8049748207269430, 1.3260072025441065) | 4077643425547639 / 18014398509481984 |
| entropic_r256 | (0.0873721263455148, 0.4962344142187713, 0.9870733797402054, 1.2607553000827910) | 1573956302608913 / 18014398509481984 |

r64 的四个 power coefficients 也全正，可以直接证明。r256 的三次项为负，不能套用该简化论证；Bernstein proof 覆盖完整区间，而非仅检查 33 个验证点。

沿用原 protocol 每个 action 的舍入包络 $2^{-40}(1+\|c\|_1)$，两 action 的合计误差分别约 $3.4711\times10^{-12}$、$4.2461\times10^{-12}$。扣除包络后，下界仍分别大于 0.226354680859、0.087372126341。因此在原声明的 binary64 nearest、gradual underflow/no FTZ、fsum 最终误差不超过一 ulp 等条件下，实际浮点比较也始终选 safe。精确多项式结论本身不依赖这些浮点条件。

## 2. 真值切换点与 η=0 必须分别处理

冻结 laws 为 safe 恒得 $1/2$；risky 以各 $1/2$ 概率得 $-1$ 或 $5/2$。预算 1 仅允许 safe；预算 2 两者均允许。对 $\eta>0$，

$$
C_s=\tfrac12,\quad C_r=\tfrac34-\frac{\log\cosh(7\eta/4)}{\eta},\quad
\Delta=C_r-C_s=\tfrac14-\frac{\log\cosh(7\eta/4)}{\eta}.
$$

令 $h(t)=t\tanh t-\log\cosh t$，则 $h(0)=0$、$h'(t)=t\,\mathrm{sech}^2t>0$，所以 $\Delta'(\eta)=-h(7\eta/4)/\eta^2<0$。

正参数的平局方程是

$$e^{3\eta/2}+e^{-2\eta}=2.$$

其左侧减 2 的函数满足 $F(0)=0$、$F'(0)=-1/2$、$F''>0$ 且最终趋于正无穷，故恰有一个正根。以 Fraction Taylor exp degree 40 和几何尾界、倒数区间、100 次二分及向外取整得到：

$$
0.165529801283347264917599326525
<\eta_*<
0.165529801283347264917599326527.
$$

JSON 另存两个端点 $F$ 的严格异号有理区间。$\eta=0$ 不是 CE 平局：按均值极限 $C_r(0)=3/4>C_s(0)=1/2$。指数方程在零点恒等成立，不能替代这个极限判断。

因此预算 2 下真值在 $[0,\eta_*)$ 选 risky，在根处平局，在其上选 safe。旧 entropic 模型始终选 safe，所以整个 $[0,2]$ 的 regret 为 $\max(0,\Delta)$，最大值**精确为 $1/4$，发生在 η=0**；预算 1 的 regret 为零。

## 3. 为什么不能归因于 Newton 不收敛

实际优化目标是完整有限 law 上的 proper loss 加 $\lambda\|\theta\|^2/2$，不是零 policy regret。其 Hessian 为非负加权的 $e^{\eta(q-Y)}\phi\phi^\top$ 之和再加 $\lambda I$，因此严格强凸。两次 entropic 求解各 6 次更新；归档 production 梯度范数约 $1.47\times10^{-17}$、$6.20\times10^{-17}$，显著小于原阈值 $2\times10^{-12}$；独立 reference 数值也与 production 系数相符。ordinal gap 达 0.087 以上，无法用约 $10^{-12}$ 的浮点评分包络解释。

原设计的具体问题是：训练 η 仅为 $(2j+1)/32$，不含零点；截距没有 $CE_0=\mathbb E[Y]$ 约束，且与所有斜率一同受 ridge 惩罚。r64 在零点把 risky 预测为 0.227033，而真均值为 0.75；r256 预测为 0.394448，仍低于其 safe 分数。三次特征也无法在完整区间精确表示非多项式的 risky CE。原四次拟合不能把 ridge 与特征近似的贡献唯一量化拆分。

两个单独 neutral 模型仅支持 η=0；其解析 ridge 解为各 action 均值除以 $1+2\lambda$，仍正确选 risky。它们不能自动修复另一个 entropic 模型的零点边界。

原 `RESULT.passed=true` 与上述结论不冲突：冻结 protocol 明确 `zero_regret_gate=false`，且保留了实际 regret。该有限实验没有随机训练样本或内容调用，因此这里不是抽样误差。v2 锚定均值截距是**参数类和边界条件的变更**；必须保留旧全区间最大 regret=0.25 作为对照，不能将新结果回写成旧模型已最优。

源码依据：`problem.py` 的 laws/features/dataset/decide；`fit_model.py` 的完整 ridge 目标与停止条件；`PROTOCOL.json` 的 training/validation/curve_bound；原四份 production 和 `RESULT.json`。全部精确身份见相邻 `colab_convex_policy_proof.json`。
