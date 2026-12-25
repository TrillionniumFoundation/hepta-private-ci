# Cell → generation 的限定接口独审

## 结论与范围

在已读取的 7 件候选文本及原 Cell readback、GenerationWorkerSession、NDU execution 源码范围内，未发现新适配器绕开原 currentness、一次执行或 completion 门的确定问题。这个结论是源码交叉检查；不代表 33 payload 全包独审、Cargo 构建、新 8 项测试或真实多模态模型通过。

候选索引：dd55e2e52476314174573d410950a80e56a8f33b，9,198 B，SHA256 389e9ff3b85f42277ece9a4afc8f868b30ae1693fd4054c825eec8d0c702cbf4。正常树比较基线为 main cc50d7e0cabefe53f9da8f02d29b139f72107122 与 research 39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232。候选内容不冒称已经存在于这两个固定树。

## 实际读取对象

| 文件 | Git blob | 字节 |
| --- | --- | ---: |
| cell_sequence_generation_v1.rs | e0b9d36cdb9b74a5620be6209033b8d4ea40b4b3 | 10,640 |
| cell_sequence_generation_tests.rs | eed87d1cec00b5d2f82cf7c318e30184042fc3f9 | 10,101 |
| cell_sequence_generation_cases.rs | 3f67c300178f1f2c718be6ac84b1717fabbd8861 | 10,520 |
| JOIN_SCOPE_ZH.md | e488616e85c655ca2d8dcb72ce27f68495cfe7a3 | 3,769 |
| CALLER_TRACE_AND_BLOCKERS_ZH.md | 889f16f905e925f12a0df7e0aa709724bace48d8 | 4,722 |
| cell_sequence_reader_v1.rs | d0a21cad82a18ccda7bbdec322f5ab06e9c9745e | 12,412 |
| cell_sequence_input_v1.rs | 6b6133bddcd57dc4de7eefcbac9b01aafc3a0a59 | 4,954 |

共 57,118 B。原正常源码另核：cell_journal_readback.rs 的 19b1a46ddd506833227eaa7ba29de728ab7893f2，model_worker_generation.rs 的 11ee56308dacd2dea56841f23431a5c98d0592dc，generation_execution.rs 的 0317e270189f838bb8fc942becbc9a78c4b65cca。全部内容身份见 READ_COVERAGE.json；封存时对缓存原文重新核 SHA256，不声称额外读取当前宿主状态。

## 保留的逐边合同

1. **Cell 来源不是 caller 自填 receipt。** GenerationCellObservationV1 字段私有，from_cell_sequence 从原 CellOwnerJournalReadbackV1 读取 snapshot、pending 与 canonical request 对应的已提交 lookup。没有把传进来的公开 receipt 直接当成观测。
2. **Reader 与原模型输入完整绑定。** reader.runtime 与定义中 model/manifest/weights/tokenizer/preprocess/quantization/runtime/device tuple 相等；generation、encoder、frontier、head、输出宽度都核对。原 reader.encode 核完整 HCSQ0001 序列、mask 与坐标；consumed_bytes 必须等于实际 observation 长度，truncated_bytes 必须为 0。HCSQ0001 保持独立输入 profile，不冒充 SharedFeatureBatch。
3. **提交后状态一致。** scope、definition、frontier、operation、semantic request、bundle、checkpoint_after 以及 DENY_ALL 同时匹配。readback 的共享 journal 锁与独立 witness 检查仍由原实现完成。
4. **使用时再次核 currentness。** execute_with_cell_sequence 调用 require_current，拒 pending、lookup 变化或 snapshot 变化；使用的是原 readback view，不是仅凭此前拷贝的 receipt。此门不是跨所有外部进程的全局 CAS。
5. **状态、请求与原决策相接。** decision.before.observation_digest 必须等于绑定摘要；WorkerRequest.payload_digest 必须等于实际保留输入 bytes 的摘要。摘要覆盖 state revision/writer epoch、原请求/模型输出/checkpoint、表示、policy、confidence/OOD、deadline 与原成本。
6. **只有原执行和完成路径。** 然后只调用原 self.execute。原 session 的完整 snapshot/current plan、request uniqueness、begin 先扣费、worker status、task validator、actual output digest、refinement/emission 及失败停机语义保留。新适配器没有第二个 dispatch loop，也不能退款或自行 sealed。

