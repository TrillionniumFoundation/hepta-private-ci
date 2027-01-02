# 特征坐标变化后保留原参数能量

`metric_transport.py` 接续已有 `mergeable_readout.py` 和 `summary_transport.py`，为同一个有限面板二次目标增加原惩罚因子的搬运，支持非正交和矩形特征变换、不可表示的原先验，以及明确的数值零空间选解。

## 1. 同时搬运特征与惩罚

设 B 为 features × outputs，外部 API 的 field 为 B.T。原问题是

\[
F(B)=\tfrac12\|HB-D\|_F^2+\tfrac12\|L(B-B_0)\|_F^2.
\]

已有摘要完整保存数据项：`||H B-D||² = ||R B-G||²+e`。新特征为 H_new=HT、旧物理参数为 B=TQ 时，同一个问题为

\[
F_T(Q)=\tfrac12\|RTQ-G\|_F^2+e/2+\tfrac12\|LTQ-LB_0\|_F^2.
\]

仅搬运 H 后继续使用 lambda*I，一般会改变原目标。已有 `ridge_recover` 仍正确表示它明确声明的当前坐标 isotropic ridge；需要保持旧费用时使用本接口。

T 可逆时只是同一目标的坐标变换；T 降维时是在 range(T) 内求解受限问题；T 扩维且有零空间时，物理参数可以唯一而新坐标不唯一。

## 2. 完整平方根表示

`QuadraticPenalty` 保存 factor、rhs、residual_squared、coordinate_id 和 penalty_id。`make_penalty(L, B0.T, ...)` 表示原惩罚。`pullback_penalty` 计算 C=LT、d=LB0，并用薄 QR 压缩：

\[
C=Q_cR_c,\quad G_c=Q_c^\top d,
\]
\[
\|CQ-d\|_F^2=\|R_cQ-G_c\|_F^2+\|d-Q_cG_c\|_F^2.
\]

多次搬运时，旧常数残差与新残差累加。原先验不必在 range(T) 内，不能一般地用 T†B0 作为新先验后忽略剩余项。例如 T=(1,1).T、L=diag(1,2)、B0=(1,0).T，新惩罚中心为 1/5，欧氏投影 T†B0 为 1/2；不可消除的平方残差为 4/5。丢掉右端会改变解，丢掉常数会报告错误费用。

## 3. 求解和数值选择

合并数据与惩罚因子后，直接以 SVD 求增广最小二乘，不构造正规矩阵或 inverse：

\[
A=\begin{bmatrix}R_{new}\\R_c\end{bmatrix},\qquad
Y=\begin{bmatrix}G_{new}\\G_c\end{bmatrix}.
\]

输出采用现有 centered output gauge；右端的非零行均值仍保留在实际目标中。默认 `rank_policy="require_unique"` 要求数值列满秩。显式选择 `closest_anchor` 时，在保留的奇异子空间内求 particular，再加入 anchor 在数值零空间中的正交投影。满秩解不依赖 anchor，因此不先计算 Y−A*anchor 再加回巨大 anchor。

物化后的 field 必须保留已求出的奇异坐标，否则拒绝。诊断包括丢弃奇异值、完整实际驻点残差及明确的 solution_tolerance。数值 rank 截断是声明的数值子空间，不是精确实数秩证明；默认拒绝不意味着数学问题不可行。

微小梯度使用缩放范数。矩阵乘法、误差界中的标量乘积、距离和 gap 出现未解析下溢或非有限值时明确拒绝。NumPy/BLAS 的浮点状态检查与有限对照不构成任意平台的区间包围证明。

平方能量使用缩放及 `frexp/ldexp` 重建，支持精确零或正常范围内的正 F64 平方范数。
非零平方范数和最终半平方目标若小于最小 normal F64，均显式拒绝；不会把它们默认为零能量。
这是有意收窄的数值域，不承诺任意 subnormal 能量、区间包围或精确实数计算。

## 4. 联合陈旧数据和目标的误差界

设原始增广面板为 A,Y，实际面板为 A+E,Y+F，整面板满足 ||E||2≤eps、||F||F≤eta。r 包含两类 QR 常数残差的完整拟合范数，zeta 为当前 field 的实际中心化驻点残差。令 P_center 为输出行均值为零的切空间正交投影，则

\[
\|P_{center}\nabla F_{true}(B)\|_F\le g
=\zeta+\epsilon r+(\|A\|_2+\epsilon)(\epsilon\|B\|_F+\eta).
\]

