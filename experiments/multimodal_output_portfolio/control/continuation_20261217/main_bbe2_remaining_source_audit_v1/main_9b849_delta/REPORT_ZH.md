# main a7c6 → 9b849：Cell / Sequence Reader 异步桥接增量审阅

## 结论与证据层级

固定审阅对象为 `9b849ab60cb26677831b3fcac409317093e9585e`，根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。它相对已审阅的 `a7c6c37848ffaddba8f4addd808c4a97945b3975` 前进 6 个提交；独立树重构与 compare 的变更集合一致：8 个新增文件、9 个修改文件，无删除。本文审阅源码、契约和测试正文，**没有执行 Rust 编译、测试、科学程序、AST 检查、H 或云作业，也没有更新 Git ref**。提交说明声称的测试资格不转化为本次观察到的运行结果。

本次新增实现确实补上了一个具体接口缺口：Cell 原有准备、pending、恢复与提交路径现在可以接到异步 Sequence Reader host，并在真实数值调用入口保留原 Cell 时钟的队列样本。先前“Cell 与异步 Reader 没有此库级接线”的结论应随固定提交更新。

这个接口的输入仍是已经获准、已经算好的 Q24 序列。新输出头是预先声明的单标量轴投影。源码没有因此获得原始文字、声音、图片、视频的物理 Encoder，也没有构成全模态大模型训练。它不自动启用 Agentd，不建立普通 reservation / Assigned owner，不选择 source / cohort，不提交参数晋升或完成 token settlement；这些条件由真实外部宿主提供。

来源：[固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9b849ab60cb26677831b3fcac409317093e9585e)、[新增契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md)。

## 目录身份与语义覆盖

| 项目 | 本次结果 |
|---|---:|
| 完整树条目，含目录 | 14,307 |
| 文件 | 12,636 |
| 目录，不含根 | 1,671 |
| 重构并逐一匹配 Git tree 对象 | 1,672 |
| 全树变更条目，含目录节点 | 22 |
| 文件变更 | 17 |
| 本次全文审阅的新覆盖路径 | 10 |
| 这 10 个文件的全文 | 2,721 行 / 104,766 B |
| 原 244 个语义覆盖路径中完全同 blob | 237 |
| 原覆盖路径中按完整旧正文 + 全部精确差分更新 | 7 |
| 当前语义覆盖路径 | 254 |

完整树通过正常根树、codex-rs 直接子树、两个改变 crate 的完整递归树建立。只有根的 codex-rs 节点、其下 hepta-infer-worker-host 与 hepta-neuron 两个节点变化，其他子树仅在身份相同后继承。全部目录重新按 Git tree 格式计算对象身份；compare 仅作独立交叉检查。17 个当前源文件及 9 个修改前源文件都核对了字节长度与 Git blob。全部 9 个修改文件均保存精确正向、反向复原差分。

`IDENTITY_AND_COVERAGE_CHECKS.json` 的 **16,317 个通过项**是保存字节、树身份和覆盖算术检查，不能叫做产品测试或科学实验。全文目录盘点也不能叫做全仓语义审计完成。当前 Hepta 范围仍有 695 个 implementation_candidate、596 个 test_or_test_support_source、24 个 example_source 未计入全文语义覆盖。hepta-neuron 的 51 个实现候选均已有正文覆盖；其 51 个测试/支持文件、4 个例子及其他资料仍有未读项。

来源：同目录 `TREE_AND_COVERAGE_MANIFEST.json`、`FULL_TREE_9B849.json`、`SOURCE_IDENTITIES.json`、`MODIFIED_SOURCE_DELTAS.json`、`CURRENT_COVERAGE.json`。旧基线为已发布 `FULL_TREE_A7C6.json` 与 `CURRENT_COVERAGE.json`。

## 具体实现改变

### 1. 输入绑定的是既有序列，不是物理模态提取

`cell_sequence_input_v1.rs` 的规范格式包含标签、完整序列 identity digest、原 expiry、rows/width、所有 i64 Q24 值、mask，以及每行的 x/y/time 坐标。输入至多 256 行、宽至多 512，乘积至多 512 个值；解码后的 ImmutableFeatureSequenceV3 必须与已持有的原序列完全相等，尾随字节和不完整输入都不接受。输出给 Cell 的向量是该原序列的展平 Q24 值；记录实际消费字节，truncated_bytes 为 0。

这保证的是已经存在的序列没有被另一个输入替代。实现明确没有调用 tokenizer、音频/图像 stem、视频特征提取或 Encoder 权重。source frontier 与 encoder digest 的匹配也不代替真实 source/Cell/Circuit admission。

来源：[输入实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_input_v1.rs)。

### 2. 新的输出 profile 是明确的单轴模型

`CellSequenceReadoutV1::new` 固定 width ∈ [5,256] 和 drive_index。声明的模型为 `drive = scalar × e_index`、`prediction = 0`。profile digest 绑定宽度、轴下标和实际 codec/projection 源文件；新的 head、manifest、runtime 身份继续绑定原 Reader 的真实 artifact/runtime。完整计划在 acquisition 之前固定。

私有 backend 调用原 Q24 Reader 一次，要求其输出恰好一个 scalar 且 prediction=[0]，随后按预定义 profile 生成新 observation，再交给原 worker 建新 receipt。它没有把一个已签发的旧 scalar receipt 改名变宽。与此同时，该 profile 仍只有一个可变化输出坐标，不能据此宣称实现了多维 learned head、所有模态的生成器或输出组合最优策略。

来源：[Reader 与 backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs)。

### 3. 延迟调度令牌保存了原 Cell 状态关系

