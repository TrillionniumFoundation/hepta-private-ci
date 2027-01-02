# 固定 dual 的共享预算条件反馈

**状态：本地 v2 冻结资格 2,129 项检查通过；Colab 同源复核通过，原件已回取且自有 runtime/kernel 已释放。** 本目录承接 [fixed_budget_feedback.py](../fixed_budget_feedback.py) 的有限范围实现；本地结果绑定[六文件源码冻结清单](qualification/local/SOURCE_FREEZE.json)。云端结果单独记录，不继承旧 R19、共享 Colab 或未执行 tree-budget 后继的资格。

当前 [运行结果与复现](RUN_ZH.md) 汇总本地及 Colab 原件；[执行理论增量](THEORY_EXTENSION_ZH.md) 补充条件业务值、零概率端点和幅度边界，原 V2 冻结包保持。

## 接口与固定问题

| 接口 | 用途 |
| --- | --- |
| `initial_state(problem)` | 检查根字段及 cell 形状，构造 `elapsed=0`、各 `added_count=0` 的状态；完整数值准入由求值器完成 |
| `evaluate_fixed_feedback(problem, state, dual, *, max_joint_states=4096)` | 在给定完整状态求同一根问题、同一固定 dual 的价值、条件风险、导数与连续反馈 |
| `solve_initial_budget(problem, violation_limit, *, max_joint_states=4096)` | 只在根状态拟合一次有限非负 dual，返回该实际存储值的重新求值；要求 `0 < violation_limit < 1` |

典型调用为先保存 `solve_initial_budget(...)["dual"]`，以后始终把同一 `problem`、该 dual 和新完整状态交给 `evaluate_fixed_feedback`。后续不能重设根时钟、清空历史或按原风险上限重新拟合 dual。

`problem` 是字段必须恰好匹配的字典：

| 字段 | 合同 |
| --- | --- |
| `id` | 长度 1–100 的字符串 |
| `origin_time, duration` | 有限 binary64 根起点和非负窗口长度，作为分离的时钟量保存 |
| `temperature` | 正规正 binary64 温度 λ |
| `terminal_cost` | 有限常数终端费用 g；不依赖终态 |
| `cells` | 1–4 个根 cell，字段见下表 |
| `hit_costs` | 每个 cell 一个有限命中费用，可带符号 |
| `pair_costs` | `[i, j, coefficient]` 列表，`i < j`，索引对唯一并严格递增，系数有限 |
| `resource_weights` | 每个 cell 一个 0–1,000,000 的整数资源权重 |
| `resource_initial, resource_budget` | 0–2³¹−1 的整数；根已用资源与固定预算 |

每个根 cell 的字段恰好为：

| 字段 | 合同 |
| --- | --- |
| `beta` | 有限漂移参数；活动坐标的被动漂移为 −β |
| `diffusion, reset, refractory` | 正扩散 D、正 reset 距离、正确定不应期 h；物理系数须满足现有 R19 可表示域 |
| `kind, coordinate` | `active` 时距离 x > 0；`refractory` 时物理年龄 0 ≤ z < h |
| `count` | 根历史计数，严格整数 0–64 |

`state` 的字段恰好为 `elapsed, cells`。`elapsed` 是从根起点算起的有限时间，满足 0 ≤ elapsed ≤ duration。每个当前 cell 的字段恰好为 `kind, coordinate, added_count`，顺序与根 cell 相同。

`added_count` 为根窗口内的历史增量；每个 cell 上限为 8，还须通过过去物理时长与根事件界。当前计数为根 `count + added_count`，因此根 64 后出现第 65 次历史计数合法。原 `CountPotential` 默认根历史上限仍为 64；新增可选增量不将原入口放宽成任意历史。

## 分离时钟与状态一致性

绝对终点是精确的 `Fraction(origin_time) + Fraction(duration)`，输出于 `clock.absolute_endpoint_exact`。余时先精确计算 `Fraction(duration) - Fraction(elapsed)`；当前标量接口要求它能无误差表示为 binary64，否则拒绝。不要先把巨大绝对起点与小窗口相加再相减。

准入检查包括：时间零与根状态一致；无新增命中时确定年龄／释放原子一致；每次新命中有严格正活动时长；新不应期年龄给出的末次命中时刻合法；历史增量加未来事件范围不超过根窗口事件界。这些是最小物理一致性门，调用方仍负责提供同一执行历史产生的完整状态。

活动边界 x=0 用命中后的 `refractory, coordinate=0` 表示；确定不应期结束用 reset 后的活动状态表示。实际事件由外部过程推进，本接口不生成或认证事件回执。

## 费用、价值与风险

设当前历史为 n，余下联合计数为 K，计数潜在费用为
`F(n)=Σ cᵢnᵢ + Σ cᵢⱼnᵢnⱼ`。每行 `joint.cost` 是完整的 `ΔF=F(n+K)-F(n)`，包含历史交叉项。过去已支付费用不再计入剩余价值。同刻多次命中的实际收费应使用联合潜在差或逐次望远镜求和，不能把各次费用都按同一个旧历史计算。

