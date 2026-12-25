# 直接线性求解能替代什么：动态 contact 特征的 variable projection 验收

本轮新增的是当前 tensor contact kernel 与动态特征优化的实际集成和导数核验。变量投影本身是已有方法，见 Golub 与 Pereyra 的 [1973 年原始论文](https://epubs.siam.org/doi/10.1137/0710036)；仓库此前也已讨论固定特征 ridge。这里不将它称为新学习算法，更不据此声称全网免 BP。

## 1. 唯一可直接消去的是给定特征下的线性读出

设实矩阵 `H(theta)∈R^(n×p)`、固定目标 `Y∈R^(n×q)`，固定 `lambda>0`：

\[
F(\theta,W)=\|H(\theta)W-Y\|_F^2+\lambda\|W\|_F^2.
\]

记 `A=H^T H+lambda I`。A 正定，即使 H 不满列秩，仍有唯一解

\[
A W^*=H^TY.
\]

实际使用线性求解，不显式计算逆矩阵。本例所有读出行，包括常数特征对应的截距，都受同一个 ridge 正则约束。损失使用平方和；若改为均值，必须同步调整正规方程里的正则比例。非线性 theta 的优化仍然存在，lambda 为正并不使它成为凸问题。

## 2. 同一个内层目标的一阶 envelope 梯度

令 `R=HW*-Y`。全微分为

\[
dF=2\langle RW^{*T},dH\rangle_F
+2\langle H^TR+\lambda W^*,dW^*\rangle_F.
\]

精确 ridge 解满足 `H^T R+lambda W*=0`，故约化训练目标 `phi(theta)=F(theta,W*(theta))` 的梯度为

\[
d\phi=2\langle RW^{*T},dH\rangle_F.
\]

因此，每次 theta 更新时重新求 W*，再将 W* 对当前一次求导作 `detach`，可得到正确的一阶训练梯度；也可直接把 `2RW*^T` 作为 H 的反向 cotangent。H(theta) 内部的参数、内生 B/alpha 及状态依赖仍需求导，不能把这称为上游免 BP。

消项要求同一目标、同一 lambda 与足够精确的内层驻点。近似 W 的遗漏项是 `2<H^T R+lambda W,dW>`。此处的 `detach` 也不保留约化目标的完整 Hessian；若 lambda 或 Y 本身依赖 theta，须补相应显式导数。

## 3. 外层损失通常不能套用这个省略

固定 lambda、Y 时，微分正规方程给出

\[
dW^*=A^{-1}\{(dH)^T(Y-HW^*)-H^T(dH)W^*\}.
\]

若另取外层数据和特征 `Hv(theta),Yv`，损失 `L=||Hv W*-Yv||_F^2`，令 `Rv=Hv W*-Yv`，则

\[
dL=2\langle R_vW^{*T},dH_v\rangle_F
+2\langle H_v^TR_v,dW^*\rangle_F.
\]

训练集的 ridge 驻点不令 `Hv^T Rv` 自动为零。外层直接 detach W 通常会漏第二项；特殊情形可能抵消，但没有一般消项保证。代码先检验完整外层梯度与独立有限差分一致，再将漏项差异作为反例，未把任意两个自动微分结果不同当作证明。

## 4. 本轮可复现构造

脚本：[variable_projection_contact.py](variable_projection_contact.py)。CPU float64、PyTorch `2.13.0+cpu`，未执行 CUDA。

- theta 共 11 维：8 个物理参数按 `mid+.8*halfwidth*tanh(theta)` 留在已验收盒内，另 3 个系数通过 tanh 控制 margin，使其始终位于 `(-.09,.29)`。
- 使用原 `native_contact_20261213/tensor_kernel.py` 的全部真实 autograd 路径，特征列为 `[1,A/.04,R/.2]`；核心仍采用已声明的 16 点求积。
- 训练点 23 个，外层点 17 个；两列目标分别为 `sin(2.7u)+.25u²` 与 `cos(1.9u)-.15u`，不由 HX 核或读出教师生成。外层数据不用于更新 theta。
- `lambda=.2`。每个训练步重新解 ridge，用 envelope 梯度更新 theta；16 步只用于验证动态特征与读出确实同时变化，不是优化器速度比较。
- 在初始点、一个确定性扰动点、训练后点，分别检查 11 个参数；中心差分取 `1e-5`、`5e-6`，每次扰动都重新求 W*。
- 有限差分的值参考采用增广矩阵 `[H;sqrt(lambda)I]` 的 QR 最小二乘，和被微分的正规方程求解不同；不调用任何自动微分。它独立核验导数与读出求解，不构成另一套金融模型验证。

## 5. 实际结果和范围

最终 [v2 回执](variable_projection_v2_receipt.json) 的 10 项检查全部通过；源码和各检查点完整向量均在回执中记录。

| 检查 | 实测结果 |
|---|---:|
| 正规方程驻点残差最大绝对值 | `1.30e-14` |
| 正规方程解与增广 QR 解最大差异 | `1.09e-14` |
| 正规矩阵条件数范围 | `252.70–268.20` |
| full-solve 与 envelope 梯度最大 scaled 差异 | `3.16e-15` |
| 训练梯度与 QR 有限差分最大 scaled 差异 | `8.67e-10` |
| 完整外层梯度与 QR 有限差分最大 scaled 差异 | `5.54e-10` |
| 外层 detach 漏项范数，三个检查点 | `.118236, .119761, .0286005` |
| 漏项范数 / 完整外层梯度范数 | `24.55%, 23.65%, 32.67%` |

scaled 差异定义为逐项 `abs(error)/(1+abs(reference))` 的最大值。16 步约化目标从 `3.82026165` 降到 `3.41120362`，特征变化范数 `1.43790`、读出变化范数 `.304217`。这只是独立解析标签上的受控集成验收，不是现实任务泛化、跨方法质量优势、全网络直接设权或训练加速的证据。

保留 [首次回执](variable_projection_receipt.json) 的失败身份：一个额外扰动点 `min|x|=9.21e-5` 未满足预设 `1e-4` 的光滑区 fixture guard，尽管全部梯度比较已通过。v2 仅把该额外检查点的扰动幅度 `.08` 改为 `.04`，未改目标、训练、lambda 或通过阈值；最终三个检查点的训练样本均有 `min|x|>=.00111366`；这个距离 guard 统计的是训练样本，外层梯度另由实际 QR 有限差分核验。这里不重复原 kernel 已有的 C1 边界资格检查。

## 6. 复现与后续用途

从仓库根目录、在已装 torch 的环境运行；输出路径须不存在，程序拒绝覆盖旧回执：

```bash
python3 research/hcsn_free_boundary_20261213/variable_projection_contact.py \
  --output research/hcsn_free_boundary_20261213/variable_projection_rerun.json
```

每次特征更新后直接重解线性头，是后续可比较的训练方案。它节省的是该线性头的迭代求解步骤；特征前向、上游反向、矩阵构造/分解和任何外层梯度仍有成本。在同质量、同硬件、同预算测量前，不把这个代数消元关系转写为时间优势。文件身份见 `variable_projection_identity.json`。
