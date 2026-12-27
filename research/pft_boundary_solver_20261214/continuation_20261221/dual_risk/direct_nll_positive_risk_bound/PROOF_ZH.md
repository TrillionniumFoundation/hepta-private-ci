# 直接 NLL 边界在正旧风险预算下的原能量下界

## 1. 与零风险拟合问题的区别

本模块只给保留锚点和保留非负乘子计算下界，不拟合或提出模型更新。`ker([P;R96])` 中的16维拟合即使达到该子问题的全局最优，也不能据此断言允许正旧风险预算的原问题已最优。这里使用整个 `ker P`，保留二次风险，允许 `R96 U≠0`。

考虑固定特征、28个可写列下的数学问题

\[
\min E(U)=\tfrac12\|U\|_F^2,\qquad PU=0,\quad
L(U)\le\alpha,\quad D(U)\le\delta,\quad
R_o(U)=\frac{\|R_{96}U\|_F^2}{2\cdot96}\le b,
\]

其中 L 是完整33步路径负对数概率之和，D 是已暴露64行完整词表平均 ΔNLL，b=2.5×10⁻⁵。两者都是参数 U 的凸函数。真标签在冻结集合时，其目标 logit 改变量为0，仍必须纳入64行均值；不能将冻结桶当成该标签。

分别报告设计门 `rho=.951, delta=.009` 和原门 `rho=.95, delta=.01`，其中 alpha=−log(rho)。实际 F32 安装与其他验收门不因这个下界而改变。

## 2. 两个保留切面给出弱对偶下界

在同一固定锚点 Ubar，记 gL=∇L(Ubar)、gD=∇D(Ubar)。对任意固定 λ,ν≥0，定义

\[
G=\lambda g_L+\nu g_D,
\quad\beta=\lambda[L(\bar U)-\langle g_L,\bar U\rangle-\alpha]
+\nu[D(\bar U)-\langle g_D,\bar U\rangle-\delta].
\]

由凸切面不等式，任意可行 U 满足 `β+<G,U>≤0`。锚点本身不必可行，β也可以为负。对任意 η≥0，令

\[
M_\eta=I+\eta R_{96}^TR_{96}/96\succ0.
\]

若 V 是 ker P 的正交基，则

\[
K_\eta=V(V^TM_\eta V)^{-1}V^T,
\qquad
\boxed{d_\eta=\beta-\eta b-\tfrac12\langle G,K_\eta G\rangle\le E_* .}
\]

这是把凸损失替换为支持切面后，显式最小化原能量加风险 Lagrangian 得到的弱对偶下界。不需要 Slater 条件，也不需要声称 λ、ν 已经是原正预算问题的最优乘子。矩阵内积为 `<A,B>=tr(AᵀB)`，包含全部输出列。

P 满行秩时，同一表达可写为

\[
K_\eta=M_\eta^{-1}-M_\eta^{-1}P^T
(PM_\eta^{-1}P^T)^{-1}PM_\eta^{-1}.
\]

代码只接受数值上明确独立的保护行，拒绝未解决的秩判断，不加 jitter。V 可固定为整个 ker P 的基；风险度量随 η 完整更新，没有把零风险16维空间冒充正预算允许集。

## 3. 原坐标与保护容差

对任意保护乘子 Xi，令 W=G+PᵀXi。直接在原坐标最小化可得

\[
d(\eta,\Xi)=\beta-\eta b-\tfrac12\langle W,M_\eta^{-1}W\rangle.
\]

在精确保护下，最优保护乘子为

\[
\Xi_\eta=-(PM_\eta^{-1}P^T)^{-1}PM_\eta^{-1}G.
\]

任何 Xi 都给有效下界，并不要求数值求出的 Xi 恰好满足驻点。若将保护放宽为逐元素 `|PU|≤tau`，则支持函数给出

\[
\boxed{d_\tau(\eta,\Xi)=d(\eta,\Xi)-\tau\|\Xi\|_1\le E_{*,\tau}.}
\]

这里的1范数是全部保护行和输出列的绝对值之和，代码用 tau=10⁻⁵。优化精确保护 d_eta 后使用同一 Xi 扣除该项，仍是合法下界；它不宣称已经最大化保护容差问题的对偶值。

