# Action-head 来源与语义 resolver：实际资源和可实现接线

日期：2026-12-30（America/New_York）。本轮逐文件只读源码基准为 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7`。文档分支继承已保存的 bootstrap 后继 `bccd9c7ea58a1f0f86c6b6b555d208c4c9cd5a7e`，没有修改其六个源码文件，没有运行原生测试、模型或训练。

## 结论

缺口包含两类：可以实现的 owner 间接线，以及尚未由真实宿主提供/确认的来源许可与语义材料。已有 Memory Replay API、真实 native 观察能力和数值求解器，不能据此自动得到合法 action-head 训练样本。尤其不能把一个非零 digest、可反序列化 DTO 或成功的传输状态视为来源授权、action-row 含义或独立评价。

## 1. 已有真实来源边界

| 现有对象/API | 能证明或执行什么 | 仍不能替代什么 |
| --- | --- | --- |
| NativeTurnObservationOwnerV1 / NativeObservedTurnV1 | 生产路径在真实事件关联和原 durable settle 后生成私有构造的过程内观察；保留实际 TurnStartParams、终态通知和累积输出 | 完整 token/tool trace、teacher 正确性、模型权重版本、训练许可 |
| AgentdObservedObjectiveInputV1 | 真实 AuthBus、durable publication/readback 后捕获的原 typed Objective 记录 | Native 执行终态、工具调用轨迹、文本 Encoder 特征 |
| AgentdObjectiveReplayInputV1 | 对原 opaque Objective 观察进行显式保存，绑定 exact Memory revision；当前 Replay 许可核验后才能重读 | 新造 observation、恢复缺失 native trace、Cell 更新权限 |
| SharedExperienceUseV1 | Memory owner 私有字段 receipt，绑定 owner、consumer/workspace、policy revision、purpose、expiry 和真实 Memory revision | 模型/Cell 更新或采用授权；过期/撤回后继续使用 |
| DatasetSnapshotReceiptV3 + verify_decision_replay_bindings_v1 | exact dataset records 与原 Generator 的 Decision→Replay source 关系；在同一学习 owner 的 trust 下核验完整关系集 | 原始 trace 本身的真实性、action-row 含义、teacher 效果评价 |

固定路径：[native capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)、[Objective capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/src/objective_input.rs)、[Objective Replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/src/objective_input_replay.rs)、[Memory Replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-memory/src/shared_experience.rs)、[Decision/source relation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs)。

### 当前性要求

SharedExperienceUseV1 是可克隆的历史 receipt。`CognitiveStore::revalidate_shared_experience` 重新读取真实 owner 并比较完整 receipt；`revalidate_time_window` 只检查已经观察到的期限，不能发现后来的撤回。后续异步 I/O 或写锁等待之后仍须用真实时钟复验时间界；来源变化必须走当前 owner。

现有 native terminal capture 在 writer 锁内重新采样真实 now，先复验该 Replay time window，再用同一 now 验证 Observer 证据并 append。若真正 append 后才发生来源变化，仍保留 LedgerAcknowledged 恢复事实。新接线必须保留这种前后边界，不能改写已发生的持久事实。

## 2. 轨迹 parser 是数值/结构入口

`TrajectoryHeadSampleV1::from_native` 接收 NativeRunRecord，检查完整终态、原 request/dispatch/turn/provider 绑定，然后把完整 `output.output` 作为精确 label。它不会从一段自由文本里推断行动。action map 的 alias 上限和长度约束仍生效，未声明的 label 被拒绝。

`from_mcp` 检查仓内固定 MCP profile 的 request/response 字节、ID、完整结果和工具名；其 label 是实际 request.params.name。它不执行 MCP，也不认证 caller 提供的 bytes 来自哪个真实连接。NativeRunRecord 和 JSON pair 是可提供的数据；真正的 owner 观察能力与当前 Replay 许可须在上层保留。

target 是 unit-weight one-hot Q24 的有限行动克隆，不是 reward，也不是成功概率或 foundation-model 全 token 蒸馏。当前合同宽度最多 64、行动数最多 16，不能把已有 Python 560×256 读出实验宣称为该 native 合同已经装载。

固定路径：[trajectory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/trajectory_head.rs)、[MCP parser](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/trajectory_head_mcp.rs)、[contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/head_learning_contract.rs)。

## 3. 为什么语义不能从已有结构默默推导

CellHeadV1 的数字矩阵没有 action ID、feature schema、normalization 或 target-unit 声明。`CellHeadLearningDeclarationV1` 显式保留 semantic_owner_record_digest、source_head_digest 和完整合同；当前数值 bridge 检查摘要/数值绑定，不存在凭此字段认证 semantic owner 的生产适配器。

CellDefinitionV1 已绑定真实 runtime/head/encoder/normalization pins，且每个 candidate 有明确 activation_index。这些是有价值的现有资料，但其执行选择读取 `signal.activation_q24[candidate.activation_index]`，即 Cell kernel 产生的状态坐标。它不是一般情况下的 ridge 输出行声明，不能自动当作 action-row 顺序。还必须明确记录具体 head 的每一行对应哪个 action、哪一套输入特征和 projection。

SharedFeatureBatchV1 的字段私有，只能通过 SharedEncoderOwnerV1 与 concrete driver 获得。该 owner 保证请求/输出 pin、generation、Cell membership、维度和数值范围；SharedEncoderRequestV1 接收的是数值 input_features_q24。原始文本/轨迹如何成为这些数值、所用实际 encoder artifact/backend 和 normalization，仍是宿主资源与语义声明，不能用旧统计矩或重贴 generation 代替。

固定路径：[ridge declaration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/cell_head_ridge.rs)、[Cell definition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/cell_binding.rs)、[实际 selection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/cell.rs)、[SharedEncoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-neuron/src/shared_encoder.rs)。

## 4. 可以继续实现的最小接线

### Native capture → 显式 Memory Replay

仓内已有完整的过程内 NativeObservedTurnV1，但本次固定路径及默认分支搜索未找到它的 typed Memory 保存/再读适配。Objective Replay 给出了可复用的所有权模式。

可实现的边界是：必须从真实 NativeObservedTurnV1 capability 开始；显式由 source owner 保存完整且有上限的请求/终态/输出绑定；保留原 opaque observation 与 exact Memory revision；消费方提供已存在的目的限定 Replay grant；再读时由原 Memory owner 复验 exact revision、consumer/workspace/purpose 和当前权限。复制 JSON 或只给 output_digest 不能构造原始观察。超出保存上限应在持久写入前拒绝，不截断成另一份“完整轨迹”。

这条接线不自动创建 grant、不自动开启 capture、不选择模型、不签名 Outcome、不把 Completed 变成正确性或奖励。已经导出的明文不可被该 API 召回；后续训练/发布/消费仍需实际 currentness 检查。

职责应位于已有同时拥有 worker 与 Memory 的上层宿主。当前 worker Cargo.toml 没有 hepta-memory 的直接依赖，Agentd 已被 worker 依赖；不能反向让 Agentd 依赖 worker 制造环。下一步先查已有共同宿主，再确定最小实现位置。本次没有新增依赖或合并两个 owner 边界。

### Source permission → head source dependency

已有 current Memory receipt、同一 LedgerWriter 的 exact dataset 读取与 signed Decision/source relation，可以复用为上层 head 数据依赖。source_use_digest 应由该真实绑定导出，并保留后续复验所需 receipt/证据。单纯增加一个传递 raw digest 的 trait 无法代替这些实际调用。

这仍不是完整 semantic resolver；它不会证明未经 owner 认证的 action map 或 projection 含义。

## 5. 仍须真实宿主提供的资源

| 资源 | 为什么不能自动生成 |
| --- | --- |
| 实际 source owner、exact Memory revision、当前 Replay policy 与明确 consumer/parameter scope | 请求输入或捕获成功不能替用户/owner 创建用途许可 |
| 原始 Native/MCP 捕获能力及当前记录 | parser 的合法 JSON 不证明实际生产连接来源 |
| 真实语义 owner 记录：head/Cell/bundle、ordered action IDs、feature schema、projection、normalization、target units、当前版本/撤回 | CellHead 数字和非零摘要不足以确定含义或授权 |
| concrete encoder/backend 与同一输入投影 | SharedEncoder 的数值完整性不是模型真实性，也不恢复缺失原特征 |
| 独立 evaluator/session、合法 active-head adoption owner | 原 registry CURRENT、候选拟合损失和调用 Completed 都不授予下一请求采用权 |

“未提供/未确认”仅指本轮调用链尚未获得这些真实资源；本轮没有扫描部署主机或声称所有环境中不存在。应分别记录代码接线完成和真实资源配置可用，不能用单元夹具替代部署状态。

## 验证及证据边界

本轮只读源代码，未运行任何新测试或实验。现有 native capture 测试使用明确的 test-event/terminal fixtures 验证绑定拒绝与容量；不能把这些夹具称为实际外部模型调用或训练收益。bootstrap 后继的九项配置回归仍等待统一原生队列。默认分支代码搜索的范围为 main `8f76f94205906ce70aeb6d8c558cb5b1524d609b`；确切文件内容另以固定 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7` 逐 blob 核对。跨全部分支/全部部署的不存在结论不在本审计范围。
