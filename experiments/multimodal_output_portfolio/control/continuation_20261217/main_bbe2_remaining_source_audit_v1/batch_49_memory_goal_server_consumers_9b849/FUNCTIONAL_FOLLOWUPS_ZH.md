# B49 最小普通功能修复设计与正常回归需求

状态：两项 source-confirmed gap；**没有生产 postimage、没有项目执行、没有故障复现或测试通过声明**。依据固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`；完整身份和证据见 FINDINGS.json 与 REPORT_ZH.md。ROOT 统一决定实施与原门执行。

## F49-01：代理初始化责任覆盖首轮受理

目标是保留 AgentRunner 当前正常 fork/prompt/turn API，同时使创建已交付而首次提交未完成成功的分支有明确清理 owner。

1. 在 spawn_subagent 已返回、Core startup delivery 已确认后，建立单一初始化责任；直到 AgentRun 成功交付才解除。不能依赖丢弃局部 Arc，因 manager 持强引用。
2. 正常明确未受理或显式错误保留原错误。清理使用已有 shutdown_and_wait 与按同实例移除；超时/不明终态只报告观察结果并保留责任，不能直接移除未知运行线程或替代实例。
3. 初始化 future 被取消时，责任须转交给可观察的 live-runtime owner。不要把 abort 请求等同终态，也不承诺 runtime 已退出后的绝对完成。
4. 成功交付不清理，显式失败与取消路径不能重复拥有 cleanup；不删除原持久历史。

实际源：ext/agent/src/lib.rs `bcd8fbb69ec5126ead8e663e95b9f2ce66e97da8`65–91；core/thread_manager `4991575aa14fce78eebb5eb5623e555ceac994da`1479–1498、1950–1973、2385–2428、2722–2750；app-server/turn_processor `9fd203f3d16b03e5c7edafbdb45b63dc741badc5`1387–1471。

现有 ext/agent/tests/agent_service.rs `9b36d4a69bd1542e3056670c84d5de5311a6d9f9` 是合法成功 fixture；Cargo `6c3f10a43319a122e2da129e31ba34aa4f1df49a` 把 lib test 设为 false。应在实际 integration target 用普通受控 adapter/同步机制新增：
- 正常成功：同 prompt/turn 行为、责任只交付一次；
- 正常未受理/显式错误：保留原错误，精确实例正常结束与单次清理；
- 正常初始化等待被取消：等待可观察的责任移交与 cleanup 结果；
- 原实例已不在 registry 或合法替代实例存在：不得误移除其他实例。

不以网络故障、攻击输入或未经观察的时序竞态作为回归；不改权限、预算、deadline 或 retry。ROOT 实施前应核适用 AGENTS，沿仓库 `just fmt`、scoped `just fix` 与真实 integration 的 `just test` 入口执行；本设计没有预先宣称具体新测试已可编译。

## F49-02：终态更新绑定目标版本与共享修改责任

目标是使 tool 的 accounting、metrics、Complete/Blocked、返回行/事件和运行态清理代表同一目标，保留既有 budget-limited 优先级。

1. 操作开始捕获本次目标 ID；零 usage 时仍有独立目标身份，不能只从可选 progress delta 推导。
2. tool 取得与 GoalService set/clear 相同的 goal-state 责任；保持既有 goal-state→accounting 锁顺序，避免给两个同步器引入逆序。
3. 所有 metrics/usage/status/clear 都绑定 expected_goal_id。旧版本影响0行返回正常可恢复未应用结果；不把更新转投当前新目标。
4. 持久层 UPDATE 后单独 get 的返回行仍需一致。应选同一事务/RETURNING，或确证共享窗口覆盖所有合法写入；仅加 WHERE 条件还不能单独证明读回行一致。
5. 同目标 objective 修改可能仍沿用 ID；clear/new 形成不同 ID。回归明确二者，不把每次 set 都假定成版本替换。

实际源：ext/goal/tool `f15a5e90fbb4c870a30a5087f0cf354436aa58f3`228–395；api `149c95d0a1b1ddeaeea6fd6f735c441a71682da5`176–238/288–328；runtime `4f6547aca71ae4ad63cc7f1b5578f02bbb0c2971`136–264；state/runtime/goals `59415536d35eba2b303c20ad5358df7633cfe7b3`156–419/845–910。Extension 需注入共享责任，不能在 tool 内另造与现有 API 无关的锁。

正常 typed 回归：保持现有 replaced-goal fixture，增加同版本 Complete/Blocked + accounting + event；正常 clear/new 后旧操作不应用且新目标不变；零 usage；预算达到时原优先级；持久返回/metrics/事件一致。使用受控合法写入顺序，不运行竞态利用或改变访问控制。

## 已闭合观察和未计能力

B48 旧 collab 状态展示疑问，经 B49 bespoke V2 canonical consumer 全文阅读闭合为边界说明，不新增补丁。H7 writer 的 observation-only/not_applicable 是当前真实合同，不按故障处理；需要数值训练 consumer 的后继工作另行设计。F47 read-only OnceCell cached-Err 包由另一代理持有，本代理未完成其可选 peer，不计通过。

所有源码和原测试仍未修改。本批冻结证据与后继修复隔离，避免把设计或静态 metadata checks 写成实际 Rust 测试完成。
