# Batch 31：持久操作、控制面投影与真实消费者全文审计

## 1. 本批结论和正式覆盖边界

本批固定在 main `9b849ab60cb26677831b3fcac409317093e9585e`，完整阅读 50 个此前未记信用的路径，共 **626,236 字节、17,785 行**。分类为 21 个实现文件、25 个测试或测试支持文件、4 个示例。所有原件先经正常 Git 全文读取、完整字节与 blob 身份核验，再逐段实际阅读；取得原件本身不计语义覆盖。

最终有 **135 段完整可见阅读**。原 `b31r022、b31r023、b31r117、b31r118` 因工具结果在界面截断，始终记零信用；九个较小替换段精确覆盖相同字节和连续行区间。原计划和两份补充计划均保留，未把截断工具返回的缓存内容充作阅读。两个已在 B20/B27 接受的消费者只作定向复核，新增路径信用为零。

ROOT 已正式接受前置 B30：固定树 **1493** 路径，DD25 **1495** 路径。对应固定接收 `c2a1eaa837ffe23b9fe512c9848173700f25e3c4`，DD25 转移接收 `451e713a270bdf755c95fe01fcbed3c7d9e9cb34`，DD25 覆盖 `893c9aeb524bc16bcf1658602d02e1ca5019846e`。最初范围文件中 B30 尚未接受的表述原封不动保存；新正式前置记录补充实际接收，不重写历史。

本批提交 ROOT 独立验收的候选并集为固定 **1543**、DD25 **1545**。这些是本批待验收候选数字，**全仓仍未完成**。DD25 的四个变化叶子均不在本批；同 blob 转移有独立明确集合，仍等待 ROOT 核验。完整原件身份、阅读区间、语义说明和前置证明见本包 JSON 文件。

本批没有执行 Rust、SQL、项目测试、科学计算、H/HIA 或模型；没有编译、导入审计源、修改生产文件或 Git refs。普通功能缺口以下列最小设计交付，测试仅是待执行的正常回归需求。

## 2. 实际读到的产品链

| 范围 | 实际实现或定义 | 对全模态 NDU 产品目标的证据边界 |
|---|---|---|
| cognitive-types 四个合同测试 | 人工构造多模态 span、asset、HNMF、NDU 摘要、plasticity proposal 与生命周期 fixture | 字段和可序列化合同存在；不能推成数值 encoder、NDU 求解器或已应用权重 |
| compiled-use | 固定 256 字节 action ABI、VecDeque runner、proposal 分支和默认 SandboxNotConfigured | 没有由这些示例执行 OS/browser/native 模型，不是通用全模态生成器 |
| control-plane | organ 生命周期、嵌套图、注册、WAL、退休依赖；cart 示例采用固定 Q24 控制逻辑 | Echo、反转、转大写或固定标记回调是具体 fixture；不具备已证明的学习闭环 |
| 两个 intuition fast gate 示例 | 固定 utility 为 index+1，固定候选规模、计时菜单和手工 learned-scorer 元数据 | 核的是候选门控范例；两个例子的计时和分配统计范围不同，不能作为实际大模型训练吞吐 |
| operations | prepare/outbox 同事务、领取/fence、进入 dispatch 的持久边界、未知恢复、目标去重和 observer 终态 | 这是实际任务创建与副作用一致性基础；`model.rs` 在此是业务状态模型，不是神经参数模型 |
| SplitReceiptGate | 参数、artifact、driver 等阶段的摘要顺序检查 | 文件明确是投影 gate；`ArtifactLoaded` 阶段名称不执行权重 loader |
| supervisor Matrix 与 Robrix | 真实进程 spawn/adopt/health/stop、代际与 lease、只读投影和 schema/corpus | process generation、binding digest 和 snapshot 是控制身份；不能替代数值权重恢复证据 |

