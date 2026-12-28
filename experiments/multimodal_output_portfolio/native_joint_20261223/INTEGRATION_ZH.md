# 联合估值接入现有生成 owner：已实现研究接缝与剩余边界

更新日期：2026-12-27。本目录 [SCOPE.json](SCOPE.json) 保留 12/23 的历史审计与执行记录。本轮以 main `4da5a690c24b92d3ff7d073cd14516bea6ac1036` 为基线，首次接缝移植复用已发布研究提交 `6e802aa9b714ecb400f4489b619693816728859d` 的实现；新有限时域 planner 的首个源码候选为 `a9bf6194d5a67be7b83416626e12a821c8b2c992`。后续在同一研究线新增下述 C1b 跨 crate 轨迹测试，不将新增内容或测试结果归入旧提交。这些候选不等于已合并 main，也不能沿用历史提交的通过数作为本轮测试结果。

`JointPortfolioValuatorV1`、exact-state 编码、两种 Emit 入口及实际 forward 后的确认轨迹现已有源码。新增 planner 能在声明的有限经验模型上回扫中间最优 continuation。候选 `cef464c359e62e6c2ca8cd261a208b352bc2a317` 已在隔离 Pocket4 checkout 完成定向 Rust 验证：265 项通过、0 项跳过；包括新增 planner 与跨 crate 轨迹测试。详见 [REMOTE_VALIDATION_20261227.json](REMOTE_VALIDATION_20261227.json)。自然四模态训练、总体保证、完整 latency 与生产装配仍未闭合。

## 1. 复用的代码与一个必要区分

- `codex-rs/hepta-ndu/src/feedback_generation.rs` 已导出二动作 `Emit/Refine` owner。
- [modality_portfolio.rs](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) 是四模态 MP1 owner，动作是 Emit 加四个具体模态的 Refine；库入口现已用 `ModalityPortfolioSessionV1`、`PortfolioModalityV1` 等名字导出所需类型。
- [joint_portfolio.rs](../../../codex-rs/hepta-ndu/src/joint_portfolio.rs) 的 `JointPortfolioValuatorV1::choose` 将完整合法 Refine 估值与声明的外部终端值接入原 MP1 owner；[joint_emission.rs](../../../codex-rs/hepta-ndu/src/joint_emission.rs) 的 `choose_joint_emit` 将合法 Emit 也纳入同一 joint model/target。
- [joint_entropic.rs](../../../codex-rs/hepta-bellman-operator/src/joint_entropic.rs) 提供一步固定风险联合估值；[joint_finite_horizon.rs](../../../codex-rs/hepta-bellman-operator/src/joint_finite_horizon.rs) 新增完整有限时域回扫。两者均不执行 decoder，也不替代 MP1 的物理预算和执行确认。

四模态没有压缩成一个匿名 Refine。适配器使用命名模态动作，估值后仍只调用一次原 MP1 `choose`；没有复制另一套预算或执行状态机。

## 2. 已实现的研究接缝

`JointPortfolioValuatorV1` 固定 joint model、target 与任务目标身份。每次调用输入原 session、当前执行 snapshot、非零 generation context 和共享 WorkControl。`choose` 另接收绑定 snapshot、target、合同和来源的 `PortfolioEmitValueV1`；`choose_joint_emit` 接收 `PortfolioJointContextV1`，用联合律计算 Emit 的随机终端效用。输出保留 before/after snapshot、state/model/target 身份、完整估值表和原 owner 所选的 pending action。

源码顺序为：

1. 读取 owner snapshot 与适用目标、模型、成本 profile。
2. 核对建模时与当前推理使用的 state/action 编码。保留模型的可复用状态身份与本轮 session 身份的区别。
3. 用 owner 的真实规则确定合法动作和完成全部输出所需的 reserve。
4. 对所有仍合法的 Refine 动作，使用同一 model/target 计算值；`choose_joint_emit` 同时评估合法 Emit。任何合法动作缺模型支持或缺 continuation 都拒绝本轮估值。
5. 检查整张动作表的累计结构工作量、取消与 deadline。
6. 一次性调用既有 choose，由原 owner 扣费并进入等待实际执行确认的状态。
7. 实际 refinement 或 decoder 执行后，沿用原 `confirm_refinement/confirm_emission`。预测的后继不能充当执行确认。

所有数值检查必须在 session 变更之前完成。choose 之后已经进入 pending execution，现有接口没有自动退款或无条件取消完成语义，不能伪造 acknowledgement 来清空 pending 状态。

## 3. 已实现的 exact-state 绑定与模态顺序