令 A 表示根已用资源加全部根窗口新增资源严格大于预算，δ 为固定 dual。候选枚举完整被动联合计数律 P，并计算：

```text
hδ = E_P exp[−(ΔF + δ·1_A)/λ]
Vδ = g − λ log hδ
qδ = Qδ(A)
J_original(Qδ) = Vδ − δ·qδ
```

| 输出 | 含义 |
| --- | --- |
| `penalized_value` | 包含终端超额罚项的 Vδ |
| `original_policy_value` | 同一受控律的原费用 J；扣除实际 δqδ，不扣除目标 δε |
| `unpenalized_optimal_value` | δ=0 的原问题最优值；通常不同于受预算约束策略的原费用 |
| `original_objective_via_entropy` | 用 `g + E_Q ΔF + λ KL(Q∥P)` 独立组合出的同一原费用 |
| `conditional_risk, conditional_feasible` | 超额与可行两尾分别计算；保留可表示的正可行尾，即使风险已舍入为 1 |

根风险拟合返回实际 binary64 dual、实际风险和 `probability_tolerance=5e-12`。该绝对数值门不提供全域概率误差界。条件风险随历史变化，可以超过根 `violation_limit`；控制问题和 δ 仍固定。

资源已经越界时仍可调用条件求值器：风险为 1，罚项成为常数，`penalized_value = unpenalized_optimal_value + dual`，原费用与反馈退回无罚问题。根拟合器遇到根超额已不可避免则拒绝。所有未来计数均安全时风险为 0。终点余时为 0 时未来计数为 0，原剩余价值为 g、罚后价值为 `g + δ·1_A`，u 与 Z 为 0。

## 连续反馈与数值域

活动 cell 返回 `u_star=2D·∂x log hδ`、`Z=√(2D)·∂x Vδ`，以及价值和风险的一、二阶空间导数。不应期返回年龄导数，u 与 Z 为 0。`h_horizon_over_h, V_horizon, risk_horizon` 对余时求导；物理时间导数还需取负号。输出线性方程、HJB 和风险鞅残差，残差的浮点值不构成全域误差证明。

- 每个 cell 保留至多 8 层完整 renewal 计数；根和当前联合网格均不超过 `max_joint_states`，其允许范围为 1–4096。超限拒绝，不截断联合支持。
- 根完整计数网格上的 `max ΔF − min ΔF + dual ≤ 512·temperature`，dual 有限且非负。费用用输入 binary64 的精确分数形成，再转换输出。
- 复用当前 `transient_reference.py`、`entropy_control.py`、`count_potential.py`；正概率相减失辨、正质量下溢、不可表示输出等情形拒绝。
- 被动和受控联合质量不作事后归一化；完整质量数值门为 2e−10。控制不裁剪；未提供设备动作幅度上限保证。
- 本接口不使用时间网格、路径采样、后续 dual 重优化或 owner 写入。

## 独立参考与资格边界

[independent_reference.py](independent_reference.py) 的 `enumerate_reference(problem, state, dual)` 用 mpmath 75 位十进制精度直接枚举联合计数，并对单独实现的 Brownian 首达概率直接求导。它不导入候选或候选的 CDF／导数 helper；精度、全枚举和差异比较仍需由冻结资格记录约束。

[qualify_feedback.py](qualify_feedback.py) 是有限资格入口。本地 v2 的实际结果如下，源码身份见[冻结清单](qualification/local/SOURCE_FREEZE.json)：

| 项目 | 本地 v2 记录 |
| --- | --- |
| 检查 | 2,129 项通过 |
| 正例面板／正例根拟合 | 25 案／3 案 |
| 预期拒绝 | 18 案，覆盖 13 组 |
| 75 位独立参考调用 | 28 次 |
| 反馈入口 | 335 次：320 成功、15 拒绝 |
| 根拟合入口 | 6 次：3 成功、3 拒绝 |
| 单事件 tower | 48／96 阶确定性积分，核受控质量与条件风险塔式关系 |

根拟合内部的反馈调用已计入反馈入口次数；检查数、案例数、入口调用和积分节点不相加为独立任务。该有限面板包含终点、不同相位、历史交叉费用和正可行尾；命中／释放的全域拼接另需相应数值域验证。单事件 tower 不使用路径采样。Colab 已同源通过，原件与生命周期回执见运行记录。

当前范围是**给定状态的条件求值与有限单步 tower 验证**。完整受控路径采样器、任意多步组合误差、全参数误差界、tree-budget 扩展、真实设备 owner／HIA 执行、部分观察滤波与模型辨识、实际任务收益均未由本入口完成。只读原件复核与新执行分开记账，相应理论与后续结果由根任务补齐。