`prepare_deferred_step` 使用原 enter/encode 流程，尚不写 admission；完成过的精确操作直接返回原 receipt。新准备令牌不可 Clone、没有公开构造器，携带完整 cohort version vector 及原 prepared snapshot。

`admit_deferred_step` 再核对 cohort、definition、snapshot，使用原 witnessed journal 写 pending，并明确保留 host_queue_age=None。新 token 丢失不赋予重新调度许可；重开只能经过原 recover_step。

`sample_deferred_dispatch` 检查仍为同一个 pending、此前没有 queue sample、时钟没有倒退、独立 Cell deadline 与 max queue age 都满足，产生绑定 request digest 与原 admission 时刻的 timing。记录 timing 时再次核对请求、原时刻及差值，通过原 journal 写真实样本。准备后的源重置或 cohort 变化会被拒绝。

来源：[staged owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_population_staged.rs)。

### 4. 异步桥接保留两份原始事实和恢复边界

`dispatch_prepared_cell` 的顺序是：

1. 核对 prepared 的完整 request/runtime/原 observation/encoded values，以及 scope 与 NDU snapshot。
2. 冻结原 Cell input_digest 对应的新计划；要求普通 owner 已是 Assigned，并拒绝已经存在的 worker/control 事实。
3. 写 Cell pending(queue=None)。
4. 进入原 async host；其 acquisition fence 在 issuer await 前持久化。
5. 原 worker 完成 live FinalUse 与两份 intent 后，在私有 backend 的 before_compute 回调采样原 Cell 时钟，随后同步调用 Reader。
6. 同步调用返回后，不论数值/WAL 成功或错误，都尽可能通过原 owner 记录已经取得的真实 timing；不确定写入要求原 journal 修复。
7. 正常 executed 分支只读原 control 与匹配 worker completion，再调用原 Cell recover/decide/commit。

`recover_cell_step` 不获取 grant、不执行模型、不重新 reservation、不重置状态。原 queue sample 丢失时保持 pending 并返回 UnmeasuredQueueCost；两 WAL 缺失或不一致仍需 reconciliation。已完成 Cell 精确重试直接回原 receipt，甚至不采样时钟。

这补上了明确的库级 async consumer。它没有创建外部 owner/source/Circuit authority，也没有补齐默认 Agentd 调用点。本次改变范围没有触及 Agentd 或默认宿主入口；不能从该桥接 API 的存在推导整条部署链已启用。

来源：[bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs)。

## 测试正文能说明什么

新测试正文覆盖：所有规范输入字段/坐标绑定；未 Assigned 的 owner 在 Cell pending 前拒绝；两 WAL intent 后的 queue/deadline gate；issuer await 取消后保留 pending(queue=None)；已有数值与真实样本但最终 Cell 时钟拒绝时，重开只读原两 WAL 结果；输入 Q24 值变化使实际 Reader 的预期输出变化；完成后再次恢复不重新调度、不采样时钟、不改写 WAL。另补读旧 host 465 行与 population 427 行测试正文，辨明其 fixtures 与新测试依赖。

测试里出现的 10/20 微秒队列样本是受控时钟 closure 的预设值；10,485,760 与 5,592,405 是断言中的预期 Q24 输出。**本次未运行测试，不能把这些常量描述为本次测量结果。** 所谓 cold reopen 是同进程 drop/open；它不等同独立 OS 进程崩溃恢复。issuer、source、reservation、calibration 均由 fixtures 明确提供；不能作为已部署授权或已完成校准的证据。

来源：[桥接测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_behavior_tests.rs)、[staged 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_population_staged_tests.rs)。

## 成本口径与剩余目标距离

Cell queue 样本从 admission 前的原 Cell 时钟开始，覆盖 journal 写入、issuer 等待及两 WAL intent 到 backend 入口；它不含更早的调用方队列。model latency 覆盖同步 provider、RSS 采样与 projection；它不是完整 host wall time 或能耗。Vec payload 账目为已知执行段分配之和，不能当 allocator 总额、同时驻留字节或物理峰值；RSS 另为采样值。原时钟 epoch 必须在重开后保持可比，真实外部宿主承担该义务。

| 目标环节 | 9b849 的证据状态 | 下一项实际闭合条件 |
|---|---|---|
| Cell 与异步 Reader 接线 | 已有明确源码实现；测试正文已审阅，运行未观察 | 固定本提交与完整依赖，受预算约束地运行对应行为套件并保留正常终态和产物 |
| 原始模态 → 序列 | 当前只解码已有 ≤512 Q24 值 | 绑定真实 Encoder/预处理版本、量化/投影、完整 mask/坐标、误差与实际成本，产生可核对序列 |
| 默认部署调用链 | 新代码是显式库 API | 真实 owner/source/cohort selection 与默认宿主调用点，以及端到端原 operation 的终态 |
| 多 output 可学习生成与 NDU 策略 | 当前是 scalar-axis 的固定 readout | 明确可学习多维 head/各模态 decoder、受控策略与 rollout，使用真实输出质量和成本评估 |
| 崩溃与跨进程重开 | 源码保留未知状态，测试为同进程重开 | 独立进程与真实持久时钟的 kill/reopen 行为；未知原操作继续 reconciliation |
| 全仓语义审阅 | 完整盘点，当前254路径语义覆盖 | 按未读清单继续；不能把目录 hash 检查计为所有正文审阅 |

本次增量与独立 Torch index3 caller 的研究验证属于不同证据链。这里没有生成或改变 Torch 科学结果，没有据 Rust bridge 声称 NDU 改善、参数晋升、全局最优策略或真实全模态训练已经完成。
