# 实际caller与逐步绑定缺口

固定research39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232。下表是已读直接链，不是全仓穷举调用图。

| codex-rs下路径 | blob | 实际作用 |
|---|---|---|
| hepta-infer-worker-host/src/bin/hepta-infer-worker.rs | 0427a78d5b1bd7f2f6506b386084eaf0e599d40b | 真CLI构造AppServerModelDriver和DurableInferenceControl，分profile1/2调用两generation方法 |
| hepta-infer-worker-host/src/native_generation.rs | b0243240d021d65abbc6ec7cc85e73a45fa8e4c0 | 内建GenerationExecutionSession；plan/begin、Native run、真实output投影、完成 |
| hepta-infer-worker-host/src/native_generation_exact_candidate.rs | 661d75e3a564d19ddf8b64e1690d5b2acb682955 | 原循环；Emit只封已有exact candidate，原durable prepare/commit |
| hepta-infer-worker-host/src/native_generation_profile.rs | c4fba2b7ed2cd286aa84226462fb13f0f31b5004 | 有界JSON/text、有限模型及prompt/output投影 |
| hepta-infer-worker-host/src/native_cli.rs | e4ea893709ba80a5f389fb31b67090a252c4dffa | 在owner/stdin前拒绝generation与intelligence/context混用 |
| hepta-infer-worker-host/src/model_worker_generation.rs | 11ee56308dacd2dea56841f23431a5c98d0592dc | 同步ModelDriver的库wrapper；本包原字 |
| hepta-infer-worker-host/src/model_worker_encoder_completion.rs | 86c786b48b7c948bf7f5004a961932b3176a9f75 | SharedFeatureBatch私有binding接原execute，不创建Encoder |
| hepta-infer-worker-host/tests/generation_execution.rs | 4f320ecb30126460557f16d7a70735150c741135 | finite model/session构造fixture |
| hepta-infer-worker-host/tests/generation_execution/encoder_completion_tests.rs | 5068029e7f8ecec5f0ab13e0fe693c75c0f30786 | TestEncoder→SharedEncoderOwner.encode_for_cells→binding/session八例 |
| hepta-agentd/src/intelligence_product.rs | b3cbd1e99e27c8f952e6dfaded636374748be65b | 私有同次NduEvaluationReceiptV2，一次take后核selected可行集 |
| hepta-agentd/src/intelligence_product_runner.rs | 29726691d8a984cf1186509bc29230ab9b55c20c | body_generation与完整candidate IDs门 |

本包具体caller在新committed_cell/generator与八个case中：真实Cell readback→有限ModelDriver/GenerationCompletionModel/GenerationWorkerSession→新adapter。它是fixture，不能改名为Native生产调用。CellSequenceReader返回CellEncodedInput，不产生SharedFeatureBatch；后者由原SharedEncoderOwner私有构造，摘要域不可互换。

## 确定阻断

B1：Native CLI直接用AppServerModelDriver内的GenerationExecutionSession，不构造库GenerationWorkerSession。新增库类型/方法不会自动接入该循环。

B2：Native state为已生成JSON字段mask；from_json要求initial mask=0，只有真实output经project_output可迁移。Cell selected_candidate/drive不是output/mask，不能把候选索引放进initial_state或补造previous_candidate。Cell→finite profile/action的模型映射尚未实现。

B3：research已有Agentd私有原NDU回执门，不能重复实现成摘要门。该值没有公开一次消费接口，也不是Native session许可。native_cli明确拒绝output_generation与intelligence/context同开，错误为output generation requires separate per-step intelligence/context bindings。此门保留；不能把一次Agentd许可通用于后续步骤。

## 后继接口需求（尚未实现）

模型应提供select_profile_for_cell(cell: &GenerationCellObservationV1, task: &str, candidate_id: &StableId) -> Result<NativeGenerationProfileV1, ProjectionError>或明确V2。完整固定definition/weights/版本需解释candidate/drive，并保持initial mask=0；缺映射返回Unavailable。

每步provider应在原plan之后、begin/dispatch之前，以当前Cell/profile/action/input/资源状态重新产生绑定；bind_cell_native_action(cell, profile_digest, decision: &GenerationExecutionDecisionV1, request_id: &str) -> Result<(), ProjectionError>只是所需语义签名，不是已实现API。它必须复用同次实际NDU evaluator/原owner消费结果及逐步FinalUse，不能由任意外部摘要或复制集合签发。provider缺失/陈旧应显式拒绝。

真实output经原project_output、observe_refinement推进之后，下次须重新取得当前绑定；原validator/observe_emission仍是唯一完成路径。若Cell状态也更新，输入必须是已验证实际output及durable receipt。资源支出仍归原owner，效用不改grant；V2 local Emit继续核原exact candidate。

Root已要求接续最小per-step provider增量；当前十九源只闭合Cell/library候选。没有提交伪可执行CLI选项、删拒绝门或声称Native模型已运行。新provider需另冻准确字段来源、插入位置和有限counterfixtures。
