# 原 CI 热路径：同线程 CPU 上界、状态回放边界及新 ABI 探针

这是 `PRIORITY_READONLY_EVIDENCE.zip` 封存后的独立补充。原数据、协议、运行结果和原包均未改动。Chain 源码固定为 `0952922ecb156c402fcbe12b502f814e95596b95`。没有重跑 53 分钟历史试验、压力确认测试或任何训练／模型推理。新增执行仅为读取原 SQLite 的 SELECT 诊断和一次 1.675 毫秒的操作系统 feature probe。

## 1. 可以成立的 Amdahl 比较只针对这个 work 子区间

原确认报告中，七个无攻击页和两个压力页完成了独立 W1 验证。每页记录了 work 子区间的调用线程 CPU，以及标为 work 的 Host checkpoint 调用线程 CPU 累计值。

线程归属不能只由 JSON 字段名推断；这里由固定源码补齐：

| 调用层 | 同源实现与作用 |
|---|---|
| `history_import::admit_packet` | 在同一 `observe_submit_phase(... Work ...)` 闭包内调用 `verify_history_work`。 |
| `verify_history_work` | 直接调用 `WorkCheckedPacket::verify_with_progress`；每一原 W1 progress 同步执行 `history_checkpoint`，其 resource 闭包调用 `Control::check`。 |
| `WorkCheckedPacket::verify_with_progress` | 直接转交 `pon_work::verify_with_progress`，不创建线程或异步任务。 |
| `verify_with_kernel` / `verify_checked_with_kernel` | 固定选择 FullLimb；noise、矩阵行、transcript tile 和 product correction 都在顺序循环内调用同一个 `&mut FnMut`。这一条验证路径未把回调下发给 worker。 |
| `Control::check` / `observe_host` | 在当前线程调用真实 `kernel.verify()`。`HostGuard` 使用 `ThreadCpuStamp` 包住它。 |
| work guard 与 Host guard 的时钟 | `request_observation.rs` 的 `ThreadCpuStamp` 保存当前 `ThreadId`，结束时再次检查线程一致，读取 `ClockId::ThreadCPUTime`；跨线程、时钟失败不被写成零 CPU。 |

因此下表的分子确实嵌套在同一个 work 调用线程的分母内。这个证明**只对上述顺序 W1 子区间成立**；M06、其他 scoped worker、整个 parent 的 cpu.stat、整个 CI job 均不继承这一可比性。

| 原 phase / 页索引 | work CPU (ns) | work 内 Host CPU (ns) | 剩余非 Host CPU (ns) | Host 占比 |
|---|---:|---:|---:|---:|
| baseline / 0 | 31,068,184 | 29,039,992 | 2,028,192 | 93.4718% |
| baseline / 1 | 30,211,187 | 28,325,183 | 1,886,004 | 93.7573% |
| baseline / 2 | 30,039,508 | 28,140,842 | 1,898,666 | 93.6794% |
| baseline / 3 | 29,966,976 | 28,118,411 | 1,848,565 | 93.8313% |
| baseline / 4 | 30,001,246 | 28,095,543 | 1,905,703 | 93.6479% |
| baseline / 5 | 30,029,904 | 28,138,661 | 1,891,243 | 93.7021% |
| baseline / 6 | 30,474,377 | 28,579,462 | 1,894,915 | 93.7819% |
| pressure / 0 | 38,890,153 | 36,475,704 | 2,414,449 | 93.7916% |
| pressure / 1 | 36,473,172 | 34,096,317 | 2,376,855 | 93.4833% |

机器可读的精确整数与比值在 `SAME_THREAD_W1_BOUND.json`。令该页 work CPU 为 `T=H+R`，其中 `H` 是本次观察到的 Host CPU。**在 H 保持不变这一条件下**，即使把所有剩余 R 全部降为零，work 调用线程 CPU 的加速也最多为 `T/H`；九页中这个上界最大为 **1.06984134 倍**。R 还包含非数学开销，实际只优化算术通常更弱。

这不是端到端延迟或吞吐上界。调度、I/O、其他线程竞争、Host 的等价实现、配额周期对 wall time 的影响可以变化；释放的 CPU 也可能被别的参与者使用。它尤其不能把九页短确认场景的比例直接套到 4105 页另一场景。结论是“只加速这段数学 kernel 的空间很有限”，不是“整个系统无法改进”。

## 2. 1099 次 Host 调用有可核对的原计算边界

固定 `N=64`、`R=8`。原 full verifier 的最少 progress 数可直接计数：

| 边界 | 最少次数 |
|---|---:|
| BeforeReplay | 1 |
| 四个 noise 展开，每个 512 个 u32，每个 SHA256 最多提供 8 个可用 u32 | 4 × 64 = 256 |
| 两个 noise 矩阵，每个 64 行 | 128 |
| transcript tiles | 8 × 8 × 8 = 512 |
| BeforeProduct | 1 |
| product correction 矩阵行 | 64 + 64 + 8 + 64 = 200 |
| BeforeVerifiedWork | 1 |
| **合计** | **1099** |

rejection sampling 只可能增加 noise 回调数。九个成功页都恰好记录 1099 次成功 Host checkpoint；额外的 CPU refill 循环若发生会再增加 Host 调用。不能因此删掉这些边界，也不能把 1099 宣称为所有输入都固定不变的次数。

失败第三页只完成 373 次 work 标签的 Host 调用。在原顺序调用链中，开始第一个 transcript tile 前至少要成功通过 `1+256+128=385` 次 Host 检查。因此它在首次 transcript tile 的算术前就已经停下；尚未进入该页的 M06、SQL 持久化、索引插入或 final activation。这个结论只界定阶段，不定位某一条具体内核调度事件。原 `PUBLIC_REQUEST_DEADLINE` 保持不变。

