# Functional KL 独立静态与数学审查

审查者 /root/actual_v2_recovery。对象为初始提交 7c351945da0efc06122f11ef84b4060786c54fee。仅静态读源、核对恒等式与推导；未运行 synthetic、模型或优化拟合。结论：核心数学及 functional_kl.py 实现正确；首轮运行前应澄清两种约束乘子、补一般 SPD/非平凡 joint-null 几何覆盖、声明 baseline 算术口径。

## 已审字节

| 文件 | bytes | SHA256 |
|---|---:|---|
| FUNCTIONAL_KL_BOUNDARY_ZH.md | 5179 | fcd84daf3909afc444dfe9b820af3be7541d15a499a8435d715c8876d1fa32a6 |
| functional_kl.py | 7128 | a71528bf5bf5df1b42f5ed48f871f70c73996b367fce93a032ae928e6c546d01 |
| run_synthetic_review.py | 6973 | 6eec691d2f17555b351360b5af81b3908090f57d5c7d9765f3053a5b39b7fa7b |

## 1. KL 压缩、梯度和 HVP

当 p0=softmax(z0)、仅 S 列增加 δ=RU 时，完整词表恒等式为
\[
K(U)=m^{-1}\sum_i[\log Z_i(U)-\log Z_i(0)-p_{i,S}^{0\top}\delta_i].
\]
冻结词表指数和可压缩为一行一个标量，所有冻结概率的共同 normalizer 变化仍包含在 partition 差中。代码对父行共同 shift，然后将冻结 logmass 与可写 logits 一并参与 logsumexp，没有在 S 内重新归一化。p0_S 与 logZ0 来自同一个 baseline。

梯度为 Rᵀ(pU_S−p0_S)/m；HVP 为 Rᵀ[diag(pU_S)−pU_S pU_Sᵀ](RV)/m。代码的先按元素乘、按行求和、再减外积作用对应正确。该矩阵是完整 softmax covariance 主子矩阵，PSD 且范数≤1/2，因此 Hessian 上界 ||R||₂²/(2m) 成立。只读有限输入、合法唯一且 proper subset 的列验证与当前范围一致。

代码无非负 clipping，保留 per_row_kl 与 minimum_unclipped_row_kl；F64 极小值消去误差不会被隐藏。数学上 p0 全部严格正，数值下溢不等于证明真实概率为零。普通 F64 仍非区间证书。

## 2. 联合保护白化

代码用 Q=LLᵀ 的下三角 Cholesky。stacked whitening 为 [H;R]L^{−T}，保护 whitening 为 PL^{−T}；N 为其 null basis，J 为 protected joint rowspace basis，返回 lift=L^{−T}NJ。因此 P lift=0、liftᵀQlift=I。两次 solve_triangular 的转置方向正确，等价于理论中的对称平方根坐标。

删除白化 joint 行空间之外分量同时保留 HU 与 RU，非零分量的能量严格降低，所以一般 κ>0 不能只保留 target H rowspace。rank 的模糊带拒绝与残差门没有添加 jitter，但属于 F64 数值秩诊断而非精确秩证明。零列 lift 不代表目标已经可行。

V3 case03 原件记录 H 为 33×128、P 为 16×128、q=28，已报告 numerical protection rank=16。若后续将旧 64 行观察面板改作开发校准，则 joint rank≤min(112,33+64)=97，变量≤97×28=2716；target-only 至多 924，整个保护空间为 3136。这里没有测量新的联合秩或读取真实 R 数组；64 行仍是已暴露开发数据。

## 3. Toy 的两种乘子

令 m=log(ρ/(1−ρ))。根 u2+(κ/2)tanh((m+u2)/2)=0 唯一，κ>0 时位于 (−m,0)。在 u1=m 上，∇F=(m−u2,0)。

对 g_linear=m−u1≤0，λ_linear=m−u2。对原 g_nll=log(1+exp(−u1))+logρ≤0，边界梯度为 (−(1−ρ),0)，所以
\[
\lambda_{\rm nll}=(m-u_2)/(1-\rho).
\]
初始 active_constraint_multiplier 数值属于线性约束，名称含混；ρ=.95 时两者相差因子 20。建议分别记录两种乘子及原 NLL 的 stationarity、feasibility、complementarity。

toy 根、KKT 充分性和 Pareto 单调性正确。κ₂>κ₁ 时，从固定可行集上的两条精确最优性不等式得到 K₂≤K₁、E₂≥E₁；这不表示真实标签 NLL 或未见输入质量单调改善，也不等于有限容差求解器已给出精确 Pareto 最优。

