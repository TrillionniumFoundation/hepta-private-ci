# 单用户真实样本配对与 Memory 训练编排：独立静态复核

日期：2026-12-06。审阅方式：直接读取已经封存的 GitHub blobs，并按固定提交核对原有 Memory、source adapter 与 source-row API。没有修改产品源码，没有运行新模型、teacher、拟合或 Rust 测试。

## 输入身份

本次结论只对应以下三个候选源：

| 候选文件 | Git blob |
| --- | --- |
| operator_action_sample.rs | 0942668718a173f06ea39c6c785c5498fc8ca935 |
| operator_action_dataset.rs | d8774404fe0a8557875ccab9901459548d017501 |
| operator_memory_training.rs | 6d055d36470340351d4019f5b4326cbf77c19816 |

原有依赖按提交 9c0dd24a40723fb1b4529530eb35d4c2bf11928f 读取：

| 依赖路径 | Git blob |
| --- | --- |
| codex-rs/hepta-agentd/src/cell_head_memory_source.rs | d4cf170ce0339b8ac0c07e27a6d8a11f603b5ef3 |
| codex-rs/hepta-memory/src/shared_experience_consumer.rs | 61619c47d9ca8b9d91f9040635a601e4a8a00cee |
| codex-rs/hepta-memory/src/shared_experience.rs | a020310b066d9b4bdf8bd6593f67cefa8cd97066 |
| codex-rs/hepta-neuron/src/cell_head_source_rows.rs | 602f23427416c9268a5d8a93a37702a166c61ff6 |
| codex-rs/hepta-neuron/src/cell_head_source_rows_shards.rs | 4508593152bdec2172bf52ea5819ef6073237b93 |
| codex-rs/hepta-neuron/src/cell_head_update.rs | 7739f5ac3f6f7e7cc1e912816fced5f553d25422 |
| codex-rs/hepta-memory/src/cognitive_model.rs（读取前 80 行容量定义） | 38f87484a8e07da934ceb429ff73f9104d9241a0 |

## 结论与证据范围

在所声明的“一个实际 operator、描述性结构化请求、私有真实 teacher 配对、已有 Memory Replay 加独立 ModelUpdate”范围内，未发现阻断性的权限消费顺序或数值接口误用。该结论是静态审查，不保证未编译候选通过编译，不替代原生集成测试，也不证明实际宿主已经按要求持久化全部记录。

本轮没有重新证明 NativeObservedTurn / final_answer 私有能力的产生与生命周期实现。这里依赖该实际 API 的既有不伪造边界；原始捕获层由其作者及相应资格验证覆盖，不能用本文来补造缺失的真实捕获。

## 配对和分区

PreparedCalibratedTaskV1 在 teacher 调用前由完整请求生成私有 activation。完整 canonical request、全部 profile 字段、实际 14 个坐标、源 profile/request/input digest 和 score_semantics 全文进入实际任务。score_semantics 使用独立域的 digest 与 profile 精确比较；动作含义也与被冻结的 interpretation 比较。

修订版已把 Training/Retention 从 teacher prompt 移除。其角色仍进入宿主完整 prepared_record，随后进入 source commitment 与私有 evidence。这既保留输出前分区，又不让该角色成为 teacher 的额外可见条件。prepared_record_bytes 本身不执行 fsync；调用者必须在实际 provider 调用前保存完整 bytes 并完成 fsync。

observe 消费 prepared task，使用匹配的原 private observed turn 及其实际 final_answer；label 来自已冻结候选顺序的纯映射。没有接收独立外来 feature、label 或输出字符串的构造器。source_bytes 保存原请求、terminal、output 和 item-completed 的完整原 JSON 字节字符串，以及配对承诺。

这些字段证明的是实际输入/动作的关联，不证明上游评分质量、教师正确、Agentd observed invocation、独立有用性或新权限。完整 semantic source_digest 与 Memory 内容哈希是不同承诺，不能混称。

## Dataset 与实际数值接口

Dataset 接受 2..16 个私有配对，限定同一个实际 owner、同 profile、同候选顺序、同 parent/head binding，并拒绝重复 capture 或重复 Q24 input。数据角色由原私有 sample 的预先分区决定，训练与保持两部分都必须非空。它形成一个真实 operator source contribution；不把多条输入冒充独立用户。

