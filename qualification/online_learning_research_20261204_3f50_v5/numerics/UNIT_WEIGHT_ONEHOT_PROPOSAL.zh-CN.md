# 单位权重 one-hot 形成段：独立最小修改提案

**DESIGN_ONLY。没有生成或应用生产 patch，没有运行测试/模型；不修改已冻结 A/B、原 solver、数值验收或权限接口。** 以下位置全部针对固定 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，`codex-rs/hepta-neuron/src/cell_head_ridge.rs` 的 Git blob 为 `cf02e265626b5677796f86f569d16b6558987222`。

## 1. 最小改动范围

唯一生产修改位置是 `fit_with_objective` 的 Gram/RHS 形成段：原第 244 行分配，246 行逐样本，263 行完整 Gram 内积，268 行全部 target 行，275 行开始加 ridge，287 行才进入未改动的原 solver。范围可直接用固定 [源码链接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge.rs)核对。

拟议差异只在 `FitObjective::ActionOnlyOneHot` 分支生效：

| 原位置 | 拟议处理 | 必须保留的内容 |
| --- | --- | --- |
| 前置 validation 和预算 | 原样 | 原 plan、target、batch、row ID、范围与错误先后；预算字段和拒绝边界 |
| 每样本 Gram | 仅循环 `j ≤ i`，表达式仍为原 `weight * z[i] * z[j]` | 每个保留元素的原样本顺序和原 FP64 乘加表达式 |
| 每样本 RHS | 保留原 target enumerate；仅 action-only 且 `target == 0` 时跳过该 target 的内层 `p` 循环 | 非零 target 的原表达式与原样本顺序，不重新接受标签/合成 target |
| 全部样本累计完毕 | 仅 action-only 将下三角逐值复制到上三角 | 在原加 `λI`/`λW0` 之前完成；不是每步重新求和 |
| 其余 objective | 原循环完整保留 | `Parent` 与 `Retained` 不进入优化分支，非整数 anchor weight 也不进入 |
| 后续流程 | 原样 | 唯一 solver、全部 condition/residual、Q24 冻结、profile/digest、参数差、artifact、保持与 owner 门 |

不增加公共 API、可配置 fast-mode、不同 hash 域、跨 generation retag 或 new authority wrapper。也不把输入转成未认证的外部 ndarray/BLAS 数据结构。若实现阶段确实需要私有 helper 以复用原测试，范围必须仍是上述纯形成过程，不把完整 fitter 重写成新协议。

原 `TargetChannels::accepts` 已保证 action-only 每行恰一个 `Q`，其余目标恰为整数零。保留外层 enumerate 并跳过零目标，可避免增加“找不到 hot index”的新错误或 `unwrap` 分支。这个改变不会减少既有 target 验证次数。[固定 target 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_targets.rs)

## 2. 受影响范围须比 32 行 adapter 更广

生产入口是通用 `fit_cell_head_action_only_ridge`，所以等价论证和测试不能只覆盖 B adapter 的 `n≤31,d=64,k≤15`。原直接 fitter 还允许 `1≤n≤256,1≤d≤64` 和 general head 的至多 16 个动作；`pk≤1024` 是 update learner 的另一条门，不是直接 fitter 的普遍限制。提案不缩小这些旧可接收输入。

合法 feature tick 范围为 `[-8Q,8Q]`，`Q=2^24`，bias 坐标 tick 为 `Q`；故每个坐标都能精确转换为 binary64 的 tick/Q。计划中的 λ 仍按原有限正数范围处理。本提案不改它，不因形成优化把任意 f64 λ 偷换成 Q24 λ。

## 3. 数值等价的具体论证

### Gram：不声称精确，只保留同一运算结果

在 action-only 中 `weight = 1.0`。对任何样本、任何 `i,j`，原上、下三角对应项分别为 `(1 * zi) * zj` 与 `(1 * zj) * zi`。第一步乘 1 精确；第二步的两个操作数交换而精确乘积相同，按相同 binary64 舍入规则得到同一结果。两格初值均为 `+0.0`，并按相同样本顺序进行同一序列的累加。因此原完整形成后两个对称元素相同。

新路径保留原下三角每一步表达式与累加顺序，只把其最终值复制到上三角。它没有改变加法结合顺序，也不依赖 Gram 本来就能被 FP64 精确表示。随后 ridge 的对角加法与原 prior 处理逐字保留，原 solver 实际读到的矩阵应相同。

该论证约束的是现有 native 浮点语义；不引入 fast-math、任意 SIMD reassociation、不同 FMA 策略或外部可改舍入模式的执行约定。实现评审应核编译语义未变；差分测试在实际受支持 runner 上比较全部 f64 `to_bits`，不能只比较近似容差。

### RHS：one-hot 路径还有精确部分和界

非零标签为 `Q`，原贡献为 `1 * zj * (Q/Q) = zj`；零标签的贡献数值为零。每个 RHS 分量的任意部分和都是 `Σ feature_tick / Q`。由 `n≤256`、`|feature_tick|≤8Q`，其整数部分和绝对值不超过 `2^35`，远小于 binary64 连续精确整数的范围。故在加 prior 以前，这个 one-hot RHS 累积没有新的数值舍入误差。

