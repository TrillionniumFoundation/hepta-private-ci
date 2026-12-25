# 固定 d7b8：MP1、联合律与生产派发的实际接线范围

## 结论与本轮交付

固定 main 为 `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`。现有代码提供了可复用的联合估值、研究预算 owner 和生产 effect 入口，但没有把三者闭合为真实模型四模态控制的 adapter。本轮交付精确接口、缺失输入和最小改动计划；未编写一个用合成概率或自报摘要冒充实际执行的 Rust target。

这个结论限定于所列固定源码与明确未实现的接缝，不是“系统不可能实现”。31 份文件已按实际 Git blob 重新计算并保存；大文件的选读范围单列于 SOURCE_INDEX.json。没有编译、导入候选、运行测试、模型、HIA operation、资源分配、权限启用或 Git 写入。

源级证据：[未实现的 INTEGRATION 设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)；它已明确声明适配函数未实现、状态编码和真实生成轨迹仍需接入。

## 1. 真正存在的接口

| 层 | 固定入口 | 已有行为 | 当前不提供 |
|---|---|---|---|
| MP1 研究 owner | SessionV1::new / snapshot / choose / confirm_refinement / confirm_emission | 固定五动作、预算预扣、pending 状态、模态隔离摘要关系 | tensor、模型加载器、真实完成证明、动态成本 profile、持久恢复 |
| MP1 传输 | modality_portfolio_protocol::run；ndu-modality-portfolio binary | INIT / CHOOSE / REFINED / EMITTED，4096B 行上限 | 对生成器的执行调用；生产权限 |
| 联合模型 | fit_joint_transition_model[_verified_v1] / predict_joint_transition | 同一 (state,action) 下保留 (outcome,next_state) 配对；经验 count/N | 真实模型概率、持续时间、reset、innovation、观测值真实性 |
| 联合表 | evaluate_joint_action_table_controlled_v1 | 1..64 唯一动作、同 model/target、任一失败整表拒绝 | 选择、owner 变更、跨调用累计成本、STOP |
| 在线生产扩展入口 | AgentdProductionWriterHost + ProductionFinalUseOutboxDispatcher + FinalUseProductionOutboxTarget | host 显式注册、独立授权、durable effect-entry、终态观察 | 现成 MP1/model destination 实现及其 payload/receipt 语义 |
| NDU 生产 owner | NduAuthenticatedOwnerV1 | 冻结 utility policy、评估贡献、授权 projection append/select/revoke | 模态 refinement / decoder 派发 |
| 已完成轨迹入口 | evaluate_generation_rollout_v1 | 检查候选 complete mask、实测 wall、成本上限与 advisory 评估 | 在线合法菜单、执行确认、概率模型验证 |

[MP1 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-ndu/src/modality_portfolio.rs) 的类型为 `pub(crate)`；binary 通过 `#[path]` 引入。hepta-ndu/lib.rs 没有该模块或公开出口，Cargo.toml 也没有 bellman-operator 依赖。因此外部调用者不能仅写一个 use 就获得该 owner 与联合表的组合。

不能改用已公开的二动作 FeedbackGenerationSessionV1 来省略模态：匿名 Refine 丢失被选择的 latent 和确认哪个模态的责任。

## 2. 实际合法菜单与精确成本

`choose` 要求完整五项表：Emit、Refine(Text)、Refine(Audio)、Refine(Image)、Refine(Video)。必须动作唯一、值有限、费用精确相等；表输入次序不决定优先级，owner 重排后按 Emit/Text/Audio/Image/Video 比较，只有 `value > best + 1e-12` 才替换。

物理合法条件为：Emit 留有 330240 MAC；Refine 要求总次数 <2 且 `8704 + 330240 <= remaining`。另叠加 Adaptive / Clean / Committed 的私有 policy。所有不合法项必须是 0；这是“不参加比较”的占位，不是估值零。有资格却模型不支持的动作不能用该占位代替。

固定 Config 只接受总预算351232、init3584、decoder=[6656,69632,53248,200704]、refine=[8704;4]、max_refinements=2、q_index<8。这些是研究 profile 常量，不是当前 Omni 或其他真实骨干的实测开销。