若 mu=(sigma_min(A)−eps)²>0，且 B_* 表示约束 B·1=0 子空间内的真实最优解，
令 B_c=P_center B、B_n=B−B_c、v=||B_n||_F。由于设计矩阵作用于 feature 轴，
输出投影与设计矩阵作用可交换，B 与 B_c 的切向梯度相同。强凸性首先给出投影后的界：

\[
\|B_c-B_*\|_F\le g/\mu,\qquad
F_{true}(B_c)-F_{true}(B_*)\le g^2/(2\mu).
\]

接口的 field 校验接受每个 feature 的输出均值绝对值不大于 1e-10；这不等于实数中严格居中。
因此对原始传入的 B，必须计入它的法向分量。若 h 为 B 处的完整真实梯度上界，正交性及二次展开给出

\[
\|B-B_*\|_F\le\sqrt{(g/\mu)^2+v^2},
\]
\[
F_{true}(B)-F_{true}(B_c)
=\langle\nabla F_{true}(B),B_n\rangle-\tfrac12\|(A+E)B_n\|_F^2\le h v,
\]
\[
F_{true}(B)-F_{true}(B_*)\le g^2/(2\mu)+h v.
\]

最后一个 raw-field gap 相对居中最优值定义；非可行 B 可能取得更低费用，不能把该差值当作必然非负。
`solution_error_upper_bound` 和 `objective_gap_upper_bound` 对原始 field 返回上述已计入 v 的界。
`gauge_violation_fro` 报告 v；`projected_solution_error_upper_bound` 与
`projected_objective_gap_upper_bound` 单独报告 B_c 的界。`field_evaluation_domain` 标明原始输入语义。

`metric_perturbation_bound` 记录整面板证据范围，并检查正曲率在数值系统中是否可分辨。少量 probe 行不能建立未观察数据的 eps 或 eta。返回量是浮点诊断，而不是 outward-rounded 上界。

为保留已有键且不误导旧调用方，`true_gradient_upper_bound` 现在返回保守的完整梯度界；`tangent_gradient_upper_bound` 单独返回切向界。
`gradient_bound_domain`、`stationarity_domain` 和 `solution_domain` 明确约束域。
另返回未投影的 `full_gradient_residual_fro` 与 `true_full_gradient_upper_bound`；后者以完整当前梯度范数替换 zeta，使用同一漂移预算。
右端行均值不为零时，切向驻点可以为零而完整梯度非零。投影界使用切向量，原始 field 的界还计入容差内的法向分量；两者均以居中最优解为参照，不能当作到无约束最优解的距离。

## 5. 多 cell 合并

每个 cell 可以在自己的已知坐标中压缩观察，先搬回共同坐标，再沿用原 `merge`。原始 row IDs 必须不相交，模型、目标、feature、输出顺序和物理时钟语义一致。共同惩罚在汇总端加入一次；各节点重复加入同一 prior 惩罚再汇总，会把强度乘以节点数。独立解后平均也通常不等于共同最优解。

coordinate_id 和 penalty_id 绑定调用方声明，不证明特征关系真实，也不提供数据隐私或恶意节点验证。未知坐标对齐、异步模型更新和分布外质量需要另外的观测及验收。

## 6. 与已知 FBSDE / 控制问题连接

已知线性系统的输出可控 Gramian G 若正定，最小控制能量为 `r.T G^-1 r/2=||L r||²/2`，其中 L.T L=G^-1。残差 r=TQ−b 时，本接口表示 factor=LT、rhs=Lb。

若 G 奇异，必须另约束 r∈range(G)；单用 G† 会把不可达方向当作零费用。本接口的 singular penalty 仅表示软费用，不自动添加可达性硬约束。已知 prompt/output 不会自动提供动力学、Gramian、隐藏特征、噪声或共享参数相容性。

## 7. 使用和验证

```python
from tools.parameter_field.summary_transport import transport
from tools.parameter_field.metric_transport import (
    make_penalty, pullback_penalty, recover_metric)

penalty = make_penalty(L, prior, coordinate_id="old", penalty_id="energy-v1")
new_data, _ = transport(old_data, T,
    source_coordinate_id="old", target_coordinate_id="new")
new_penalty = pullback_penalty(penalty, T,
    source_coordinate_id="old", target_coordinate_id="new")
field, info = recover_metric(new_data, new_penalty, coordinate_id="new")
```

```bash
python -m unittest tools.parameter_field.test_metric_transport -v
```

独立对照涵盖矩形映射、不可表示先验、分片合并、联合 design/target 漂移、巨大 anchor 和保留的数值反例。接口返回候选 field 与诊断；实际 checkpoint 存储、完整模型行为、留出质量和运行时采用由对应消费者验证。
