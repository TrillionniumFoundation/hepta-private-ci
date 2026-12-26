# 在真实 Rust 终端重做三种结算，并保留两次中断

[终端协议](DEFERRED.md) · [评分进程重启](SETTLE_REPLAY.md) · [独立付款](SETTLE_PAYER.md) · [常驻进程](SETTLE_RESIDENT.md) · [本轮汇总](settle_terminal_check.json)

本轮在 ROG 启动真实 learning_runtime 的忽略测试。每个实例执行受控 A 探针、两臂 B、选择、C、待确认时的进程核对和关停后从原账本冷恢复。对每种实现分别运行日历和缓存值两种分区，每种都运行对照和中断评分进程的脚本。[离线重建](settle_build.json)重新生成 1,262 项构建产物，耗时 2,337.22 秒，测试程序和[原二进制](deferred_opt2_build.json)逐字节一致。CLI 的 SHA-256 为 `21f2db5fb05edeb8d621bbf8db6bf64ec1566c96833116baf8ee8fe0dea5681d`。

| 完整运行 | 槽位 | 行动 | 评分进程注入退出 | 已扣费 | 底层读取 | 槽位用时之和，秒 | 最慢，秒 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [直接读取](settle_terminal_baseline.json) | 32 | 544 | 96 | 202 | 218 | 66.328 | 3.249 |
| [逐次启动付款进程](settle_terminal_isolated.json) | 32 | 544 | 96 | 202 | 202 | 64.036 | 2.309 |
| [按阶段常驻](settle_terminal_resident.json) | 32 | 544 | 96 | 202 | 202 | 39.506 | 1.416 |

每轮 16 次采用与 16 次保持，使用相同的 16 个实例重复核对。日历 C 命中 3/8，缓存值 4/8。控制组和注入组的每个动作、分数、恢复后签收数及总损失复现原结果。每轮 16 次付款结果重用解释了直接读取多出的 16 次实读。付款进程在自身持久化前退出仍可能产生重复读取。结果限于受控终端链路，无法推断新任务收益、盲测或生产守护进程可用性。

## 两次中断

按执行顺序是直接组完成、逐次付款组中断、常驻组中断、逐次付款组完成、常驻组完成。中断时停止整轮，保留原目录。完整重跑使用全新目录。下表保留独立失败前缀，未并入成功轮计时。

| 方式 | 已完整分组 | 中断分组 | 分组内已结算 A / B / C | 现场结果 |
|---|---:|---|---|---|
| 逐次付款 | 2 | 缓存值对照 | 18 / 30 / 3 | 测试进程失败，首次捕获只保留外层报错，内因未确定 |
| 常驻 | 1 | 日历注入 | 42 / 70 / 7 | 槽位 6 的待确认核对成功，最终恢复子进程报 Busy，父进程退出 101 |

已结算次数无法证明最后一次恢复成功。驱动的 shutdown 会中止并等待驱动和签发任务，读者随后尝试独占打开见证文件。单次 Busy 尚不能确定是哪一个持锁任务。下一次显式探测原见证文件与账本是否同时可锁，超时或文件错误直接失败。不得复制已关停的原始历史替代冷恢复，不得因 Busy 略过核验。

每批只限制在两个逻辑处理器上。计时包含每槽启动测试到该进程退出，不含分区准备和最终审计。机器负载、执行顺序和早停都会影响对比。本轮无四分之一核配额，不能抵消[服务时限失败](DEFERRED_OPT2.md)。Pocket4 只重算本页公开汇总，原始账本和 Rust 进程在 ROG。

## 复现和复核

按[原实验](DEFERRED.md)准备私有短临时目录、UCI 归档、开发 CLI 和 HIA 分区程序。用本记录对应的构建和全新输出目录。第一组核对逐条物理读取，另外两组还核对付款记录、响应次数和并发恢复。最后一条命令只需本仓库。若有现场目录，可向[核对脚本](settle_terminal_check.py)依次传入归档、三套原始完整目录和两套中断目录。它额外读取原账本，要求每个计时记录与对应现场完全相符。不同批次不会重现相同的耗时或中断。

~~~bash
set -euo pipefail
python3 -B -S settle_service.py "$BIN" "$Z" "$SENSOR" "$DIRECT"
python3 -B -S settle_check.py "$Z" "$DIRECT" | cmp - settle_check.json
python3 -B -S settle_payer.py run "$BIN" "$Z" "$SENSOR" "$ISOLATED"
python3 -B -S settle_resident.py run "$BIN" "$Z" "$SENSOR" "$RESIDENT"
for dir in "$ISOLATED" "$RESIDENT"; do
  python3 -B -S settle_payer_check.py "$Z" "$SENSOR" "$dir" | cmp - settle_payer_check.json
done
python3 -B -S settle_terminal_check.py | cmp - settle_terminal_check.json
~~~
