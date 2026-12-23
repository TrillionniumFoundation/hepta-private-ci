# 有限未提交训练轨迹：最小接口与后续协议草案

本目录把 [质量可行性说明](../ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md) 收敛成一个可实现的 **单臂、train-only** 能力恢复闭环。数值和选择顺序写入 [PROTOCOL_DRAFT.json](PROTOCOL_DRAFT.json)；当前只有接口设计，没有实现或执行新的训练。设计只依据固定源码、已公开 pilot、共同初值和来源元数据，未读取正式中途 outcomes。既有三臂、四轮规则、唯一 primary 和全部正式结果保持原样。

## 1. 本次实际实现边界

沿用当前真实 UTF-8/PNG/WAV/AVI、两次 refinement、正整数政策和实际 `G-fee`。目标仍是 **terminal-only entropic CE，eta=1**，即已经接线的 NDU 特例。其路径是：冻结 encoder bank → 可训练 adapter → 4 步初值 phase → 原 heads/policy → 实际输出反馈 → 原 MLP `advance`。当前 phase 不在每次 feedback 后继续携带物理状态演化，也没有 first-passage/reset。

本次的可验证目标是：有限监督轨迹能否恢复全部必需输出；从这个候选出发，有限 joint NDU 轨迹能否在保持完成与逐模态均值条件下通过原实际 CE 门。它不会把 CE 或这条初值接线表述为一般 Duffie–Epstein 递归 NDU、全模态大模型或 BP-free 已完成。[原接口](../ndu_natural_phase_20261223/model_bridge.py)

## 2. 固定起点与 19 个文字发射位点

使用原 pilot 的完整 `phase_trainable` 初值 `a2059795…`，而非任意正式训练的中间/最终 checkpoint。输入是原顺序的 8 个训练 context，语义读取 evaluation 为零；全部 295 文件继续先后身份核验。任何目标只进入训练损失和 evaluator。

每个 context 的完整树具有 19 个文字 head 调用位置：初始根的 sign=0；根文字 refinement 的 sign=−1,+1；原 8 个 child 节点各自的两个文字 refinement sign。共 152 个监督位点，使用原目标无关的 h0/h1 F32 words 和原 innovation。这里的 152 是有序模型位点数，不是独立样本数。

有一项可利用而且必须核实的源码条件：`flow1` 输入依次为 h16、action5、feedback16、budget3、mask4；原初始化把 `flow1_w[:,21:37]` 置零。若只改变文字头，其他参数和 h0 不变，则在解析模型中 h1 对变化的文字反馈不敏感，所有非文字输出与 policy 也保持不变。新代码不得把这个推导当成 F32 字节证明：每个实际候选仍逐字核全部节点 state/policy/count，以及全部非文字 payload；不一致即该固定状态方案失败，禁止临时换成别的状态采集规则。[原模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_model.py)

原始实际树先完整保存，再取这些公开状态形成不可变 `FrozenTextSites`。标签随后按对应训练 context 绑定。需要明确区分：创新 sign 是该 head 的生成事件参数，可以进入生成头；它不能被添加为原 actor 的可见输入。

## 3. 监督 shadow 轨迹：32 步，固定 8/32 两个候选

仅更新 `base.head0_w` 和 `base.head0_b`，共 279,616 个 F32 参数。其余参数字节完全冻结；保留原模块的 `requires_grad` 标记，通过明确的两个参数列表请求梯度，避免破坏 `PhaseMedia.blocks` 的现有契约。这个阶段不训练 phase；从原实际树保存的固定输入反传到文字头，不声称在这些缓存上做完整端到端梯度。

使用声明的新 batched F32 线性 head 计算 152 个位点，而实际候选仍由原 scalar head/codec 产生。令 \(\widetilde y_e\) 是目标字节序列末尾加一个 EOS，训练 loss 定义为