MP1 的 `joint_digest()` 只绑定四个 latent。现有 `joint_portfolio_state_id_v1` 先要求 owner 处于可选动作的 ready phase，再将四个 latent、剩余预算、各模态 refinement 次数、policy、任务目标及 generation context 一起编码。固定 MP1 构造器约束成本 profile；外部 generator/encoder 版本、条件、缓存、belief 和噪声状态须由调用者充分声明在 generation context 中。

可复用模型 state ID 故意不含 session ID/version；适配器另外逐字段检查调用前执行 snapshot。这样可在完全相同的声明状态间复用经验支持，也能拒绝 stale execution binding。它是 exact-state profile，不提供未见 latent 状态的泛化；digest 不证明声明的 context 具有统计充分性。

已有数据与 owner 的模态顺序不同：

| 接口 | 顺序或编号 |
|---|---|
| E64 `E64_PROTOCOL.json` 的 input_modes | text、image、audio、video |
| MP1 `ModalityV1` / modality-index 语义 | text、audio、image、video |
| generation rollout 位掩码 | text=1、image=2、audio=4、video=8 |

必须按模态名显式转换，不能把 E64 的第二个向量直接当作 MP1 的第二个 latent。自然 encoder bank 的 context ID 也不能替代 refinement 后的状态编码。

冻结 target 绑定 eta、continuation 和声明合同。单步适配器本身仍不训练或求解该 target；新的有限时域 planner 提供单独的回扫入口，见第 6 节。一个估值表固定同一 model/target；跨轮版本改变仍须另行记录。

## 4. STOP、成本和量纲

`choose` 保留绑定当前 snapshot、单位、target 和来源的外部终端值入口，数值与来源语义仍由调用者负责。`choose_joint_emit` 已实现另一入口：Emit 与 Refine 使用同一联合模型，每个 Emit atom 必须到达由合同绑定的专用 terminal，该 terminal continuation 必须为零；Refine 不允许直接到达此 terminal。缺合法 Emit 样本时直接报错，不填零。该限定 profile 假定四个 decoder 全部完成、联合质量可以随机；没有实现部分输出完成或 decoder 失败的状态模型。

MP1 当前是固定研究 profile：总预算 351232 MAC，初始化 3584，四路 decoder 合计 330240，每次 refinement 8704，最多两次。它不是任意自然模型的实测成本。

硬预算的物理扣费与效用中的软成本是不同账目。物理 MAC 由 owner 扣一次；entropic 输入已是当前节点净 outcome，不能再减同一效用费用。完整 episode 终端得分也不能当作即时 reward 后再次加 continuation。

联合样本的 Q32 outcome 限于 `[-1,1]`，但冻结 continuation 和输出 Q 允许有限 F64。不得把最终 Q 强行裁到 `[-1,1]`。若使用正尺度 `S` 将 reward 和 continuation 同时除以 `S`，对应 eta 应乘 `S`，输出值再恢复尺度；量化误差需要另行记录。变长路径不能任意加每步常数偏置。

旧有限控制参考允许零风险，当前原生 V1 要求正 eta。风险中性模式需要独立定义，不能用隐式极小正 eta 冒充。

## 5. 支持、工作量与实际延迟

MP1 要求完整五项表，owner 判定不合格的动作必须使用协议零占位。该零只表示“不参与选择”，不表示该动作被估值为零。仍有资格而模型不支持的动作必须报错，避免零值击败已估出的负值。

`WorkControlV1::checkpoint(completed)` 检查调用者给出的累计量，不自动累计每次独立估值的消耗。对四个动作分别传同一个 control，并不能自动覆盖整张表的总量。需要整轮预检或显式累计，并共享同一 deadline/cancellation。

后续提交 `868c650335f0adfbe83f6b260da9f18fc5ed4557` 已增加
`evaluate_joint_action_table_controlled_v1`：同一 model/state/target 下的
1..=64 个唯一动作先预检 `3 × Σatoms`，然后完整求值，任一失败整体返回错误。
它关闭了完整候选表和整轮结构预算的原语缺口。预测 clone、provenance、hash 不包含在该结构计数内。当前 MP1 适配器已消费这一完整表并接入上述状态、动作和 Emit 约束；独立 MP1 choose 调用之间的结构预算仍不自动累积。新的有限时域 planner 在自己的整张计划内累计，不能将这一限定能力外推成整段在线生成 session 的成本账本。

MAC、结构 work unit 和 latency 是三种不同量。当前 owner 无完整 latency reserve；所有候选估值、传输、实际 refinement、decoder、取消前已耗时间，都需要单独计时。一个人工填入 Q 的常数罚项不能建立真实耗时约束。

