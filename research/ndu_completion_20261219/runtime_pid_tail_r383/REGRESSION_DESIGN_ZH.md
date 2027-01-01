# 两项真实文件回归（均未执行）

本次候选共两个 `#[tokio::test]`，放在既有 Unix 专用 pid_tests.rs，不增依赖、不改已有测试、不调超时。源码中抽出的 read_log_tail_from_file 是正常 read_log_tail 在真实 metadata 后调用的读取段；测试复用同一正常实现，非 cfg(test) hook。

## R1：长度观察后追加

先真实写入一个日志，打开 reader 并读取其 metadata.len；随后用独立 append writer 写入 512 行后续记录，flush 完成；最后调用正常共享读取段。两种初始文件分别短于 4096 和大于 4096，故覆盖 start=0 与 start>0/首行裁剪。比较完整二元组（返回内容、reader 实际 cursor）与期望（原窗口尾文本、observed_len）。

该次序明确锁定 append 在 metadata 之后、读取之前，不依赖 yield/sleep 或后台任务恰巧调度。原无界读取若保留在同一读取段，将把已 flush 的后续字节读至新 EOF，内容或 cursor 必不符合此期望。这个反例是源码论证，尚无实际修复前失败或修复后通过记录。

## R2：UTF8 跨观察末端

原文件以 UTF8 首字节 E2 结束，metadata 已观察后追加其 82 AC continuation 以及下一行。读取窗口只覆盖旧长度，沿用 lossy 解码后得到替换字符。原无界读会把新追加 continuation 合成完整字符，故能区分“先完整读取、后仅裁字符串”等错误修补。也核实际 cursor 未越观察末端。

## 覆盖与限界

现有公开 read_stderr_log_tail 的 recent complete lines 测试逐字保留。新回归特意从同一真实文件的 metadata 结果进入共享正常读取段，以固定时序；不是启动完整 daemon 后随机碰运气，也不声称已执行并发事故。文件覆盖或截断仍可能影响窗口内内容，本修复不提供文件系统快照。最终 UTF8 字节数可超过 raw byte 数，且真实磁盘 IO 仍可能慢或报错。

正常 full package just test 将同时包含原有生命周期回归与这两个新测试；当前编译、测试、H 均为 0。
