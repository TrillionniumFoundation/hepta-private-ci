# 最优值层的 custom-VJP 实现要求

## 接口及 forward

建议新层的数学接口是 `optimal_value(profile_tensor) -> value`，诊断与 controls 可另行返回为不可微 metadata。当前 stdlib scalar_control.py 使用 Python float/math，并非自动微分实现；不能把其结果包装成 tensor 就声称具有 encoder 梯度。

每个 profile 的 forward 使用已采用具体 pin 的控制器，保留完整 profile、最优近似 controls、活动集、root/late 结果、H 斜率、计数、全 20 维残差与正式/观测标志。固定 tolerance、步数、失败策略和 profile 准入。不得将观测失败的右端分支、未满足 residual 的根或越域输入变为可训练成功样本。

controls 停梯度，目标 evaluator 和两个隐式根保留 profile 依赖。新的层可以复用 forward 根并提供解析 backward，或使用已资格的隐式-root 原语；不能靠自动微分穿过离散 bisection 的符号分支来替代 envelope。共享参数不能复制成无关可训练张量。

原 `PolicyBatch` 只准许一批共享 dt/discount/curvature/risk/noise driver；B、δ、service_cost 可逐 profile 改变。若 encoder 产生逐样本不同 driver，必须用正确逐样本实现并新资格，不能静默沿用首样本 self.p。共同 driver 的参数梯度应累加所有样本贡献。

## backward 的精确要求

给定上游标量 cotangent bar V，对每个 profile 返回 bar V 乘 ENVELOPE_ZH.md 的七坐标梯度，或使用等价方向式 (2)–(5)。以下全部路径必须存在：

| 路径 | 必须保留的项 |
|---|---|
| late 隐式根 | (dot C_l−dot H_p(L))/H'(L) |
| root 隐式根 | (dot R−dot H_p(V))/H'(V) |
| B | g 的分子/归一化分母与 cB 成本 |
| δ / 一般 π | 均值与 variance 的 law 导数 |
| Δ | 两层 H、风险前 Δ、variance/Δ，以及真实 decoder/cost 的额外时钟依赖 |
| ρ、λ、β | 两层 H 的参数项与完整风险项 |
| 共享 decoder / encoder θ | 所有直接和 profile 介导路径，各计一次 |
| 创新坐标 | 若不采用矩消元，b 与 Σ 的全部导数及正确协方差度量 |

返回 controls 若参与下游梯度，必须明确该 cotangent 尚未支持或另实现真实策略敏感度；不应无声返回零。对于“最优 value 再经一个标量 loss”的用法，envelope 已处理 argmax；对于其他用法，如 eval law 的另一目标、动作监督或轨迹输出，不能套用此捷径。

参数化可保持在严格 gate 内，例如在固定安全子域用可微映射输出 B、δ、价格、正时钟和具有余量的 driver。不要把 guard/clip 的通过当成对其边界的光滑性证明。p_θ 本身若有 kink，只能按该映射的实际可导/方向定义处理。

## 近似与证据

F64 forward controls 的停止梯度产生近似 envelope，必须明确 q_hat、根 residual、Γ 的观测性质。现有 root-value/control-gradient 预算不能直接冒充新的全部 profile-gradient 预算。未经额外误差分析，禁止设置 formal_envelope_gradient_certificate=True。

新 backward 资格应另冻协议，不修改当前 scalar forward qualifier 的固定菜单和入口计数。最低应覆盖：

1. 原七参数逐方向的解析 VJP 与完整重优化 value 差分，使用各点原 guard 内的扰动。ρ、λ、Δ 同时进入两层隐式根，δ 同时进入均值与方差，B 同时进入 decoder 和价格。
2. 内点、early 左边界、真正可达的 late 接缝，以及参数域边界的域内单侧比较。跨活动集时检查 value/envelope 的一致性，不要求 optimizer 导数连续。
3. 完整八后继 moment 方向导数与参数依赖协方差实现的对照；非正交变基必须同时变换 metric。可单独保留不完整创新反例，禁止把完整方差当作任意风险 driver。
4. 共享 θ 同时驱动多个 profile 字段和 decoder 的组合方向，验证累加与链式法则；共同 driver batch 与逐 profile driver 的实际接口分开。
5. 非零上游 cotangent、batch sum/mean 缩放与 loss 组合；controls cotangent 未支持时明确拒绝或不可微标记。
6. 候选失败/近似未达门时保留原 prefix；所有额外 forward、backward、重优化、参考差分和参数扰动须计入新的显式工作预算，不并入旧 62 solve 的历史收据。

此处仅定义所需资格，没有选择数值结果、启动这些案例、编写 Torch candidate 或执行任何模型/参考/H。

## 能训练什么

在原家族内，encoder 可把公开历史映射到符合准入的 profile，外层训练通过精确 value envelope 更新这些 profile 依赖和共享参数。若只想替换昂贵的控制 actor，解析 planner 已直接给控制；若仍需 amortized actor，须另外训练它近似 planner 或优化其本身的策略值。

改变自然 decoder、目标 law、过程异质性或信息到达结构会改变控制问题。此时通用 envelope 思想可能仍适用，但本 scalar 层的二维全局性须重新证明。内层 controls 全局最优、外层神经训练有效、真实任务泛化以及物理执行成本是不同结论，各需各自证据。