## 4. 只搜索一个标量

令 `(R96 V)/sqrt(96)` 的奇异值为 s_i，并在其右奇异基中写出 `VᵀG`，第 i 行平方范数记为 w_i；零奇异方向保留，不丢弃梯度分量。则

\[
d_\eta=\beta-\eta b-\tfrac12\sum_i\frac{w_i}{1+\eta s_i^2},
\quad d'_\eta=\tfrac12\sum_i\frac{w_i s_i^2}{(1+\eta s_i^2)^2}-b.
\]

导数第一项正是二次替代问题最小点的旧风险，随 η 单调不增；`d''≤0`。若 η=0 时风险已不超过 b，最优标量为0；否则 b>0 保证导数最终为负，可作有界倍增括区和二分。代码限制80次倍增、160次二分，不搜索 λ、ν，不调用模型或修改锚点。若未收敛，保存已计算的有限下界与失败状态，不把它包装为已优化结果。

两套门使用同一锚点、λ、ν和 b，差别只有 β，所以只需一次几何与标量计算。数学上

\[
d_{\mathrm{original}}
=d_{\mathrm{design}}-\lambda\log(.951/.95)-.001\nu.
\]

保护支持扣项相同。不能将设计门下的最优性或下界数值原样移给较宽的原门。

## 5. 残差核对与 F64 范围

数值计算另用原坐标 Cholesky 重算 M_eta、Xi、x≈M_eta⁻¹W，并报告谱表达差异、原空间驻点残差、保护残差与 Gram 残差。没有显式求逆或添加正则改变度量。

对于二次函数 `q(Y)=.5||Y||²+.5 eta||R96 Y||²/96+<W,Y>`，Hessian 至少为 I。在 Y=−x 处，若 `r=M_eta x−W`，精确算术下

\[
\inf_Y q(Y)\ge q(-x)-\tfrac12\|r\|_F^2.
\]

这给出不要求线性方程精确求解的残差修正表达。**代码中的损失、梯度、log-sum-exp、SVD、Cholesky 和残差均为普通 F64；这个表达本身不会把浮点计算升级为严格下界。**保存的冻结质量与父配分函数也已经过 F64 舍入。报告仅为 F64 数值诊断，没有区间误差包围，不等同于前一轮纯有理 margin 证明。

数学上的完整词表公式以真实冻结 log-sum-exp 为常数。代码使用归档的 F64 近似，并报告基线压缩误差，不能据此声称对原完整词表实数模型完成了严格误差控制。

二次替代最小点只作为对偶算术见证保存，不是满足原概率／NLL门的新候选。结果保留原始较弱或负下界，不用优化器状态替代原始可行性。它不证明完整 F32 GEMM 可达集、总体能力保持或新面板泛化。

## 6. 接口与未执行状态

`run_bound.py` 接受固定已暴露父统计、既有候选 NPZ／update key，以及既有 λ、ν；可另绑定提供乘子的结果 JSON。它拒绝其他父统计 SHA，不访问 next64。候选和乘子路径由 root 给定后再连接，不预先读取未知候选。

输出包含两套门、原空间算术见证、有限搜索轨迹、锚点能量／风险／保护残差和输入 SHA 前后复核。负下界和数值失败会保留。准备本模块没有执行实际候选计算，也没有增加模型调用、候选拟合或测试批次。

在 `dual_risk/` 下的接口如下，占位符须由既有归档结果填写：

```bash
python -B direct_nll_positive_risk_bound/run_bound.py \
  --parent fresh64/actual_v1/PARENT_STATISTICS.npz \
  --candidate <retained-candidate.npz> --update-key direct_nll_update \
  --lambda-path <retained-lambda> --nu-nll <retained-nu> \
  --multiplier-result <retained-result.json> --output <new-result-directory>
```

`--multiplier-result` 只绑定提供乘子的结果文件，不自动解释其尚待确定的字段结构；接入时必须核对 CLI 数值来自同一既有结果。λ、ν即使不是最优值，只要非负，数学弱对偶仍成立；来源绑定不应被误写成乘子最优性验证。代码不包含自动选锚点、自动搜索两个损失乘子或模型加载器。