上述结论来自各文件全文；精确行引用与 Git 身份见 `SOURCE_READ_NOTES.json` 和 `SOURCE_IDENTITIES.json`。本批没有新增“encoder→真实 forward→全局 NDU→参数更新→checkpoint→重新加载”的端到端成功证据。已有研究实验的成败仍以 ROOT 的原始实际结果为准，本报告不替换、不重算，也不把旧 checkpoint 读取说成新训练。

## 3. F31-01：精确领取没有接入既有过期恢复

`hepta-operations/src/exact_claim.rs:16–65` 的 `claim_exact` 获取写事务和锁后时钟，直接读取请求的 scope/operation，要求状态为 Prepared、outbox 为 queued 且符合到期条件。这里没有先调用 `recover_expired_leases_tx`。

同 crate 的 `durable_store.rs:247–355` 中，`claim_next` 先做既有过期恢复再选择行。恢复函数 `1322–1372` 区分了安全未发送的 Prepared 与已经进入 dispatch 的状态：前者可回 queued；后者维持 Indeterminate，不能因此自动重发。这一差异不能由“两个 API 都是 claim”抹平。

实际消费者复核为 B20 已接受 `hepta-agentd/src/operations_host.rs`，原 blob `19e8c07cb625ed2de70d68aff6ecdb2a1f3bf315`。`open` 在初始化时打开并恢复 durable store，正常 `create_automation_task:119–192` 则经 prepare、目标观察、admission 后调用 `claim_exact:144–152`；这条长驻对象调用链没有再次恢复。公开 source_store 允许外部自行调用恢复，所以结论只限此已读默认路径，不能说所有调用者都无法恢复。

现有 `exact_claim_tests.rs:64–110` 在过期重领前显式调用恢复；因此该测试定义没有覆盖“同一打开对象的精确入口自行恢复”这一普通生命周期需求。最小方向是在精确 claim 的同一写事务、同一锁后时钟中复用原恢复函数，再选择原请求的那一行。不能降低 dispatch/UNKNOWN、owner generation、attempt 或 stale fence 条件。

这是恢复接线问题，和 F29 等待依赖消息阻塞其它到期消息不同。没有运行数据库、复现事故或声称发生重复副作用。

## 4. F31-02：来源回执桥接的 typed-contract 边界

`durable_store.rs:1227–1249` 的 `reconcile_destination_receipt` 仅显式检查 outcome 非零，然后根据 receipt 的 scope、operation、outcome 进入来源 observer 终态。该入口未对 source 原 intent 的 destination、payload_digest 作匹配，也未验证 receipt.semantic_digest 与自身完整 identity 的一致性。公开 receipt/identity 字段见 `durable_model.rs:264–297`。

目标端实现不是同样缺失：`destination_dedupe.rs:118–148、261–291` 已核完整身份和 semantic digest。再复核 B27 接受的 `hepta-automation/src/operation_destination.rs` 原 blob `326b8e84307fe3c16ecfd25aa5bb5bf4b3dfe954` 全文，可见正常 create 构造精确 expected intent、逐字段比对；observe 由同样的 destination_identity 接入去重表。真实 Agentd 调用方接收这一路返回的 receipt。

因此这是公共 typed API 的防御性一致性设计缺口，**不是已经证明当前 Automation 生产消费者会错误结算**。现有 `tests/destination_recovery_binding.rs` 的完整 404 行覆盖目标端 receipt 的绑定、重开和冲突，没有直接覆盖来源 bridge 的这组条件。

最小方向是在来源终态事务里装载原 intent、验证 receipt 完整 identity 和 semantic digest，再复用原 observer/fence/幂等终态规则。若需要分拆私有事务 helper，只改调用组织，不分离身份检查与提交，不调整权限或 owner 资格。正常回归应覆盖匹配 receipt、精确幂等重放和另一个正常 destination 的类型不匹配返回；错误前后状态必须保持相同。

## 5. F31-03：Matrix companion 的运行时所有权不能随普通错误返回消失

`hepta-supervisor/src/matrix.rs:466–659` 的 tick 在 472 行先从 slot 取走 MatrixRuntime，至 628 行才在非退出路径放回。中间存在 driver poll/kill/stop、deadline、持久 restart 状态以及 lease 清理等多个可失败的返回点。按 Rust 的正常错误传播语义，这些返回路径没有把原 runtime 放回 slot。

