# 367 锁 28 的完整七目标主轮和复跑

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel367full.zip
echo "57b606b6c9dcfb28a98751f56b1b9ef04dba27aec0babfc76df31c321ac1ab07  bazel367full.zip" | sha256sum -c -
~~~

# #367 严格七目标构建、同树增量与 Linux 直接执行

[已验证] 私仓候选 604bf9533914a5105f2316c4b2e32305a36a52ff，树 af7b846932ec0075b03b4bc0544b5997839c7094。本机临时 HEAD 为 bb9bf90c778863e9defe5355f9287a6ff8d56cf7，Git 树相同。两版索引、24,499 项候选、1,359 项稀疏清单与 23,140 项实物摘要随包保留。公仓依赖固定为 878b8f9bbdd03b642ff9745283126232fa83210e。Bazel 9.2.0 严格执行 --lockfile_mode=error 和 --nofetch，两把锁保留原字节并在构建后复核。

| 锁文件 | SHA-256 |
| --- | --- |
| MODULE.bazel.lock（格式 28） | 8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71 |
| codex-rs/Cargo.lock | 73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0 |

## 实际执行

每次以单个逻辑 CPU，nice +17，JVM 最大堆 1,800 MiB，SerialGC 运行。远程缓存、远程执行、磁盘动作缓存关闭，保留同一隔离目录的本地动作缓存。每轮都有独立构建事件、日志、退出状态、输入检查、留存和测试记录。

| 运行 | 结束 UTC，2026-12-29 | Bazel 用时 | 创建 | 本地缓存命中 | 实际执行 | 目标回读 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| freshb，续建 | 14:53:13 | 753.029 秒 | 24,456 | 13,920 | 228 | 7/7 |
| warm，同目录复跑 | 15:00:48 | 93.992 秒 | 24,456 | 14,147 | 1 | 7/7 |

[已验证] 续建有 226 个 processwrapper-sandbox 和 2 个 internal。复跑只有 1 个 internal。上述计数来自构建事件，不是根据文件数或命令行进度推算。两个完整轮均退出 0。首个完整轮从 #299 预置缓存和前一轮中断后的状态续建。前轮已实际执行 951 项动作，不能把 228 项解释为从 #299 直接升级的全部成本。

| 类型 | Bazel 目标 |
| --- | --- |
| 库 | //codex-rs/hepta-fleet:hepta-fleet |
| 库 | //codex-rs/hepta-neuron:hepta-neuron |
| 库 | //codex-rs/hepta-agentd:hepta-agentd |
| 库 | //codex-rs/hepta-infer-worker-host:hepta-infer-worker-host |
| 测试程序 | //codex-rs/hepta-fleet:hepta-fleet-unit-tests-bin |
| 测试程序 | //codex-rs/hepta-neuron:hepta-neuron-unit-tests-bin |
| 测试程序 | //codex-rs/hepta-bellman-operator:hepta-bellman-operator-unit-tests-bin |

[已验证] 七件分别从成功目标对应的默认输出组定位，再独立复制、回读、归档和逐项流式解压核验。跨轮七个成员的长度和 SHA-256 相同。两个实物 ZIP 由各自运行独立创建，容器摘要不同。每份均为 30,754,220 字节。ROG 的 r4/step367-bazel 下保留以下实物。

| 路径 | SHA-256 |
| --- | --- |
| readback-freshb/direct.zip | 0ae0009f8fc0e450db92774c0142e06eba08cad01dcad5596b44ec954dfa747b |
| readback-warm/direct.zip | 775a4136812b709fa866e0140a972888b4a3db7b8d79f179304d566ce4afe6c6 |

[已验证] 两轮各回读此前 #299 清单的 1,024 项。与 #299 相同 928 项，变化 96 项。该表只表明对应路径的储存内容，不据此断定新构建一定消费了所有路径。首次归档要求全部常规文件，遇到 75 条链接而终止。改为先归档 7 件直接实物，再核对 949 个普通路径及 75 个独立副本内的链接路径，未跟随未指定的外部路径。

## Linux 功能实测

| 集合 | Fleet | Neuron | Bellman Operator | 正序通过 | 反序通过 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 前版固定 Linux 集合 | 12 | 16 | 11 | 39/39 | 39/39 |
| 新增声明 | 0 | 2 | 22 | 24/24 | 24/24 |

[已验证] 63 个互不重复的用例，两次共 126 次通过。每轮先完成七件留存，再运行各自的 Rust 程序副本。逐一核对 --list、忽略项、--exact、退出码、标准输出和单例执行结果。两个计划保留了原先的用例、源码定位与登记时间，续建时只重新绑定构建控制脚本。先前中断轮留存程序的 63 次单独执行未计入此表。

## 失败、告警和边界

[已验证] 更早出现离线映射缺失退出 48 和内存保护中止退出 8，详见 bazel367partial.zip。本包还保留了新一轮归档对普通路径的错误假设。首份离线核对脚本复用了一个局部变量，运行时发生类型错误，已保留该版、故障记录和更正版。两个完整轮各有 21 条 WARNING 级消息，另有 Rust 编译告警。外部依赖标记的 17 条告警另由 bazel367compare.zip 核对。

[未解决 / 纯概念] 没有运行整个 Linux 清单、Windows 测试、全特性构建或生产网络。执行方式是 bazel build 生成程序后原生逐例运行，没有调用 bazel test。新旧候选树不同，不能将这些结果外推给尚未验证的版本。

## 离线复核

解压至独立目录，使用 Python 3.11 或以上运行 `python3 -IBO validate.py`。核验 SHA256SUMS 后在普通与优化模式下复算 verified.json，使用标准库读取 zlib 和 base64 分片。日志中的主机根目录替换为 $HOME，原始摘要单独留存。离线验证检查记录、源码片段、两个 Git 树、构建事件、留存报告及各次测试的对应关系。原始缓存、二进制与完整物化源码留在 ROG，未随本证据包分发。