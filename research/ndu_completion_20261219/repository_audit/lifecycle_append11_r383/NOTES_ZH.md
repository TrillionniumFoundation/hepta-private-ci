# 代理生命周期与真实持久化追加：11 件逐源审阅


# multi_agents.rs

完整审阅 1–99 行。该生产模块把五个旧版工具接到 AgentControl，使用 multi_agent_v1 名称空间。UUID 解析失败返回原工具错误，targets 只保证非空和每项可解析；这里没有去重或新增数量阈值。本批不臆造可接受 cap。

collab_tool_call_status 在有 receiver 且状态不是 Errored/NotFound 时返回 Completed，这是工具事件状态，不能被解释为代理任务或费用结算已完成。外置 multi_agents_tests.rs 本批未重新读取或运行；公共 helper/spec 的完整源码沿父包 d633c1241a18845699a006d194572ced2ffe7021 引用，不重复给覆盖信用。


# close_agent.rs

完整审阅 1–164 行。真实路径为解析目标 → 可选 metadata/known_agent → ItemStarted → subscribe_status（已知但冷/缺失代理允许 get_status 退化）→ AgentControl::close_agent → ItemCompleted → 传播保存的 result。关闭结果若失败不会被返回值伪装为成功。

返回值和完成事件中的 status 是关闭前订阅到的状态；因此事件显示 Completed 或返回 prior Running 不能单独证明静止、持久关闭或费用关闭。ItemCompleted 的 awaited 事件在效果之后，取消可丢掉调用方确认；本批不据此重派关闭。

实际控制器 support/agent/control/legacy.rs 已全文补读：live close 的 graph 状态写失败仅 warn，已知 cold close 的同类写失败是 Fatal；shutdown 会等待已取得 thread 的 termination，但整个 handler 没有一个新增总时限。这是既有行为差异而非本批引入的 owner 改动。V1 没有机械复用 V2 ensure_known_agent/root/self 限制；需按其实际管理器权限合同判断，不能仅凭 UUID 入口宣布跨用户越权。


# resume_agent.rs

完整审阅 1–209 行。UUID 解析、metadata 与 spawn-depth 门先建立；仅 get_status==NotFound 时构造恢复配置并调用 resume_agent_from_rollout，否则保留当前加载代理。配置经过共享 live-turn helper，恢复源由 thread_spawn_source 建立，未把 role/custom model 改写成无条件允许。

ItemCompleted 先于保存的恢复错误传播；真正 Ok 后才增加 spawn telemetry。取消可能发生在恢复已生效但事件或计数未完成处，故 telemetry 缺失不代表未恢复。本文件不求解 NDU，不产生任务质量或完整财务账。


# send_input.rs

完整审阅 1–163 行。parse_collab_input 保留真正 UserInput 向量；render_collab_input 只是事件 preview。metadata 存在时确保 V2 代理载入，未知 metadata 并不会在本文件直接拒绝；最终由实际 AgentControl/ThreadManager 路径处理。interrupt=true 的中断发生在 Started 事件与发送正文之前，因此失败/取消可能留下中断前缀，而不是一个原子 interrupt+send 事务。

发送结果经保存后再读取状态和发 Completed，最后 result? 保留原发送错误。成功返回 submission_id 是提交或 steer 的标识，不是任务完成、持久副作用或费用已认领的证明。父包已全文读 control.rs 的真实 start_or_steer_turn 路径；本批不为重复 support 计覆盖。


# spawn.rs

完整审阅 1–263 行。深度、full-context 与 agent_type 约束、模型/推理档、角色配置、service tier，以及最终 runtime permission/sandbox/cwd 继承均来自现有 helper/控制器。full-context 禁止 agent_type override；非 fork 路径可套 role，最后重施运行时覆盖。没有绕过权限或增加阈值。

真实 spawn_agent_with_metadata 返回后才收 snapshot/metadata/status；有效模型优先来自 snapshot，失败时保留请求用于事件。Completed 事件在 result? 之前；实际 spawn 失败仍返回错误，实际成功后的取消可能阻止计数/确认。成功计数是观察而不是容量 lease 或 NDU 费用。这些字段也不等于 raw 媒体编码/自然环境 law。


# wait.rs

完整审阅 1–324 行。V1 与 V2 mailbox 等待不同：它为指定 UUID 建 watch，任一初始终态立即返回，否则 FuturesUnordered 等待首个最终状态，再收当前已 ready 的其他结果。NotFound 归入终态；watch 关闭会查询最新状态，仅最终状态才返回。

