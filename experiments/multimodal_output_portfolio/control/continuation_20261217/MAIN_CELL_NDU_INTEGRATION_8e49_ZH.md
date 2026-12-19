# 主线 Cell 到新增 NDU 控制的调用边界

## 结论与范围

冻结主线为 `8e49e8b6d8ce994d898e19e336b2aa9c6884374c`。当前已读路径有真实的特征推理、Cell 状态提交、NDU 候选评价和独立准入接口；新增研究 actor、partition Bellman 与 rational HIA selector 尚不能直接替换这些接口的数值与动作语义。
这份审计定位具体接线工作，不把未来集成要求描述成已复现的生产故障。

旧审计 `ca2c92e42ef01f7ef232cef249a8b52be4662063` 的54个研究源和模态顺序结论继续沿用，没有重新扫描或重跑。
从旧 main `ce719c539b3b2e59be459aae7286c18f57cb0709` 到本次冻结 main 的 Git compare 为 ahead51/behind0，列出22个净变更文件，没有 `hepta-ndu` 文件。
本次另外按精确 main 读取20个相关文件或明确列出的段落；完整身份和阅读范围在 audit JSON `56beb24610350a14a2ec8f6321d7e3d9ac24527d`。

父线程独立负责 `recursive/coefficient_profile/conditional_moments/covariance/evaluator` 与 `NDU_FBSDE_SPEC` 的数学实现审阅，本页不重复其内部算法。
没有 AST/import、测试、RNG、模型、CDF/LP、native、H/SSH、工作流触发或 ref 更新。

## 1. 已有实际接口与还需实现的连接

| 边界 | 已读实际行为 | 连接新控制所需的工作 |
|---|---|---|
| 模态输入 → Stem | [multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/multimodal_stem.rs) 接收每模态 Q24 特征，作有界 affine 投影，缺失槽补零并附 missing mask | 固定真实原始媒体预处理、编码模型、归一化与资源观测。Stem 本身没有实现 tokenizer、波形、像素或视频解码 |
| 共享 Encoder → Cell | [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/shared_encoder.rs) 对传入的具体 driver 调用一次，并给所有指定 Cell 共享同一不可变特征；[cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell_types.rs) 的 CellInputEncoder 是宿主 trait | 提供具体 driver/encoder，并绑定真实执行与输出。接口和 digest 存在，不等于该模型已被部署 |
| Cell 推理 → 动作 | [cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell.rs) 经 sparse_tick 和 calibration 后按合法 mask 取最大正 activation，否则 abstain；policy receipt 为 one-hot ppm | 新 actor 的 categorical law、count-gap 状态与停止时点必须作为明确版本接入，不能仅改参数名或把 action logits 当作已归一概率 |
| Cell 证据 → Group | [neuron_observation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence/src/neuron_observation.rs) 只做 Q24→Q32、execution+queue micros 映射；[group.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-ndu/src/group.rs) 另接调用方提供的 candidate table | 需实现有来源绑定的 conditional action-value/partition-bound producer；现有 Cell 值没有自动变成这一表 |
| 生产计划 → NDU | [planner_ndu.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-control-plane/src/planner_ndu.rs)、[vertical.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence/src/vertical.rs) 和 [Agentd owner ports](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-agentd/src/intelligence_product.rs) 调用 evaluate_candidates_with_policy；Agentd 的 neural stage 调 sparse_tick | 需把真实 dispatch、观测、更新和下一次决策连成宿主循环，保持现有 admission/recovery/owner 语义 |
| 最终输出 → 评价 | [feedback_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-ndu/src/feedback_generation.rs) 确认调用方提供的 latent/output hashes；[generation_rollout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-ndu/src/generation_rollout.rs) 接收完成后的 TSV 证据 | 需真实 encoder/transition/final-decoder 和独立质量评价；feature 分数与输出 hash 不能替代文本、音频、图像、视频最终质量 |
| 固定 checkpoint → holdout | 新增 [artifact_product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence-eval/src/artifact_product_runner.rs) 绑定 candidate/baseline 原始 bytes，并通过宿主 provider 执行 | 可以复用此接口，但必须实现该控制器的具体 executor；数据独立性、重试语义和实际 propensity 都仍由宿主合同负责 |
| partition bounds → HIA | 新 rational selector 接收五个非负 u16 值及 mask，输出 packed 数值和高权集合 | 需真正的同状态 action-value 上下界、共同 scale、动作名称映射与原始 u64 无损解码；当前 Group 的 signed Q32 gain 不是这种输入 |

## 2. Cell 决策和研究 actor 的差别必须显式保留

当前 prepare_cell_step 检查 encoder digest、feature width、Q24 范围及消费/截断字节数。
[infer_cell_with_clock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell_inference.rs) 先保存原请求，再测队列时间、调 feature port；不确定结果留下 pending admission，后续只能读取原请求。
[inference_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/inference_control.rs) 校验真实 feature receipt 后返回 drive/prediction Q24 与资源观测。

之后 decide_cell 的选择是确定的：按声明顺序查合法 activation，严格大于当前 best 才更新；截止时间或资源超限导致 abstain。
[CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell_head.rs) 是另一块有界 Q24 affine action/value/uncertainty 读出；其 action_logits 字段本身不进行 softmax。

