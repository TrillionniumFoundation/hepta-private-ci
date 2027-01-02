# MCP 正常门：继承资源与留证预算

此门沿用已审 combined controller 的全部硬上限，没有把三个阶段的结果冒充原全仓测试。

| 项目 | 本次固定上限 |
|---|---:|
| GitHub ubuntu-24.04 单 job | 360 分钟 |
| 从工具安装前开始的共同 work clock | 19,800 秒 |
| 单进程 RLIMIT_AS | 8 GiB |
| 单命令 CPU soft/hard | 有效命令秒数 / 加 5 秒 |
| 源 target filesystem 每阶段准入 free floor | 16 GiB |
| stdout/stderr 共同上限 | 192 MiB |
| 全部 evidence 共同上限 | 512 MiB |
| 最终 RESULT 预留 | 16 MiB |
| 单份原 JUnit | 16 MiB |
| 单个 runtime binary 读取 | 2 GiB |
| command 计数上限 | 192 |
| 原进程组 cleanup | 5 秒 |
| 原失败保全 grace | 60 秒 |

TEST_MCP 单阶段上限 3,600 秒，FIX 2,400 秒，FMT 600 秒。原 fixture 上限 600 秒，五个实际 binary build 各上限 5,400 秒。所有命令实际期限取自己的上限与同一剩余总钟的较小值，不能把这些最大值相加后声称可以同时耗满。原 normal toolchain Rust 1.96.0、just 1.51.0、nextest 0.9.111 与 build jobs=2 不变；原 nextest 并发/过滤/重试配置不变。

完整可达命令数的保守结构上界为 98，小于保留的 192：最多 9 次 snapshot 各 7 条命令，加 BASE index rows 1、control/marker 4、工具版本 15、format base 3、FIX catalog 1、原 fixture 1、Cargo metadata 1、5 次 binary build、3 个正常阶段、额外 before cat-file batch 1。正常成功路径有 8 次 snapshot；第 9 次只为失败观察。这是源码计数界，不是预报实际执行次数。

固定 8 目标每次完整源共 109,087 B；9 次最多 981,783 B。48 个 build guard 每 snapshot 全读但不重复把所有原件写入 evidence。JUnit 只对应一条 TEST。stream 192 MiB、JUnit 16 MiB、fixture archive 24 MiB、单个 index 16 MiB、目标不足 1 MiB、最多三次 8 MiB extra snapshot 与其余 metadata/最后 16 MiB 均受共同 512 MiB 帽；index 如真实变化则按 SHA 去重保存，额外异常元数据仍可能触发共同硬帽，因此不承诺任意超大异常都完整写入。单个巨大输出只能保允许的真实前缀并使门失败，不能升级为成功。

原 FIX catalog 4,096 条、extra 128 文件、extra 每 snapshot 8 MiB、单 Rust 源 1 MiB 维持不变。原 fixture archive 24 MiB、展开 40 MiB、单件 16 MiB、失败目录前缀 32 MiB 维持不变。六个真实 binary 的完整逐字读取计入实际共同时间，但 executable 内容不另外冒称上传产物。

8 GiB 是 owner/child 每进程 address-space 限制，不是整个进程树 cgroup 总量。target free floor 只由实际机器文件系统观测决定。冷构建不能完成时保留真实失败；不降工具版本、删除别的目录、放宽预算、改过滤或重复 launch。GitHub job 是最终外层生命周期 owner，原 controller 的进程组结论不覆盖任意主动逃逸 session。

SOURCE_ONLY：没有执行 Rust、fixture、candidate、H 或 CI，也没有移动普通 refs。
