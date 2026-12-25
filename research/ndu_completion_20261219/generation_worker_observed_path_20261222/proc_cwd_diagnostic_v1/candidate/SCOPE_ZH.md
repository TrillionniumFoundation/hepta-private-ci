# /proc cwd 权限失败的最小后继范围

原 v2 的 cwd 读取已经在 st_uid == 1000 分支内。原 PermissionError 不能被写成“先读所有 root PID cwd”，也不能从它推断 PID 2433 的真实 UID、身份竞态或 task 归属。
原 H 1a2ac34f445-d253-24746 已由 Root 报告实际 exit1、完整终态、0 Cargo/0 case。旧 RESULT 2387061 B / 5c84ff5f4c263c86adeefa94fade375a83a1edf0143d6577ef50162a59268d48 保留；本包没有修改或重放它。

## 必要性与声明范围

全同 UID cwd 可读性既不是固定内容复制的必要条件，也不证明没有旧根写者：不在该目录的进程仍可持文件描述符。新副本必须仍满足独立 owned 根、精确原清单、每件原字节/SHA、完整复制写回以及原/新树和缓存首末核验；任一失败仍使 build 不通过。

本修订保留两次有界当前 /proc 枚举，并固定两个历史相关 unit：原 v1 编译 H 和刚闭合的 v2 H。完整 cgroup 读取/格式/身份稳定是必须条件；命中精确 unit 立即拒绝，不再等 cwd。cgroup PermissionError、未知读取失败、身份改变仍是准入失败。原采样非原子与进程消失计数不变，不称内核级无进程证明。

仅在本 PID cgroup 已读且没有相关 unit 匹配之后，UID=1000 的附加 cwd readlink 若返回 PermissionError，保留真实 attempt、errno/PID、returned_bytes=null、cwd_coverage_complete=false。它是未知诊断；不称 cwd 不在旧根，也不称无人写旧根。可读且属于任一 retained root 的 cwd 仍记录并拒绝。其他 readlink 错误没有被吞掉。

行级 complete 只表示本次规定的扫描流程正常完成，不能忽略 cwd_coverage_complete 和 sampled_not_atomic。新字段 fixed_snapshot_checks_required=true、proves_no_retained_root_writer=false 显式限制消费者。历史 process_group_absent=false 永不回填为 true。

## 不变的边界

- 原 4096 PID / 8192 entries / cgroup 16384 B / cwd 8192 B / 每次 10s / 两次顺序保持。
- 最多 64 条 cwd 权限未知记录；超过也拒绝，已发生 attempt/计数保留。
- 不提权，不读 environ/cmdline，不 kill，不访问外部服务。
- production 模型/借用/Rust源码与旧 v2 来源不在此文件修订范围。
- 后继 v3 必须单列 retained v2 根、其真实 RESULT/MF 和 H；当前只有 Root 给出的 RESULT pin，未猜造 MF 或未来测试结果。
- 此包 0 H、0 host 写入、0 Python/AST/SMT/Cargo/模型执行，只不可变源码 blobs 与全文回读。