这些检查证明对象之间的字节/身份关系。真正 driver 是否消费了该 profile 对应的原输入，以及 host 最初是否选取真实模型、时钟和资源观察，仍需真实 producer/caller 提供证据；digest 自身不补足这些事实。

## 与私有 NDU receipt 的边界

这个适配器不接收或消费 Agentd 私有 utility_evaluation。CellDecisionReceiptV1 与 NduEvaluationReceiptV2 是不同对象，不能互相当作权限。

研究 AgentdOwnerPortsV1 在每次 prepare 中新建，保存本次 evaluate_candidates_with_policy 结果，并在 decide_intuition 中通过 take 一次消费；候选必须位于该次 evaluated 集且不在 rejected 集。新 Cell 适配器没有绕开或复制这项实现，也没有据 Cell.selected_candidate 自动映射成 NDU action。

GenerationExecutionDecisionV1 来自原有限 generation model / session。它与 Agentd 七 owner 路径的连接还需要真实 invocation / per-step provider。现有 public 复用口是 evaluate_candidates_with_policy，或 control-plane 的 evaluate_prepared_plan_with_ndu；不得为取得私有 receipt 而暴露可重放 setter。

## 新 8 项源码用例的准确范围

- cell_generation_committed_state_actual_output_and_single_completion
- cell_generation_complete_input_reader_and_committed_lookup_binding
- cell_generation_input_and_observation_mismatch_precede_dispatch
- cell_generation_reset_or_pending_cannot_reuse_historical_current_state
- cell_generation_execution_and_validation_failures_retain_original_charge
- cell_generation_refinement_uses_original_owner_and_rejects_duplicate_request
- cell_generation_cancel_and_deadline_keep_original_worker_gates
- cell_generation_advisory_abstention_is_not_a_task_completion

这些用例使用显式有限 scalar backend（3x+2）、真实 Cell journal/readback 及原 worker/validator 合同；不包含真实音频、视频、图像或通用文本模型。Cell 的 advisory abstain 或过期诊断不等于任务已经完成，也不自动禁止后来经独立授权的生成；候选将这一点保留为显式案例。

## 下一 per-step provider 的最少真实输入

与 runtime_hia 的 Native loop 工作分工如下，本审没有另写第二套 provider：

| 来源 | 必须复用的事实 | 不得代替为 |
| --- | --- | --- |
| 原 Cell owner/readback | 当前 view、witness、scope/frontier/revision 与已提交输入 | caller 自填旧 Cell receipt |
| 原 generation session | 完整 current snapshot、remaining budget/refinements、observation、action catalog | 只有 state_id 或 candidate 名称 |
| 实际 Native 输出 | 本次 request/turn/output 字节与 JSON-mask 的结果 | 先验输出或后补的 declared completed |
| 原资源 / FinalUse owner | 当前同次测量、扣费与原 grant | 保存表 expected MAC 或扩大的预算 |
| 真实 NDU producer | 完整 candidate 集、单位、profile 与来源明确的 utility/risk/resource 数值 | Cell policy 数值或 fixture logits |

现有 CLI 实际走 AppServerModelDriver 的 Native generation loop；GenerationWorkerSession/SharedFeatureBatch 仍不能由库导出或这些有限用例推成 CLI 已接通。最小后续是把上述真实 provider 接入那个原 loop，每步输出后重新绑定；缺失或陈旧就拒绝，并保留原未知终态/取消和冷恢复语义。

本审没有 H、宿主写、Cargo、候选导入或 ref 变更。
