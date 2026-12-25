# 真实 producer 的最小事件合同与接线位置

## 实施边界

本文件是后继实现合同；本次 40 例入口不执行此方案。当前 exporter 只验证完整有限资料的结构与数值，真实 producer/disclosure authentication 仍为 false。缺少实际来源时保留 Rust Unsupported 出口。不能默认补 true、复制一个成功轨迹覆盖未访问分支、重解释旧失败或另建控制 owner。

精确适用基线为 main c85ff8b89a7111f5deb37e0c42434ab78dac2026 与 research 3d05c133417907cb23a60fc664524e5ab827b0d5。两个基线不同；五份 materialized Rust 文本只有明确 capability 拒绝缝，没有编译、merge 或集成证据。后继补丁须按实际选择的单一基线重新核来源。

## 已存在的类型和缺口

| 固定源码 | 已存在接口 | 当前缺口 |
|---|---|---|
| research/codex-rs/hepta-ndu/src/generation_execution.rs | Session::new/snapshot/plan/begin/observe_refinement/observe_emission/stop；Decision、Snapshot、CompletionEvidence | modeled units、单次 owner 状态与 caller digest；没有实际 MAC、完整历史、稳定 action catalog、decoder 内容验证或反事实覆盖 |
| research/codex-rs/hepta-ndu/src/generation_completion.rs | Model/Solution/State/Emission；每个支持后继都须有预算内完成方案 | 有界 F64 规划表，不提供真实生成产物或 F64 误差证明 |
| main/codex-rs/hepta-bellman-operator/src/joint_world_model.rs | Prediction 的 model/dataset/state/action、sample_count、联合 atom 的 next_state/outcome/count/source IDs | 单 state/action 的经验联合律，不认证整个政策或实际完成路径 |
| main/codex-rs/hepta-bellman-operator/src/joint_entropic.rs | 冻结 eta/target/contract 与单动作 JointEntropicEstimateV1 | value_f64 与 tilted_weights_f64；numerical_error_bound 当前 None，不能倒算 exact 策略 moment 或物理成本 |

固定全文 pins：
- generation_execution.rs：9604 B，SHA256 300f5996a4beec4f937ac99805075dd41d081cf2186b594f548270ff27003fea。
- generation_completion.rs：8464 B，SHA256 75b1047096d7b5dbcc991ffa702bedb14d760b1c603ad9d2d599803535d2d842。
- joint_world_model.rs：10425 B，SHA256 880360613c7cd3400f8cdb7747b0d55f0ffad828d03157dafb7a6e62967a34b0。
- joint_entropic.rs：11877 B，SHA256 0fdad4530183906fb251080e5b1435f301988f108c67946204c04995f8d25d75。

这些断言只针对已核固定源码，其他 main 演进不自动进入合同。

## 第一块补丁：被动记录，不再求解或调度

拟在 research 的 generation_completion 模块旁新增 generation_execution_evidence.rs，重用原 Decision/Snapshot/CompletionEvidence/Action 类型，由现有调用 begin/observe/stop 的入口追加记录。Session 的选动作、扣 modeled units、版本、Refine horizon、Emit、Unknown 行为保持。新增模块只验证与序列化，不调用 plan/begin 或后端，不成为第二个控制 owner。

拟新增 ObservedGenerationStepV1 与 GenerationEvidenceContextV1；名称属于本方案、尚未实现。字段必须来自实际对象及固定执行器，禁止成功默认构造器：

| 事件 | 必须绑定的原对象与新证据 | 失败处理 |
|---|---|---|
| EvidenceContext | 完整 policy/context-input/model/checkpoint/source/eta/target/contract、action catalog、observation profile、物理单位和后端模式 | 缺来源即 Unsupported/Incomplete；session/seed 标签不自动可见 |
| DecisionBegun | begin 返回的 Decision.before/version/action/cost_units 与之后 snapshot；目录解析的稳定 action_id | 保留已扣 modeled charge；录制失败不假装 begin 未发生 |
| PhysicalCallClosed | 唯一 call ID、实际 operation/shape/路径、输入输出、observer 来源、实际 MAC/partial-cost、exit/close | 失败/超时/unknown 消耗照记；缺测量不填 0 |
| RefinementObserved | observe_refinement 的 version/next_state/digest、实际揭示事件与冻结 projection、调用前后 snapshot | 只有真实成功形成状态事件；错误/未回执保持未决 |
| DecoderBundleClosed | 目标要求的所有模态、完整 bytes/length/SHA、格式与语义 validator、模型版本与序列化成本 | 必需 decoder 任一未完则不能进入完成通道；非零 digest 不等于内容合格 |
| EmissionObserved | 完整 bundle、原 Evidence、前后 snapshot/Sealed | 只记录实际成功；未知不写 completed |
| StoppedOrUnknown | stop reason、最后 snapshot、已开始调用与 partial work | 保留账务；不自动重试或释放他人资源 |

纯 Rust Session 不是持久 journal。记录不自带 durable/原子承诺；需要持久性时接现有真实 executor 的 journal/receipt。必要边界不能持久登记则阻止尚未派发操作；若 begin 已成功，保留扣账并使用原 owner 的停止/未知路径，不伪造 rollback 或跨进程原子性。

## 冻结 action 与可见信息

action catalog 须在把 CompletionModel 移入 Session::new 前，从同一模型 vectors 加真实 dispatcher 注册表生成。保留 state_index、refinement index、Emit、稳定 action_id、descriptor/parameters digest、modeled units。同 action_id 不能对应两种描述。缺 index→真实实现映射时，不准由 policy 自填字符串。