\[
L_{\rm text}=\frac1{152}\sum_e\left[
\frac1{|y_e|+1}\sum_{j=0}^{|y_e|}\operatorname{CE}(z_{ej},\widetilde y_{ej})
+\operatorname{softplus}(1+z_{e,0,\mathrm{EOS}}-z_{e,0,y_{e,0}})\right].
\]

第一项包含实际目标字节及结束 EOS，各位点先按自己的目标长度求均值，再等权平均位点；padding 不贡献 loss。第二项直接针对已知首 EOS 平台，目标是提高正确首字节相对 EOS 的 margin，不能把这个代理下降叫作实际文字质量提升。准入要求目标为合法非空 UTF-8 且长 1–63 字节。

预设 Adam 32 步：lr=1/32，beta=(0.9,0.999)，epsilon=1e−8，无 weight decay/AMSGrad；两块共同梯度 L2 上限 1，F64 累加 norm，F32 moments，更新后参数投影到 [-4,4]，moments 不重置。实现前必须固定实际运算顺序和库入口。此选择针对明确的 EOS=.5 初始化与小步平台，不来源于正式结果，也不保证 32 步足够。

第 8、32 步产生两份完整候选 checkpoint；两者都实际枚举并保留后，按固定顺序选择第一个同时满足下列条件的候选：

- 上节全部冻结状态/非文字/policy 不变量成立；
- 完整 584 终端 atom 的必需模态失败质量为零；
- 实际文本质量均值严格高于初值；
- 原实际区间门 `L_candidate-U_initial > 2^-32` 成立。

原始文本在所有正质量叶均为空且面对非空目标，因此原文字质量为零。若不变量成立，新文字质量总在 [0,1]，其余模态、质量权重与费用完全相同，原联合回报逐叶不降；只要有正质量叶的文字质量严格提高，CE 也严格提高。这是本特殊 head-only 方案的性质。实际门仍必须支付两份 Q32 的误差，不能用该解析单调性跳过原件评分。

如果两个候选都不满足条件，保留初值并返回 `capability_not_restored`。完整 32 步和两个失败候选均留下，后续 joint 阶段按预定分支不运行；不据结果自动加步数、删掉困难 refinement 或放宽完成条件。

## 4. Joint shadow 轨迹：两步连续工作参数，原生成目标

从选中的监督候选开始，调用原 `model_bridge.gradient` 与 `update` 两次，仍用原 `soft_partition(factorized=False)`、全 827,147 坐标、STEP=1/8、整体 norm cap 和原 boxes。此最小版本不同时换 LR center、codec 或新 NDU driver。

第二次提案从尚未提交的第一次工作参数继续计算，即使第一次 actual law 不会通过最终门。两个 checkpoint、完整原梯度和实际 law 都保存后，按 [1,2] 选择第一个满足“失败质量为零、各模态实际均值均不低于监督 anchor、原 CE 严格优于该 anchor”的候选；否则保留监督 anchor。

这样最多有两次被接受的模型替换，工作轨迹的 32+2 次参数更新不等于 34 次已接受改进。joint 候选的生成仍使用有偏代理；实际 gate 证明的是被提交候选对固定 cohort 的原回报改善。若主要收益来自更早 STOP，报告为费用变化，并保留全部内容指标。

当前完成谓词仅要求合法非空文字及原其他媒体格式/长度。它是结构完成门，不是语义正确性；未来任务相关阈值另立合同。机会预算接口用精确 Fraction 保留，**本次固定 delta=0**，不允许运行时因困难而自动变成宽松 chance 约束。

## 5. 最小新增模块与审计接口

实现应放在本新目录，不修改原 21 源、11 源 reader、typed law 或三臂 comparison。可按以下四个边界分工，每个复杂模块保持小于 500 行：

