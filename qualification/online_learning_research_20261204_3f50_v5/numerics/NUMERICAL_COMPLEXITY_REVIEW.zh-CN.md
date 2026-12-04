# 真实 Cell head 求解成本、共享结构与可实施优化边界

状态：**固定源码与数学审查；没有运行 Rust、模型、仓库测试或性能基准；固定基线及 A/B 冻结源未改。** 本文以已发布提交 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc` 的 Neuron 为数值基准。32 行有限样本 adapter 是另一个冻结的 `stage-b-prefmt-v2` 候选，状态仍为 `SOURCE_ONLY_NOT_FORMATTED_NOT_COMPILED_NOT_RUN`，不能把它的调用接线算作 113391 已发布或已执行行为。后续获准的单位权重形成优化仅写入独立候选目录，另行记录，尚未格式化/编译/运行。

## 1. 先给结论

原实现已经为所有训练输出建立**一个 Gram 矩阵、做一次 Cholesky 分解**。每个动作只增加右端项及利用同一分解的三角求解；没有把所有动作参数耦成一个 `(kp) × (kp)` 大稠密系统，也没有每个动作重新分解 Gram。可优化的事实是：原求解器还求解了 `p` 个单位右端，并做完整逆残差检查；这部分也是三次复杂度，且在本 adapter 的小批量范围内占据更多源码预算项。不能通过删除该数值门来宣布训练加速。[S1][S2]

对当前冻结 adapter 的 64 维配置，令训练行数为 `n`，保持行数为 `r`，动作数为 `k`，加上显式 bias 后 `p = 65`。adapter 要求两组均非空且 `n + r ≤ 32`，所以 **`n ≤ 31`**。原 update 另有 `pk ≤ 1024`，因而这个 64 维 update 路径要求 **`k ≤ 15`**；不能把 general head 可有 16 个动作误当成该 update 的可接收范围。普通直接 ridge fitter 的 256 行上限、独立 update 保持集上限和 adapter 的 32 行总量是三种不同边界。[S1][S3][A1]

存在三类不同工作：

1. **不换目标和数值验收的窄优化候选**：只在单位权重 one-hot action 路径按三角形形成对称 Gram，并仅累计每行非零标签对应的 RHS；保留原求解、condition/residual、Q24 冻结、参数差和保持门。这减少确定的形成工作，不代表已测得时间收益。
2. **已有能力的实际接线**：仓库已经有精确整数充分统计量的累积、合并、减去真实贡献及 solver-only fit。它要求相同完整父模型和来源身份；原 durable training owner 明确不接受 moments-backed learner，不能靠传一个摘要替代原有完整输入 admission。[S4][S5][S6]
3. **需要新数值 profile 的候选**：在 `n < p` 时用 dual solve，或维护低秩更新，确有数学工作量优势；但原完整逆残差门、浮点舍入、Q24 边界与全父模型绑定仍需单独解决。现有源码不支持直接把这些方案称为同精度、同接受集合的替换。

## 2. 实际被优化的参数与目标

固定特征列组成 `Z ∈ R^(p×n)`，最后一行为常数 1；`Y ∈ R^(k×n)` 是训练目标，`W0 ∈ R^(k×p)` 是父模型相应参数（含 bias）。原目标是 SUM 形式：

\[
J(W)=\|WZ-Y\|_F^2+\lambda\|W-W_0\|_F^2,\qquad \lambda>0.
\]

原计划接受有限正 `λ ≤ 10^6`；bias 与其他参数一起正则化，不是自由截距。ActionOnly profile 的 `Y` 是精确 one-hot Q24 标签，只训练动作行；value、uncertainty 和 abstention threshold 冻结。legacy profile 训练动作加 value，仍不训练 uncertainty。[S1][S7]

令

\[
A=ZZ^T+\lambda I_p,\qquad B=YZ^T+\lambda W_0.
\]

由于 `λ > 0`，实数问题的唯一解为 `W*=BA^{-1}`。目标按输出行可分，但所有行共享 `A`。代码正是先形成一个 `p²` Gram、一个 `kp` RHS，再调用一次 `solve(gram, rhs, p, k)`。保持集上的 argmax、abstain 等检查是拟合后的接受条件，没有把它们偷偷变成联合非线性优化目标。[S1][S2][S3]

这解释了本项目可以明确主张的“无 BP”：**对固定合法特征及已给定标签的这一 affine head，求解上述正则化目标不需要反向传播。** 它不证明特征表示已学好，不把教师行为视为真实任务效用，也不证明同一个解对未见任务或整个 foundation model 最优。

## 3. 原代码的计算结构与预算

### 3.1 求解器的真实顺序

`cell_head_ridge_solver::solve` 先按最大对角元素缩放 Gram/RHS，然后依次执行：[S2]

| 阶段 | 实际结构 | 渐近计算量 |
| --- | --- | --- |
| Cholesky | 对一个 `p × p` 矩阵分解一次 | `O(p³)` |
| 逆诊断 | 对 `p` 个单位向量使用同一三角分解，再算每列完整 `A x - e` | `O(p³)` |
| 训练输出 | 对 `k` 个 RHS 使用同一分解，再算完整残差 | `O(kp²)` |
| Q24 冻结 | 对训练参数舍入、检查范围/参数差，构造新 generation | `O(kp)`，另有完整 artifact 拷贝和摘要 |

逆诊断要求 inverse residual 不超过 `1e-8`，并使用原完整矩阵的无穷范数构造 condition estimate，要求不超过 `1e6`；各输出的相对残差要求不超过 `1e-10`。源码明说这是 native FP64 诊断，不是区间算术证书。[S2]

因此，从原始已编码训练行开始，一次 ordinary action-only fit 的主算术量为

\[
O(np^2+nkp+p^3+kp^2).
\]

该式尚未包含输入取得、实际 encoder、当前授权、原 journal I/O 和外部验证。多输出共享 Gram 已经实现，不能再次将其计为新优化。

### 3.2 源码定义的整数预算

原代码使用以下 dot-product/prior 预算项：

\[
T=n p(p+k)+kp+\frac{p^3-p}{6}+(p+k)p(2p-1).
\]

其中最后一项包含 `p` 次逆列及 `k` 次 RHS 的三角求解与完整残差乘积。预算不是硬件 FLOPs：除法、开方、范数扫描、验证、摘要、分配等不因此消失。原 weighted retention fitter 还为 anchor 的加权乘法另加项；不能把它与单位权重 action-only 路径混用。[S1][S8]

原 FP64 solver payload 上界字段为

\[
M=8(2p^2+2kp+4p)\ \text{bytes}.
\]

注释明确排除输入、Q24 artifact、摘要、allocator metadata 和进程 RSS。learner 的工作内存字段是 `524288 + M`；它不是实测峰值。learner steps 另加 `2r(k+2)d`，因为父、候选两次实际 inference 都计算动作、value、uncertainty，即使后两类参数被冻结。[S1][S3]

下面只是对原公式的纯整数代入，没有执行 solver。`n=31,r=1,d=64,p=65` 是总量 32 且两组非空的一组合法尺寸上界示例，不声称其数据通过所有条件/保持门。

| 原预算项 | `k=2` | `k=15` |
| --- | ---: | ---: |
| Gram/RHS 形成 | 135,005 | 161,200 |
| prior | 130 | 975 |
| 一次 Cholesky 内积项 | 45,760 | 45,760 |
| `p` 个逆列三角求解与完整残差 | 545,025 | 545,025 |
| `k` 个 RHS 三角求解与完整残差 | 16,770 | 125,775 |
| solver 总项 `T` | 742,690 | 878,735 |
| 完整父/候选保持推理项 | 512 | 2,176 |
| solver payload `M` | 71,760 B | 85,280 B |
| learner 工作内存字段 | 596,048 B | 609,568 B |

表中诊断项较大是源码计算结构结论，**不是 CPU 采样比例或 wall-time 结论**。完整代入及有理数比值见同目录 `STATIC_FORMULA_COUNTS.json`。

## 4. 完整一次使用的成本边界

原代码有几种不同的时间及资源记录，不能相互替代：[S1][S3][S6][A1][A2]

| 边界 | 已在该边界内 | 在该边界外或没有由它计量 |
| --- | --- | --- |
| `solver_elapsed_nanos` | 缩放、分解、完整逆诊断、各 RHS 求解/残差 | Gram/RHS 形成、Q24 冻结、输入/来源/encoder、保持检查、journal |
| `fit_elapsed_nanos` | fitter 内验证、形成、solver、冻结及其摘要等 | 上游实际编码、保持集评估、owner 来源/授权、持久化 |
| learner `propose` elapsed | request 编码/摘要、请求检查、拟合、artifact 编码和冷解码、父/候选保持推理、接受决定 | learner 构造时的完整 dataset 规范 JSON/hash；上游 Memory 与编码；journal admission/completion I/O |
| training journal | 原 admission 的完整输入保存、两次来源与模型授权 cut、完成记录验证/编码/冷解码/持久化 | 没有把这些成本加回 fitter 的数值 receipt；源码要求 enclosing host 单独计量 |

`propose` 用阶段性 elapsed 检查并在最终结果上再次核预算；这不是抢占式 CPU 限制，也不能保证某一个未中断的长阶段在预算时刻被立即终止。原 journal 同样明确要求 host 提供硬时间/CPU 限制。[S3][S6]

冻结 B adapter 还有可核的实际顺序：

1. `prepare_finite_training_material` 从私有 pre-send 输入选择真实样本，执行第一次当前 Memory 来源读取；保持行由实际 candidate encoder 在下一 generation 生成 batch，并核对原上下文。它构造一次 learner，以取得真实 dataset/mask/budget 绑定。
2. `executor.prepare` 在 bounded blocking task 中再次构造 learner，调用原 journal preview，并生成所需权限描述；它不能拟合或发许可。
3. `executor.start` 再构造 learner，调用原 `journal.admit(...).run()`。独立 async reader 最多服务两次实际来源读取，分别对应 admission 和紧邻拟合的再次检查；只有这一条原 run 进入一次 `propose`。
4. 完成后读取同一原 journal 的历史状态；不自动重试教师，不用 cold readback 重铸新的 fit permit。[A1][A2][S6]

所以有三次原 learner 构造/规范输入验证，但没有三次 fit。纯不可变 dataset 的重复规范化可以作为将来 profiling 的具体候选；当前来源/模型两次授权 cut 有不同安全时点，**不能为了消除重复工作把它们缓存成一次**。这里没有测量这些阶段的占比，也没有新建无调用者的缓存 API。

## 5. 已有充分统计量：能复用什么，不能省掉什么

当前代码已经存储带 bias 的精确整数 moments：

\[
G_Q=\sum_i z_{Q,i}z_{Q,i}^{T},\qquad H_Q=\sum_i y_{Q,i}z_{Q,i}^{T}.
\]

它们使用 checked `i128` 累积。按原单字段 `8Q`、至多 256 行的边界，每个 Gram 元素绝对值不超过 `256(8Q)^2=2^62`；该边界不等于转成 FP64 后仍无舍入。拟合时一次转换并除以 `Q²`，然后仅加一次 `λI` 与 `λW0`。合并未正则化 moments 后再加一次 prior，是当前代码已有语义。[S4]

实际约束包括：

- 完整 parent head 相等，不能只比较 encoder 或维度；action-only wrapper 还核 binding、supervision、scope。
- 行身份集合及内容摘要必须对应真实贡献，merge 拒绝重叠 row ID，subtract 要求实际完整匹配的贡献；完全移除返回空结果而不是伪造零样本拟合。
- update 使用 statistics 时仍带完整原训练行，重新校验 row identities/context/split；不是只接收任意 `dataset_digest`。
- 原 durable `CellHeadTrainingJournalV1::admit` 的首个 profile 明确只接受 per-row action-only，learner 的 admission material 对 `statistics.is_some()` 拒绝。因此 moments-only 的 durable admission、冷恢复和来源撤回接线仍是实际缺口。[S4][S5][S6]

这使相同父模型、相同已认证表示上的 shard 合并成为真实可用的数值库能力。合并本身仍须读取并合并矩阵和身份，若接入 durable owner，还必须把来源贡献撤回、失败 attempt 和候选完成的原子边界保留在原日志中。不能把库 API 的存在视为生产调用已经接通。

原 stats profile 与 per-row profile 分开是有理由的：前者精确整数求和后转 FP64，后者每行做 FP64 乘加。对任意合法输入，累积舍入顺序不一样，可能越过 Q24 参数舍入边界。已有相等 fixture 不构成所有输入逐 bit 等价证明。[S4][S5]

通信也不免费。当前私有存储使用完整 `p² + kp` 个 `i128` 数值，`p=65,k=2` 时仅这两数组就有 69,680 B，尚未包含行身份、来源、父模型与协议开销。若另设计理想对称 FP64 传输，数值量可降至 18,200 B；但对 `n≤31` 的原始 Q24 feature/target 数组 `8(64+2)n=528n≤16,368 B`，它仍较大，且改变了精度和编码假设。这是静态字节比较，不是现有网络 codec 或隐私承诺。足够统计量本身也不提供保密性，特别是含常数 bias 的单行 moments 能直接泄露对应行的数值。

## 6. 最小兼容优化候选：只缩减 action-only 形成工作

原单位权重 action-only 分支逐样本遍历完整 `p²` Gram，并为每个 one-hot 的零目标也形成 RHS 乘加。可以在这个明确 profile 内考虑：

1. 每个样本只累计 Gram 的一个三角形，保持每个元素原来的样本顺序，完成后镜像另一半。
2. 每个样本仅累计其唯一非零 one-hot 目标对应的 RHS；其他 RHS 保持原来的零贡献语义。
3. 保留同一个原 solver、condition/residual 门、Q24 冻结、完整 artifact 编码/冷解码、原参数差和所有保持接受条件。

在当前有限 Q24 输入、单位权重、通常的 IEEE binary64 运算语义下，对称乘积交换后产生相同舍入结果；再按相同样本顺序累加，才能得到相同对称元素。one-hot RHS 的非零贡献就是原 Q24 feature，其任意部分和 tick 的绝对值至多 `256×8Q=2^35`，在加 prior 前可被 binary64 精确表示。实现仍须保留求和顺序、符号零/舍入边界与支持平台的实际数值语义，不能只根据数学对称性改成任意 BLAS/reassociation。[S1][S2]

**不应将同一变换未经论证套到 weighted retention**：原计算顺序是 `(weight * zi) * zj`，与交换 `i/j` 后先舍入 `weight * zj` 的顺序不同；对任意 FP64 weight，其对称数学目标不保证逐 bit 对称形成结果。[S1][S8]

仅按原 dot-term 口径，单位 one-hot 路径的形成项由 `np(p+k)` 变成 `n[p(p+1)/2+p]`，此外仍需标签检查、镜像拷贝和索引工作。对上表两例，新形成项均为 68,510，相对原完整 solver 预算差分别为 66,495 和 92,690（约 8.95% 和 10.55%）。这不是全部 CPU 指令减少比例，更不是端到端时间提升。保留旧预算可以作为保守上界；如需改变公开 receipt 数值/计费解释，必须单独审核合同及 exact-boundary tests，不能顺便重定义“已执行工作”。

必要而有意义的验证应针对原 profile：真实 one-hot fit 的 artifact/receipt 数值与原参考路径一致（不要求耗时相同）、边界正负 Q24/消去/符号零、原 condition 拒绝与 exact budget 边界、cold artifact、保持 argmax 与 value/uncertainty 不变。不要用 mirror 实现生成预期值；原真实测试与独立固定参考是基础。独立候选位于 `/workspace/scratch/3f50abfcc071/neuron-onehot-formation-source-v1/prefmt-v1`：仅两源文件，并新增两个使用解析有理数预期的真实 fitter/cold-load 测试定义；它仍是 SOURCE_ONLY，本文没有执行它。

## 7. Dual solve：适合该小批量，但不是原 profile 的直接替身

由 `W*A=B` 减去 `W0*A` 得

\[
(W^*-W_0)(\lambda I_p+ZZ^T)=(Y-W_0Z)Z^T.
\]

利用 `Z^T(λI_p+ZZ^T)^{-1}=(λI_n+Z^TZ)^{-1}Z^T`，得到

\[
W^*=W_0+(Y-W_0Z)(\lambda I_n+Z^TZ)^{-1}Z^T.
\]

因为 bias 已放入 `Z` 且使用同一 `λ` 正则化，此恒等式直接适用于当前实数目标；若将 bias 改成不正则化，则不能照抄。[S1]

新矩阵为 `n × n`，主要工作为形成 `ZᵀZ` 的 `O(pn²)`、一次分解 `O(n³)`，以及 `O(kpn+kn²)` 的残差与恢复。已给定 feature/target 后的数学主量是

\[
O(pn^2+n^3+kpn+kn^2).
\]

在 `p=65,n=31` 时，单独 Cholesky 内积计数由 45,760 降为 4,960，比例为 `286/31`。**这不是整次训练快 9 倍的依据**：原 545,025 个逆列诊断项尚未处理，上游材料与保持/持久化也未处理。若仍明确构造 `A^{-1}` 并照原方式算完整 `AA^{-1}-I`，其三次工作不会因换一个小分解自动消失。

此外：

- 代码核的是原矩阵的无穷范数 condition/residual，不能拿 dual 矩阵的 condition 数直接顶替；`n<p` 还存在 primal 的 `λ` 特征子空间。
- FP64 中两条计算图不逐 bit 等价；即使实数解相同，也可能导致最后 Q24 参数、最大参数差、保持输出及 argmax 不同。
- 现有 exact certificate 只在显式 `λ=L/Q` 域给出 affine-SUM ridge 目标差的上界，且检查实际量化候选。它不是任意 `f64 λ` 的证书，不是原 Q24 inference 损失、未见任务表现或使用许可的证书。[S9]

现有 certificate 内核报告 `kp(p+2)` 个整数 residual products 和 `kp` 个 bound squares，提供了一个具体可复用的目标差验证部件；不能把这个不同目标的证明误称为已经通过原 inverse diagnostic。因此可实施路线是一个明确版本化数值 profile，保持同一真实输入/父模型/来源/保持门，并为新分解诊断给出可审的保守误差界。没有这些补充，不应把 dual 结果贴回原 profile 标签或借原 solver 测试资格。

## 8. 低秩更新与跨代复用的实际限制

同一个固定特征与 prior 的 ridge 目标中，新增少量真实行可以用低秩更新维护充分统计量或因子；这是数学机会。但当前实现每次 fit 仍重新求解，private stats 严格绑定完整父模型，候选 generation 相邻推进，batch 也带 generation。接受一次 candidate 后，下一目标的 prior 已变；要保持相同 `λ`，RHS 还需要对应 `λΔW0` 修正，不能只更新 Gram 后重贴旧统计量的 generation。[S3][S4][S5]

撤回也不仅是矩阵相减：必须减去对应真实 row 内容，保留来源范围与历史身份，保持正定性及原数值接受门，并在原 durable owner 中确定撤回与候选提交的时序。当前 source audit 没有证明跨 generation 的合法 owner 接线，也没有实施新缓存或 RLS 协议。

可量化的收益主张应限定为：固定合法表示、真实同输入/目标、相同 regularizer/prior 语义、明确诊断 profile 内，减少某段数值算术。未知的 encoder/教师成本、原观察能否支持目标、持续保留旧任务与完全分布式网络性能，都不能由这一推导补齐。

## 9. 原测试入口与后续最小原生门

以下均是固定版本里已存在的真实测试源码，本审查没有执行它们，也不把旧 e3/其他分支的 PASS 转移到新候选：

| 原入口 | 要保留的实际边界 |
| --- | --- |
| `cell_head_ridge_tests::correlated_equal_diagonals_fail_the_full_matrix_condition_check` | 对角相同仍可能病态；不能改成只检查对角 |
| `cell_head_ridge_tests::exact_solver_budget_boundaries_and_parameter_delta_are_enforced` | 恰好预算可过，少一 byte/term 拒绝；参数差不裁剪 |
| `cell_head_ridge_tests::largest_admitted_feature_and_row_counts_work_but_wider_heads_reject` | 真正构造 64 维/256 行并拒绝 65 维；这是 fitter 边界，不能代替 adapter 32 总量 |
| `one_hot_fit_freezes_nonzero_readouts_and_cold_scores_only_actions`；`action_only_proposal_keeps_full_readout_cost_and_exact_replay`；`action_only_rejects_real_feature_drift_despite_frozen_parameters`；`one_hot_retention_refuses_wrong_action_even_when_squared_error_improves` | 已完整读对应四个原测试体：真实 cold readout、漂移、aggregate SSE 掩盖回退、精确 replay 与失败留存 |
| `disjoint_action_moments_match_per_row_fit_and_real_cold_readout`；`same_parent_with_reordered_actions_or_changed_recipe_cannot_merge`；`cell_head_update_statistics_tests.rs` 的四个原用例 | 已读对应六个测试体；包含向实际下一代 cold head 重用旧 moments 被拒绝，以及撤回行与完整 rows 必须同时一致 |
| `exact_zero_and_incompatible_candidate_or_lambda_are_unambiguous` | 已完整读原测试体；合法零 bound、λ 范围、generation/encoder/宽度/frozen tail 不兼容拒绝 |
| training journal 原模块 | 原 admission 前持久化、两授权 cut、冷态不重 fit、完成记录验证 |

本审查实际完整读了上述 14 个测试体，精确函数名和定义位置在 `READ_SCOPE.json`；training journal 测试在本轮只定位名称，没有重复全审其全部 fixture。所有这些仍是源码证据，不能把目录存在或曾读测试称为执行通过。后续窄优化的最小资格应是同一准确候选源上的原 Neuron package 门及必要新反例，由唯一 runner 排队，不因这是“小改”绕过现有门。

## 10. 来源索引与当前证据范围

- [S1] 固定 [cell_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge.rs)，Git blob `cf02e265626b5677796f86f569d16b6558987222`。目标/计划/receipt、形成与计数、冻结、holdout。
- [S2] 固定 [cell_head_ridge_solver.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs)，blob `908c1139c2ea63806400596bea9eb122740a37ca`。已全文读原求解流程。
- [S3] 固定 [cell_head_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_update.rs)（`c587a0978befb5ed391e087bcf0dfbce21ad4f4e`）及 [cell_head_update_data.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_update_data.rs)（`2dde58e51825d474e3d224eb758de31cedf4197a`）。
- [S4] 固定 [cell_head_ridge_statistics_core.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs)，blob `63b06db259c00b80874bef94c0efe1a615f18ffc`。
- [S5] 固定 [cell_head_action_only_statistics.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs)（`db4b79349547a3049780319ba4900cb9f7d67178`）与 [cell_head_update_statistics.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_update_statistics.rs)（`a58eb92ded605ee26d2863aafa27a6a9cd3eb479`）。
- [S6] 固定 [cell_head_training.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_training.rs)，blob `bf32d9bed5dc17f08ba5a697eec1671d27cb8d9e`。
- [S7] 固定 [cell_head_ridge_targets.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_targets.rs)（`8db96547fab6bfd8a22fbc1d5e8f96f4917f67c0`）及 [cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head.rs)（`262a6c05683efccb30f416cda614493c39a5bec8`）。后者实际 inference 使用 i128 累积后 trunc toward zero；fitter 的 FP64 参数冻结是另一层舍入。
- [S8] 固定 [cell_head_retention.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_retention.rs)，blob `5e29a67e82988a59b27ef330eed8e2964782e165`。
- [S9] 固定 [cell_head_ridge_certificate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_certificate.rs) 与 [cell_head_action_only_certificate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_action_only_certificate.rs)。
- [A1/A2] 冻结候选 `stage-b-prefmt-v2` manifest SHA256 `6d9bbd3be21581e0fec3a92438575bb948524fc62f88ea90c36e790c74910c8a`。两生产源 `native_cell_training.rs` / `native_cell_training_owner.rs` 分别是 blob `01bda31bbf6b9c6f9d3e3d2f861795a0d20bfb36` / `b1c4857e9737df0930ecedd1ddc653f3e2a2cc9f`；独立恢复与逐字身份见本目录 `ADAPTER_SOURCE_IDENTITY.json`。
- [A3] 同一冻结候选的 `native_cell_input.rs`，blob `09cfca97838a121bc18015e985517748ac22f1ec`；第 28 行 WIDTH=64、第 64 行实际 parent.width 检查与真实 identity driver 已读并核，见 `ADAPTER_WIDTH_PROFILE_IDENTITY.json`。这证明当前具体 finite profile 的宽度，不是所有未来 encoder 的统一上限。

最初曾逐 blob 核对 38 份 Neuron 源（348,251 B），旧身份表 SHA256 `d305ae9201e8197ea56773d70c0769bc4b6ad556f4e6ba89fee09df318dfa0be`。临时目录重置后，四份原 GET 从会话原响应恢复，团队随后按固定 113391 完整恢复 165 blobs/1,642,155 B，并重算 Neuron tree `5086f880351f43359b0e18888112e884d6a67ba4`（完整读回 SHA256 `76f6c9047c6ccfd614c7cd0763143fcd2bf17fa626f1533389903866309ab2cb`）。本目录现在独立重新选定并核对 38 份实际分析/测试上下文源，共 326,459 B，索引 SHA256 `afd0b8d1753f640981a52d08a42271d12946441a0dc4028d5ef400030504364b`。这是清楚声明的新范围，不冒称已重建丢失旧 manifest 的同一字节。`READ_SCOPE.json` 分开全文、局部、仅身份/名称读取；恢复和静态算术均不产生原生资格。
