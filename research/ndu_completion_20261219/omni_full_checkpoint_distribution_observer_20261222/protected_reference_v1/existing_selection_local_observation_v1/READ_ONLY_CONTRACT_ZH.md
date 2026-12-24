# 当前 existing-assignment 的本地最小投影

本包只提供尚未执行的本地 SQLite 观察入口。固定当前新 key；不调用 account launcher、Manager、Backend、OAuth、provider、任何 job.run/status/cancel；不调用 close-unstarted，不改 installed release、allowlist、账号、key 或 ownership 谓词。

## 已读的业务事实

OBSERVED_PROVISION.json 绑定实际 854 件 provisioning 的完整有界本地搜索（1,830,126 B，0 跳过）。同 endpoint 只命中当前新 key 和 hc-88351f1e0597cf4c7264aa7df1830809f6cde738；后者是 bound/owned runtime/owned kernel，allocation/kernel 次数各 1，release 次数 0。此信息不证明该任务已停或 GPU 空闲，也不证明是 ba1f 的 runtime。

当前 key 记录为 runtime_ready、owned_runtime=false、owned_kernel=false、两 submit_attempts 均 0，没有 profile 或 kernel。原公开 create H0 不能满足本轮已冻结的 owned-runtime gate。

正常 bind 的现有语义允许同账号既有 assignment 上创建新专属 kernel；这是 kernel 归属，不是 runtime 归属或排他性。原 close_unstarted 首门拒绝此 ownedfalse 记录；本包不绕过它。现有 inspect-unstarted-absent 只接固定旧 scope，不能套到当前 key。

## 唯一建议请求及读取范围

REQUEST.json 是 Root 审阅后才可派发的固定本地请求。使用原已审 /usr/bin/python3.14，7,477,160 B / SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。无进程实际启动记录。

query_selection.py 首末核 20 件原 job release 文件，再使用现有 read_only_ledger。该函数检查原 ledger/sidecars 的 private 单链接身份，SQLite mode=ro、query_only=ON、BEGIN；没有构造写入式 Ledger。它只 SELECT 当前 endpoint、已知 ba1f、原 UNKNOWN 5e 及当前 submit key 的公开业务列和事件名计数。

不会 SELECT profile_json、code、private_input_json、receipt_json/manifest_json 的正文或 events.details_json；两个 receipt/manifest 只做 IS NOT NULL。endpoint/kernel/session/idempotency_key 仅输出 SHA256。5e 只参与本地行关联，不触发远端 observe/control，也不把 state=unknown 改写成 stopped。

最多 512 个 job 投影、8192 个 event-name 分组。主 SQLite 文件限 64 MiB，WAL/journal 各 64 MiB，shm 4 MiB；不存在主库是失败，不当作空库。查询最多 5,000,000 附近 SQLite VM opcode（每 1000 步回调），内部 20 s，外部 30 s、256 MiB、CPU100/nice19。SQLite cache 为 1 MiB，关闭 mmap；stdout 完整 JSON 最大 256 KiB。两业务记录每次最多 16 KiB，release 源每件 128 KiB。普通文件已返回字节和 SQL 回调次数单列；不把文件大小限额冒充整个 SQLite 的累计物理读字节上限。

SQLite mode=ro 不等于绝对零文件系统作用。WAL 读事务可能获得共享锁、接触既有共享内存/sidecar；原 helper 不使用 immutable=1，不忽略 WAL。若共享状态、文件权限或既有 sidecar 条件不能满足，应保留失败，不能通过复制无 WAL 的 DB 或改 journal_mode 伪造空闲。本包不创建新的 ledger，也不请求恢复/终止任何资源。

## 证据和终态边界

原 helper 正常关闭语义保留；调用处将已发生的主异常与 close 异常分别记录。输出没有 payload/credential 正文。DB 是同一个读事务快照；provisioning 搜索和两次业务记录读取不是跨文件原子快照。当前选中记录须保持已读 SHA，另一个 owner 若更新则如实返回 other_record_same_bytes=false，不能据旧状态准入。

即使本地同 endpoint active/unknown 数为 0，也只表明该 SQLite 快照没有这些行；不证明远端 kernel、未登记进程、GPU、runtime 当前空闲或归本任务独占。只要出现同 endpoint 未决 job/owner，即应作为实际冲突保留。此观察不改 current_create_gate_passed=false；下一 provider 行为仍由 Root 基于完整事实单独审定。

不需要运行任何模型、LP、数值资格或既有 science，也不重新派发原 ba1f/5e。原业务 record、ledger、已建 payload 均保持。
