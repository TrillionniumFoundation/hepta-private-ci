# 从 E/F 单行均值到多样本条件 CE：来源与可合并评估契约

固定基线：G，`615a755b6e1764e6462b50c30fb3b2a5f6dc72c2`；下列源码路径相对仓库 `codex-rs/`。本轮只有源码审阅和解析推导，没有新增 solver、拟合、采样、权限或部署。已有 proper loss、总体 excess→policy 界及递归误差传播见 `masked_ndu_targets_zh.md`、`ce_population_policy_gap_zh.md`；本文补它们所需的数据接口。

## 1. 当前真正缺少的接口

| 固定源码 | 当前事实与范围 |
| --- | --- |
| `hepta-agentd/src/cell_decision_replay.rs`，`observe_cell_decision_replay_v1` | 读取当前 Memory、真实 Cell history 和 Ledger；入口明确要求 `bindings.len()==1` |
| `hepta-agentd/src/shared_terminal_source_binding.rs`，`verify_decision_replay_bindings_v1` | 检查完整 dataset 的全部 Decision，但全部关系使用同一个 `source`；不能逐项喂裁切的伪 dataset |
| `hepta-learning-ledger/src/production.rs`，`DatasetFreezePlanV2/derive_dataset` | plan 只有 snapshot/objective/inclusion digest；按同 objective 全部活动 episodes 推导记录，inclusion digest 不执行任意子集筛选 |
| `hepta-agentd/src/cell_terminal_head.rs` | E 只冻结/拟合一行；Replay scope 明确为 `selected-mean-head.v1`；profile 没有 eta 或 continuation 身份 |
| `hepta-agentd/src/cell_terminal_head_publication.rs`，`frozen_binding` | F 的真实发布/冷读同样要求一条关系，不能直接接多 source 新目标 |
| `hepta-neuron/src/masked_head_learning.rs` | 私有构造的分 action 矩、sample 去重和精确合并；不保存可重算指数矩的原行 |
| `hepta-bellman-operator/src/owner_terminal_joint.rs` | 已有 owner terminal 非零 eta 经验 CE，但明确要求常状态；内部 terminal marker 不是实际下一状态、STOP 或预算事件 |

同一 Ledger 累积第二个 Decision 后，新冻结包含同 objective 全部活动 Decision，不能反复调用 E 得到新的单例。已有历史单例若 producer 仍有效、source 仍活动且 witness 已确认可以继续读；`revalidate_dataset_snapshot` 不要求当前 head 等于原 head。这保留合法旧来源，但不是通用多样本抽取器。

最窄新增接口可为 `observe_cell_decision_cohort_v1(cell, definition, learning, complete_dataset, signed_bindings)`，第一版限一个 Cell owner/definition。根据每项原 binding 的 `source_policy_id` 读各自 Memory，以 `decision_record_id` 建键；输出私有构造的 cohort，保留全部真实关系。此 API 是设计，交由独立代码实现者实现，不是本文已完成源码。

必须保持：

1. 原 owner 读取的完整 records 与 receipt 精确一致；Decision 键集和 binding/source 键集一一覆盖，拒绝遗漏、重复、额外或 legacy Decision。不能修改 receipt 裁切子集。
2. 对每项复用原 `Manifest::read/require_decision`、`decision_support`；用该 source 和完整 dataset digest 构造原 `DecisionReplayBindingV1::for_decision`，核原 Generator 签名及全部原身份字段。新增 keyed 多 source 入口不能削弱旧完整集合检查或重释旧签名。
3. 先读全部 Memory/Cell，再读原 Ledger；重新读当前各 Memory 并比较；最后 Ledger I/O 后取 authbus 实际时间，纯核全部 source 时窗、原 evidence/producer 有效期及完整关系。保持原端点语义，不承诺跨 owner 原子快照。
4. Ledger records 上限 4096；Cell history 每次最多 64 queries、总 source material 最多 1 MiB；cohort 另有明确总量上限，不能用循环绕过。摘要排除本地 `frozen_at`，保留原签名、policy revision、Cell checkpoint 与完整来源身份。
5. resolver 的合法观察不自动形成共同训练授权。后续 terminal cohort 须精确核共同 feature/action/prior、behavior/run/units/delay、parameter scope，以及每 episode 唯一当前 Terminal Outcome。不得把失败/未完成行静默丢掉；若要筛选，需真实实现并签入选择规则。
6. 原 Decision event 定义稳定 sample ID；Outcome 更正替换该 sample，不能把新旧两行相加。不同 ID 本身不证明样本独立。post-check 失败保留已计算诊断/原 ACK，关闭当前使用资格。