MP1 controller 的 `1e-12` 比较容差不是数值误差界；新 planner 的精确 F64 平局规则也不是误差证书。两个选择规则不同，不能省略这一差异后直接声称 policy 逐字等价。目前原生估值明确不提供 numerical/population error bound。

## 6. 新增有限时域回扫与实际确认的边界

`solve_joint_finite_horizon_controlled_v1` 输入每层不可变模型、全部状态的有序合法动作集、terminal values、固定正 eta 和 NET contract。它从 terminal 倒序计算全部状态的经验最优值，每层冻结下一层结果后完整评估所有动作，不需要调用者外填中间 \(V^*\)。结果记录各层 policy/value、模型与 continuation 身份、输入/输出 digest；限定范围为 1..=64 层、每层/terminal 至多 1024 个状态、每状态至多 64 个动作。

全计划在数值 backup 前累计预检 `3 × Σatoms`，全程保留同一绝对 deadline/cancellation，再跨表累计 completed work。缺紧邻下一层状态、缺模型支持、重复项、非法 eta、超限或数值失败均整体报错；H=0 拒绝。停止需要显式零后续 reward 的吸收状态，没有隐式 STOP、折扣或退款。

这关闭了“只能单步估值、所有中间 continuation 需外填”的原生算法缺口。它不新增 NDU owner，也不自动安装在线策略。调用方将 planner 的分层值表转换为当前轮冻结 target 的 C1b 接缝，现已在新增跨 crate 合成测试中实现；原独立穷举 reference 保留为比较基准，不作为新轨迹的 target 来源。

[joint_portfolio_trajectory.rs](../../../codex-rs/hepta-ndu/tests/joint_portfolio_trajectory.rs) 已有有限 tanh encoder/refiner/decoder 合成轨迹源码：4 个输入 condition、两步二元噪声的全部 4 条路径，先估值选动作，再独立执行被选 forward，然后用实际 latent/output digest 调用 `confirm_refinement` 或 `confirm_emission`。因此模型预测的 successor 没有被当成执行 acknowledgement。它输出的是 4 个标量通道，不是自然文字、声音、图片和视频；该候选的跨 crate 测试已实际通过，观测范围仍是该合成 profile。

同文件新增 `planned_continuations_drive_actual_mp1_forwards_and_match_independent_paths`：独立枚举 forward 构造 3 个决策层，Emit 在当前层取得 Q32 终端质量，随后进入专用吸收态并以零 reward 保持到末层，terminal continuation 为零。运行 `solve_joint_finite_horizon_controlled_v1` 后，下一层的 `receipt.stages[..].states[..].value_f64` 是各轮冻结 target 的唯一中间值来源；再调用 `choose_joint_emit`、实际 selected forward 和实际 acknowledgement。每个 refinement 只计一次净费用，四路 decoder 的物理 MAC 也只扣一次，ack 不再次扣费。

交叉核验保留原独立全树 reference：逐状态比较 planner 值，逐动作比较 owner 收到的估值；只有 oracle 的最佳 gap 大于 `1e-9` 或仅有一个合法动作时才比较选择身份，不修改 MP1 的 `1e-12` 容差。最后从 4 个 condition × 4 条实际噪声路径的终端输出质量及已执行 refinement 费用，重新计算根指数矩并与 planner/reference 比较。提前 Emit 后未使用的噪声按原概率合并，费用与终端质量不会随吸收层重复。这里关闭了有限合成 profile 的分层接线与实际执行验证缺口；自然任务推广仍需独立证据。

新 planner 的 10 项测试已实际通过，包含两步 recourse 相对 myopic/固定 schedule 的手算值、随机 continuation 的完整路径指数矩、全策略独立穷举、风险翻转、whole-plan 预算、取消、缺支持、数值失败及显式吸收。这些预期数值和断言已由上述候选的实际测试执行核验；该回执不扩展其模型与数值范围。

## 7. 信任与剩余验收出口

新 verified joint wrapper 复用 frozen evidence membership，但不独立认证 outcome 或状态语义。适配器的记录是绑定和追溯信息，保持 synthetic/DENY_ALL；它不授予 production dispatch 或修改目标的权限。

已编写的适配器和合成轨迹测试覆盖合法动作支持、终端约束、model/target/state 映射、实际 forward 后的确认、decoder reserve 及 choose 前失败不变更 session。当前候选已取得实际 Rust 编译/测试回执；仍需在真实自然 generator trajectory 上验证同样性质，并测量完整估值、传输、refinement 和 decoder 延迟。

E64 特征 bank、一个正确的 Bellman 原语或一个通过的人工 fixture，分别只能支持自己的范围。完整自然四模态生成与普通 Agentd 生产装配仍须独立完成。