同一个 Session 的 remaining 确会跨 choose 累计：init 后347648，最多两次 refinement 共17408，Emit 后0；直接 Emit 则余17408。constructor 扣 init，却没有 initialization execution receipt。该内存状态也不是跨进程/恢复后的持久累计账本。

## 3. 完成 mask、STOP 与真实确认

MP1 没有 required/completed modality mask 字段；它的 Emit 固定解码全部四路，且只在 `confirm_emission` 收到四个非零摘要时 sealed。因此当前部分模态 text-only 成功无法合法冒充 MP1 四输出完成。

`confirm_refinement` 核 session/version、pending 模态、四摘要非零、未选模态不变；它不要求选中摘要改变。既有测试明确用原 hashes 确认，符合“真实执行可能不改变输出”的语义，却也说明该方法本身不是执行证明。

`confirm_emission` 检查 joint latent identity 和四个非零输出摘要，未检查文件、输出格式、decoder 调用或独立 observer。既有测试直接把 latent digests 当 output digests，属于状态机 fixture，不能提升为模型完成证据。

这里的 paid STOP 对应 Emit：先付全部 decoder 费用，进入 AwaitOutputs，实际完成后才 sealed。不得换成 generation_rollout 的 literal zero-effect `abstain`；后者既没有付解码费，也不表示完成请求。

choose 后已扣费并进入 pending，接口没有退款或“失败也视为完成”。dispatch 不明、取消、decoder 部分失败时必须保留 pending/已耗成本，不能回填预测后继或伪造 ack 来继续。

[轨迹 mask 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-ndu/src/generation_rollout.rs) 的 required mask 至少两位，非 abstain 候选需恰等于该 mask；它是离线已完成 rollout 的接口，也不是当前 text-only online owner。

## 4. 模态顺序必须按名字映射

| 名称 | MP1 数组/内部 enum 下标 | rollout bit | INTEGRATION 所引 E64 位置 |
|---|---:|---:|---:|
| text | 0 | 1 | 0 |
| audio | 1 | 4 | 2 |
| image | 2 | 2 | 1 |
| video | 3 | 8 | 3 |

MP1 与 rollout 两列已直接从源码核对。E64 列目前只有固定 INTEGRATION 文稿的声明，本轮没有取得该 E64_PROTOCOL.json 的原件，不能声称独立核过 E64 实际资产。若真实输入采用 E64 顺序，转换必须显式为 [T,I,A,V]→[T,A,I,V] 并绑定其实际 schema 身份；Rust enum 内部 cast 也不能当成外部 FFI ABI。

## 5. 联合估值可连接的数学范围

WorldModelSampleV1 只含 sample/state/action/next_state ID、Q32 outcome、evidence digest。verified wrapper 验 receipt 和完整 evidence 集合，但不重新认证数值 outcome 或状态含义；原注释对此明确。

JointWorldModelV1 是不可变拟合对象，公开 prediction 是 detached inspection，恒有 synthetic=true、DENY_ALL。count/N 是该有限样本的经验律；即使 source rows 来自实际观测，也不能据此改名为真实物理概率或宣称校准通过。

冻结 target 绑定正 eta、净 reward 合同与每个 continuation。每个有支持的 successor 必须有显式 continuation；没有实际模型状态编码或 continuation 来源时不能填零。当前节点 outcome 已是净 reward，不能把完整 episode score 再加后继价值，也不能重复扣同一软费用。

返回值允许有限 F64，reward Q32 才受[-1,1]约束。不能裁剪 Q 来迁就 NDU 的 normalized utility 输入；尺度变更必须同时固定 reward/continuation/eta 与独立归一化合同。

`numerical_error_bound=None`、`population_error_bound=None` 是固定原语的实际输出；controller 的1e-12比较容差不是这些界。只可保留经验点值 advisory；任何要求动作/风险保证的生产准入都必须把未提供的界列为阻塞，而不是 None→0 或仅因 is_finite 就通过。

[联合表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/joint_action_table.rs) 对每轮先统计3×总atom数，再评估完整表。其预检仍需做 prediction clone，且结构计数明确不含 clone/provenance/hash；所以不能把3×atom当作完整CPU、MAC或wall上界。

## 6. 跨调用工作与实际成本仍有一个明确接口缺口