```python
# 只收目标无关的原树公开状态；完整顺序和 checkpoint 绑定。
collect_frozen_text_sites(actual_trees, source_checkpoint) -> FrozenTextSites

# 返回两份候选及全部内部步骤日志；不提交模型。
supervised_trajectory(base, sites, training_targets, fixed_config, store) -> Candidates

# 复用原实际 build/evaluate/strict_batch；新 completion 记录单独计算。
score_candidate(checkpoint, training_packets, original_core, store) -> ActualEvaluation

# 连续未提交两步；完整梯度与候选 law 保留。
joint_trajectory(warmup_anchor, training_packets, fixed_config, store) -> Candidates

# 标准库。精确失败质量、质量分项和原 CE 区间共同判定。
select_first_qualified(anchor_evaluation, ordered_candidates, contract) -> Decision
```

`FrozenTextSites` 保留 152 个来源位置、原 h words、innovation、原 context 索引和 source/checkpoint hash；target 不属于其生成侧字段。监督训练另持有 `TrainingLabels`。完整模型 checkpoint 继续保存原 `requires_grad` 元数据；新日志必须另列 `optimized_blocks/coordinates`，不能把这些标记误称为本监督阶段请求了 827,147 个梯度。

第 8/32 步保存完整 checkpoint、原始两块 gradient 和更新后的 Adam m/v words。其余 30 步保存每块完整 raw hash、finite/count/min/max/L2/Linf、更新前后参数与 moments 身份、loss、norm/scale 和计时。**不保存的中间梯度不能由 hash 恢复**；独立 reader 只能核相应日志/绑定，不能声称逐字重算全部 32 步。两个 joint 步继续保存全部梯度与完整 checkpoint。

新 auditor 可复用冻结的 codec/tree/interval 算术 helper，但要另写完整 schedule、候选选择、head-only 不变量和 Adam 记录读取器。旧 `b86` 完整 driver 只接受原 pilot/四轮训练 schema，不能未经修改便给新 schedule 签出同一个“完整审计通过”。所有科学原件、失败前缀和 provider 日志继续私有保全，公开源码及复核后的聚合。

## 6. 哪些资格可以本地做，哪些必须真实 Colab

| 资格 | 可纯标准库合成完成 | 必须真实 Torch/Colab 才能成立 |
| --- | --- | --- |
| 固定 schedule | 32 步计数、两 milestone、先全部保存再选、无成功则不进入 joint、禁止多步补跑 | 实际执行次数及 native 终态 |
| law/gate | 584 个精确 mass 的失败概率、0 预算、逐模态 Fraction 比较、严格 CE 双误差阈值、第一合格选择 | 新候选真实媒体、全部可达输出和原区间计算 |
| 冻结状态 | 19 位点/请求的排序和来源、私有标签与 actor 字段隔离、未知/缺失来源拒绝 | h0/h1、policy 和非文字字节在两个实际 head-only 端点均与 baseline 相同 |
| optimizer | 标量手算 Adam/bias correction/clip/project 顺序、摘要与字节布局、非有限和字段遗漏拒绝 | 新 batched supervised loss 的实际 Torch 梯度、F32 optimizer、完整参数变化 |
| 保留 | 创建后短写/fsync/身份变化、完整实际目录清单、失败终态覆盖、容量与流式 ZIP | 真实原件双持久副本、完整原生日志和环境 before/after |

真实资格至少包括：固定初值整份 SHA、zero feedback 列与冻结块准入；新 loss 的独立有限差分方向检查；batched head 的声明数学/梯度与 actual scalar head 的接口检查；head-only 端点不变量；两个 joint 步继续使用已资格的 phase forward/VJP 和原完整参数布局。有限差分步长、方向、dtype 和容差必须在首次运行前随实现一起冻结。不能看到失败后用更宽容差或不同采样位点替换它。

这些检查可以在同一预先固定的 Colab 请求中先完成准入/梯度资格，再条件进入 shadow 轨迹；失败立即保留完整原件并结束，不能把未通过资格的后续更新算作成功研究。具体 payload、源码闭包、实际环境及完整资格程序完成后，才形成可派发版本。这里没有发起新请求。

## 7. 容量与真实成本边界

