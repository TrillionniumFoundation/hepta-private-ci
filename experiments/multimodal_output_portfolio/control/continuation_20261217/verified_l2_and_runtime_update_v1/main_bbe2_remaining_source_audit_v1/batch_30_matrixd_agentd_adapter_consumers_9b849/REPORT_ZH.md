# Batch 30：Matrixd、Agentd 产品回归与 Codex adapter 全文静态审阅

## 1. 已完成的范围和仍然未完成的目标

本批完成固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 中 50 个原文件的全文语义阅读，共 **830,385 字节、22,766 行**。包括 Matrixd 的 31 个剩余 Rust 文件、Agentd 的 13 个文件及 Codex adapter 的 6 个文件。完整原文及逐段身份保存在 `sources/`、`SOURCE_IDENTITIES.json`、`SOURCE_READ_NOTES.json` 和 `READ_SEGMENTS.json`。文件分类沿用既有全树分类：17 implementation、29 test/test support、2 example、2 fixture；Rust 位于 fixture 目录仍保留 fixture 分类，不为增加实现数量而改类。

本批最有价值的结论是澄清真实产品链。Matrixd 确实有持久 inbox、原子 Core admission、事件投影、outbox 与既有授权检查的调用；本批文件所消费的输入是文字。真实进程、真实 Matrix SDK、真实队列与真实 socket 这些事实，没有把脚本模型 provider 变成真实数值模型，也没有接入 encoder→NDU→梯度更新→数值 checkpoint 的研究闭环。当前审阅不能宣告全仓、全模态模型或所有 blocker 已完成。

正式前置为 ROOT 已独立接收的 **固定树 1,443 / DD25 树 1,445** 路径。ROOT B29 正常接收是 `c9c08f` exit 0、1,754 项检查；同 blob 迁移是 `b5bd4f` exit 0、218 项检查。原错误 helper `acae67` 的 reason 字段不匹配记录仍由 ROOT 保留。三个前置不可变对象为：

| 前置对象 | 正常 Git blob |
| --- | --- |
| ROOT_REVIEW | 36cd8ecebb56f863f513d9ad379a8655e12ecfcc |
| ROOT_DD25_TRANSFER_REVIEW | 6d2ec94e5c7069e652bf47e389d370a67c20eeaf |
| ROOT_CURRENT_COVERAGE_DD25 | f048de4e55313300f22b73f5637fe137374805ae |

本批精确并集是固定树 **1,493 候选**；四个 DD25 改动叶均不属于本批，故有显式同 blob 迁移候选 **1,495**。在 ROOT 独立接收之前，这两个数不属于正式接受数。固定全树仍为 12,636 个文件、1,671 个非根目录；本报告没有声称其余路径已读。

## 2. 实际输入和运行消费者

以下引用都是同一固定源码的文件和闭区间行号；相应 blob 与全文件 SHA 在 SOURCE_IDENTITIES 中。引用不代表本轮执行。

| 层次 | 已读调用 / 数据合同 | 对原研究目标的含义 |
| --- | --- | --- |
| Matrix 输入 | `hepta-matrixd/src/runtime/input.rs:16–69` 只接收 m.room.message/m.text 的非空 plain body，生成 UserInput::Text | 这是文本解析和筛选，没有音频、图片、视频 encoder，也没有向量初值训练 |
| AppServer bridge | `hepta-matrixd/src/lib.rs:336–516` 核完整文本输入，调用 ThreadQueueReconcile；AllowIfAbsent / ReconcileOnly 区分保持 | 提供稳定操作的队列 admission，不等于模型完成或任意外部效果 exactly once |
| 启动/恢复 | `runner.rs:70–328` 先锁、store、授权配置、Agentd 精确代次，再 login_or_restore；首轮 durable sync 先于恢复已有 thread | owner、持久游标和已知 thread id 是恢复对象，不是数值权重 |
| 持久恢复预算 | `runtime/recovery.rs:13–82` 最多 64 项，250ms 合作预算，只可取消 semaphore 等待；已获 gate 的事件须完整结束并记录 disposition | 不是每次 RPC 的硬 250ms deadline，也不是 NDU 动态规划时间步 |
| 文本展示 | `chat.rs:39–405`、`chat_live.rs:16–146` 真实 AppServer 调用、当前连接 scope、bounded text 缓存、保守 durable merge | chat 文件明确不调用 plan-gated Hepta worker；此链不能视为新 Hepta 模型 forward |
| 出站 | `runner.rs:156–258`、final_use 原件及 B29 已审 SDK/store 调用 | 沿原授权、owner、fence 和事务边界；缺 final-use 配置会禁用出站，不伪造送达 |
| Agentd 生命周期 | 本批 five_agent、supervisord、optional_module、queue_capacity 等完整定义 | 进程隔离、任务 receipt、writer epoch、队列资源与文本 memory 恢复；没有本批数值训练消费者 |
| HMI / wire | `hmi_jsonl.rs:1–49,174–235` 和 adapter tests | 已有 thread 的 text admission、presentation、reconcile；WireV2 请求仍 Indeterminate 且无 model/provider authority |

