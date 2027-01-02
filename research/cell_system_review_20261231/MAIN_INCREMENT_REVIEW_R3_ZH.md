# Cell 主线增量审阅：联合状态、时间信用、程序内核与感知边界

会话日期：2026-12-31（America/New_York）。本轮读取固定主线 `da321d218b4bb5444322873aa05080b9a8cb50c5`；原运行报告中的 UTC 日期和源码身份保持原样。

## 1. 此次审阅的覆盖和证据层次

本件增量全文读取了 `cell_mixed.rs`、`cell_kernel.rs`、`gaussian_pairwise_frame.rs`、`gaussian_pairwise_native.rs`、Temporal V2 R2 参考源码与独立审查/README、Pair clone/value 资格与输出提取、Program native repair 结果、speech 投影信息界，以及被该信息界引用的 speech_models.py 与 HCSN upstream/model.py。Pair 的四份生产接口此前已按固定 c09 主线完整审阅。

此处的测试数来自相应原资格报告；本件没有重新执行其测试或把这些不同源码基线合称为一次最新全仓通过。数值证据、生产接线和新任务收益分开判定。审计中提到的 SHA/摘要用于功能一致性和来源绑定。

## 2. 主线已有六种内核标签

当前 [cell_mixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/codex-rs/hepta-neuron/src/cell_mixed.rs) 的两个 enum 同时包括 Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram。`into_mixed` 保留 cell、bundle、state schema、runtime、候选与容量/时效边界；step 和 validate_frontier 先检查对应 checkpoint 变体，再委派给原内核。只有 Sparse 可以转成 Sparse checkpoint。内存 dispatch 标签由绑定的 partition table 重建，wire payload 仍使用具体状态的原格式。

因此，框架已经具备承载异构动力学和状态解释的基础。Temporal/TemporalV2 是状态版本，PhasePairProgram 是组合状态标签；六个标签不等于六种已训练完成的功能细胞。功能划分继续采用已有的七族：PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN，以及跨族 Communication 角色。

下一次接口扩展应给每个 kernel 明确列出：输入与输出类型、充分状态、时间含义、编辑坐标及允许范围、eligibility 的数学定义、状态迁移、计算/存储预算和真实 owner。不能通过把不同状态装进 opaque bytes 来省略这些约束。

另一个具体接口缺口已经定位：当前 Gaussian 的17,584 B frame 明确只是一份数值 codec，尚未实现 `CellCheckpointV1`，也不在上述 mixed enum 中。`execute_local_native` 返回原请求摘要和本地 wall cost；业务 owner、调度账单和最终采用仍由上层提供。已有 `forecast_before_observation_bits` 保存本帧最后一个观测到来前的预测，不能被拿来作为 T64 之后的下一观察预测。新完成的19,328 B→8 B causal forecast 应走自己的请求/结果类型，并绑定完整模型、原 frame 和成本后再接上采用链。[frame 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/codex-rs/hepta-neuron/src/gaussian_pairwise_frame.rs)、[native 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/codex-rs/hepta-neuron/src/gaussian_pairwise_native.rs)、[新 forecast 原执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/cell_system_review_20261231/gaussian_causal_forecast_r2/actual_native_r0/ACTUAL_NATIVE_QUALIFICATION_R0_ZH.md)

## 3. 三条已取得具体进展的路线

| 路线 | 当前原始资格报告 | 对下一研发的影响 | 尚需实际完成 |
| --- | --- | --- | --- |
| PhasePair clone/value | 27 项定向通过、580 项默认包通过，二者重叠；另有1项既有 E64 原件要求跳过 | 可以继续使用完整16状态 joint、Program状态与显式时钟建立 shadow 子代；固定价值头可读取联合信息 | 父 writer fence、真实路由切换、子代新任务使用和完整成本后的收益 |
| ProgramCell HIA | 四变体均有新原生构建；53,792 次 warm forward 与完整 numeric Step 相等；38,432 行独立冷重放一致；合同正控制36次 native | 有限确定程序记忆已具备可核的原生执行路径，可承载需持久保持的离散事实/控制状态 | 更广任务语义、真实设备行动、可验证修改的 owner 采用和跨任务保持 |
| Temporal V2 credit R2 | 16条固定输入历史、78候选；33改善、26恶化、19相等；共2806分类检查包含70项新增身份检查 | 时间常数 τ 的 shadow derivative 与真实整数回放可以并存，参数型 credit 应保留状态版本和原动作身份 | 生产历史读取、反馈来源、typed credit→候选字节→Evaluation/Selection/NextUse，以及有界 HIA 接线 |

来源：[Pair 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/hcsn/stem_weight_programming_20270101/pair_clone_value/QUALIFICATION_ZH.md)、[Program 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/hcsn/stem_weight_programming_20270101/program_native_repair/REPAIR_RESULT_ZH.md)、[Temporal R2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/cell_system_review_20261231/temporal_v2_credit_r2/README_ZH.md)。这些是各自固定基线的执行数量，不能相加成独立现实任务数量。

