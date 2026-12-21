# F49-01 独立静态审阅：首次提交清理责任

## 结论和范围

独立阅源未发现需要阻止候选进入原生门禁的新增功能问题。NewThread 交付后、首次提交尚未成功时由私有 owner 持有清理责任；Err、NotSubmitted 和这一等待窗口的取消均保持 armed。成功分支同步 disarm 后返回 AgentRun，中间无 await。清理先等精确 child 正常终止，再按 Arc 身份移除；失败或超时不主动移除未经终止验证的登记。

本文绑定 P 的 DELIVERY 972a720e8ae4b5a2dc378383fa4f731642309a34。T 不是修复作者；未改五目标、运行 Rust/H/项目测试或修改 ref。ROOT 已派发实际门禁，本文不预填终态或测试通过。五秒是合作式期限，成功 AgentRun 再次丢弃不在补丁范围；错误回归只覆盖真实关闭 child 的私有提交阶段。

## 1. 所有权边界

原 lib bcd8fbb69ec5126ead8e663e95b9f2ce66e97da8 全 100 行：spawn_subagent 返回后直接 await start_turn_if_idle，失败不返回 AgentRun。manager 已持强 Arc，局部变量析构不会关闭 child。

ThreadManager 4991575aa14fce78eebb5eb5623e555ceac994da 的 2722–2750 插入 registry；2385–2428 的独立 startup owner 等 delivery acknowledgement。未确认走原 unclaimed cleanup，确认走 claim_published_thread（1950–1963）。新 owner 不重放交付前清理。1228–1261 是历史 fork 路线，不可仅凭 spawn_subagent 名字假定 agent-subtree 图边。

新 lib a164670f165994a97206a3d8dfb10ccb1027ea8b 全 174 行保持原 prompt、trace、配置和错误分类。取得 NewThread 后，同一连续 poll 进入私有 helper；首次提交 await 前已捕获 manager、ID、精确 child Arc、Tokio Handle。

| 分支 | 责任 |
| --- | --- |
| 未交付 NewThread | 原 ThreadManager startup owner。 |
| 已交付、首次提交 Pending | 新 owner armed。 |
| Err / NotSubmitted | 原错误返回，Drop 安排清理。 |
| Started | 同步 disarm，再返回 AgentRun；无后续 await。 |
| Pending caller 取消 | Drop 一次安排独立 cleanup task。 |
| AgentRun 已返回后的等待/丢弃 | 本补丁不保证回收。 |

普通异步取消发生在悬挂边界；因此 owner 位于取得 NewThread 后首次可悬挂操作之前。此结论不扩大到 panic-abort、runtime teardown 或成功输出后续无人保存。

## 2. Drop、终态与五秒期限

Drop 只有一个 spawn 位置（lib 148），没有自动重试。cleanup 先 shutdown_and_wait，Ok 后才 remove_thread_if_matches；五秒包住二者，包括 registry 锁等待。

CodexThread 017d71c84dc6d880864811b46eb7e095f11563e7 的 280–286 委托 IO shutdown。session/mod.rs 5bdd0b54c0ac7c1ca98edbfaf901630df7528545 的 928–936 提交 Shutdown；已停的 InternalAgentDied 被接受，但仍等待 session_loop_termination 后才 Ok。这不是仅发送取消就认定终止。

manager 1479–1498 在 write guard 内 Arc::ptr_eq 才移除：旧 child 不能删除替换实例，无 parent/all-manager 清理。超时或错误时不主动移除未经终止验证的登记；终态已完成但移除锁未及时取得时，可以留下已停登记。补丁没有删除持久历史，不应描述成回滚所有已有效果。

独立读取锁定 Tokio 1.53.3 官方 raw 源码（https://raw.githubusercontent.com/tokio-rs/tokio/tokio-1.53.3/ 下对应路径）。以下 pin 为完整内容的 Git blob 计算值；未在私有仓库另建这些外部源对象：
- runtime/task/join.rs，完整字节 pin dc680353e9bc7429a108e99bc0a398c201ef86a1，已读 1–45、176–198、326–367。JoinHandle Drop 分离 task，不是 abort；所以丢弃新清理 JoinHandle 不使它被原 caller 取消。
- time/timeout.rs，pin 48862cea2fe7767488a037c9655175f159eff4cd，已读 1–108、186–249。inner future 先 poll，再检查 timer；不让出执行可超过期限。timer 在 cleanup task 被实际 poll 时建立，不能把排队时间或 runtime 停止保证算进五秒。

因此结论需要存活且启用 timer 的 Tokio runtime 继续被调度。shutdown Err/timeout、runtime 退出及同步阻塞未获终态保证；告警只能说明该清理分支的结果。原 session loop 接收后的 Shutdown 不因外层 waiter 被丢弃而撤回；本候选仍不证明所有 runtime 内部资源在异常 teardown 中完成回收。