`lib.rs:120–159` 对最强保证已有明确限定：stable client message 的 persisted Core admission。它排除了 Matrix delivery 和任意外部效果。报告和后续修复必须保留此限定。

适配器的测试也保留了真实未知边界：`lib_tests.rs:392–481` 中 InProgress 不产生终态；只有明确 observed overload 才允许 admission 前安全重试，internal/unknown error 保持 Indeterminate 并对原操作 reconcile。人工 fixture 中的 Completed、Supported、passed 等值没有被计成本轮实际成功。

## 3. “real” 回归的具体范围

### 3.1 Real Synapse：真实传输和配对进程，模型端是固定脚本

`hepta-matrixd/tests/real_synapse_e2e.rs` 的 6,424 行、247,242 字节已用 42 个完整可见分段全部阅读。它是 Unix 加 `real-synapse-e2e` feature 的 opt-in 资格入口，不是默认所有 test 的运行内容。

主入口要求本地 Synapse、固定 manifest schema 8、真实配对 Agentd/Matrixd binary、源码/build/工具/依赖身份以及有界 fixture。模型端在 527–564 行明确写入 MockResponsesConfig 和两组预置 SSE 序列（A 五项、B 三项）。因此它的真实范围是 SDK、进程、消息协议、稳定事务重试、冷恢复和输出对应关系；不证明模型语义质量、encoder、NDU 或训练收敛。

3233–3297 行的完成记录主动写明 `runner_revalidation_required=true`、`promotable=false`、`release_execve_atomic_binding=false`。这些条件不能被审计摘要删去。资格入口还含明确 Apple SDK / Xcode / Homebrew 前提，不能因为 cfg(unix) 就声称同一合同已在 Linux、Colab 或 Kaggle 可运行。本次没有启动 Synapse、网络、模型、签名流程或测试。

### 3.2 Agentd：恢复的是任务和 owner 状态

- `optional_module_restart.rs:1–5,168–201` 的四十个 required sibling 是 echo 服务；它不是四十个真实 Codex 会话。真实 seam 是 RuntimeTasks 和 AutomationStore。持久 writer handoff、drain、retire 与只读历史 receipt 的定义不等于模型参数迁移。
- `authbus_text_product.rs:243–266` 中 checkpoint 是 AuthBus replay frontier。它不是数值 weights。该回归的 provider 同样是 wiremock。
- `supervised_two_agents.rs:158–212` 的 memory 是测试直接写入的 source 和文本 memory revision。冷开 retrieval 是文本记忆恢复，未通过梯度训练产生。
- `queue_capacity_product.rs:44–150` 实际要求 manifest 的 queue capacity 被 AppServer 消费，但两个 running turn 用 30 秒脚本响应保持占用。此资源合同不是模型显存或训练批大小合同。
- `h4_persistent_writer.rs` 是 opt-in 操作示例。其声明持续保持 external_effect、production_caller、kg_write_authority、physical_power_loss_claim 为 false；事件回放 witness 不是模型 checkpoint。

本报告只确认这些原回归的实现和意图。ROOT 后续其他分支的实际 native gates 独立保存，不能回填为本轮固定 9b849 原文已经运行。

## 4. 两项新的普通正确性发现

### F30-01：失败诊断本身没有局部截止

位置：`codex-rs/hepta-agentd/tests/five_agent_rolling_upgrade.rs:656–715`，原 blob `634da2d536b046f3884de82755df61426137109d`。

当 typed health 调用失败时，assert_peers_healthy_and_unchanged 会调用 raw_health_response 补充原始诊断。后者连续 await UnixStream::connect、write_all、shutdown、read_line，没有包裹局部 timeout。直接调用点也没有给这次诊断单独截止。主测试外层 nextest 终止规则仍可能结束整个测试，这不能让诊断步骤在原失败之后及时返回。

最小方向是在这一诊断内部使用固定短 deadline（现有 `support/supervisord_health_diagnostics.rs:14–52` 已有 1 秒局部模式），保留最初 typed health 错误，将诊断 timeout 作为附加信息。原 readiness、release、nextest deadline 与重试、fence、peer 状态断言均不改变。只需要正常 helper 返回/错误/超过诊断预算三种窄功能验证，不需重现整个 fleet 故障。

这与先前 ROOT 已处理的 nextest 跨进程串行调度缺口不同。这里没有对历史 timeout 作新归因，也没有执行任何挂起、网络或故障复现。

### F30-02：JSONL 示例的正常收尾忽略 writer 错误