WorkControlV1 保存同一绝对 deadline 与单调 cancellation，但 checkpoint(n) 只检查调用者给的 n；它没有自增 consumed。重复调用完整表并在每次从0开始，会各自通过而未限制整次会话的合计 work。

现有整个表函数解决“本轮四个动作合计”的问题，没有解决多轮/重估/失败消耗。新增 adapter 必须持有不会每轮清零的 work reservation，并记录失败尝试；共享 deadline 不得重新创建以延长会话。保留结构 work、实际 MAC、wall 三个不同单位。

同时，MP1 fixed MAC 未收费联合估值、状态编码、传输和 observer。若让这些开销进入同一物理预算，需要新注册成本 profile 和 reserve，不得静默占用原decoder reserve，也不得把旧固定profile宣称覆盖了这些调用。

## 7. 已读的真正生产入口与容易误认的旧文件

Agentd/lib.rs 实际导出的是 [AgentdProductionWriterHost](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-agentd/src/production_writer_host.rs)。它显式注册独立 target/authority，并从 durable receipt 取得 exact final-use binding 后向外部 grant provider 取授权；本轮不安装或修改任何授权。

`operations_host.rs` 虽存在 automation queue 实现，但在固定 Agentd/lib.rs 中未声明，不能凭文件存在把它写成当前编入的生产 MP1 host。通用 hepta-operations::DurableDispatcher 也只是另一公共持久派发原语，不等于已接入当前模型路径。

[生产 target trait 与 dispatcher](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-memory/src/production_writer.rs) 接受 ProductionDispatchRequest、返回 Committed/NotApplied/Rejected/Indeterminate；独立 observe_terminal 的默认值是 Unavailable。effect-entry 前持久化不明态、unknown 不自动重发。这是应复用的真实扩展点，不能用 MP1 supplied hash 绕过。

当前 AgentdIntelligenceOwnerInputsV1 收 ContributionSet/utility profile、SparseTick、prompt/intuition/context/evaluation 输入；utility阶段调用 evaluate_candidates_with_policy，而不是 joint model、MP1 session 或 tensor executor。它的带签名 evaluation gate 认证具体评估来源/使用绑定，不自动证明完整四模态 forward。

NduAuthenticatedOwnerV1 的授权 mutation 是 projection append/select/revoke，不能当成模型 Refine/Emit 的 final-use grant。上述三种 owner/dispatcher 必须按不同职责保持边界。

## 8. 真实输入缺口与可立即落地的下一步

本轮未找到可供该 adapter 直接调用并验证的“实际模型状态→可复用 state ID”“真实模态执行→独立 terminal receipt”“实际完成/费用→owner回填”接口实现。固定 INTEGRATION 也明确列其为待实现。只新增一个要求调用者填这些字段的 trait，不会让缺失 producer 变成实际 producer。

因此当前不写会返回伪通过的 adapter。最小后继落点与批次在 PATCH_PLAN_ZH.md：先确定真实 backend 的状态/终态输入，再在原owner内提取单一合法菜单谓词；随后接完整表、跨调用预留和既有生产 target；最后由真实observer解锁 pending。每个候选批次控制在500实质行内。

对于当前真实骨干线，应先取得实际加载和至少一种模态输出。部分模态须新 profile 或明确拒绝，不沿用 MP1 的四路完成和固定0.351M MAC。四模态真实消费、held-out校准、误差/风险界、完整计时和生产授权装配仍分别是验收出口。

## 9. 本轮范围与保留的失败

本轮只读固定 Git 文件并写隔离审阅目录。一次本地 git grep 因缺promisor对象而exit128，故不宣称全仓源码负搜索已完成；结论来自列出的真实接口、模块声明与明确未实现的文稿。

大段本地证据写入首次在进程创建前触发 Argument-list-too-long；后续分块记录器首段有 Python 字面量 SyntaxError（exit1，空目标未写），保留原返回。改用JSON包装的字节传输后31源Gitblob全部相同。没有对任何科学任务重试，修正的只是审阅材料记录器。

最终自查只重算保存字节/固定符号与公开文稿范围，不把它计作Rust测试、真实provider终态或模型资格。所有原始研究/失败结果和dirty checkout保持不变。
