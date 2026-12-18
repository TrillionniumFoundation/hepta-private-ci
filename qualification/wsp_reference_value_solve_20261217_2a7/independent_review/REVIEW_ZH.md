# Reference-value 共享 196 维编辑的独立审查

**结论：固定设计问题的精确证书及已保存 Actor 回放一致，未发现阻断性缺陷。** 本结论适用于已暴露的 33 个世界、两种冻结且精确归一化的有限 DAG law，以及固定 witness 的保守 QCQP；不证明 fresh 泛化、真实交易收益或全网络/NDU 全局最优。

独立脚本 `../independent_reference_review.py` 不导入项目执行模块、不调用 solver 或 Actor、不生成随机数或新世界。`READ_LEDGER.json` 保存全部读取；`REVIEW.json` 保存精确复核结果。审查用 Fraction 自行复算多项式、dual residual 与 Bellman 代入。

## 数值与来源

| 项目 | 核验结果 |
|---|---:|
| protocol SHA256 | `6689cb9be151ad6e66208b8f7ad2526f2d948ef286c9b7d043e16b755d20a638` |
| candidate gzip SHA256 | `323f5703c86a6e51b6cdd945630d4e1627364ce6cc60effcf26ceda04af5de31` |
| 来源哈希 | 9 个 source 清单项、131 个 input 项全部一致 |
| 精确约束 | 19,943 comparison + 16,404 trust + 1 radius = 36,348 |
| dual 非负支持 | 46 个乘子 |
| 固定 QCQP gap 上界 | 1.5053214338612536e-11，精确分数与原报告一致 |
| saved first-argmax | 13,452 / 13,452，一致；实际最大值平局 0 |
| Bellman 直接代入 | 53,808 次，reference/candidate × 两 law × 全状态 |
| candidate ≥ reference | 26,904 / 26,904 个状态/law 对 |
| root candidate = reference | 66 / 66 个根/law 对 |
| action 改变 | 24 个状态 |
| 严格状态价值改善 | 每 law 46 个，且为相同的 46 个物理状态 |
| new solver / Actor / world / randomness / fresh 读取 | 全部 0 |

head 距离从 0.10591779845933509 降到 0.08639630412285487，下降约 18.43%。共同 W1 charge 列删除不计入该数。计入固定 W1 改动后，总 W1+head 距离是 0.5041802036949955 → 0.5004432226871932，下降约 0.74%。不能把 head 降幅写成全模型改动降幅。

## 数学审查

### 曲率界与凸可行域

原 Actor 的 terminal 通道为 `q4=1-2*sigmoid(z)` 与 `q5=2*sigmoid(z)-1`。剪裁外令 t(z)=tanh(z/2)、u=t(z)，有

\[
t'(z)=\tfrac12(1-u^2),\qquad t''(z)=-\tfrac12u(1-u^2).
\]

全局 `max |t''|=1/(3√3)`，二阶 Taylor 余项 ≤ `d²/(6√3) < d²/10`。因此代码的 `CURVATURE_REMAINDER=1/10` 有效。t(z0)、t'(z0) 的有理数包围区间中点记 t_m,g_m，半宽记 eps0,eps1。对于 |d|≤rho，

\[
\beta t(z_0+d)\ge\beta(t_m+g_m d)
-|\beta|(\epsilon_0+\rho\epsilon_1+d^2/10).
\]

其右侧是参数增量的凹二次函数，因此把线性 Q 差加到该下界并要求 ≥ margin，得到凸约束。trust 是线性约束，head 半径是球。`rigorous_tanh.py` 的正项 Taylor 和、几何尾界、向外整数舍入、重复平方与负 z 映射正确；所有中心满足声明范围，`|z0|+rho<700`，未跨入 Actor sigmoid 剪裁。全部 8,202 组还通过独立 Decimal90 区间交叉核验；后者是数值佐证，不替代解析证明。

### first-argmax 与 Bellman 单调性

每组成员拥有相同冻结 hidden 与 legal mask。safe-set 是组内所有状态、两 law 的 reference Bellman safe-set 交集，witness 固定且位于该交集。对 unsafe action u，若 u 的编号比 witness 小，比较要求正 margin `2^-20`；若编号更大，非严格比较足够。这正好对应 first-argmax。其他 safe action 超过 witness 仍被允许，因此实际 action 无需始终等于 witness。

候选 action 在 reference safe-set 内意味着 `T_candidate V_reference≥V_reference`。所有继续边 child index 严格增、tick 增 1，概率非负且精确归一化。由叶至根反向归纳得到所有状态 `V_candidate≥V_reference`，无需无穷期收缩条件。独立复核直接从保存的 edge/reward 字重建两 policy 的 Bellman 等式，没有把数值 DP 的近似结果当成精确值。

精确证书的输入是保存 binary64 hidden/参数对应的有理数，不是任意平台上完整神经网络浮点计算的普适保证。原 F64 Actor 的保存结果已逐状态另行检查 first-argmax，弥合了当前数值平台上的这一边界。

### dual gap 的含义

目标 `f(theta)=0.5||theta-parent||²`，凹约束 `g_i(theta)≥0`。任意非负 lambda 给出 `L=f-Σ lambda_i g_i`，L 至少 1-强凸，故

\[
\inf L\ge L(\theta)-\|\nabla L(\theta)\|^2/2.
\]

对精确可行候选，由弱对偶可得

\[
f(\theta)-f^*\le\sum_i\lambda_i g_i(\theta)
+\|\nabla f(\theta)-\sum_i\lambda_i\nabla g_i(\theta)\|^2/2.
\]

这与源码证书一致。乘子可以来自数值求解器：证书把非负乘子字转成精确分数，独立复算约束、互补项和梯度残差即可，不要求精确 KKT，也不依赖 Slater 条件。46 个支持项重算与报告精确分数完全一致。因此 gap 不是 SLSQP 自报精度。

## 报告时应保留的限制

* 最优性属于固定 reference、witness、safe intersection、trust 和曲率内近似的最小 head 改动 QCQP。它不等价于所有策略/全网络/NDU 收益的全局最优。
* 所有 33 世界均已用于设计，名称为 validation 的数据也不能重新当作 fresh holdout。
* 结论针对两种具体存储概率归一化后的 law，不针对未知真实市场分布。
* 所有根与 improved reference 完全等值。本次是更小改动的同根收益候选，没有新增根端到端收益。结合非负 Bellman 增量，可推得严格增值状态不在对应 candidate 从根出发的正概率可达路径上。
* 半径与 18.43% 降幅只涵盖 196 维 head；固定 W1 删除另行核算。发布时应保留候选冻结、source/input manifests、数值 profile、完整 replay 及审查 ledger。
