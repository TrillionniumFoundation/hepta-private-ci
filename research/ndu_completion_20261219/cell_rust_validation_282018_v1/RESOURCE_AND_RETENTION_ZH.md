# Cell CI 资源与留存合同

状态 SOURCE_ONLY；数值为执行帽，不是已测消耗或完成时长。
唯一 operation: ndu-cell-rust-validation-c2949-282018-r399-v1。
runner: ubuntu-24.04；CARGO_BUILD_JOBS=2；原 nextest 并发/线程配置不改。

| 项 | 固定值 |
| --- | --- |
| GitHub job wall | 180 分钟 |
| 从首个 clock step 起的正常工作 wall | 9000 秒 |
| TEST / FIX / FMT wall | 3600 / 2400 / 600 秒，均再受共同剩余 wall 限制 |
| 子进程 CPU | 继承 helper 的 soft=该命令剩余秒数、hard=soft+5 |
| owner/child RLIMIT_AS | 8589934592 B，每进程，不声称总 cgroup 限额 |
| actual target filesystem free floor | 17179869184 B，入口及每门前后 |
| 两路 command streams 合计 | 201326592 B |
| 所有 evidence | 536870912 B |
| 最终 RESULT 留存 reserve | 16777216 B |
| 正常命令数 | 最多 192 |
| 进程组清理期限 / 失败留存 grace | 5 / 60 秒 |
| Git index / JUnit 单件读取 | 16777216 B |
| target Rust / extra before 单件 | 1048576 B |
| FIX extra catalog / files / 每快照字节 | 4096 / 128 / 8388608 B |

这些帽继承已读控制器的真实写入前检查、部分写计数、first-error latch 和 final reserve。
完整正常路径有 BASE 加六个 phase 前后快照；失败最多再尝试一个 FAILURE_AFTER。index 每个新 SHA 仅保一份。
381 个不可变源码/fixture 身份读取共 7.14 MB/快照，另 21 个可跟踪 Rust targets 保完整原字；只把 source/fixture receipt 写进快照，输入实体已在固定 Git source/本来源包中保全，不把每次读取重复写入 evidence。
完整 target 原文、被 FIX 新发现的原 Git 对象/后像、全部 Git diff/index/命令两流、JUnit 均保留。
无论预测产物多小，仍以实际共同 stream/evidence 帽为准；超帽是失败，不截删成成功。最终 JSON 也必须能放进 reserve，不能假设任意异常体一定可完整序列化。
原 describe 保 message/trace 全 UTF8 长度与 SHA 加 16 KiB prefix/complete；并不声称无限错误文本全留。
partial writes/fsync/close 错误保首错与次错；JUnit 原失败观察不当作完整成功。
进程边界是已 spawned leader wait、两流 EOF 与原 process group 消失；不声称能证明任意脱离会话的后代已退出。
GitHub job 是外层 lifecycle owner；setup 阶段若未进入 Python owner，只有 GitHub 原始 step/log 状态，不能补造 RESULT。
新 target/evidence 位于 RUNNER_TEMP 任务独占路径，create-only；不清理共享 cache 或旧 run。
