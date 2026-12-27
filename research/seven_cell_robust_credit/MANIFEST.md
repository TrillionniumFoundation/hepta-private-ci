# 同内容复用的 64 个受限学习实例

[对照方案](MANIFEST_PLAN.md) · [微观测量与源代码](MANIFEST_MICRO.md) · [回执比较](settle_manifest_calls.json) · [复算](manifest_review.py) · [全部时限与压力](manifest_review.json)

**正式验收未通过。** 新版总 CPU 比旧版少 2.463504 秒，两个分区分别降低，仍有一个缓存值实例超过四秒。保留原始失败，不以微观结果替代服务测量。使用同一 ROG，由 Pocket4 重算。八批每批八个全新进程实例，每例 17 次行动、两次冷恢复。全部回执与原任务一致。

| 顺序和条件 | 四秒内 | CPU 秒 | 最慢，秒 |
|---|---:|---:|---:|
| [旧版缓存值](deferred_matching0.json) | 3/8 | 8.820074 | 7.456 |
| [新版缓存值](deferred_manifest0.json) | 7/8 | 6.929068 | 4.177 |
| [新版日历](deferred_manifest1.json) | 8/8 | 6.067670 | 3.584 |
| [旧版日历](deferred_matching1.json) | 7/8 | 6.755479 | 6.269 |
| [旧版日历](deferred_matching2.json) | 8/8 | 5.880175 | 3.600 |
| [新版日历](deferred_manifest2.json) | 8/8 | 5.906572 | 3.795 |
| [新版缓存值](deferred_manifest3.json) | 8/8 | 5.723928 | 3.580 |
| [旧版缓存值](deferred_matching3.json) | 8/8 | 5.635014 | 3.505 |

合计及时数 26/32 → 31/32，CPU 27.090742 → 24.627238 秒，测量区间累计墙钟 119.688138 → 109.133813 秒。旧版首次缓存值批次有五次超过时限，最后两对的 CPU 在新版反而略升。新版本首轮第一例为 4.177365 秒，对应 CPU 0.930312 秒。外部测量区间的 CPU、I/O 和内存压力分别为 2.243318、1.053601、0.035659 秒，范围可重叠。样本依赖同一台主机的资源变化。不能把总差额归因给清单解析。

单独开启跟踪时四次对照中的 agent.toml 成功打开次数分别为 724、723、716、725，所用会话和回执均与[前一项](settle_version_calls.json)一致。两份 Rust 源文件的改动和[版本构建摘要](settle_manifest_build.json)对应。重编 1,262 个构建项中的 8 项，耗时 342.36 秒，没有放入部署时间。代码仍保留在研究分支。

按[原限额和命令](DEFERRED_ARENA.md)运行默认分配器和同一深度 6 私有目录。另行跟踪时给 manifest_counts.py 依次传入旧程序、新程序、归档和 HIA 目录。仅从仓库复算执行以下命令。

~~~bash
python3 -B -S manifest_review.py | cmp - manifest_review.json
~~~