## 4. 几何 fixture 的具体缺口

初始测试 Q 为对角阵，且 joint_rank=protected_width=3。它不能检出一般 Cholesky 转置错误，也没有真正删除非零 joint-null 分量。建议固定一个非对角 SPD、joint_rank<protected_width 的例，选择满足 P U=0 且带非零 joint-null 分量的 U，检验：

- Q-正交性、硬保护；
- U_proj=lift liftᵀQ U 保留 HU/RU；
- Q-Pythagorean 能量分解与严格能量减少；
- 可追加原空间和投影空间目标/导数一致性。

这一有界补充对应具体剩余风险，不需模型、搜索或重跑旧案例。当前代码的 whitening 方向本身已人工核实正确。

## 5. 强凸与当前接口边界

Q 正定、κ≥0 时 Fκ Hessian≥Q。若固定目标 NLL 与 PU=0 的可行集非空，闭性与二次能量 coercivity 保证唯一最优解；唯一性来自所选准则，不代表原模型被唯一识别。

λ≥0 时 Lagrangian 亦 Q-强凸。文档下界
\[
F_\kappa(U)+\lambda(L-\alpha)+\langle\Xi,PU\rangle
-\tfrac12\|Q^{-1/2}(QU+\kappa\nabla K+\lambda\nabla L+P^\top\Xi)\|_F^2
\]
由强凸切线和弱对偶成立，α=−logρ。普通 F64 数值仍非严格包围。有限最优 KKT 乘子的存在需要相应 constraint qualification，例如相对 equality subspace 的 Slater；唯一原始解本身不足。

当前 API 只有 KL 内核及 joint lift，没有完整 constrained solver、dual bracket/内层停止门、F32 安装和真实模型验收。旧 energy-only 下界不能忽略 κK 与 κ∇K 后直接复用。

## 6. 零 KL 与最坏冲突的新增证明

q<V 且 logits 有限时，
\[
K(U)=0\iff R U=0.
\]
证明：均值 KL 为零使每行完整分布相同。至少一个冻结列 logit 不变，其概率相同迫使两个 partition 相等；所有可写概率相同继而迫使 δ=0。逆向立即成立。

故零 KL 与硬保护等价于 [P;R]U=0。若 [P;R] 满列秩，则只能 U=0；若 H 位于 [P;R] 行空间，则 HU=0。父模型已失败的目标在这些情形下无法零 KL 地修复。

完整路径概率≥ρ 使每个真前缀目标条件概率≥ρ。若某校准行重叠该前缀且父目标概率 a<ρ，log-sum inequality 给出该行 KL≥kl(Bern(a)||Bern(ρ))>0；平均值至少此下界/m，不同重叠行可相加。增加时间或节点不会消除该数学冲突。

不能据此宣称当前 case03 已存在冲突。64 行校准加 16 行保护最多 80 行，小于 d=128；若 H 在 null([P;R]) 上仍有满 33 行秩，任意有限目标 logit 增量在数学上可零 KL 实现。实际秩、条件数、能量和 F32 安装误差必须另行测量，本审查没有测量。

## 7. 同一 baseline 与实际 F32 forward

prepare_calibration 内部 baseline 一致，这是通过点。后续必须区分 F64 代理 z0=R(F64)@parent_head(F32→F64)、候选 z0+RU，与真实父/候选 F32 完整 forward logits。

数学上精确的 compressed-full-vocabulary KL 不保证与实际 F32 forward 位级相同。尤其不能在代理 logZ0 中混入另一套 F32 parent probabilities，否则 K(0)=0 与梯度中心不再属于同一个 KL。真实模型 KL 仍须独立完整词表评估。

旧 64 行若改作校准只能标为已暴露开发数据；KL 低仅说明更接近父分布，不保证标签 NLL 或新输入质量改善。

## 8. 分布式与 HIA 范围

行 owner 可在同一 U、V、baseline、S 顺序下计算局部 KL/梯度/HVP，按真实行数或预冻结权重聚合；不能无条件平均不同大小节点的均值。完整分母和共同联合行空间必须保留。该可分性不自动证明通信、同步、容错、吞吐、能耗收益，也不是 physical execution 或 HIA 实现。

结束状态：核心静态/数学通过；两种乘子、一般几何覆盖及 baseline 文档改进待首轮运行前更新。未产生任何 synthetic pass 或模型质量结论。