## 2. 精确反例：均值矩不足以恢复 CE

固定一个 action、八个不同 sample ID、普通 feature 为零且 bias 为一。A 标签为四个 −1、四个 +1；B 为一个 −2、六个 0、一个 +2，全部可精确表示为合法 Q24。两组 N=8，G 仅 bias 对角为 8Q²，h=0，target_square=8Q²，Q=2²⁴。

对 eta>0，负指数矩为

\[
M_A=\cosh\eta,\quad M_B=\tfrac34+\tfrac14\cosh(2\eta)
=\tfrac12(1+\cosh^2\eta),\quad
M_B-M_A=\tfrac12(\cosh\eta-1)^2>0.
\]

所以 CE_B=−log(M_B)/eta < CE_A。相同正 ridge lambda、相同 bias prior p 下，常数预测的目标满足

\[
J'_k(q)=\frac{e^{\eta q}M_k-1}{\eta}+\lambda(q-p),\qquad
J''_k(q)=e^{\eta q}M_k+\lambda>0.
\]

导数差 `J'_B−J'_A` 对所有有限 q 为正；两目标各有唯一无约束极小点，且 q*_B<q*_A。零 feature 对应的另一个参数仍为 prior。因此相同数值矩不能决定非零风险 proper CE 目标或其正则最优解。

这里相同的仅是 **N/G/h/target_square**。当前 stats 另保存私有 `sample_id -> row_digest`，而 row digest 包含标签，所以完整 stats/digest 不同；没有哈希碰撞主张。承诺绑定来源，却不通过当前接口提供可读的原标签或指数矩。原 `merge_exact` 不能被重新命名为风险 critic 训练。

## 3. 固定 candidate 的可合并评估

对一个 action，x 包含 bias，y 是同一冻结 target，theta/prior p 为实数参数。第一版继承 unit weights；若改为 w_i>=0，规则、来源、上限也进入新合约。W=Σw_i>0，固定 eta>0、lambda>0：

\[
J(\theta)=\frac1W\sum_iw_i\frac{e^{\eta(x_i^\top\theta-y_i)}-1-\eta(x_i^\top\theta-y_i)}{\eta^2}
+\frac\lambda2\|\theta-p\|_2^2.
\]

同一 candidate/eta 的各 shard 回传

\[
S_0=\sum_iw_i e^{\eta(x_i^\top\theta-y_i)},\quad
S_1=\sum_iw_i e^{\eta(x_i^\top\theta-y_i)}x_i,\quad
S_2=\sum_iw_i e^{\eta(x_i^\top\theta-y_i)}x_ix_i^\top,
\quad T_x=\sum_iw_ix_i,\ T_y=\sum_iw_iy_i,\ W=\sum_iw_i.
\]

于是

\[
J=\frac{S_0-W-\eta\theta^\top T_x+\eta T_y}{\eta^2W}+\frac\lambda2\|\theta-p\|^2,
\quad\nabla J=\frac{S_1-T_x}{\eta W}+\lambda(\theta-p),
\quad\nabla^2J=\frac{S_2}{W}+\lambda I\succeq\lambda I.
\]

和量在实数代数中可相加。完整 objective 需要 T_y；unit weights 时可从正确绑定的 bias RHS 换算。每 action 使用自己的 W_a，保持旧 learner 的归一化；ridge 在合并后只加一次。W_a=0 表示无监督，该 action 保留 prior，不定义除零目标。

每份响应必须绑定完整 cohort/target law 版本、candidate 参数字节与 action 行序、eta、prior/lambda、feature/units/normalization、预先声明的 shard 及互不重叠 sample 集。换 theta 必须重新合法读取原行并重算，不能把上轮 S2 当恒定 Gram；漏 shard 不是零贡献，更正/撤回后原 summary 不能继续用于当前目标。新 scope 须声明完整非零 eta target；原 `selected-mean-head.v1` grant 不自动升级。

数值实现另需以下明确条件，本文不新增实现：

