# Native intelligence 来源侧车：独立候选001

状态：**SOURCE_ONLY；生产路径未应用，ref 未移动；0 build、0 native test、0 Bazel、0 模型执行。** 基线固定为 `2448f2b538120938a0441955357dc4666dc6ae40`。本候选不改 Memory004、其六阶段、positive002 或任何旧运行证据。

## 1. 实际实现范围

本片将一份私有、只读来源关联接入原 native owner 的实际路径。既有 `NativeObservedTurnV1` 新增私有 `Option<NativeObservedIntelligenceSourceV1>`，只有只读 getter。新类型没有公开构造器、反序列化入口或 setter；其 authority 始终是 DENY_ALL。获得字符串或重新计算摘要不能制造该进程内对象。

来源 payload 保留原 `NativeRequest`、原 durable dispatch 的完整字段和 revision、原 intelligence binding 的 run_id/expected_revision/context/envelope，以及实际 `run_mark_dispatched` 返回的完整 `AgentRunReceipt`。这里的 revision 是实际 dispatch revision，不冒称另行读取了最初 Reserve 行的 append revision。ACK 的 generation 是 Fleet 生命周期版本，NativeRequest.worker_generation 是进程版本；不把两者强制相等。

最后以原 observed-turn V1 摘要、实际 settle revision 和上述来源 payload 摘要构造独立 source 摘要。**原 observed-turn V1 摘要表达式逐字保持**，request/terminal/output 三份序列化字节的格式也未改。新来源 payload 另计入原 capture 的 payload 容量，且自身最多8192字节；原容量定义仍不是 RSS 或外部 Arc 克隆的上界。

## 2. 原路径与构造点

1. 原 `run_bound` 构造并 reserve NativeRequest，原 `run_once` 从这一持有者读取 source_admission_digest。原 v2 请求摘要绑定 prompt、context_query、socket、timeout 和 intelligence binding；本片没有另造一套这些字段的摘要来源。
2. 原 `dispatch_native_with_pre_effect_abort` 返回的实际持久 dispatch record 被保留。原 `verify_persisted_dispatch_binding`、最终使用权限、健康状态和授权检查均保留。
3. 原真实 `run_mark_dispatched` RPC 返回之后，仍须先通过既有非幂等 ACK 检查。其错误/未知分支仍先执行原 abort/shutdown 并返回；构造点位于该分支之后。可选 capture owner 存在时，私有构造器才核对实际 record、binding、原 handoff fence 和 ACK。原 ACK 门的源码块逐字未变。
4. 可选来源元数据拒绝或超过8192字节时只留下 None，不替代 ACK，不改变原物理执行的权限。None 不区分普通运行、未获得来源或元数据拒绝，不能当成某种成功证明。
5. 原 terminal event 必须来自本次实际连接；原 intelligence terminal 提交失败会设置 stop_reason，因此不会满足原 output.succeeded()。原 fresh-success 分支才把 PendingNativeTurn 交回。
6. 原 `settle_native` 成功之后，capture.publish 改为从**同一个** `DurableInferenceControl` 只读取得当前记录，而不是接受调用者提供的 NativeRunOutput。未有 observation 或未 Released/未成功时不发布。
7. 来源 finish 比较完整冻结 NativeRequest 与 dispatch、原 turn、实际 native revision、owner/process generation/model、App Server request/source/payload digest 关联。错配时不插入观察记录；通过后才将来源附着到原 opaque turn。

精确后像锚点在 MANIFEST.json：native_app_server.rs 759、1093；native_run_control.rs 184；native_turn_capture.rs 202、290；native_turn_source.rs 78、137。完整原件与后像 blob 均在 manifest，可独立按固定版本核对。原文件 `native_app_server.rs` 已超过800行；本片只加实际 owner 边界的18行并替换一行，独立逻辑放入184行的新模块。

## 3. 锁、失败与重放

不增加新锁、新账本、新状态文件或异步任务。原独占 mutable control 完成 settle 后，再借用同对象的只读 record，并在原 capture Mutex 中序列化/校验/插入；该段无 await。RPC、metadata 冻结与物理执行不持有 capture Mutex。外部不能经侧车改变 durable record。

已取消、非成功、未结算、结算错误、连接/终端相关性错误都不能产生带有可用来源的新 turn。错误 ACK 与未知 ACK 原分支在 Pending 构造点之前返回。原 reopen/reconcile 分支逐字保持：它不会重新创建 Pending，因此 journal JSON、旧 terminal 或丢失 ACK 的重放不能升级为本次新来源。

