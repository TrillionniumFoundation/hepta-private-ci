# B49：memory / goal / app-server 实际消费者全文审阅

## 结论与范围

固定提交 `9b849ab60cb26677831b3fcac409317093e9585e` 的本批 50 个文件、848,431 字节、22,617 行已经完整可见阅读。新增两项普通功能正确性缺口：**F49-01 首轮启动失败后的代理线程清理责任**，以及 **F49-02 goal 终态操作的目标版本一致性**。两项均有实际生产消费者与现存普通 fixture 支撑，但本批没有运行项目、复现故障、修改生产代码或执行测试；设计不是已部署修复。

对用户的主目标，本批确认了实际存在的多媒体消息消费、goal 调度和本地 Hepta 记录链。与此同时，H7 writer 明确保存 observation-only / not-applicable 记录，goal 的 token/time 预算属于会话控制；这些事实不能作为“原始多模态 encoder → 数值初值 → 递归 NDU → 联合输出 → Hepta cell 权重更新与冷恢复”已经产品接通的证据。Python 研究树原有每叶四输出、joint mean/min 和最多两次 refinement 的事实保持，不把本批控制面边界误写成研究模型没有联合输出。

正式 ROOT 覆盖仍是 **B36：固定树 1793 路径 / DD25 快照 1795 路径**。本批把作者待验收集合从 2393 增到 **2443**；DD25 候选通过原四文件差异合同形成 2443。不是 ROOT 正式接收，不自动迁移到当前 main `7e6060e2290d126527565933ba74a50836990ed0`。固定全树 12,636 个文件仍有 10,193 个未取得该候选集合的全文信用，不能宣称全仓完成。

## 阅读证据

| 项目 | 精确结果 |
|---|---:|
| 固定 scope | `1aabca2d4f4cce3f09103c2f0a48f233d9efafaa` |
| 完整文件 | 50 |
| 原始 display 计划 | 137 段 |
| 总 display 尝试 | 141 |
| 完整接受 display | 137 |
| 截断 display | 4，全部零信用 |
| 原拒绝 → 新完整替代 | r020→r138；r021→r139；r101→r140；r102→r141 |
| 外部上下文原件 | 6 个，fetch 不计全文信用 |
| 上下文 display | 26 次；23 完整、3 拒绝并补读 |
| 上下文新增覆盖路径 | 0 |
| 本批普通实现 / 测试分类 | 42 / 8 |

拒绝段保留原原因和原身份；替代段是后来真实完整显示，不伪造原回执。六个原始测试标签仅在最终 notes 中归一为现存普通测试类别，原快照原字保留。25 条继承分类仍待最初 classifier 合同核对，不能把精确路径并集混同精确分类余量。新增 ext/hepta-memory 文件也不会被误算进既定 `codex-rs/hepta-` 前缀统计。

`SOURCE_READ_NOTES.json` 包含所有50件的语义、完整段和限制；`COMPLETE_READ_LEDGER.json`、`RANGE_PLAN.final.json`、拒绝历史与原 Git blob 可独立重建每件字节和连续行区间。上下文模型 `state/src/model/thread_goal.rs` 只有完整获取身份，没有新增显示信用。所有文档当前仅 normal Git create/full-fetch 保全，`local_exact:false`，不声称已落本地 Library 或已附着分支。

## F49-01：AgentRunner 首轮提交错误后的清理责任

[AgentRunner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/agent/src/lib.rs)，blob `bcd8fbb69ec5126ead8e663e95b9f2ce66e97da8`，65–91 行：先取得 `spawn_subagent` 返回的 `NewThread`，再 await `start_turn_if_idle`。该步骤的错误或 NotSubmitted 直接变成 Err；只有成功才返回带 thread_id、turn_id 和线程 Arc 的 AgentRun。

这不是仅凭局部 Arc 推测进程生命期。固定 [ThreadManager](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/thread_manager.rs)，blob `4991575aa14fce78eebb5eb5623e555ceac994da`，2722–2750 行把强 Arc 放入 manager 注册表；2385–2428 与1950–1973行的 delivery acknowledgement 结束的是交付前未领取 startup 清理责任。已成功收到 NewThread 后的首轮提交窗口不再受那个交付前 owner 覆盖。1479–1498行已有按精确实例移除的接口。

真实消费者是 [app-server detached review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/turn_processor.rs)，blob `9fd203f3d16b03e5c7edafbdb45b63dc741badc5`，1387–1424行：runner 的 Err 在调用者拿到新线程身份之前返回；成功分支1444–1471行才建立 watcher/listener。因此普通错误分支需要明确由谁回收新线程。全进程 shutdown 仍可能清理它，不能称永久泄漏，更不能归因于任何历史实验失败。