同文件 spawn/adopt 的部分失败分支（183–247、319–389）只提出 kill 请求并返回或删 lease，未取得“已观察退出”结果。这里不能把 kill 调用成功和进程实际终止画等号。它与运行时 owner 失联属于同一清理边界问题，但本批没有启动进程或执行故障复现。

Matrix lease 清理 `lease.rs:231–248` 是 unlink 加目录 sync。相邻 `lease_removal.rs` 则给 agent runtime 保存具体 root 和原 lease 的删除见证，可区别“本次已成功 unlink，尚需 sync”和“文件现在不存在”。Matrix 路径缺少等价的具体见证；这不是允许凭文件不存在推断旧进程已结束的理由。

最小方向为原地借用或所有返回点均恢复的 owner guard；spawn/adopt 后的失败清理保存 pending termination，直到 driver 观察到 terminal。退出后清理应绑定原 Matrix lease 的完整身份，保留 unlink 后重试 sync 的状态，完成后才进入既有 restart 流程。受控 driver 的普通错误回归即可验证 owner 保留，不需要制造真实泄漏或扩大测试权限。

与旧发现的关系必须分清：F18-01 是外层 `with_slot` map 取出后的恢复及 preflight 路径；F26-01 是 Browser transport 的 child/reader 所有权。本项是 MatrixRuntime 消费者，不能声称这些旧修复已经覆盖本路径，也不按三条相似症状重复增加数量。

## 6. 已核清而未追加成新缺陷的事项

`dispatcher.rs:57–75` 的批次领取不是一个整体事务；若后续调用返回错误，较早已领取的 Prepared 项仍有原租约。然而完整读取恢复实现后可知，这些安全未发送项能在过期恢复时回 queued。可记录批次部分成功与等待时间边界，不能称永久丢失、自动重复发送或全部变为 UNKNOWN。

Robrix schema 明确把结构校验和权威语义校验分开；选定进程、跨字段相等、事件连续性等差异有专门声明。生成源码、固定 corpus 和摘要清单不等于真实 UI 已跑过。health 的 registered_agents schema 上限与只验非零 PID 的 Rust validate_health 范围差异，归入已有 F18-03 高基数 roster 容量审计的相关投影，不另记本批新问题。

V14 memory fallback 可以是语义、procedure 或固定 interpreter 的 SourceEvidence，并不必然含模型参数 artifact；V1 的 artifact 条件不能无区别推广，也不能把 fallback 宣称为 ModelPrediction。

两个 fast gate 示例使用固定分数；计时是否含候选 clone、分配计数是否仅 alloc 请求，两者定义不同。它们都没有测训练更新或真实多模态 encoder 的质量、收敛与端到端性能。标准签名/摘要调用仅按现有库接口和格式核对，没有进行密码保护强度、算法弱点或攻击分析。

## 7. 修复和验证交接

本包给出三项最小设计及正常回归矩阵，未写入共享生产候选。ROOT 可在明确兼容前置后独立准备/应用修复和运行原 gate。Rust 项目验证应遵循现有 AGENTS 的 `just test`、`just fmt` 约定；如未来触及依赖则按其 root `just bazel-lock-update` 和锁文件要求处理，不能将直接 cargo test 冒充约定 gate。

精确原件和测试定义是 review input，不是通过回执。当前唯一实际执行是标准库元数据程序：读取字节、计算身份、解析 JSON、核对区间和集合；从未导入或调用被审代码。最终 `METADATA_VALIDATION.json` 及保存的进程返回只支持这些元数据命题。

下一批选择 50 个未读普通源文件、953,728 字节：provider/qualification/evidence 消费者、相应类型、Supervisor Matrix/lease/handoff 的真实测试与恢复实现、路径库和一个 memory 性能示例。仍只固定源读取，来源、执行证据与模型能力分别记录；未读项目不预填覆盖。
