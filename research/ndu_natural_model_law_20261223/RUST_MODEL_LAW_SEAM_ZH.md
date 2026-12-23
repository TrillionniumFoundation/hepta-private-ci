# 枚举模型概率接入现有 Rust 联合 Bellman 接口的边界

本次只读审计固定在 main commit **8ff72549f6972c29fa4466e1b77be918ad353b83**。没有修改 Rust、冻结自然训练源、reader 或 transport，也没有读取真实自然 bank、输出或评价结果。以下新增类型和函数名称均为接线建议，尚不是主线已有接口。

**结论：当前 JointWorldModelV1 没有可以直接、如实接收枚举概率质量的入口。** 应保留现有经验样本拟合语义，另增有明确来源种类的不可变模型概率对象；共同的数值消费者读取经过验证的精确概率比。不能把一个叶子的整数权重复制成若干“独立样本”，也不能修改公开 prediction 后回灌。

## 1. 当前接口实际做了什么

|源码|已有合同|对本次转换的影响|
|---|---|---|
|world_model.rs / WorldModelSampleV1|每行包含 sample/state/action/next_state/outcome/evidence；没有显式概率权重|一行就是一次来源记录，不能表达任意枚举质量|
|joint_world_model.rs / fit_joint_transition_model|至多 16384 行；sample_id 和 evidence_digest 全局去重；按 state/action 分组，再按 next_state 与精确 Q32 outcome 联合分组；count 来自 sources.len()|提供 73 个叶子会得到 73 行等权 law；按叶质量复制到 1024 行虽可能凑出同一比值，却改变了来源含义|
|JointWorldModelV1|estimates 私有；predict 返回独立的公开副本|公开 prediction 不是可接受的构造入口|
|joint_entropic.rs|只接收不可变 model；用 count/sample_count 算固定 eta 的 CE；不使用 atom.probability 的 Q32 近似|必须在模型类型边界解决质量语义，不能只替换显示概率|
|joint_action_table.rs|对 1–64 个不同、受支持的 action 完整求值；任何失败拒绝整表；不选动作|可复用整表和 work-control 结构，不能把表本身称为部署策略|

源码并未证明样本独立同分布。唯一 ID、唯一 evidence digest 只是记录身份检查；即使是真实来源行，也不能据此宣布 iid 或人口泛化界。当前模型输出明确 synthetic=true、DENY_ALL；entropic 输出的 numerical_error_bound 和 population_error_bound 均为 None。新模型概率类型应继续保留这一边界，而不是把枚举分支升级为真实观测证据。[1][2][3][4]

## 2. 最小新增类型：精确质量与来源分开

建议增加独立的 EnumeratedJointModelV1，保留 JointWorldModelV1 的构造和既有调用不变。其预测或内部只读 view 至少需要：

|字段/类型建议|含义与必须保持的区别|
|---|---|
|ExactMassLawV1|每个 state/action 的正整数 mass_units 与共同正整数 total_mass_units，精确相加为总量；没有 sample_count 字段|
|JointMassAtomV1|next_state_id、原 outcome_q32、mass_units、来源位置；仍保留 reward 与 successor 的联合分布|
|ModelEnumerationOriginV1|冻结生成器/检查点、枚举器/codec/reward 合同、原树/原包及独审身份；同一原包可支持多个分支，不要求把包 hash 伪造为彼此独立 evidence|
|StateInformationProfileV1|明确是 occurrence graph 还是经过验证的 public-history conditional graph；两者不可自动互换|
|ActorObservationV1|只绑定生成时可见的 latent/history/mask/预算与模型作用域；context 和隐藏 sign 属于来源，不是可单独选择动作的观察|
|RewardAccountingV1|本次固定为 full-terminal-net：非终端奖励零，终端是原 G−fee(depth)，吸收态 continuation 零|

共同数值核可以使用 crate 内部的封闭只读 law view，由两个已验证的模型构造器分别提供。对外仍不接受可任意修改的 prediction。新的 estimate/scheme 必须保留 empirical-observation 与 model-enumeration 的区别，不能继续标成 empirical-count-law。若暂不抽出共同核，增加单独 enumerated consumer 比改变 V1 样本含义更容易审查。

采用共同整数分母即可满足本次固定有限模型，不需要把 mass_units 展开成多行。整数宽度和总质量上限应作为模型概率合同检查，不能把“质量分母”再称为“观测样本上限”。进入既有 F64 数值核时，应限制整数到可精确转换的范围或另行核实转换误差；当前自然有限 law 的规模不需要大整数展开。

