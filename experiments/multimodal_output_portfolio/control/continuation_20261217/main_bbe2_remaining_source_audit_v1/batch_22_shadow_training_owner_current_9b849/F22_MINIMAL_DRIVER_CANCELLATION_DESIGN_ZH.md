# F22-01：异步发送取消后的驱动状态收束

## 结论与适用范围

固定 driver.rs 存在五个实现写入点，均在 write_wire 完成之前将自身阶段设置为下一阶段或 Complete。显式返回 Err 时调用 fail；调用方取消一个仍 Pending 的发送 future 时，Err 分支不会执行。驱动自身与共享 RunStage 的状态因此可能仍处于可推进状态，而发送/flush 是否完成未知。这是公开、可复用 AsyncWrite 驱动的普通取消语义问题。

这里只读源代码，未运行取消复现、协议或项目测试。完整 QualificationClosure 还要求子进程、HTTP、数据库、token、语义报告等独立证据；不能从这个局部状态问题直接推出完整资格报告会错误成功。既有固定 session 对 send 的具体使用与通用 driver API 的取消正确性应分别验收。

## 原始证据

原路径 codex-rs/hepta-shadow-qualification/src/driver.rs，Git 690d684dc5151c0250ece07fb1fdeda4c692ef6b，455 行。

| 写入点 | 预先状态修改与 await | 返回错误后的清理 |
|---|---|---|
| AppServerDriver::start_turn | 198–203 已持久化 pre-send 与 outbound；204–208 先推进；209 await | 210 调用 fail |
| AppServerDriver::send_control | 234–237 持久化；238 先推进；239 await | 240 调用 fail |
| McpDriver::start_thread | 321–327 持久化；328 先推进；329 await | 330 调用 fail |
| McpDriver::continue_thread | 348–354 持久化；355 设置 Complete；356 await | 357 调用 fail |
| McpDriver::send_control | 381–384 持久化；385 先推进；386 await | 387 调用 fail |

399–405 的 write_wire 是 write_all 后 flush，二者均为 await。216–222 和 363–369 的 finish 只接受本地 Complete 与相应 Active RunStage，然后推进共享阶段。246–249、393–396 的 fail 同时设置本地 Failed 和 RunStage::Failed。

五个实现点共承载 app-server 五条、MCP 四条逻辑消息。历史 READ_PROGRESS_027 的六处措辞已另附更正，原件不改。

原 driver_tests.rs，Git fd8953e77bd0b46ebf12ca6762771e5273cc97b4：12–54 检验 pre-send 先落盘、5/4 条写入及四个样本 token；57–81 检验 Ready BrokenPipe 后失败保留记录；99–135 的测试 writer 总是 Ready。没有覆盖 Pending 写入或 Pending flush 后取消。

## 最小修复设计

无需依赖变化，也不修改 workload、timeout、资格门、token 或协议格式。修复应覆盖全部五个实现点：

1. 保留原阶段前置检查和所有同步持久化步骤。样本 pre-send token/outbound 文件继续先于任何外部写入形成。
2. 在第一个 write await 前，保存本次成功后应恢复的 next 和原合法 Active RunStage，然后使用现有 fail 将本地与 run 状态预先置为 Failed。
3. 执行原 write_all 与 flush。返回 Err 就保留失败，不重新发送；取消 future 同样保留失败，不依赖一个不会被 poll 的 Err 分支。
4. 只有 write_all 与 flush 都完整返回 Ok 时，同步恢复 next 和对应 Active RunStage，然后返回原 token/Ok。恢复与返回之间不能再加入 await。
5. 不因调用取消删除 pre-send 证据，不把缺失返回值解释成“没有发送”，不允许自动补发或重复使用 token。失败后的 finish 和后续发送应继续拒绝。

在现有独占 &mut 驱动/共享 run 借用下，可用局部值加预先失败状态实现，不需要额外 Drop guard。若选择 guard，必须独立验证其所有权、成功解武装以及 writer 借用范围；不能只给 writer 加 Drop 而遗漏共享 RunStage。

成功时恢复 run 的前提应显式保持为进入发送时已经合法的 AppServerActive/McpActive。不能通过无条件恢复掩盖原来已经 Failed 的 run；原入口不变量或必要的窄断言应由补丁审阅确认。此设计不是授权放宽 RunStage 门槛。

## 普通回归与验收

ROOT 可在固定 preimage 的隔离完整 checkout 中实现无外部服务的 AsyncWrite fixture。分别覆盖控制消息、首个样本、最后样本，以及已接受部分 bytes 后 Pending 和全部 bytes 已写但 flush Pending 两个阶段。取消后断言本地与共享 run 都不能继续完成；只保留原持久化记录，不重发，不由取消推断外部终态。

保留原正常 5/4 条序列、四个 token、持久化先行及 Ready BrokenPipe 测试。正常 write/flush 都 Ready 时才能恢复 next；最终样本取消后不能让 finish 通过。本批只提出回归需求，没有执行或宣称通过。未来执行遵循仓库 just test、just fmt；不以直接 cargo test 替代正式门。

F19-02 是 supervisor 在 lease 发布失败时的进程 cleanup owner；F21-01 是 CognitiveTestHost 尚未构造完成时的 task owner。本项属于 qualification driver 的发送 future 状态，路径和前置不同，不重复计入旧发现，不据此关闭旧项。