最小方向是让初始化责任覆盖“fork 已成功 → 首轮受理 → AgentRun 已交付”。明确未受理时保留原错误，经正常 shutdown_and_wait 结果与精确实例匹配处理清理；等待被取消时保留可观察的责任转交，不能靠丢 Arc 或删除不明运行态来宣称终止。成功只转交一次，持久历史、替代实例、owner/fence 与未知状态边界不改。

现有 [agent_service fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/agent/tests/agent_service.rs)，blob `9b36d4a69bd1542e3056670c84d5de5311a6d9f9`，11–70行只有正常 fork/prompt/turn；其 [Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/agent/Cargo.toml) 明确 lib test=false。因此后继回归应落到实际 integration test target 或已有合法测试 adapter，不能新增不可执行的 inline test 后称覆盖完成。本批只提出正常成功、正常未受理及初始化等待取消的责任回归，未执行。

## F49-02：goal tool 终态操作的目标版本不一致窗口

[goal tool](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/goal/src/tool.rs)，blob `f15a5e90fbb4c870a30a5087f0cf354436aa58f3`，228–298行实现 Complete/Blocked：先 account_active_goal_progress，再读取 metrics，再以 `expected_goal_id: None` 更新当前 thread goal，最后清理当前 turn goal。310–395行的内部记账本身绑定 expected_goal_id 并持 accounting permit；那个作用域返回后不再保护后续终态更新。

[GoalService API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/goal/src/api.rs)，blob `149c95d0a1b1ddeaeea6fd6f735c441a71682da5`，176–238和288–328行的合法 set/clear 使用 goal-state permit。[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/goal/src/runtime.rs)，blob `4f6547aca71ae4ad63cc7f1b5578f02bbb0c2971`，136–245行说明 goal-state 与 accounting 是不同责任；clear/set 的 effect 改变记账上下文，不隐式结束整个模型 turn。253–264行其他终态路径已明确需要持 goal-state 责任直到 accounting/status 完成。tool 的构造却只拿 accounting state；见 [extension](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/goal/src/extension.rs) 411–455行。

固定 [持久化 goals](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/state/src/runtime/goals.rs)，blob `59415536d35eba2b303c20ad5358df7633cfe7b3`，271–419行已有 expected_goal_id 条件。None 正是无版本限制。156–270行的 clear 后新建可产生新 ID；普通修改已有 objective 不必产生新 ID，报告不把两者混为一谈。[thread_goal_processor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/thread_goal_processor.rs) 的合法 live set/clear 消费者确实存在。

静态结论是：这些 await 之间没有同一目标版本/共享修改窗口，因此终态写入、前面的进度与后面的运行态清理不构成被源码保证的同一操作。没有运行并发复现，也不推定发生频率。

最小方向是从操作开始独立确定目标 ID，使用与 GoalService 相同的 goal-state 责任，保持既有 goal-state→accounting 锁顺序，使 metrics、usage/status、返回行、事件与运行态清理绑定同一版本。零 usage 时 snapshot 可能为 None，不能借此省去 ID。影响0行应返回正常可恢复未应用结果。现持久层 UPDATE 后另行 get，也要保证返回对象仍是相同版本；可采用事务/RETURNING 或明确覆盖所有合法写入的共享窗口，不能只补 expected_goal_id 后忽略返回行。

已有 goals 845–910行普通 typed fixture `update_thread_goal_ignores_replaced_goal_version` 可提供回归基础。后继需覆盖原目标 Complete/Blocked、零 usage、正常 clear/new 后旧目标未应用、同版本事件/metrics 和 budget-limited 优先级；本批没有改变同步、测试或数据库。

## 本批实际产品消费链

### 实时多媒体事件与消息是存在的

[bespoke_event_handling](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/bespoke_event_handling.rs)，blob `e15d859cce6288c5c27986d65e37bf20364b299c`，431–588行真实消费 Core realtime 的 SDP、audio delta、输入 speech/transcript、助手 transcript、item/handoff/error/closed。[dynamic_tools](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/dynamic_tools.rs)，blob `0069b6d3e4d3830fa7e4925f5a6cea9fef6155c2`，将 typed text/image/audio 客户响应转换为 Core op；[queue processor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/thread_queue_processor.rs)，blob `3e573d2ebb7949383fb086ead4d7a7c5a0ea0d95`，把合法 typed media input 排入 Core turn。这些是生产消费者，不能写成系统只有文本。