**精确概率质量不等于所有数值运算无误差。** 自然记录中的 reward_q32 已有原 Q32 舍入；现有 Rust CE 核仍是 F64 点值，没有数值误差包络。新的入口可以无损保存 mass 和原 Q32 words，却不能取代已经冻结的 Fraction 区间接受门。原有严格接受门不得换成该 F64 点值比较。[2][3]

## 3. 为什么完整叶 law 是 dyadic，条件 law 仍可能不是

原自然树的五动作整数策略总质量是 16，每个动作至少 1。每个被选精修动作后的两个 innovation 分支各占一半。完整单树 73 个叶子的整数总质量为 1024；八个 context 的固定均匀混合为 584 叶、总质量 8192。[5]

但未来按公开历史建立条件 law 时，不能只保留 ProbabilityQ32：

- 设相同公开根历史包含 m 个 context；该固定 cohort 条件下每个成员质量为 1/m。
- 给定同一首动作后，有 2m 个 context/sign 成员，各占 1/(2m)。
- 同一实际可见输出归入的公开子历史有 M 个成员，其边概率是 M/(2m)，子历史内成员条件质量为 1/M。

因此可能出现 1/3 等非 dyadic 条件概率。原共享根 actor 的动作概率在条件化时是共同因子，可以约去；没有理由把这些概率近似成 Q32 再声称完整无损。保留整数比可表示这一条件化，并在最终乘回固定 actor 与根先验后恢复原叶质量。

以上推导只对应当前均匀 context、等权两个 innovation、同公开历史共享 actor 的冻结 profile。换先验、innovation law 或 actor 可见信息后，必须重新绑定条件化规则，不能沿用上述均匀成员公式。

## 4. occurrence graph 与可部署公开状态不是同一接口

原生成器的公开根 key 是完整 h0 F32 words 与 mask F32 words。第一次精修后的 key 是该根 key、已选动作、实际序列化的第一份输出 bytes。原代码把同 key 的 h、policy words 与整数 counts 强制相同；key 中没有 target、packet/context ID 或隐藏 innovation sign。[5]

同事正在实现的最小转换候选按每棵原树保留 9 个 source occurrences、45 个条件 action laws 和 81 个物理分支，并显式保存 ActorObservation/public group。这能忠实记录原完整枚举及固定 actor，**不能据此宣称已经得到可自由逐状态优化的 public Markov quotient**。在 occurrence 上独立取 max 会允许不同 context/sign 选择不同动作；若它们具有同一公开观察，这种选择使用了策略原本看不到的信息。

生产接线可以分两步完成：

1. 先只允许固定策略求值。策略通过 ActorObservation/group 取五个共同 counts，不能通过 occurrence ID 取不同动作。隐含成员保留在条件 reward/next-state 的混合来源里。该步可以验证回到原 73 叶/1024 和八 context 的 584 叶/8192，不新增最优化声明。
2. 将来若要优化，先构建并核验公开历史条件模型：为每个 public group 保存正确条件成员质量、相同可行动作、同模型作用域和足够公开历史。然后才允许对这个观察信息集共同决策。单独只留 h1 而丢弃公开动作、已有四输出缓存、历史或剩余预算，尚无充分性证明。

完整 h0/h1 虽不是人类原始文字，也属于该生成进程自己可见的内部状态；可见性与是否为自然语言无关。context、隐藏 sign 即使可以通过实际输出间接推断，也不能在未观测前作为独立决策输入。公开分组必须按实际观察进行，而不能人为将可见输出相同的分支拆开给不同策略。

跨 checkpoint/phase 参数、codec 或 reward profile 的相同字节不自动属于同一模型。model_scope 应绑定整张图；state identity 同时区分决策阶段/剩余预算，terminal 明确无后继决策。未知 public state/action 应拒绝或 abstain，不能偷偷补一个从未被验证的转移。

即使 public key 完全无 target，事后以清洁 target 计算出的精确 reward 表仍是评估者掌握的表。对 held-out 表直接优化所得策略属于 target-informed 诊断，不能因为 key 是公开的就称为部署控制器。部署还需要只使用可用信息的 reward/continuation 估计或已经冻结的 actor。

## 5. terminal fee：采用单一结算口径

原 evaluate_tree 在全部目标无关的输出树构造结束后计算：

\[
R_\ell=G_\ell-\mathrm{fee}(d_\ell).
\]

原 strict_batch 已把该净 reward 的 Q32 word 传给 CE，continuation 为零。Rust joint_entropic 的既有合同也明确 outcome 是此节点的 NET reward，计算 reward+continuation，不再减 fee。[3][5]

