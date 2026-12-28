# Colab 单单元筛查原始执行故障记录（2026-12-20）

科学请求为 `wsp601614-singleunit-necessary-colab-20261220-v1`。唯一适配器 job 为 `07710049-2199-4062-b729-32d326c6449a`；provider key 为 `hc-39406c5f64fde265d42fcc578ff48b36be3f3379`。普通路由完成本任务的 runtime allocation、kernel binding 和 local submit，未取得科学结果或云终止回执。router controller 正常 exit 0 不代表科学任务成功。

## 已取得的原始证据

- 原输入 15 件共 4,598,436 B，manifest SHA `72938699757f3e147e9e3117abd9515d8abb943e217e3a6751c5c012c933767c`。正常路由 frozen ZIP_STORED payload 为 4,604,790 B、SHA `6e6a0ef6a3651ecb2bee02485d583f4e0ce27b45debbd3fae7caa9ddc2803c25`。
- 原 ledger 从 queued、dispatch_claimed 进入 private_stage_dispatch_intent，随后首先记录 `ConnectionError`，之后才记录状态读取的 `FileNotFoundError`。没有 `private_archive_whole_bytes_verified` 事件。
- 原 IOPub 为完整 178 B，SHA `822dbf1b2ba2ffb1c45cd704f253a3942d9b08350880a279a09102986bde6e54`，报告 `private_inputs_claimed:true`、`scientific_child_started:false`。
- 最后完整普通 inspect 仍为 `RECONCILIATION_REQUIRED`；adapter 的 `submit_attempts=1`、`state=unknown`、`cloud_receipt=null`、`artifacts={}`、`cloud_execution_stopped=false`。没有把状态改成 succeeded/failed，没有直接修改 ledger。
- 原 controller 已 durable exit 0；只读 ledger 查询 controller 也 durable exit 0，输出 1,299 B。随后真实主机 PID 分页中原 worker PID 1155373 不在其对应有序位置；分页本身不是跨主机原子快照。

## 可支持的结论

已安装且完整读取的 adapter `Engine.run` 先等待 `_stage_private` 返回，之后才调用包含科学 runner 的 `provider.execute`；`_stage_private` 成功返回前必须写入 `private_archive_whole_bytes_verified` 事件。原 worker 已退出且原账本没有该事件，同时保留了准备阶段的失败。因此本次原执行路径未到达科学 wrapper 的 dispatch，新增科学计算次数为 0（源代码与原始事件账本联合归因）。这不是云端 `cloud_execution_stopped` 回执，也没有修复系统账本中的 unknown。

私有输入目录可能已建立。输入 archive 上传是否有部分效果尚未取得完整云端证明，不能把缺失科学结果解释为模型失败。需要修复/恢复的是已拥有 runtime 的连接及阶段化回执，而不是重新训练模型。

## 保持的执行边界

保留原 request、job、account、kernel、session、payload 与来源 SHA；不更改 auth/profile/release guards，不直接 unassign 被 unknown 任务占用的 runtime，不以另一个 account 复制执行同一科学工作。不自动重试筛查、不增科学预算；新的独立联合 Q/Belief 任务目前仅完成普通输入运输。

SDK 根因定位与正常恢复仍在继续。完整旧磁盘配额失败、一次账号占用拒绝、readiness 未决、实际 execute/inspect/local status、原账本事件和 IOPub 均保存在本包，未用后来成功覆盖早先失败。