metadata 超限会使侧车缺席；整个 capture 超限仍沿原 capacity_refusals 逻辑拒绝捕获。finish 阶段的关联错误在插入前返回错误；它可能表现为已完成 durable settle 后的 capture 错误，**不回滚既有物理作用或已持久化观察**。不能把这个错误表述成外部调用未发生。

## 4. 已编写但未执行的控制

新增4个测试方法，原2个 capture 方法改为通过实际 DurableInferenceControl 的 reserve→dispatch→started→settle 建立记录，保留原断言。

| 方法 | 计划验证 |
|---|---|
| settled_source_preserves_actual_records_and_legacy_turn_bytes | 完整 JSON 对照原 NativeRequest/dispatch/ACK；Fleet generation 9 与 worker generation 1 的区分；原 turn 摘要和三份字节相同；来源字节加入容量 |
| mismatched_or_nonfresh_ack_cannot_construct_source | 11个子条件：幂等、错误 phase/run/generation/revision/context/envelope、terminal/cancellation、过大来源 |
| unsettled_and_rejected_settlement_never_publish_source | 未 settle，以及真实 core 因错误 turn 拒绝 settle 后，均无已发布 turn |
| a_foreign_frozen_request_or_dispatch_cannot_join_the_settled_owner | 私有负控中外来 principal/model/dispatch 与实际已结算 owner 不相容，拒绝插入 |

以上是**源码控制设计，4方法/0运行**，不是4项通过。测试 ACK 与 transport event 使用现有测试类型构造合法合成 fixture，不是实际 Fleet/AuthBus 签发或真实用户数据。ACK RPC 失败路径目前只有原错误分支与构造位置的静态证明；没有新增真实服务故障注入或已执行 RPC 资格。普通无 ACK 的合法 capture 仍可有原 turn，但其 intelligence_source 必为 None。

## 5. 分阶段补丁及来源完整性

完整候选6路径，共470行增删；另提供可顺序应用的两个真实补丁：

- A：5路径、318行增删；来源类型、原 owner hooks、原两测试的 durable fixture 迁移。
- B：2路径、152行增删；注册并加入4个新方法。

A+B 的后像逐字等于完整候选。完成的是 JavaScript 中的严格、无 fuzz hunk 重放和 Git blob 全字节回读；没有执行 git apply、Rust parser、编译、测试或 fmt。原4个修改文件的 preimage、两个新路径在固定 src tree 中不存在的证明一并交付。

没有 Cargo 依赖变更。原 worker→agentd 依赖方向保持，没有 agentd→worker 新 normal 依赖。新文件均为同 crate 的正常 Rust module；固定 BUILD/defs.bzl 已静读，原 src/**/*.rs glob 包含它们。本片不增加 include!、compile_data 或锁文件内容，也不宣称完成 Bazel 生成。以后进入资格须按原 AGENTS 运行受影响项目完整 `just test -p codex-hepta-infer-worker-host`，随后 scoped `just fix` 与 `just fmt`；任何快失败小组不能代替完整项目门。

## 6. 尚未闭合的下一接口

本片提供的是**真实 native owner 生产调用点上的候选接线**，默认 CLI 没有因此启用 capture。外部 host 可在以后通过已有 observation owner 的 get/take 和新增只读 getter 取得该进程内值，但本片未实现后继 host provider、真实授权 RunStart 的接纳或实际 scoring consumer。

原 ObjectiveInputRecord、原 RunStart 完整授权记录和终端 ACK 的完整 receipt 不在侧车新增 payload 中；当前 worker 接口不能凭空补齐它们。后继 host 必须用原 owner 可核验记录关联这个历史 run_id，重新验证新 RunStart 与当前权限，并把**历史**观察作为后继任务输入。不能把本次完整结果塞回本次动作前输入。这里的摘要不代替原 owner/verifier，不授予训练、模型选择、效用或外部作用权限。

原三个 RunStart model 字段未改释义，评分单位与现有 ScoringCommitment 未改。下一片仍需解决真实输入 owner 到 effective scoring request 的传递，并消除 State 预先克隆旧 request 后继续提交旧评分对象的断点。此片没有数值前向、训练、参数采用、任务收益或生产上线声明。