- eta→0 时直接算 S1−Tx 有消去。令 r=xᵀtheta−y，梯度用 `r·expm1(eta r)/(eta r)` 的连续延拓；loss 用 `r² phi2(eta r)`，phi2(u)=(exp(u)−1−u)/u²、phi2(0)=1/2，须用稳定级数/积分形式，避免再次消去。eta=0 恢复 MSE。
- log scaling 的各 shard 按共同尺度重标；有符号 S1、S2 非对角项仍可能消去。数学可加不是 binary64 逐位精确，exp/求和误差和拒绝语义必须明确；不能因 overflow 静默裁剪或改变 eta。
- 现 feature/参数各在 ±8、宽度≤64，仅给 |q|≤4104、|q−y|≤4112，不保证 naive exp 可计算，也不保证实际 `CellHead.evaluate` 输出域。原 head 输出检查继续保留。
- 对同一**无约束实数经验目标**，若测得梯度 ghat 的严格误差≤e_g，则 `||theta−theta*||₂≤(||ghat||₂+e_g)/lambda`。盒约束最优性须另处理。原 i128 均值 ridge residual 和 G 的 N=1 闭式不是这个 CE 梯度误差界。

共享有限参数与 ridge 仍有投影偏差；经验误差也不是总体误差。propensity 只能依原 Generator 声明及实际信息条件使用，不能由样本频数捏造。已有总体 excess→policy 界的覆盖、统计与 occupancy 条件仍需独立成立。

## 4. 从 terminal CE 到递归 NDU 还缺哪些事实

真实 terminal cohort 最窄学习的是固定 behavior/run 下 `CE_eta[Y|feature,selected action]`，不需要伪造其它 action 标签。固定 eta 可对应独立 head；当前 CellHead 没有隐式 eta 输入，跨风险使用须有明确 feature/profile 或 artifact family。

固定 target policy、充分下一状态以及 r/D 在下次动作前可见时，总回报 R=r+D R' 对应 entropic target `y=r+D Ubar(S',eta D)`，D>=0 且 eta D 在已定义风险域。已有 CE 单调/平移界将 continuation 误差 e 传播为至多 dbar·e；它不能补出未观测 transition。

| 最小新增 typed 事实 | 当前 E/F 的边界 |
| --- | --- |
| 原 Decision/Cell operation → 同一实际 transition 的 source/next state、终止标记和关联 ID | Ledger 每 episode 只接受一个 Decision；当前没有多步 parent/next-transition 关系 |
| 同一联合观测的 r、D、S'，资源/预算时钟和费用归属 | terminal scalar、Cell latency、内部 boundary marker 不能推成这些事实；不得独立化 r/D/S' 或重复扣费 |
| 下一状态可见信息、动作集合、state/encoder 版本与完成/STOP 条件 | digest 不证明 controlled sufficient state；预算耗尽不等于生成完成 |
| 冻结 continuation artifact/参数、target policy/生成参数、偏好/driver、risk eta D、单位 | 当前 profile 没有 continuation 身份；随机 D 时固定 eta head 不能自动给出 eta D 的值 |
| 当前原 owner 信任、撤回、target 量化/预测误差和修订 lineage | caller 给的 y 或旧摘要不是当前可用监督 |

实际终端可显式令 continuation 为零并沿原完整 terminal utility，这不制造非终端样本。bootstrap target critic 在一次 evaluation/fit 中须冻结并合法读回；若 target 随当前 theta 一起变化，上述固定-target 凸性证明不再直接适用。target policy 与 behavior continuation 不同，仍需真实执行、可靠受控 law 或满足支持/信息条件的明确轨迹修正。

一般 NDU 另需其 driver、forward/joint-noise/time-step 与 BSDE/递归目标；CE loss 不是任意 driver 的通用 loss，Z 也不是 head 权重梯度。已有一般敏感度和 HJB 证明不自动提供这些数据。

## 5. 下一块的可审验收

先闭合完整 dataset 的多 source resolver，再实现一次固定 candidate 的可验证评估；两步都不需要新增 optimizer。必要 fixtures：两次不同真实 Cell journal 操作、两个 signed Decision/Terminal Outcome、一个完整当前 dataset、逐 Decision 的原 Generator 关系；核真实 feature/selected-action/label 身份，遗漏/重复/外来关系拒绝。

更正 Outcome 后旧 cohort 不可用，新 cohort 保留原 Decision sample ID；任一 Memory 撤回、证据到期、witness 故障或后检查失败关闭当前结果，保留实际计算/ACK 事实，不通过删除失败行改 objective。对后续训练另核共同 profile/scope；来源正确不自动意味着统计充分、全局策略改善或生产 activation。

本轮新增的是：数值矩不可恢复 CE 的解析反例、singleton/full-dataset 的实际接口阻塞、同 candidate 可重算和量的身份要求，以及递归 transition/continuation 缺项。既有 proper loss 与 population 界没有被重新标为已执行训练。
