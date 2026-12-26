# 两包编译优化对尾部时间和总计算的影响

[测量前方案](DEFERRED_RELEASE.md) · [相同源码](SETTLE_CROSS.md) · [新构建](settle_focus_build.json) · [常规测试](settle_focus_suite.json) · [完整复算](deferred_focus_check.json)

**未通过。** 两个包改为三级优化后，31/32 次在四秒内完成，另一次耗时 4.077 秒。相同源码的二级对照为 29/32。三级配置在缓存值的 CPU 略少，在日历上反而更多。未达到两分区分别节省 CPU 的条件。未改变仓库默认构建。

试验使用分机预付改动后的相同 Rust 源，关闭预付模式。两组均用同一个本地任务进程、相同开发 CLI、默认分配器、原验证与恢复、四分之一核、单核亲和、2 GiB 内存、无交换、256 任务上限。保留所有端到端的计时区间和独立压力统计。在 1,262 个 Cargo 产物中重编 11 项，耗时 377.03 秒。两种构建的同一组 24 个常规用例独立通过。各 32 次带外部任务的调用动作、签收、恢复分数均与基准一致。ROG 执行，Pocket4 复算公开记录，另有研究工作并行。

| 顺序与原始计时 | 设置 | 及时 | 总 CPU，秒 | 最慢，秒 |
|---|---|---:|---:|---:|
| [1 缓存值](deferred_joint0.json) | 原 | 6/8 | 6.902 | 4.280 |
| [2 缓存值](deferred_focus0.json) | 两包 | 8/8 | 6.585 | 3.813 |
| [3 日历](deferred_focus1.json) | 两包 | 7/8 | 7.556 | 4.077 |
| [4 日历](deferred_joint1.json) | 原 | 7/8 | 6.634 | 4.004 |
| [5 日历](deferred_joint2.json) | 原 | 8/8 | 6.499 | 3.877 |
| [6 日历](deferred_focus2.json) | 两包 | 8/8 | 6.165 | 3.214 |
| [7 缓存值](deferred_focus3.json) | 两包 | 8/8 | 6.274 | 3.402 |
| [8 缓存值](deferred_joint3.json) | 原 | 8/8 | 6.077 | 3.196 |

四个超时实例的 CPU 依次为 1.029、1.065、1.007、1.004 秒，均已越过四秒的名义预算。三级配置相对于二级的 CPU 变化，日历 +587,455 微秒、缓存值 −119,426 微秒。两包在相邻批次的四次对照中各胜负两次。离散的失败数量和这个样本不足以估计可靠性差异。没有对某次运行调整时间线或舍弃超时。

在[原编译选项](DEFERRED_OPT2.md)之上仅新增以下两个 Cargo 参数，保持其余选项不变。使用[原压力测量](DEFERRED_ARENA.md)的默认入口和上表批次顺序。

~~~bash
--config 'profile.signedcheck.package.codex-hepta-agentd.opt-level=3'
--config 'profile.signedcheck.package.codex-hepta-learning-ledger.opt-level=3'
~~~

在本研究目录离线重算，包含逐批两次独立读取资源限制、CPU 总量、内存和任务峰值、完整计时覆盖与每次延期的诊断。

~~~bash
set -euo pipefail
python3 -B -S deferred_focus_check.py | cmp - deferred_focus_check.json
~~~