模型当前没有稳定 action_id，故拟新增 freeze_generation_action_catalog_v1 只投影既有 vectors 与实际注册表，保持排序与选择；projection_digest 覆盖 model pin、budget/horizon/eta、全部状态和动作。state_index 是目录查找键，不能自动成为策略可见信息。

observation catalog 由独立冻结的 law/observation producer 给 atom→实际已揭示事件的多对一投影。trace digest 逐项匹配后才进入信息键。同公开结果的隐藏 atoms 必须共享信息键；更早已揭示事件不同，即使当前 observation 相同，完整历史仍不同。

v3 已检查跨枝一致性：键为可见初始 input/observation 加完整先前 action_id/揭示事件序列，包含 Emit；不会用 context/node/state/atom/world/session 标签、权重或未来 reward 分开信息集。外部尚缺的是投影确实在决策前可观察的认证；不能借 producer 未闭合绕过 v3 的目录与历史门。

随机化必须有明确、先于决策的已揭示来源及共同 law 合同；不能自动把 seed/session/隐藏 RNG 状态塞入键。会影响下一步条件律的 buffer/cache、mask/position、dtype/device/mode、RNG 与别名状态必须由现有执行器固定或进入充分状态；eval() 不构成纯函数证明。

## 物理成本的最小来源

physical MAC observer 接在真实后端 primitive 调用边界，记录 operation、实际 shape、执行次数和选定路径。费用不能来自 action value、tilted weight、budget_units 或输出大小。observer 本身、forward/AD、编解码、序列化与 wall/CPU 各列，明确 MAC 的覆盖范围及其他资源。

每个 PhysicalCallClosed 引用前后不可变计量快照和唯一 call ID；完整路径聚合真实 calls，禁止重复。失败调用仍给已发生工作或明确 unknown。缓存可减少本轮 forward，但历史费用保留，命中不能冒充新执行。

逐路径硬预算须在派发前包含必须 decoder/序列化的剩余成本上界，实际调用闭合后再核累计成本。期望成本不能授权超预算尾路径；后端无可核上界/计量则 Unsupported，不加宽松 fallback。合成 fixture 的 observer 字段不能替真实 observer。

Session modeled units 和实际 MAC 是不同账；在关系未证明前不改旧扣费语义。采集 probe、反事实或模型仍需 Root 独立有限请求，不由本文自动触发。

## 单路径不能填完整策略列

一条 ObservedGenerationStepV1 序列只证明一个已观察路径，即使完成也不能补其它正质量 atoms 的 successor/reward/decoder/cost。完整列须覆盖每个固定 context 的全部正质量联合分支，沿同一冻结政策递归，每个叶子有真实完成证据。

最小 assembler 可以只读取既有不可变分支产物及 owner 事件，无须重跑。它要求独立完整有限 count law，以及每个所需 (context, full visible history, action, atom) 的实际事件和完成包。缺一支即 Incomplete；不能挑有利分支、复制成功包或把未知质量改零。

只有 live 单 rollout 时返回 ObservedPathOnly/UnsupportedCompletePolicyColumn，仍保留该路径的成本与产物。补齐分支需要另行预声明有限反事实采集计划，真实模型状态、权限、失败和来源完整；本文没有执行，也不提出复制可变 Session 冒充真实历史。

全支持覆盖只相对冻结经验律，不代表总体支持。joint prediction 的 sample_count/count/sources 可供一段来源；近似 ProbabilityQ32 不能替精确 count/N，单动作预测不能证明全策略 law 完整。

## root moment 与数值出口

同一物理路径概率采用 context count/total 与各联合 atom count/total 的乘积。物理期望成本和 root moment 都用这些原权重；后者聚合完成路径的 moment。逐叶绑定 net return、eta、target 与 reward/fee 合同；已在净回报计入的费用不再扣第二次。

不能平均 conditional CE，也不能将单 action Q 逆 exp 当完整策略 moment。tilted_weights_f64 只能用于其参考敏感性语义，不能用于物理成本或预算。

真实叶 moment 由独立验证器给出可核 exact-reference 或原 160-bit outward interval，并绑定同路径 return/eta/target。exact-reference 也需真实来源，整数 numerator/denominator 不代表 exp 的 exact 值。无误差界 F64 点值继续 Unsupported。160-bit 区间与证据类型原样传递；零宽 interval 不降成 exact，也不截成 128-bit solver 输入。

通过完整列门只认证该固定有限政策、来源与物理律下的数值/预算/完成合同。原科学五门、24 槽顺序、真实 NDU acceptance、共享参数可实现性均不能由事件合同替代。

## 最小下一补丁验收

1. 固定 research 基线上新增被动 evidence module 和一个真实调用入口接线；原 begin/observe/stop 状态变更与动作次序不变，catalog 来自同一模型/注册表。
2. 只有一条真实闭合路径时只许 ObservedPathOnly，缺反事实覆盖的 export 必须拒绝。decoder 未完、observer 缺失、unknown、录制失败保留原 owner 状态和实际费用。
3. 具备独立完整有限来源后才向 v3 exporter 提交 artifacts；沿用目录、完整历史、逐路径预算、moment 类型与完成门，不人工补成功。
4. Rust 编译、有限语义用例和真实受限采集分别给实际回执；五 Rust 文本及本次 40 Python 用例不能替这些验证。

以上新增类型、projection 与 assembler 都明确待实现；本包没有声称它们已存在、编译或产生真实执行证据。