正 timeout 被原 MIN/MAX clamp，<=0 拒绝；计时 deadline 在 ItemStarted 与逐个 subscribe_status 之后建立，所以它限制实际等待段，不能称整个工具 wall-clock 上限。没有结果则 timed_out=true；Completed 的工具事件与这类 timeout 不构成“所有代理已完成”。元数据 label 映射可能压合重复 UUID，源码没有声称一次调用等待全部目标。

Handler 保存的 WaitAgentTimeoutOptions 用于 spec；handle_call 使用共享常量。这里没有从尚未读取的调用方推断不一致或自行更改时间阈值。全部原正常 tests 未运行。


# 真实关闭控制器接合（support，新增覆盖信用 0）

固定 85f 的 agent/control/legacy.rs 全文 117 行，原 blob f6bff6cd901b37880df84cc568864b644858dbb2，4786 B / 1b0400ab99c05373d5abac585b5f56ae26a378b50e06344eadee89b6853bd8cd；研究 f53 全文件再次取回，逐字相同。

shutdown_live_agent 在已有 live thread 上先 materialize/flush rollout，再送 Shutdown，等待 thread termination，随后 remove_thread / forget_v2_residency / release_spawned_thread。已有 Shutdown 避免重复 send。flush 错误可在后续清理前返回；本批不将此过程描述为无条件 finally 或统一有界取消。

close_agent 的 live graph 写失败 warn，known cold graph 写失败 Fatal；已知 agent 的 ThreadNotFound/InternalAgentDied 可归一为关闭成功。范围为原合同，不改变 owner 或权限。

## 新静态缺口：父关闭错误可能被子关闭错误覆盖

真实 caller 为 multi_agents/close_agent.rs → AgentControl::close_agent → shutdown_agent_tree。后者第 103 行保存父 shutdown 的 Result，104–113 行继续子代理；若一个子代理返回非 ThreadNotFound/InternalAgentDied 的错误，第 112 行直接 return 该子错误，保存的父错误被丢弃。两个错误都有实际 API 来源，不是新加虚拟 cap；这是源码可达双错保留缺口，未执行故障注入，不声称发生过生产数据丢失。

最小后继应先确认既有 CodexErr typed composite 形式与全部 caller，再保存父 primary 及子 cleanup 来源，保持现有顺序、次数、早停语义及 known-agent 归一规则；真实边界回归应区分父单错、子单错、父子双错。不要因此重派 shutdown、放宽 fence 或改变费用。此包只交完整原文与定位，不含修复/测试执行。

同父包 d633... 的 AgentControl/control.rs、公共 helper、V2 handler/spec 已全文阅读；本包引用这些 immutable 全源，不复制或重复计数。外置大测试、ThreadManager 全部下层及未展示的 flush 实现没有获得本批新全文信用。


# sqlite_metrics.rs

完整 1–40 行。OtelDbTelemetry 实现 DbTelemetry，将固定 originator 追加到标签，counter/duration 均调用 MetricsClient 并有意丢弃其 Result。recorder 建立 Arc sink；originator 经已有 bounded tag 函数限制。这里没有资金/token 预扣、费用拒绝或 durable receipt。

真实调用不是仅有 trait：state_db.rs::sqlite_telemetry_recorder 包装本函数，父包 106587227ce2b127751cecccfc47faab5f396bea 的 core/otel_init.rs 已全文读到初始化安装。失败不影响数据库行为与 trait 合同一致，不据此要求数据库因 exporter 故障中止。


# persistence_metrics.rs

完整 1–422 行，含外置测试模块声明；persistence_metrics_tests.rs 本批未执行/未新增全文信用。measure_and_filter_rollout_items 对每项调用同一持久化策略，CountingWriter 计逻辑 JSON 字节，不先建整个序列化 String；原 items clone/metadata 仍有正常分配，不声称全链有界内存。序列化失败形成 None 和 measurement_error，items 数与 bytes 用饱和加法，转换 i64 也饱和。

RolloutPersistenceTelemetry 固定 thread_id hash modulo 100 的约 1% cohort，且需要 global client。未采样线程、缺 exporter 或导出错误都不提供完整计数。turn_state 在 std Mutex 内只作同步聚合，没有跨 await；重复 TurnStarted 丢弃旧 active 并记录 boundary error，缺 start 的 finish 清 pending 并记录错误，未完成 turn 不会自动产生最终 histogram。

真实 caller 已从搜索定位后按固定 85f 整件读取 live_thread.rs：仅 sampled enabled 时测量，ThreadStore append 返回 Ok 后才 record_batch；空 raw append 直接忽略。payload_bytes 仅定义为 rollout_item_json_v1 编码长度，不是文件换行/元数据/压缩体/IO/CPU/GPU/币种费用，也不是 NDU complete cost ledger。没有把数据库动作改成因 telemetry 丢失而重试。


# state/telemetry.rs