## 3. 长历史并非每页从 genesis 重新执行全部 W1

这次实际 `PublicServer` 是 V2。其 `Request::History` 调用 `public_history_packet`，再调用 `ancestry_index::next_public_request`；不能把另一个 `history_page.rs` 的普通完整 ancestry 遍历误认成本试验的服务器路径。索引按二进制提升读取已存行，`checked` 只读当前 row 及直接两个半段，不递归复算所有旧 work；原 SQL budget、seal、header 和父子关系检查仍在。

导入侧 `state_at_with_replay_prefix` 从最近的实际 snapshot 起读取并验证后继 delta／state commitment。Legacy 保留每 128 高度的 snapshot；`persist_admission_execution` 的每块索引插入和 readback 只处理该新块的至多 63 levels，没有重写整个索引。签名任务、header、当前 parent、M06、写后完整 State／delta／packet、索引和 active-state 检查仍然存在，不能因索引有效而跳过。

另外对原 artifact 中**一份** confirmer 数据库做了字节不变、`mode=ro&immutable=1` 和 `query_only` 的 SELECT 诊断，CPU 0.857111 秒、wall 1.226066 秒，临时文件随后删除。结果是 3222 个 block rows（含高度 0 的 genesis，最高 3221）、26 份 snapshot（0、128、…、3200），snapshot 内容约 3.3–6.9 KB；每块 delta 数为 2–6；active tip 和 generation 仍为 genesis / 0。原数据库成员 SHA256 为 `25c229da0161f9bba66eaa238ca993a07496e1de393371f9a96f73c9cda706ac`。

这些是原已保留数据库的 SQL 观察，不是独立 native 重验或对每条 committed fact 的新认证。它们支持“该原始前缀具备就近 snapshot，正常回放距离至多 127”的具体解释；不能推广为所有 fork、所有缺损 snapshot 或任意长历史的复杂度上界。最初两个无磁盘 reader（deserialize、memfd URI）均报 `OperationalError: unable to open database file`；失败按原样保留在 `SQL_READER_FAILURES.json`，未修改任何数据库 header 来强行读取。

现有源码已具备 prepared statement、同 admission/SQL epoch 的 parent 重用、写后共同前缀、固定列的内联读取、每次 Host 内的单个新目录 FD 和栈 buffer，以及相邻重复 Host 检查删除。上述能力不是本轮新修复。

## 4. 最小候选：把文件类型判断并入同一次 fresh open

Linux 官方 `openat2(2)` 文档和 UAPI 定义了 Linux 7.2 起的 `OPENAT2_REGULAR = 1ULL << 32`。它仅打开 regular file，非 regular 返回 `EFTYPE`。若目标执行 Host 支持，可探索用一次带该标志的 fresh `openat2` 取代每个资源文件的 `openat` 后 `fstat().is_file()`，随后仍执行原完整 EOF 读取和解析。

拟保留的关系是：所有原 W1 checkpoint、每次 boot ID／当前目录 inode/owner／调用线程 cgroup membership／五个 limit 文件／最终 path fence 全部保留；不保留 FD、文件文本或 Host 裁决。只在明确不支持该 ABI 的情形走原完整 fresh open+fstat。`EFTYPE`、权限或其他实际拒绝必须仍拒绝，不能被当成成功、静默吞掉，或据此宣布可以关闭安全门。

这次只在当前执行主机 **Linux 6.18.64 x86_64** 做了一次 regular／FIFO／symlink／`/dev/null` 对照。原 openat+fstat 识别 regular、拒绝非 regular，symlink 为 ELOOP；带新 flag 的四次调用均为 EINVAL。**此主机不支持候选，未开展 A/B 或修改生产源码。** 原 GitHub CI kernel 支持情况仍未知，当前主机结果不能替代它。探针里的 fstat 被保留作独立 oracle；该探针不是已经实现的 fast path。

构建加执行总 wall 0.126603 秒，探针进程 wall 0.001675 秒。源码、编译 stdout/stderr、原执行 stdout/stderr 和 hash receipt 全部保留。它只证伪“此当前 host 能立即使用候选”，没有修复 27.45% 的长历史速率缺口，也没有通过原四秒业务目标。

一手来源：

- https://man7.org/linux/man-pages/man2/openat2.2.html ，页面标注 Linux man-pages 6.19，2026-07-02；regular 标志自 Linux 7.2。
- https://github.com/torvalds/linux/blob/master/include/uapi/linux/openat2.h ，UAPI 的 64 位 flags 定义。
- https://linux.googlesource.com/linux/kernel/git/tip/tip/+/refs/heads/perf/urgent/tools/testing/selftests/filesystems/openat2/openat2_test.c ，内核自测包含非 regular→EFTYPE 对照。

## 5. 下一项可区分的工作

先在真正目标 Host 记录 kernel 与新 flag 能力，若不支持则该候选在该 Host 上停止。支持时才比较完整相同检查的 syscall 差异，要求每个 checkpoint 和最终 path fence 数目一致，包含 FIFO、symlink、设备、父目录替换、limit 改变、短读／EINTR／EOF／超长和 deadline 控制。保持同配额及全部业务目标，再看实际 CPU 改善；不以 syscall 数量代替端到端证据。

旧 kernel 上尚未找到经等价性证明且足以关闭两处 blocker 的新 Host 优化。某些可见分配／序列化开销仍可独立测量，但不能先承诺它们覆盖真实吞吐缺口，也不能用扩大训练／长矩阵重跑来掩盖这里的系统开销。
