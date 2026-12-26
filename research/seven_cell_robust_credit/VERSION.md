# 每进程读取一次系统版本，总 CPU 降低 17.55%，两次超过四秒

[测量方案](VERSION_PLAN.md) · [Rust 修改](../../codex-rs/analytics/src/events.rs) · [分析包](settle_version_tests.json) · [构建](settle_version_build.json) · [独立进程测试](settle_version_suite.json) · [查询数](settle_version_calls.json) · [严格核对](deferred_version_check.json)

**保留进程内复用，四秒门槛仍未通过。** 仅把分析事件使用的操作系统版本字符串放进进程级 LazyLock，服务启动后的第一次查询结果保持到退出，进程内升级系统或首次得到未知版本都不会自动刷新。每个事件仍然新建。没有调整登录、遥测的其他字段、外部任务、预算、计时、模型选择、同步或冷恢复。此提交不切换生产版本。

## 先确认减少的是重复工作

在独立的[进程统计](version_counts.py)中，按原版、新版、新版、原版顺序执行相同的缓存值首例。每次 17 个动作、6 个学习回执、两次冷恢复，四次会话摘要相同。只汇总两个查询程序的成功启动次数，lsb_release 和 getconf 各自为 19、2、2、19。诊断没有进入正式计时。两版均通过同样的 24 项逐进程 Rust 测试，分析包 101 通过、0 跳过。首次编译在系统临时目录遇到配额问题，在原项目专用临时目录重试通过。使用相同的二级优化与开发 CLI，1,262 个构建项中重编 29 个。

## 限额和计时

同一台 ROG 上，日历和缓存值各做两对交叉测量。每批八次，每次从新进程开始，0.25 核、单核亲和、2 GiB、无交换、256 任务。四批 32 次逐一检查动作、学习、两次恢复与历史计费回执。两个版本合计执行 1,088 个动作、128 次冷恢复。Pocket4 从每批原始记录独立复算，并未把复算作为另一次计时试验。机器上并行进行其他研究。

| 顺序 | 条件 | 四秒内 | CPU 合计，秒 | 最慢，秒 |
|---|---|---:|---:|---:|
| [1](deferred_repeat0.json) | 原版缓存值 | 4/8 | 7.588 | 4.368 |
| [2](deferred_version0.json) | 新版缓存值 | 7/8 | 5.681 | 5.199 |
| [3](deferred_version1.json) | 新版日历 | 8/8 | 5.856 | 3.463 |
| [4](deferred_repeat1.json) | 原版日历 | 8/8 | 6.904 | 3.885 |
| [5](deferred_repeat2.json) | 原版日历 | 7/8 | 6.870 | 4.116 |
| [6](deferred_version2.json) | 新版日历 | 7/8 | 6.454 | 5.163 |
| [7](deferred_version3.json) | 新版缓存值 | 8/8 | 5.922 | 3.092 |
| [8](deferred_repeat3.json) | 原版缓存值 | 8/8 | 7.640 | 3.971 |

按批配对，四对 CPU 均减少。缓存值共少用 3,625,170 微秒，日历少用 1,463,570 微秒。总计 29.001992 → 23.913252 CPU 秒。计时窗口合计 121.537034 → 105.881344 秒，降幅 12.88%。及时次数从 27/32 提高至 30/32，最慢时间却从 4.368 升至 5.199 秒。这些计时来自同一主机，不能推出部署尾部概率。

两次新版超时分别在第一批缓存值的第六次、第二批日历的第一次。CPU 分别为 0.706115、0.700060 秒。超时事件的 I/O 压力时间为 1.316、1.434 秒，CPU 压力时间为 1.163、0.761 秒。压力窗口会重叠，无法靠相加分摊原因。继续在任务方的应答边界分段定位，不排除任何超时。

## 复算

按[原构建](DEFERRED_OPT2.md)和[资源测量](DEFERRED_ARENA.md)准备 OLD、NEW、原始归档 ZIP、HIA 目录 SENSOR 以及专用短临时路径。执行分析包测试和相同的独立进程套件，使用上表顺序运行默认分配器和原限额，计时阶段不要启用调用跟踪。最后一条仅用仓库记录复算。

~~~bash
set -euo pipefail
(cd ../../codex-rs && just test --locked -p codex-analytics --retries 0 --test-threads 1)
python3 -B -S settle_isolate.py "$NEW"
python3 -B -S version_counts.py "$OLD" "$NEW" "$ZIP" "$SENSOR"
python3 -B -S deferred_version_check.py | cmp - deferred_version_check.json
~~~