完整 1–207 行，含既有扩展 SQLite code 分类测试源码但未运行。DbTelemetry 的明确合同是实现本地吸收导出失败，数据库行为不依赖上报成功。OnceLock 只接受首次 process sink；显式 override 优先，否则 fallback 全局 sink。重复安装返回 false 并 debug，不替换旧 sink。

init/backfill/fallback 记录低基数 status/phase/db/error，分类沿 anyhow cause chain 检查 sqlx/migrate/serde/io，并将 SQLite 扩展码低 byte 映到固定标签。原错误对象没有因此改写到数据库返回路径。无 metrics sink 时静默不记录，不能把缺记录解释成操作不存在或费用为零。六种 DbKind 和两类 count/duration 信号不是用户 quality/cost 条件联合 law。


# rollout/state_db.rs

完整 1–742 行，包含 init/try_init、startup backfill、可选读初始化、列表与 cursor、路径查询、metadata 修复、rollout 增量应用和 updated_at 操作。init 将错误 warning+None，try_init 保留 Result；backfill gate 失败会主动 runtime.close 后返回原错。30s 上限在单轮 get/backfill await 后检查，不能误称强制中断全部底层 IO 的硬时限。

可选 get_state_db 要求已存在 DB 且 backfill complete；try_exists/打开/状态失败按原 fallback 分类，返回 None。列表检查 SQLite 配置身份，normalize cwd，保留 cursor 排序；非 relation 路径过滤已无文件的 stale rows 并按 next_anchor 继续，不凭任意 cap 截掉数据。底层分页单调性/快照合同本批没有新证明。

reconcile/read_repair 不允许一次文件系统扫描覆盖 SQLite 已选的不同 rollout 路径，保留 revert/多 immutable rollout 的选择权；既有 metadata 的 git/title/memory 模式按原分支处理。若底层写失败，多处 warn 后返回 unit，性质为可选/修复性投影，不得视为 durable 全局效用或费用账的成功。真实 SQLite sink 接合在 235–241 行，与 core 初始化父包相接。外置 state_db_tests.rs 未运行。


# thread-store/live_thread.rs

完整 1–417 行。create/resume 经 ThreadStore 实际 API，metadata_sync 用共享 Mutex；真实 raw rollout 输入进入 append_items，policy-filtered 列表用于 metadata 观察。persist_appended_items 在后端 append Ok 后才记 sampled metrics，append 是原始 items 的复制，而过滤也由后端 store 合同处理；本包不把返回 Ok 升成 fsync。persist/flush/shutdown 是分开的后续生命周期接口。

create_with_inherited_model_context 在 session metadata 中先设继承序号边界再写 prefix，append 失败尝试 discard，原 append error 优先；resume 载入 history 失败同样保留原错并告警 cleanup。shutdown 即使 metadata flush 失败也继续后端 shutdown，双错以 Internal 文本同时表达（typed 对象未保持）；这区别于 legacy shutdown_tree 的静默覆盖，不能机械称同一种修复已完成。

LiveThreadInitGuard Drop 仅在 try_current 成功时 spawn 异步 discard；无 runtime/运行时停机没有同步完成保证。显式 discard 先 take 后 await，取消边界需结合真实初始化 caller，不能将该 guard 声称为所有路径已静止的硬保证。metadata 的 observe→后端 update→mark 分锁 await，是否防并发 stale patch 由 ThreadMetadataSync 完整实现决定，本批不凭命名猜 race。该实现是下批具体阅读目标。


# 支持来源的严格范围

1. core/otel_init.rs 与 otel provider 完整原文已在 immutable packet 106587227ce2b127751cecccfc47faab5f396bea；其中实际调用 sqlite_telemetry_recorder 并 install_process_db_telemetry，与本包 state_db/sqlite_metrics 接通，重复信用0。
2. recorder.rs 固定85 blob4a1abf2c48263cb569cdbb1a2d766e89b94ba1a8，71685B/a4bb7a93963f5de7a33a1c697e99dc0c071fd03194b8945958d2fa498e3dbf51，共2121行。只读1–120及全文符号检索，符号无命中不能当全文语义审阅。完整源保存在support；本批credit0。研究f53对应204319e883e69e166ae91cd9231e016845de74ab/71731B不同，未继承。
3. Git search只用于路径发现，其返回ref997da6981c92f05d3a1fbac476046ab7a1dda0d6不是审计snapshot；live_thread最终来源由原remaining中2f043800f252f1d32e1b22c4496fe42cec78f2be/14647B核验。全部417行另读，当前研究f53源全文相等。
4. LiveThread metadata 同步竞态、ThreadStore后端 durable 合同、底层DB分页一致性不由这些部分源单独闭合；不输出无依据的P0/P1或新增cap。外置测试仅按源码引用记录，不称已读/已跑。