本次最小递归图应保留以下合同：

- 中间 refine transition 的 immediate outcome 为零。
- STOP 或预算到期的 terminal transition 使用原完整净 reward_q32。
- 所有吸收 terminal continuation 为零；不能把终端净 reward 同时再放进 continuation。
- reward 合同标记费用已包含；消费者拒绝再传一份可扣除的同类 terminal fee。

若另一个未来 profile 要将费用拆到每一步，必须整体更换明确的 reward 合同，并核对总收益和 Q32 舍入；这不是当前转换允许做的隐式重分配。路径相关费用必须留在对应随机路径收益内，不能在 CE 后减去平均费用。

MP1 SessionV1::choose 当前只比较给定 value，另从 remaining_macs 扣注册物理预算；它并不从 value 再减一笔 utility fee。因此预算账本扣 MAC 与“净效用重复减费”应区分。不能将已有终端净值再在适配层扣同一费用；也不能因为原 fee 已扣，就跳过真实资源预算记账。原自然 fee 没有包括额外 phase work，不能据此称全成本最优。[6]

## 6. 构造和消费必须拒绝什么

在未来 Rust 新入口执行任何 CE 前，应至少拒绝：

1. 负/零质量原子、零分母、整数溢出、总质量不守恒、超出已声明原子/状态/资源上限；若额外保存 Q32 概率，核其派生身份但不以它替代精确质量。
2. 不完整原树/错误 model、codec、reward、checkpoint 或 source-artifact binding；联合 outcome/successor 被分别边缘化、取平均，或原 terminal reward words 被改变。
3. context/sign 混入 ActorObservation；同 public key 不同冻结 actor；没有后验依据的公开状态合并；把 occurrence 专属动作选择冒称公开策略。
4. 终端有非零 continuation、非终端先扣了 full-terminal fee 后终端又扣、或一个 law 混用不同费用口径。
5. 风险参数非法、缺少任一 successor continuation、非有限值或现有数值核已拒绝的正质量下溢。新构造器不得绕过这些既有失败条件。
6. action/domain 顺序混淆。自然 profile 是 text/image/audio/video/STOP；MP1 的枚举顺序与 Emit 槽位不同，必须按显式名称映射，不能直接转整数。
7. 未声明的策略类变化。原五动作质量下界是 1/16；MP1 的确定 argmax 不是同一策略类。固定 actor 求值需要风险敏感动作混合
   \[
   -\eta^{-1}\log\sum_a \pi(a\mid o)\exp[-\eta Q(o,a)],
   \]
   不能用平均 Q，也不能在转换时换成无约束 max。

新 model-law 对象与 action table 都应保持模型输出和无执行授权的性质。来源核验、policy admissibility、实际调度资源以及执行确认分别完成；一张成功的数值表不能自动成为 owner 授权。

## 7. 本次关闭与尚未关闭的接口项

这份源审关闭了“能否直接把原整数叶权重送给现有经验 fit”这个问题：**不能按当前类型如实直通**。已明确一个可审核的增量：新概率来源类型、精确 mass law、共享 actor observation、单次终端净费用、带来源种类的内部消费者。

本次没有实现新的生产 Rust constructor/consumer，也没有完成 public-history posterior quotient、部署 continuation 或端到端 native interop。下一项具体资格应是对原转换格式的静态/合成接口审查，证明固定 actor 的 graph flatten 与原叶 law 相同，并拒绝伪样本、漏分支、观察泄漏和重复扣费。此资格不能替代真实训练收益，也不需要再设计一个不同的数值 toy。

## 精确源码证据

以下路径均锚定指定 commit；这里只审源，不声明运行过 Rust 测试。

1. [world_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/world_model.rs)，Git blob 556313af114ccfcc3e1215f4da8cd20529f9ae24。
2. [joint_world_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)，Git blob 3b2712484c257e5ae2d61fb57fa523c6669e0cd3。
3. [joint_entropic.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)，Git blob 95c1739f70cd8a1baeb2be15a8c8cd9574be668c。
4. [joint_action_table.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)，Git blob 17acd6a685cb78b9a304fcee34b5c446b8e9de1c。
5. 原自然 21-source snapshot 的 upstream/neural_media_tree.py，SHA-256 ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179；源闭包 SHA-256 cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64。对应[固定原源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_tree.py)。
6. [modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/modality_portfolio.rs)，Git blob a2413234dc0a53a63b200120699e0f002a4ae126。