研究 actor `39a098712a83959c9484a92588299a60b7d1aa37` 则使用 CPU/F64、16特征、147参数布局、五动作 bounded logits 和 categorical 选择，并只更新选中的通道。
因此，直接把其85维 policy 权重写入现有 affine head，或把其 transition 状态写成 SparseCheckpoint，都需要额外的数值和状态映射证明。
本页没有声称主线所有模型后端都不支持概率控制；结论只针对上述真实入口。

## 3. Group 的值生产仍是一个独立环节

group.rs 的 candidate net score 是
`continuation_value_q32 - current_value_q32 - cost_q32 - risk_q32`。
候选必须合法、资源余额为正、净值为正且严格优于显式 abstain，才会推荐 continuation。
Cell trace 的值和 uncertainty 被绑定到 digest；candidate 打分使用的是独立传入的 GroupContinuationCandidateV1 表。

这提供了明确接点，但没有在函数内部估计条件 law、训练 critic 或作 nonlinear backup。
Group 的 preflight 也只是检查未来时间报价，不预留实际资源。
[Cell evidence](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell_evidence.rs) 与 observation adapter 都明确不是身份认证或执行授权。

## 4. 费用和不确定执行不能在接线时丢失

现有接口有至少三种不同单位：

- Cell/Group 的 execution、queue 与 resource ceiling 使用实测微秒和内存。
- Feedback 使用声明的 MAC 数量；candidate utility cost 又是独立的 signed Q32 数值。
- 冻结研究 actor 用整数 logical work、初始化/策略/通道/decoder 费用和价格，源码明确不是实测时间或 FLOPs。

接线需要两个同时保留的账本：决定合法支持与停止的模型预算，以及记录真实工作消耗的执行账本。
应绑定明确的单位和转换来源，保留 decoder reserve、paid STOP、forced terminal、已付初始化与未知 dispatch。
不能用研究声明的 `cost_policy=1` 填充真实执行时间，也不能在恢复时以0或恢复耗时替代原 queue cost。

## 5. 最终多模态输出仍需真实 producer

[MP1 binary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs) 仍明确是独立 research executable，不是 production dispatcher。
feedback 的 choose 读取已有 Emit/Refine 数值；confirm_refinement 接收新的 latent digest；confirm_emission 接收4个非零 output digests。
这些函数能够追踪状态和费用，不能由 hash 自身证明执行了某种 decoder。

旧顺序边界保持原结论：MP1/feedback 的槽序是 text/audio/image/video；
rollout 的 bits 是 text1/image2/audio4/video8。
未来实际连接须按名称映射，不应把 ordinal 左移直接当 rollout mask。
本次 main 的 MP1 binary、feedback 与 rollout blobs 与旧审计一致；没有借顺序差异虚构现存 bug。

## 6. main 的新增 artifact 接口是可复用的落点

本次 main 净差分中的 artifact_product_runner.rs 是实质新增。
它用不可变借用的 bytes 计算 payload identity，固定 candidate/baseline 的 generation、runtime/adapter semantics，并将双方身份加入原 estimand。
16MiB 是该接口明确的 payload 上限。

真正执行放在 ProductArtifactHoldoutProviderV1::release_after_consumption。
源码明确：宿主要用指定 bytes 产生相应 evaluation propensities，保留独立行为/结果；hash 相同不证明这些行为。
原 IdempotentReplay 可以再次调用 provider，因此这里不自动保证 exactly-once inference 或新的独立样本。

[ndu_stochastic_admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence/src/ndu_stochastic_admission.rs) 还要求当前 artifact、projection、objective/domain 与独立资格材料一致；成功仍为 DENY_ALL。
研究回执、固定病例 native 一致性或理论上界不能直接填成这些生产资格与 activation 结果。

## 7. 新 HIA 入口的接入顺序

新 rational_v1 的六字 ABI 与 high-set/denominator/numerator 已独立冻结，其本地输入是非负 partition cost。
Group 当前按 signed gain 最大化，HIA 按 partition cost 最小化，两者需要由指定目标与条件 law 推导，不能仅更换整数类型。

一个可审的最小连接应先完成以下顺序：

1. 固定一个 estimand/profile、状态信息范围和完整合法动作集合，产生同状态条件 partition 上下界。
2. 向外量化到共同正 scale，绑定动作名字、预算状态和源身份；保留无法满足 u16 域时的明确拒绝。
3. 在原始 u64/Python int 或等价无损类型中解码 packed word；尤其不能经过 JavaScript Number 再恢复大于2^53的奇数。
4. 将 high-set 解释为该局部 odds 极值的分布描述，并由独立控制合同决定执行或仅作界。它不是动作 ID，也不保证属于共享85维策略类。
5. 在现有宿主 admission/receipt/恢复边界中记录真实一次执行；由固定 artifact 评价接口比较，再由原 owner 决定是否可激活。

以上是剩余实现任务；本次没有植入未使用的 adapter、扩大 gate，或把局部整数优化冒称全 NDU Bellman 解。

## 8. 证据限制

GitHub 搜索结果的索引仍指向67a1b2…，只用于定位候选路径；所有实际结论依据上述8e49…精确 ref 的读取。
搜索的空结果不构成全仓不存在调用者的证明，外部宿主和后续 main 不在范围。
完整 source manifest 列出每个读取的 bytes/SHA256/blob 与部分阅读范围；未把仅下载的 cell_split 等文件冒称全文审查。