parent 与相邻 generation 的特征分别由真实 identity owner 产生。source contribution 与完整 retention group 使用原 action-only SourceSet API，最终 learner 是 new_for_action_only_source_retention，不回退到一个只检查总平均误差的宽松接口。

同一 operator 不必然表示同一个 teacher 模型或 generation；如实验要求固定 teacher，宿主还必须冻结实际 provider config。当前私有证据已保留实际 observed turn 信息，但 dataset 的声明范围不应被扩大。

## 实际权限与锁顺序

Memory 编排首先核对实际 Memory owner、access、consumer 与 dataset scope 的 owner 一致。它由实际 learner 派生完整 request 和 scalar mask，不由 model 提供 permission 字符串。实际 source rows 是 owned view，未见在后续 mutable learner 更新中依赖悬垂或同时不可变借用的设计。

生成证据 source、Memory revision 与 SharedExperience grant 使用实际 CognitiveStore 的 owner API。第一次 with_cell_head_memory_replay_v1 只在原 Memory consumer 中建立真实 journal 与 private preview。该回调结束并释放 Memory 事务后，才检查 source_postcheck、调用外部持久化 preview 回调、让真实 administrator 发行 preview-bound ModelUpdate lease。

第二次消费重新进入同一实际 source group，使用 registry 的真实 verifier。journal.admit(...).run() 在 entry.authorization(&model) 的真实 source + ModelUpdate consumer 内执行。没有从描述性 preview 或普通 bool 构造授权。

这与原 adapter 的合同一致：preview 与 fit 两次使用相同来源和预算，之间不持有 Memory 写锁等待 issuer。原 adapter 在内层消费前后重新核对来源和实际 rows；真正 ModelUpdate consumer 包围原 Neuron 的 validate/fit/persist。

## 结果与错误保存

已直接核对底层 shared_experience_consumer.rs：普通 pre-entry 失败返回外层 Err；一旦同步 callback 执行，普通 callback 结果与后续时窗/事务释放错误分别保存在 SharedReplayConsumerOutcomeV1.outcome 和 source_postcheck，外层返回 Ok。候选最后一次 with_cell_head_memory_replay_v1 的 await? 因而不会把普通 postcheck 失败误说成“callback 未运行”。

OperatorTrainingExecutionV1 保留原 request、journal、Memory uses 和完整嵌套结果。调用者必须同时保存和解释 inner result 与 source_postcheck：历史 fit 完成不等于后续来源仍有效，更不等于 adoption 或 FinalUse。

panic、进程终止或 async cancellation 可能发生在 callback 已执行、外层返回之前；原 API 明确要求保留同一个 durable attempt 为 UNKNOWN，等待原 journal 读回，不能依据没有 acknowledgement 再造一次 teacher 调用或冷 fit。此宿主行为尚需真实集成保证，注释不会自动实现它。

## 容量核对与必须由宿主兑现的边界

to_memory_shards(1_048_576) 的参数是完整 payload 上限；原 encoder 对每个最终 JSON shard 包括 header/escaping 强制不超过 64 KiB、最多 16 片，因此并非把 1 MiB 字符串写进 64 KiB 的 Memory 槽。每份私有 evidence 的 256 KiB 上限也低于现有 1 MiB source 上限。

每个 Memory grant 会重复计入其全部 citation bytes，最终 Replay 总内容预算至多 16 MiB。候选正确交给原消费者重新计费；不能把这些检查说成成本为零。若发生预算拒绝，前面的 owner writes 是已发生的部分工作，需要原 attempt 账本保留。

有两个明确的宿主交接条件：

1. dataset.new 按值消费整个 sample Vec；在任一步拒绝后，其私有 pair 会被释放。因此全部 prepared records 和实际 capture 必须在调用 dataset.new 前已经写入同一原 attempt 的私有持久记录。不能仅在 dataset 成功后才保存，否则无法审计重复 Q24、格式或 profile 拒绝。
2. 出错、租约已存在、时间过期或结果未知时，保留原 Memory、lease、journal、witness 和 attempt identity。是否允许新的工作必须由宿主原状态机决定，不能为了得到成功结果静默重采或新建 attempt。

本轮没有要求扩大测试集，也没有把这三个候选的静态通过写成“真实用户训练已经完成”。实际 provider、Native final-answer 能力、持久记录、原 owner 构造与新代码原生编译仍须由各自的执行证据支持。