位置：`codex-rs/hepta-codex-adapter/examples/hmi_jsonl.rs:222–235`，原 blob `920aca0230ac7215610bb4d9cc7fc91d8b9e1cf3`。

正常 Stop / EOF 分支先 revoke、abort/join submissions、shutdown events、drop output，然后等待 writer。最后只判断 timeout 的外层 `.is_err()`。及时返回的 writer I/O/序列化错误以及 JoinError 都被丢弃；timeout 仅请求 abort，随后仍返回 Ok。主循环 177–180 行确实会处理“循环运行期间观察到的 writer 退出”，但这不覆盖已经选择 Stop / EOF 后的尾部收束。

最小方向是显式匹配 timeout、JoinError、writer Result 三层结果。只对成功关闭返回 Ok；其它结果保留原因。timeout 仍采用原 1 秒，abort 只表明请求取消，不改称已观察终止。revoke、请求身份、输入/输出权限和原 shutdown 顺序保持。

范围只限 owner-operated 示例，不据此宣称默认 Matrix 产品运行已有同样问题。现有 hmi_tests 是 socket/协议层回归，没有覆盖这个示例的 writer 尾部错误结果。详细正常回归设计见 FUNCTIONAL_REPAIR_DESIGN_ZH.md；尚无生产补丁、测试或 gate 成功。

## 5. 与前批发现和未决问题的关系

1. B29 F29-01（outbox Waiting 依赖与独立到期消息）及 F29-02（V2 opaque token 往返）属于先前 store/SDK 原件。B30 没有重复为新缺陷；已准备的独立修复包也不在本批覆盖原件里改写。
2. B29 对控制协议最大字符串 fixture 的疑问，在实际 sender 范围收窄：`control.rs:333–417` 会序列化完整 response 并检查实际总字节才写出。ASCII 最大值 fixture 仍不足以证明所有合法页面都能成功发送，但不能声称真实 sender 会无界发送。
3. B29 单独 public restore 的等待边界不能直接归因于本批 runner；实际入口是 `runner.rs:105–112` 的 login_or_restore。
4. 已知 thread id 的持久恢复与首次 ThreadStart 应答未知是两件不同的事。`lib.rs:347–355,518–613` 依赖已保存的 exact id；`chat.rs` Create 没有显式 operation id。本批场景先完成正常首 turn 后再恢复，尚未证明首次 start 未知窗口的完整恢复性质。这里只登记接口/回归问题 Q30-01，不提前认定重复模型执行，也不编造修复。
5. F18 高基数 roster 正式编号是 F18-03；本报告未把它误记为 F18-02。F16/F19/F21/F25/F27/F28 既有 issue 和 ROOT 修复不在此重新编号。

## 6. 完整阅读与元数据验收

原计划 164 段。两次模型可见输出截断合计 6 段（020–022、122–124）全部记零信用。14 个更小且连续的 replacement 精确覆盖它们，故实际接受 172 段。两份 RANGE_PLAN_SUPPLEMENT 保留每个原片段的起止、SHA、工具 chunk 和 replacement 对照；REJECTED_READ_SEGMENTS 保留原失败，不把 Git fetch 当作阅读。

COMPLETE_READ_INPUT 由原 working notes 做纯格式归一化：逗号分隔行范围转为整数闭区间，原文字 notes 和 working ledger 不变，转换记录在 NOTE_RANGE_NORMALIZATION。所有正文来源均完成 1..EOF 连续阅读，无重复路径信用、无未补完 pending 段。

本地仅执行标准库字节、Git blob hash、JSON、范围与集合元数据检查。实际 `5d829d` exit 0：**4,231 项内容/范围/集合检查**；另输出文件 readback 后总计 4,247。50 原文件的 Git/size/SHA、全部 172 段、6 个零信用片段及精确替换、1,443 前置同 blob 与 50 新路径并集均通过。执行的不是项目代码、AST、SQL、科学运算或测试。元数据源的一处未执行前说明文字修正保留于 METADATA_PREPARATION_HISTORY，不改变任何固定源码或读信用。

## 7. 下一批及仓库尚余范围

下一批仅冻结元数据范围：50 个未读路径、626,236 字节。包括 operations 20、control-plane 11、compiled-use 4、cognitive-types 4、native-gateway 1、fast-gate examples 2、supervisor 普通生命周期/投影 8。目标是继续追普通 destination→durable receipt 消费链、当前 owner/projection/lease 视图及 typed 控制面回归；尚未获取或阅读这些源，不计信用。四个 DD25 改动叶不在所选范围。

本批候选之后，Hepta 尚余 implementation 150、test/test support 108、example 7、fixture 41、build/interface 96、docs 49、other 58、generated 3。全仓其他目录也仍有大量未读条目。CURRENT_COVERAGE 和 NEXT_SCOPE 都明确保留 ROOT 接受待定，以及“全仓尚未完成”。
