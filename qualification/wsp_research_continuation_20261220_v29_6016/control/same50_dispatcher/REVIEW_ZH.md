# SAME50：成功后的 dispatcher 观察失败与正常恢复

本复核只读取已保存的 execute、inspect、collect 控制回执与已固定的两份源代码，没有读取 head 数值或科学结果文件，没有执行远端操作、测试或科学代码。

## 已证实的完整时间线

| 保存回执 | UTC 更新时间 | 外层状态 | 能证实的事实 |
|---|---|---|---|
| execute | 2026-12-20T18:29:28.820950+00:00 | RECONCILIATION_REQUIRED | 原 run 已 confirmed / succeeded / stopped；随后 status 路由观察报 DISPATCH_LEDGER_INVALID。 |
| inspect | 2026-12-20T18:30:43.255848+00:00 | REMOTE_TERMINAL | 同一 job 的正常 inspect 成功，错误字段消失，compute_succeeded=true。 |
| collect | 2026-12-20T18:32:45.287572+00:00 | COLLECTED | 正常收集完成，release confirmed；release_submit_attempts=1。 |

两次前述观察间隔为 74.434898 秒。完整对象比较证明：execute.run、inspect.run、inspect.observation、collect.run、collect.observation 全部相等。初始 execute 与 inspect 的全部 effects 相等，collect 保留这些原 effects，只增加正常 release。原 job 是 `ab80efec-96c6-4b2a-9c42-36138ec86ce6`，submit_attempts 始终为 1。原 collect controller 保存终态为 succeeded / exit 0 / output_complete / output_durable。

## 源代码支持的定位与不能推断的内容

固定 v14 的 observe_locked 在已存在 adapter_job_id 时走正常 status；异常转成 observation_error 与 RECONCILIATION_REQUIRED，同时保留已经确认的 run 回执。下一次普通 inspect 仍走原观察流程，不重投原科学任务。

固定 native release_dispatcher._ledger_runner 在只读 SQLite 路由读取中检查表、列、quick_check、唯一性与身份格式，使用 2 秒 SQLite timeout 和 3 秒查询 progress deadline。多个显式验证分支及统一 sqlite3.Error 捕获都返回 DISPATCH_LEDGER_INVALID；当前保存输出不包含原 sqlite_errorcode/name 或具体分支。因此已定位到成功后的路由元数据观察层，但无法从单一错误名判定数据库损坏、锁等待、查询中断或 I/O 故障。后续正常恢复也不能倒推出最初错误的唯一原因。

该事实与此前两个 private-input 任务的 ConnectionError / runtime absent 事件属于不同阶段；不能混成同一根因。此复核不读取实际账本，不修改原状态，不放宽原校验，不重试 submit，不重新求值模型。

## 对跨版本只读路由的约束

新 stage-inspect 路由必须保留已注册原 runner、完整原 release 与当前 control 闭包验证；原 native 路由读取拒绝仍必须明确失败。不得在原路由读取失败时改选 current runner，不得因科学 run 已成功而跳过账本或身份验证。未来新增阶段 receipt 只能记录新任务真实发生的事件，不能补造本次历史。

`SAVED_EVIDENCE_AUDIT.json` 给出所有原件 pins、完整对象比较与实际时间线；`saved_originals/` 保留原始控制输出和两份完整源。此次新增 live / test / scientific execution 均为 0。质量结论由原科学任务负责，本文件不作额外模型质量判断。
