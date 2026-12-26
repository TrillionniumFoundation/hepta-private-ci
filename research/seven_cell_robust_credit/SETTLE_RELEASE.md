# 冷恢复前核对终端文件是否已释放

[原始中断](SETTLE_TERMINAL.md) · [修改的 Rust 测试](../../codex-rs/hepta-agentd/tests/support/learning_cache.rs) · [构建](settle_release_build.json) · [分进程验证](settle_isolate.json) · [原始分组复核](settle_release_check.json)

上一次常驻组在日历槽位 6 的第二次恢复返回 Busy。驱动 shutdown 会等待驱动和签发任务。恢复子进程在 [closed_result](../../codex-rs/hepta-agentd/tests/support/learning_panel.rs) 调用见证存储恢复，后者[尝试排他锁](../../codex-rs/hepta-learning-ledger/src/durable_lock.rs)。原始输出没有给出当时持锁者的身份。

## 检查条件

只在测试中，原终端停止收件、驱动和学习通道已关闭后，同时打开原见证文件和原账本。按固定次序尝试独占锁。持有第一个锁时才试第二个。文件不存在、打开失败、锁调用的其他错误立即返回。遇到 WouldBlock 即释放本次已取得的句柄，异步让出执行权，再次尝试。等待预算三秒，每次休眠至多两毫秒。预算耗尽仍占锁就失败。该预算约束竞争重试，不能保证系统调用和进程调度的实际墙钟时间。

在同一时刻取得两个锁，说明所有遵守相同文件锁协议的冲突性持有者在该时刻都已退出临界区。推论依赖这两份原文件保持同一身份，测试从此不接纳新写者。假如允许别的写者在父进程释放锁后抢先重开，单次检查不能排除竞争。最终子进程仍需自己获取见证锁、验证账本与错误锚点拒绝、检查选择和预约、还原推理并核对 C 行动与分数。没有重试整个学习动作，没有替换历史，没有改变生产锁或签收。

## 实验

重编 1,262 个构建产物中的一项，138.90 秒。新加的测试分别让写者持有两份文件之一，要求立刻探测失败、零预算返回 TimedOut、异步释放后通过、内容不变。缺文件必须报 NotFound。

首先在单进程以一个线程运行整套 Rust 测试，10 通过、14 失败、1 忽略。换工作目录重现，后面的实例试图再次绑定进程级 Codex Home。独立运行其中的 NoUpdate 成功。用[分进程入口](settle_isolate.py)枚举 25 项，逐项启动全新进程，24 个常规用例通过。唯一忽略项依赖外部任务，按下表单独实测。

| 新程序，执行顺序 | 槽位 | 采用 / 保持 | 注入退出 | 扣费 / 实读 | 槽位合计，秒 | 最慢，秒 |
|---|---:|---:|---:|---:|---:|---:|
| [按阶段常驻](settle_release_resident.json) | 32 | 16 / 16 | 96 | 202 / 202 | 64.054 | 4.925 |
| [逐次启动](settle_release_isolated.json) | 32 | 16 / 16 | 96 | 202 / 202 | 75.664 | 3.130 |
| [直接读取](settle_release_baseline.json) | 32 | 16 / 16 | 96 | 202 / 218 | 40.865 | 1.551 |

每套 544 次行动，三套都完成。每次行动、分数、两次进程恢复后的签收和分区的实际读取逐项复核。与[旧程序](settle_terminal_check.json)相比，控制和故障两类分区没有结果变化。ROG 本机从原账本核验，Pocket4 复算公开记录。三组计时顺序与上轮不同，有并发负载。没有确认最初 Busy 的唯一原因，也无法用 96 个复用任务给生产事故率设独立样本上界。

## 复核和下一次计时

使用[完整编译配置](DEFERRED_OPT2.md)与同一 CLI。按[结算复现入口](SETTLE_TERMINAL.md)执行三套主命令，忽略其中针对旧映像的独立检查命令。下列第二行将指定的三套原目录与本次记录逐项比较。只复核公开汇总时使用第三行。

~~~bash
set -euo pipefail
python3 -B -S settle_isolate.py "$BIN" | cmp - settle_isolate.json
python3 -B -S settle_release_check.py "$Z" "$DIRECT" "$ISOLATED" "$RESIDENT"
python3 -B -S settle_release_check.py | cmp - settle_release_check.json
~~~

本轮是两逻辑处理器的功能回归。下一次在原四分之一核、单核亲和、2 GiB、零交换、256 进程限制下，使用默认分配器、原任务进程和上面修复后的程序。按缓存值、日历、日历、缓存值运行，必须 32/32 在四秒内且 32 次结果一致才通过这个串行路径。保留中断、单次超时、组 CPU 与压力数据。该测试仍不能证明另有 16 路竞争负载时的服务目标。
