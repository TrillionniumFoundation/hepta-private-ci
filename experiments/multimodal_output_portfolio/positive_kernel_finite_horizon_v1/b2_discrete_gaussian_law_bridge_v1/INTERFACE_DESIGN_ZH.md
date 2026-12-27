# 最小接口增量：保留实际 law，或显式更换它

本文件是设计，不是已经接入或执行的 adapter。原 B2、Gaussian helper、action-CE 源均保持原字。`THEORY_ZH.md` 中所有条件必须与下一 profile 的实际来源逐项绑定，不能用 normal 成功代替数学条件。

## 1. 先选择明确的比较路线

| route_id | 真正比较对象 | 新增科学 profile 是否必要 |
|---|---|---|
| `b2_exact_two_atom_representation` | 原 raw-law 两点 score 与同算子的辅助正核恒等式 (3.3) | 仅发表证明无需改算法；若实际改成求解 inf–sup，须另立执行 profile/成本 |
| `b2_same_law_entropic_replacement` | 原 C0 score 与相同两点/权重的 entropic score (3.9) | 必须，新 tau/风险形式；保留原基线 |
| `raw_regression_P_to_G` | 同一 phi、同 scalar 坐标，P 和同均值/方差 G 的 Q/Z | 必须；phi 的完整定义、law 及归一不能缺失 |
| `normalized_D_route` | P direct → G direct → G entropic | 必须；同时核归一、clock、风险及 cubic 的一致或误差 |
| `normalized_P_route` | P direct → P shifted → G shifted → G entropic | 必须；含 P 的离散 Stein defect，不能只用 Gaussian 零 defect |

相同 covariance 不等于相同 law。B2 的 native scalar increments 不是已存在的连续 400state diffuser。m=1 可直接匹配；改为 m>1 时须新支持/因子/噪声契约，不能把两原子当作全秩 I_m。列数与坐标固定；若改变 Sigma 因子，要同时声明离散 law 和辅助域的 push-forward，而不只引用 Gaussian 的旋转不变性。

## 2. 一个 law-binding 需要哪些真实字段

以下是设计字段，不给尚不存在的 actual pins 填值。应在独立新 profile 实现，不修改现有 typed reader 或旧返回。

| 类别 | 必须保存 | 必须检验 |
|---|---|---|
| 原来源 | source MF、owner/input/row/action、conditioning digest、native frame/input words | 对应同一实际两个端点；原 native handle/receipt 可追溯 |
| 原 law | raw weight words、increment words、孩子 words | 正 raw 质量；精确归一；d>0；精确 mu/c/B/Z 与实际 native 输出分列 |
| 系数 | 原 rho/kappa/A words；是否由固定 map 给出 | 比较内固定；上下界合法；不同候选系数另列误差 |
| 共同域 | I、同盒涉及的所有孩子/比较路径、actual whole_box 或独立 raw-word 门 | 原 whole_box failure 是诊断；不能从 normal=true 推导 passed |
| 不变域 | pre-fee 门、post-fee 门、visible_count/fee 原词、raw logmass 与机器裕量 | 当前一层用式 (3.8) 或更精确界；多层用式 (3.7) 或分层盒 |
| 共同 continuation | 函数/decoder/评估器身份、两个原点的对应、完整支持上的定义 | 两点一致不等于 Gaussian 支持上已定义；硬输出缺光滑性就拒绝该 bound |
| 候选 law | P/G 的实际定义、同一 noise m/state n、共同 Sigma/中心/clock | 精确均值/二阶/需要的三阶 moment；不把原 F64 归一返回当精确定义 |
| 常数 | global Lipschitz 或 M0/M1/M2/M3/M4、尾部门、W1/W2 或 moments、domain coverage | 每个数有来源和适用域；训练 MSE、两行样本、数值斜率不能代替 uniform 常数 |
| kernel 路线 | auxiliary reweight 或 physical shift、alpha/beta 域、grid/soft 规则 | 不交换不同核；alpha 覆盖所需 Z；P 的 moment/gradient defect 单列 |
| 费用与 clock | 原 fee placement、candidate fee、reference h=1、Gaussian h、两组 F 系数 | 后置费系数 1；clock 不偷换；当前原 normative fee 不声称硬件时间校准 |
| policy | 保存 pi/raw log words、allowed actions、原 critic | 真值比较固定同一 pi；若重新 softmax，另走 policy gap 分析 |

