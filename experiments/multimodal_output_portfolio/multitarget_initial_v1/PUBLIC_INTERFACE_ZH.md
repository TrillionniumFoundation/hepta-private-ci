# 初态与联合参数训练的只读接线接口

这是有限浮点控制器接口，不是实际 encoder、参数训练器、媒体生成器或原生 NDU interval owner。下游接线要先固定本包 source SHA 与已资格实际结果；现在没有实际接受状态。

## 1. Profile 与入口

`Profile(alpha, length, initial, price, event_weights, deadline_targets, late_targets, dt=.5, discount=.4, utility_curvature=.15, risk_weight=.3)` 是 frozen dataclass，所有向量/矩阵都要求 tuple。`initial` 就是四维绝对状态 z；`length` 声明每个状态域的上端。Profile 不接 caller 隐藏目标、分组 ID 或随控制改变的 law。

`solve(profile, deadline=None)` 返回一个普通 JSON 可清洗的 dict：`complete`、`status`、`first_error`、`trace`、`counts`、`wall_seconds`、`final` 和 `final_gate`。失败时保留已求得的 final、当前 line/Work prefix；允许 `IterationLimit` 和 `NumericalFailure`，不得把 final 存在解释为接受。

`full(profile, q, work, root_tolerance=4e-14)` 对保存的完整 5×4 控制 q 求值。`reduced(profile, x, work, ...)` 在给定四维 early x 上求四行近似水位，再调用同一完整模型。`Work(maximum, deadline)` 是本浮点研究的操作记录，不是 EpisodeCounter 或 NDU200M 账户。

## 2. final 的关键返回字段

| 字段 | 含义 |
|---|---|
| `policy` | 实际保存的 early 与四行 late，5×4；含完整非对角服务 |
| `value` | 该实际控制的浮点完整八事件根 NDU |
| `gradient` | 对完整 q 的 5×4 偏导，固定 z/law/fee/clock/targets |
| `initial_gradient` | 固定同一个 q 的四维 z 偏导 |
| `gamma_full` | 完整多面体 support 减 gradient·q 的 F64 残差 |
| `reduced_gradient` | `gx - sum_j max(0,max_i gyji)`，精确水位时才是精确 envelope |
| `gamma_simplex` | 上述代理在 early simplex 的残差 |
| `weighted_row_gaps_observed` | 各实际 late 行的加权 support 残差 |
| `gap_decomposition_error` | full Gamma − proxy Gamma − 四行 residual 的浮点接合误差 |
| `water_rows` | 实际水位分支、阈值查询、exact dyadic mass、余量、边际/互补观察 |
| `inner_value_gap_bound_observed` | 使用实际行残差传播的实数公式之 F64 值，非区间证书 |
| `first_state`, `last_state` | 含初态的实际绝对状态 |
| `outer_slope`, `late_roots`, `weights` | 同一 forward 的隐式根与完整 law 链式权重 |
| `atom_values`, `event_probabilities` | 完整八原子 `(D1..D4,L1..L4)` 与对应固定 law |
| `risk_scale`, `risk_partials` | 同一 risk forward 的 S 与 F 对八原子的偏导，尚未除 outer H slope |
| `late_slopes` | 四个实际 late H′，`weights` 是 F_e / outer H′，`late_factors` 再除对应 late H′ |
| `first_curve_values_slopes`, `last_curve_values_slopes` | 同一次实际曲线求值的 h 与对绝对状态的 h′；不是额外前向 |

每行 `lambda_slack_observed` 只是记录。有限精度阈值不满足精确 KKT 时，不能只用 lambda×unused-budget 当作严格误差；新代码用实际行支撑残差作更稳妥的观察，并且最终仍检查 full20 Gamma。

## 3. 可用数学边界

固定允许 profile 下记 A_D=Σ p_D m_D，B_j=p_Lj m_Lj/a，k_min 为整个绝对状态域的终端负 Hessian 下界。实数有

`mu_E=k_min*A_D/a`，`mu_F=k_min/[a*(5/A_D+sum(1/B_j))]`。

对真实可行策略和精确 full Gamma，控制距离不超过 `sqrt(Gamma/mu_F)`，值损失不超过 Gamma；若另有经过证明的全域 L_zq，则近似 envelope 误差不超过 `L_zq*sqrt(Gamma/mu_F)`。本包不以一次 FD 拟合 L_zq，也没有对 Gamma、mu 或 gradient 的机器误差作向外包围。

固定控制下的初态恒等式是 `initial_gradient[i] = gradient[0][i] + price[i]/outer_slope`。z 变化不是 early 支出，不能减去四行 carry 乘子。若 z 越过目标，初态偏导允许为负。

## 4. 下游 encoder/生成器接合

若一个实际共享参数模型给 z=E_w(o)，正确链式包含 `J_E^T*partial_z V`，以及固定 z、q 后仍通过真实输出曲线/decoder/转移进入 V 的直接参数项；采用 envelope 只停止最优控制 q 对参数的路径。

本源码仅实现固定 law/fee/clock/targets 的控制和 z partial。若 p 依赖 z 或 q，必须另加 p 的导数，旧 `gz=gx+d/H′` 捷径及水位归约不能默默照搬；真实 law 未知时还需要相应估计/可识别性条件。当前没有这样的动态参数支持。

训练接线由另一份 SOURCE_ONLY 方法单独处理，不在这里重写 main 的同质 encoder abstraction。该接口没有自然语义质量、真实多动作收益、全模态训练或物理时间/费用资格声明。
