# retention 末端时间来源修正

PRETEST；0 执行。父线独审指出 f56 的 `source_time` 使用裸 SystemTime，而 actual pair 已在锁后采得 protected clock；当墙钟落后或回拨时，二者会对原源有效期给出不同结论。

本增量让 Pending 与 Current 的末端源时间门只读取原 pair 的两个 `verified_at_unix_ms`，要求二者相等，再做纯时窗比较。原源以 seconds 表达 `[valid_from, expires)`；对实际 protected milliseconds 除以 1000 取整，与 `[valid_from*1000, expires*1000)` 完全一致，没有延展 1 秒。prepare 最后也从实际原 owner 重新读取 protected clock。H 内 SQL 捕获的 wall 时刻仍是原事实，没有改标为 protected；实际 admission/Current 两套 witness 独立保留，用于资格边界和后续 A floor。

新增实际 Host / Registry /外部 file frontier / SQLite 的控制时钟机制测试源码：原墙钟读取仍允许原 Replay，实际 Registry 的受控 trusted clock 先到原 end−1ms（prepare 允许），再到 end（实际双权限 Pending callback 拒绝，0 SQL提交、原 Current不变），后续 prepare 也拒绝。这只验证时间选择及半开边界，不声称该受控时钟是部署的受保护时钟。生产 HostAnchoredAuthorityClock 与任何 TTL 未改变。
