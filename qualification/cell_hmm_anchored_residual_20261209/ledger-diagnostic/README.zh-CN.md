# 同一拒绝码的本地复核

活跃的账号 CLI 固定使用 20261201 发布版的 dispatcher，其 SHA256 记录于 PLAN.json。此前 20261130 版本与现版的 _ledger_runner 函数逐字相同。该函数先打开私有所有的常规文件，检查 SQLite 表及必要列、快速完整性、唯一性、全表路由标识形态与命中行身份，再选择既有 runner。SQLite 错误会统一报告 DISPATCH_LEDGER_INVALID。私有路径、数据库不存在、身份歧义等分支另有返回码。

隔离诊断在自有私有目录创建一份单行 SQLite WAL，用原库 Ledger.submit 写入合成任务条目，未启动 worker，也未读取真实账号。原 reader 在普通写者持有 BEGIN IMMEDIATE 时仍可读。单独维护连接锁住这个合成文件时，原 reader 约两秒后以 DISPATCH_LEDGER_INVALID 拒绝。关闭维护连接后立即恢复。新诊断副本将 SQLite 忙碌/锁定错误明确列为 DISPATCH_LEDGER_BUSY，仍返回拒绝，正常读取行为相同。还区分 SQLITE_INTERRUPT，本次实验只实测了忙碌分支。该补丁只改变本地副本，不修改生产代码、真实账本或准入规则。

此次正式云 collect 的历史错误不包含 SQLite 原始错误码。相同请求的两个常规 fetch 随后通过相同 dispatcher 并逐件核对 SHA，同请求重新 inspect 也恢复 REMOTE_TERMINAL。这些事实证明后续的正规回收可行，无法反推出首次现场故障恰是文件锁、超时、参与的某个写者或结构损坏。原件规模也不能单独解释该报错。