最多执行 baseline、两个 supervised 端点、两个 joint 端点，共 5 个实际 batch、40 棵树和 3040 次 payload。至少保留以下完整原字节；以下是按原每种格式和 JSON cap 计算的**静态上界**，不假设内容压缩或跨候选去重：

| 原件类别 | 最大字节 |
| --- | ---: |
| 5 个实际 batch 的媒体、树、区间输入/输出与 summary | 43,036,480 |
| 5 个完整 827,147 坐标 F32 checkpoint | 16,542,940 |
| 两份完整 joint gradient | 6,617,176 |
| 两份监督 milestone 原 gradient | 2,236,928 |
| 两 milestone 的 Adam m/v 原 words | 4,473,856 |
| 固定位点记录预算 | 65,536 |
| 原/新源码快照预算 | 1,048,576 |
| 其余 metadata 与日志预算 | 4,194,304 |
| 最终化预留 | 3,145,728 |
| 合计 | **81,361,524** |

单 batch 上界为 `152*(64+3172+32044+12616) + 8*131072 + 196608 + 65536 + 16384 = 8,607,296`。媒体按完整全部调用计数，重复对象只会降低占用。新写入器须实际执行这些分项与总量门，不只把表写进 README；固定输入 bank 在既有私有完整原件中保留，未在此重复计入整 bank 的第二份归档。

该合计低于既有 private transport 的 95,944,704 字节 raw cap，余量 14,583,180 字节。仍需在源码冻结时计入新文件名/成员数量/ZIP header、实际 provider 日志和总收取 cap，并保留 missing/oversize 时的原 runtime。不得靠裁掉拒绝结果满足限额。原 `output_store` 的内部 cap 与运输 cap 不同，新版本必须使用较严格的共同约束。

现有 pilot 的单次成本可作为排程参考，但本方案新增 32 次监督批量 head/Adam，不能从公式证明满足 576 秒。实际运行记录原 CE 费用、wall、CPU、RSS、原 head/policy/advance 调用、phase RHS/channel/VJP，以及写出/封包时间；额外 phase 工作仍不在原 fee 中。达到资源上限保留失败，不自动追加另一个长任务。

## 8. 此后可接入的 continuous/feedback phase 与一般 NDU

用户的总体方向仍是 Hepta Neuron 内生生成过程。下一接口可以明确为

```python
transition(previous_physical_state, actual_public_event, remaining_budget,
           frozen_physics_profile, parameters) -> next_state, readout, trace
pullback(trace, state_cotangent, readout_cotangent) -> state_grad, event_grad, parameter_grad
recursive_backup(driver_id, public_state, paired_kernel, continuations) -> value, sensitivities
```

这里必须选择并固定真实模型：

- **节点再初始化 phase**：原 MLP advance 给出新的 bounded 16 维状态，再映射为 phase 初值运行已资格物理核。接线相对小，但它是每节点再初始化，并不等于连续携带上一物理终态，更不是已证明的生物式 reset。
- **持续携带物理状态**：后续 interval 从上一 `next_state` 开始，公开输出反馈通过一个明确的、可微且有界的驱动或状态更新进入。当前 U0 恒零、原外部输入为零的资格不能自动覆盖新的非零反馈驱动；新的参数域、状态上界、事件调度、整条 VJP 和实际成本须单独资格。

两者均须将所有层的 terminal cotangent、初值 credit 和共享参数梯度接通，并保留实际事件/预算状态。若引入 first-passage/reset，还需要正确的事件与 reset 敏感度；不能只在接口名称中写 HCSN 就把旧 fixed-H 连续核当成该模型。

一般递归 NDU 还要明确 driver、时间离散化、分支/风险变量、约束和误差门。terminal-only CE 的线性 occupancy 子问题、当前 Q32 接受误差或 `-log Z` 梯度，均不能无条件搬到任意递归效用。当前有限能力恢复闭环完成后，仍应把这一推广作为另一个有证明与真实资格的模型，而非由本次训练结果代证。