Pair 的八个确定性案例在四个时刻比较16状态，最大绝对差为 `4.163336342344337e−17`，冻结阈值为 `2e−11`。在所列两 C4 闸门、相关传感报告、一次行动预算及成本下，2秒时刻联合策略期望净值约 `0.00465218`，停钟策略约 `−0.00465218`。这具体说明了在该世界中保留相关性与物理时间的价值；后续业务评价仍需真实观测、行动与完整成本。[原输出提取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/hcsn/stem_weight_programming_20270101/pair_clone_value/VALUE_RESULT_ZH.md)

Temporal R2 的实际修复针对 Python `True==1`、`1.0==1` 与 JSON subject 不同的身份不一致：在比较前严格校验 ActionCredit、整数、字符串、tuple、Fraction 的精确类型，重新计算 original，并将传入信用、反馈 subject、返回 subject 绑定到同一个 original。已读取的代码保持原 τ 递推和平方误差目标。这个 subject 固定了参考 API 一致性，生产 owner 仍需证明它来自原已见证动作。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/cell_system_review_20261231/temporal_v2_credit_r2/temporal_v2_credit.py)、[独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/cell_system_review_20261231/temporal_v2_credit_r2/INDEPENDENT_REVIEW_ZH.md)

## 4. 感知充分性必须在干细胞设计中显式处理

实际 HCSNSpeech 对最多4096点 PCM 按64点分帧，先经 `64→32` 仿射投影，再进入两层宽32的 HCSN，最后将有效帧两层 boundary/ready 共128状态送给 decoder。最后一层 gate/out 被设为不训练；decoder 不接收有效长度。原 waveform 没有 skip 到 decoder。上游调试 cache 保存 raw inputs，但当前读出并未使用该通道。[speech 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py)、[HCSN 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/tools/hcsn/direct_stem_20261227/upstream/model.py)

固定长度 L 的实数输入有逐帧投影 P_L。若 `P_L(x−x′)=0`，投影后的全部神经轨迹及末状态相同。每个完整帧至少有32维实数核，L=4096时至少2048维。对一对同表示输入，任何仅看该表示的 decoder 的平均每样本 MSE 至少为 `||x−x′||²/(4L)`。这由平方展开和确定递推直接得到。

该连续结论没有声称已找到当前模型的合法 int16 逐位碰撞；有限整数盒可能仍被低维有理投影单射编码，Torch 实际舍入也需另验。原信息界已经给出明确反例并区分这些对象。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da321d218b4bb5444322873aa05080b9a8cb50c5/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/SPEECH_PROJECTION_INFORMATION_BOUND_ZH.md)

后续实验据此分三层：固定最终特征只编辑输出头，比较读取末状态与完整已计算轨迹，最后再比较更充分编码器或显式内容通道。每层都重新计入输入读取、状态、内存和计算成本。需要分别报告质量与新任务收益，不能因为头拟合失败就认定编码器丢失了该数据集的关键信息，也不能因为增加轨迹读出就保证跨域收益。

## 5. 对干细胞与体系结构的具体决定

基础 stem 继续定义为 `kernel + parameter bundle + typed state + ports + editable mask + eligibility + cost + owner/lineage`。初始内核组合应至少允许三种信息：随时间衰减或演化的状态、需要保持的离散程序/事实状态、保留相关性的 joint belief。Gaussian 参数后验与 HCSN 的 marked first-passage/renewal 状态仍使用各自的概率和时间语义。

分化数量先使用七个功能族和已有合法角色绑定；新增子类型以任务充分状态、时标、负迁移和扣除组织通信成本后的收益为依据。一个逻辑 Cell 可以参与共享模型、批处理与 organ；给每个 Cell 分配独立进程或数据库会改变其成本模型，应由实际规模实验决定。

框架的下一步是补齐三个接面：异构 kernel 与批执行、真实结果与参数型 credit、父子谱系与真实路由交接。已有 journal、单写者、原 action owner、预算和截止时间可以继续复用。第一条具体采用链应让同一条真实任务结果产生实际不同候选字节，通过独立评价后由原 owner 采用，并由不同后续任务冷使用；所有失败搜索、回滚和部署开销一起计入。

## 6. 下一批工程终点

1. **PRED→ACT：** 绑定完整模型/状态与实际 forecast 8 B；完成转换器剩余特殊调用和宽域费用 ACT 的原生数值资格，再按同一 owner 验证采用/下一次使用。
2. **MEM/LEARN：** 将 Temporal V2 参数型 credit 接到已见证历史，保留反馈可用时间和原动作身份；编辑后使用新配置重放或合法迁移，不能沿用旧 checkpoint 的状态解释。
3. **PRED/CTRL：** 在 PhasePair 的 shadow 子代基础上完成原父 fence 和真实 routing cutover；保持16状态 joint、程序记忆与时钟，明确转移/恢复边界。
4. **PERC：** 用固定真实输入与预算区分读出瓶颈、末态瓶颈和编码瓶颈，再决定扩宽 stem 或增加内容通道。
5. **RSI：** 比较更新器自身时使用独立外层任务、多代真实版本谱系和完整发现成本。研发代理提交代码的次数与系统自主改进的次数分别统计。

当前证据支持实现异构 Cell 体系和有限可核改进闭环；下一阶段的主要判据是原 owner 的 changed-adoption、不同任务的因果收益、跨任务保持和改进器效率，而非运行时长或生物学命名。