在原通常的 round-to-nearest native 语义中，跳过零目标保持最终零的数值和符号语义：目标是整数零，没有调用者提供的负零；累加器从 `+0.0` 开始，非零贡献是可精确表示的 Q24 值，不会下溢到负零。测试仍须用 `to_bits` 覆盖零、正负抵消、最小一 tick 与最大合法幅值，避免只用非负 profile 掩盖边界。若支持的浮点环境不满足该约定，应保留原零加法或重新界定兼容性，不能声称已证明所有外部 FP 环境等价。

### 为什么 weighted retention 保留原状

一般 `weight` 的 `(weight * zi) * zj` 与 `(weight * zj) * zi` 可能在第一次乘法产生不同舍入。它们的实数值相同，不足以保证原完整矩阵两个方向的位模式相同。所以 `Retained` 必须仍用原全部 `i,j` 循环。这是本次优化的必要分支限制，不是可顺便合并的公共技巧。

## 4. 预算和公开观察

初版应保留原 `solver_multiply_adds` 预算、payload、请求最小预算与 exact-boundary 拒绝行为。它们成为同一算法的保守工作上界；不会因实际略过零乘加就重新给历史输入发不同 credit 或奖励，也不改请求与 profile 摘要。

所有执行时间字段仍按原实时时钟记录，当然不能要求新旧 wall-clock 数值相同。预期相同的是 artifact bytes、generation、各上下文与训练摘要、参数、condition/residual 数值及相同成功/拒绝结果；时间并不是数值等价断言的一部分。

节省项只属于形成段：`np(p+k)` 对比 `n[p(p+1)/2+p]`，还须算镜像赋值、标签检查与循环控制。主报告中的整数计数不是实测速度。本提案不声称降低总训练时间，也不把“少一项乘加”当新效用或发行依据。

## 5. 最小有意义验证计划

不运行新 benchmark，不改原门。实现后先静态核原非 action-only 分支、预算表达式和 solver 字节未变；随后由唯一 native owner 对准确候选执行原 Neuron package 门。

### 新增检查应覆盖真实差异

1. **原形成算法的独立差分对照**：测试参考保留提交 113391 的完整 `p²`/全部 RHS 原算法，候选使用新路径；参考不能调用新 helper，也不能再用三角镜像/skip-zero 得到“预期”。比较加 prior 前后所有 matrix/RHS `to_bits`。有界确定输入覆盖混合符号、消去、一 tick、`±8Q`、多次出现同一 hot label、首/中/末动作位置，以及 `d=64,n=256,k=16` 直接 fitter 上界。这个测试能真实击中漏镜像、错列、错 hot 目标和重排求和；不是把新实现再抄一遍。
2. **实际 public fitter → canonical artifact → integer readout**：复用已有真实 SharedEncoderOwner fixture，在适当合法数据/预算下比较原参考形成所得到的模型与候选的 canonical bytes、数值 receipt（排除耗时）、原 generation、冻结 tail。最大输入若因原条件/参数/输出门拒绝，则两边必须保持相同拒绝；不能为促成 PASS 改 λ/范围门后声称覆盖原拒绝样本。

加 prior 的差分和真实 fitter/cold-readout 可以组织为少量有意义测试，不为每个表达式单独造 mirror test。新测试不授予来源、模型、训练或使用权。

### 原真实测试保持发现和执行

- `one_hot_fit_freezes_nonzero_readouts_and_cold_scores_only_actions`：原有已知精确参数、cold artifact、标签拒绝、heldout split。
- `correlated_equal_diagonals_fail_the_full_matrix_condition_check` 与 `exact_solver_budget_boundaries_and_parameter_delta_are_enforced`：原完整条件数和预算/参数差拒绝。
- `largest_admitted_feature_and_row_counts_work_but_wider_heads_reject`：保留通用 fitter 原宽度/行数边界。
- `action_only_proposal_keeps_full_readout_cost_and_exact_replay`、`action_only_rejects_real_feature_drift_despite_frozen_parameters`、`one_hot_retention_refuses_wrong_action_even_when_squared_error_improves`：原实际 update、完整保持输出、错误 replay。
- `disjoint_action_moments_match_per_row_fit_and_real_cold_readout`、moments proposal domain 与撤回/失败用例：既有不同统计 profile 不能被本次改动误合并。
- weighted retention 的 `unit_anchor_weight_matches_explicit_parent_targets_but_has_distinct_plan`、`anchor_weight_provenance_and_actual_compute_are_bound` 等原入口：保持原目标/预算/来源域。它们不是新的优化成果。

上述是测试**计划与已读源码入口**，不是新的 PASS 声明。原全包的发现、child/ignored 合同、fmt/fix 等门应由唯一 runner 沿实际版本明确保留，不在这里另起测试进程。

## 6. 本提案不包含的另一路工作

Dual solve 或新的低秩维护需要不同浮点计算图及数值验收论证，不能与本片混合。现有 exact affine-gap certificate 在显式 `λ=L/Q` 域确有 `kp(p+2)` 个整数 residual products、`kp` 个 bound squares 的小型检验，但它证明的目标和原完整 inverse diagnostic 不同；将其作为新 profile 的接受条件需要独立授权与审查，不是本次跳过旧门的理由。

当前 A/B 的 source/current ModelUpdate 两个授权 cut、真实来源撤回、durable admission/完成与候选 adoption 均不在本片修改范围。下一步可先审核这一限定提案，决定是否做一个独立、可逐字审的形成段 patch；在此之前没有新生产实现。