不过它们处理已有 Core 模型事件/调用结果；没有在所读模块中绑定本研究预编码 bank、827123 参数 checkpoint、递归 NDU 或联合 portfolio 梯度。这是具体连接未见证据，不能扩大为全仓不存在媒体模型。

### B48 collab 展示疑问已按消费者闭合

完整4149行 bespoke 源与测试已读。893–919行把旧 collab/raw begin-end 标记从 V2 通道排除；1010–1065行由 canonical items 驱动 V2；1336–1380行的关闭/中断 watcher 清理先核 ThreadManager 中线程已不存在；1501–1554行保留 Completed/Failed/Interrupted 区分。B48 对旧 collab previous_status 的未决疑问由此解释为展示路径边界，**本批不新增缺陷、不修改它**。旧有限观察留在历史报告中，后继结论另记于此。

### H5–H16 与 H7 writer 是明确受限的本地链

[local_turn_writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_turn_writer.rs)，blob `ee0fe1ce0eac5f48cf14c23e5358a7672ac0b3b6`，是 opt-in 的本地 SQLite lease/outbox/H7 桥：fresh NewTurn、明确 host 安装、恢复检查、持久终态与未知状态边界均存在。TTL 不把未知结果变成成功。

它在699–751和828–849行保存 `qualification:model-receipt:not-applicable:v1`、reward_bps=0、observation_only=true，propensity/support 也是 not_applicable。记录有真实字节和生命周期含义，但不是实际输出质量、动作 propensity、数值 θ 或 NDU 梯度的训练证据。将它连接训练消费者前需要新的 typed 数值合同和真实来源，不能改几个字段便宣称样本有效。

[advisory_observation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/advisory_observation.rs) 的 host 提供 H5/H6 与 digest-only turn slot，[local_rehydration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_rehydration.rs)、[local_replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_replay.rs)、[local_runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_runtime.rs)、[local_witness](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_witness.rs) 对只读计划、当前 owner/fence/turn/revision 和明确主机消费作约束。它们没有成为自动加载数值 checkpoint 的证据；也不能为了模型接线放松这些边界。[local_lifecycle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_lifecycle.rs) 的250ms本地I/O与 rollback/abort/error 区分，不能改写成外部运算终态或云任务自动重试。

### goal、history 和 resume 的语义边界

goal/accounting 使用非缓存 input+output tokens、整秒时间和明确预算；idle continuation 绑定当前 loaded thread/runtime 身份，steering 把目标安全地组织成模型 context。它们是文本目标调度及记账，没有递归效用、协方差、张量 portfolio 优化器。

thread lifecycle 的30分钟 idle 与无 subscriber 检查、10秒 shutdown 观察、Complete 且 Arc identity 匹配后移除，构成资源归属合同；超时保持 loaded。outgoing_message 的请求/线程路由、顺序、取消和写完成只是消息协议；成功写响应不证明模型或科学作业结束。persisted_resume_settings 与 goal/history resume 还原 settings、会话历史和 accounting，不能替代数值 weights 冷加载。

history-notes backend/tools 保留原 feature/provider/auth 门、host context 和35秒请求，返回 opaque encrypted content；本批只核普通接口，不研究或绕过加密。code-mode host 的 Local 默认与 ws/wss/grpc 配置属于执行器路由，没有因此得到 HIA compiler 或完整 NDU 张量/adjoint 能力。

## 后续工作与执行边界

下一批已固定 `NEXT_SCOPE_PLAN.json`，50条、763,771字节，Git `2e17159356a843be7047369bd19f12b60676b4da`。重点是 codex_thread / delegate / compact、goal integration fixtures、queue 与 memories 实际消费者、成本/反馈/usage replay。该 scope 的 fetch 或列表不产生阅读信用。

F49 两项最小功能设计与正常回归需求单列在 `FUNCTIONAL_FOLLOWUPS_ZH.md`；没有创建生产 postimage。真正编译/测试将由 ROOT 在适用 AGENTS、原 just 门和完整二进制依赖下统一执行，不跳过测试，不调宽 deadline/retry，不修改权限、owner/fence 或 UNKNOWN。

本批唯一拟执行的程序是冻结的纯 metadata JS：把项目源码当文本，核固定 tree/pins、完整段、继承精确集合和分类边界。它不替代 ROOT 独立接收、不执行 Rust/Python 项目、不证明功能修复通过。另据 ROOT 消息，V8 依赖闭包六次 build/七个 native artifacts 已正常；core+app-server 原 suite `1a29828805a-d253-32df` 最后仍在运行。本代理未接收其全部实际日志，也不预填通过。