## 3. 哪些项可以进入 action_error

这些是**得到真实非负上界之后**的放置规则，不代表本稿已计算实际上界。

| 条件已证明的量 | 误差层 | 放置 |
|---|---|---|
| 式 (3.3) 同 raw-law 恒等式 | score | law/model 误差为 0；仍保留 machine 与 inverse residual |
| 固定 law 的孩子每词误差 e | score 或递归 edge | 原正核给 max e；不能再与同一孩子误差重复记账 |
| `Delta_Q` | score | `integral_error` |
| `L_A Delta_Z` | score | `payoff_error`，明确来源为 law/regression moment |
| normalization / amplitude 的 (5.6) | score | `payoff_error`，与纯 law-change 分列 |
| 同 P entropic 的 (3.9)/(3.10) | score | `payoff_error`，新风险 profile |
| Gaussian direct–entropic 或 positive bridge 的合格余项 | score | `payoff_error`，只用已选择路线的项 |
| shifted-kernel (7.1) | score | `integral_error`；不再把另一条路线的 Q/Z 差当同一个实际操作 |
| P 的离散 Stein defect `h L defect` | score | `payoff_error`，即使 G 的 defect 为零也不能删 |
| grid / soft / 求解误差 | score | `game_error`；同一误差只计一次 |
| (8.2) 的 `U Delta_rho + U^3 Delta_kappa` | score-equivalent | 单独标为 coefficient 项后并入 pre-root 分子 |
| true-F cubic residual | score | `true_root_residual` |
| 同一位置后置 fee 的绝对差 | value | `post_fee_error`，系数 1 |
| 已经完成 inverse 的全部 value epsilon | value | 直接 `Action.epsilon`，不能再做一次 inverse |

现有 `Gaussian score_budget/action_error_arguments` 的 schema 是固定的 Gaussian→Gaussian 路线，**并没有 law-change 字段**。不可向旧 dict 静默插入新字段，也不能声称旧 helper 已验证 actual P。新 adapter 最小实现可以只组装旧 `action_error` 的七个 kwargs；另把新的明细 budget 原字保存。这里未实现或调用它。

对原 B2 参考 F，kwargs 的 inverse clock 是 `h=1`，`rho_lower=原rho下界`；counterfactual Gaussian h 是另一字段。只有两边已明确用同一个 h-scaled F 时，才能直接复用 Gaussian helper 的 h。若系数不同，先加式 (8.2) 分子，并保证候选根界 U。

## 4. 固定 policy 与 action CE

B2 的 ETA=4 位于动作聚合，不是 Gaussian 内部指数期望的 tau。先为每个动作建立 value epsilon，再用原固定 pi 的正权 1-Lipschitz 或 action-CE 包的 posterior 包络；不再传播 pre-root 单位的 delta。

Stop 动作的 continuation-law error 是 0，仅当它的 terminal/gross/fee 本身未变；它不消掉 comparator 的其他动作误差。原 critic common fee 与 free-static bypass 的不同计费也保留。raw logmass 在同一个 CE 位置的同表比较中抵消，不能穿过 C0 或跨不同 mass。

若新 Gaussian score 重新训练 critic、重新 softmax 或改变 allowed mask，必须保存新 policy 和 policy-gap 项；一个局部 law epsilon 不证明这个新策略优于原策略。任何值误差也不自动给 VJP/梯度误差；native 的旧导数接口不得在换 law 后沿用而不重新推导和验证。

## 5. 当前最小未闭合条件清单

1. **原 word-level 实数正性**：实际成功 whole_box，或原词权重/增量/系数满足式 (3.6) 的独立核对。本次没有执行它。
2. **后置费用与共同域**：原 visible_count 与 fee/mass/舍入余量，或更精确的分层盒；normal 成功不足以证明。
3. **原离散 law → Gaussian**：共同 continuation 的完整定义及 global 常数、同维归一、law距离或 moment bound。当前两个 hard returns 不足以提供。
4. **实际算法更换**：新 source/profile、收益与成本返回、失败保全；不修改原 B2 负结果、费用或实际工作 ledger。

仅原-law 证明可不改算法地采用。其余项现在是明确的条件接口，并非已就绪的 Gaussian 实验或实际性能结论。