## 3. 回归的真实作用范围

两新测试源已全文读：unit 673bf94498717a3a25a15fda1d964212d734a2d5（71 行）、integration 8f033a9910c4c2e6ceea1793b8d24fa5c36b6bcb（260 行）。

1. private Err：正常 manager fork 后先正常关闭 child，再调用同一私有生产 helper，要求 InternalAgentDied。之后只观察登记消失、parent Arc 保留，没有在观察阶段调用 shutdown/remove 帮实现收尾。这不是 public start 从 fork 到 Err 的完整测试。
2. public 取消：用真实 on_turn_start/Notify 暂停首次 reply；确认 callback 后取消 start caller，等待取消完成，再释放 callback。之后只 wait_until_terminated/get_thread 观察，不发 child shutdown/remove。
3. public 成功：同一 child 完成两个受控 SSE 回合，核真实提示与同一 registry Arc。每轮 TurnComplete 后还等待已有 pending_normal_turn_finish_completion，未把事件到达当作所有收尾已结束。

取消窗口由源码支持：turn_input 215af4dd…702–732 等 start_task 结果；tasks/mod.rs 49522d88…2218–2236/2480–2485 等生命周期回调；lifecycle a98b89b7…11–30 await on_turn_start。ExtensionFuture 与 trait 方法真实签名在 c2c41b7812a8b20464ebacac1797d851633c9837 的 94、215–244；测试没有改 gate 或伪造返回 Err。

TestCodexBuilder 3b5bc28daafb58cfd3dbc16953babecec01d97c7 的 733–748 用 SessionSource::Exec，并传入真实 extensions。隔离 fixture 先证 manager 只有 parent，再取列表差集恰一 child、核 forked_from 和 Arc。它不依赖错误的 agent-subtree 图假设。

这些测试尚未由本审阅执行。NotSubmitted 分支、runtime teardown、五秒超时及替换实例的全部安排没有被这三条用例穷举；对应源码条件与测试范围必须分开。

## 4. 构建与原门

五目标均正常完整 Git 读回。Cargo.lock 全字节取得，但语义检查仅针对 codex-agent-extension 条目及精确差分：加入两个既有依赖名 codex-extension-api、tracing，其他内容通过单块替换后全字节相等核实保留；没有把整份锁文件算逐行语义审计。

Cargo 53fdefa54e4e15d14c69e6ef6ab9f5b57db8ba6e 启用 lib test，doctest 仍 false。production Tokio rt/time、tracing 及 dev extension-api、Tokio sync/time 对应实际使用。unit 以 sibling 文件和显式 path 接入。BUILD 21793fc95778e085127231f5bdb945cf61fb46d5 原字不变；defs.bzl 2192bc6d…相关 src glob、unit、tests/*.rs 接线已读。无新增公共测试 API 或 process environment 修改。

原 agent_service 9b36d4a69bd1542e3056670c84d5de5311a6d9f9 全 70 行保留。静态菜单为旧一项加新三项；实际 discovery 和四项执行仍由 ROOT 原门确认。

根 AGENTS faa57cc0…相关规则、根 justfile a215a76c…recipes、nextest b4d157a1…原配置已读。依赖改变仍须真实 just bazel-lock-update 生成并接收 MODULE.bazel.lock；静态 Cargo.lock 不代替此门。原 just fmt、scoped fix/clippy、just test -p codex-agent-extension --test-threads=2 保持。nextest 30s×2、retry1、既有 skip 不改。GATE 的资源建议不是本审阅已运行事实。

## 5. 实际消费及未覆盖项

start_detached_review（9fd203f3d16b03e5c7edafbdb45b63dc741badc5，1387–1470）真实调用 AgentRunner::start。原 paginated-history 拒绝与 RPC 错误映射保持。AgentRun 交付后还会读取 summary、通知和建立 listener，这些后置 await 不受新 owner 保护，不能扩大为 app-server 全链取消保证。

成功后 caller 丢弃 AgentRun、runtime 退出、cleanup 超时/失败、其他 actor 控制同一线程等，不变成必然关闭结论。same-ID Arc guard 源码正确性不等于测试穷举替换安排。未完成不可写成成功，原错误/未知与门禁记录保持。

## 6. 元数据与交付状态

实际完成 614 项纯文本/身份断言：五目标完整补丁正反还原、上下文/删除行、hunk 计数、Cargo.lock 单块差异及关键接线。它们不是 Rust 测试。完整阅读与 bounded contexts 单列 READSET；大文件 fetch 不自动取得全文语义信用。

候选、原作者 DEL 均未修改。ROOT 已告知 1a29883f415-d253-3671 已派发应用/锁门/格式化/Clippy；本审阅尚未接收完整终态、实际 MODULE.bazel.lock 或格式化后像。结论是静态无新增阻断、待原门实际验收，未宣称构建或四项测试通过。
