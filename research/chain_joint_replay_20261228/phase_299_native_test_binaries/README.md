# 299 三份 Linux 测试程序的首次构建、复用与反序核对

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel299native.zip
echo "3bc0819958a8903e98b7c44fffaa90d7f41708f5abcf4a317ef7773637ec953c  bazel299native.zip" | sha256sum -c -
~~~

# #299 三个测试二进制的严格构建、同版增量及进程实测

[已验证] 私仓 8b55e4b7b6cce47fc5825d29f8b66f8d045d5183，树 2a16934a1858beaec3a866a0193c14d663d655be。公仓 878b8f9bbdd03b642ff9745283126232fa83210e。前置四库通过后，使用独立目录 test-299 中的 Bazel 9.2.0。严格双锁、--nofetch、单个逻辑 CPU、nice +17。禁用远程、磁盘动作缓存及远程执行。首次构建前复用离线工具及分析已获取的外部输入，三个目标的原始输出均不存在。实测在同一主机进行，存在其他并发工作。

## 构建

| 运行 | 耗时 | 创建动作 | 实际执行 | 本地缓存命中 | 捕获目标 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 首次 | 568.011 秒 | 4,087 | 2,136 | 0 | 3/3 |
| 同一基目录、源与命令重跑 | 45.663 秒 | 4,087 | 1 | 2,135 | 3/3 |

[已验证] 首次有 647 个 internal、1,489 个 processwrapper-sandbox。复跑只有 1 个 internal。两轮均保留 4 条 Bazel 告警，三个程序逐件摘要完全相同。第二轮证明固定输入的复用能力。更换源码、参数或依赖后的实际增量需要重新测量。基准耗时未做独占资源控制。

[已验证] 原始 aquery 确认 4,086 项声明。从三个测试文件自身回溯得到 2,126 个不同动作，加入三个程序的 .repo_mapping、.runfiles、.runfiles_manifest 后为 2,135 项。BEP 出现 workspaceStatus，两个状态文件均无可见的 aquery 生产者。保留首次实际动作数相对所选声明多出的 1 项，未给该项指定未经单动作追踪验证的来源。

## 直接执行已留存程序

[已验证] 这是三个 Bazel build 的目标文件，使用原生 Rust 测试程序 --exact、单线程、每例独立工作目录执行。没有调用 bazel test。计划在 13:17:58 UTC 写入，早于三目标构建和测试。源码声明 40 项，Linux 生成程序可用 39 项。

| Bazel 目标 | Linux 清单 | 忽略 | 源码计划 | 正序通过 | 反序通过 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `//codex-rs/hepta-bellman-operator:hepta-bellman-operator-unit-tests-bin` | 71 | 0 | 11 | 11 | 11 |
| `//codex-rs/hepta-fleet:hepta-fleet-unit-tests-bin` | 54 | 0 | 13 | 12 | 12 |
| `//codex-rs/hepta-neuron:hepta-neuron-unit-tests-bin` | 367 | 1 | 16 | 16 | 16 |

[已验证] 两轮重复覆盖相同 39 个用例，合计 78 次通过。覆盖资源分配、租约、注册表重开、状态延续与历史保存、Bellman 数值一致性。未执行整个 492 项清单。复核器按原始源码位置、测试清单、命令、退出码、输出和镜像逐项对照。

[未解决 / 纯概念] Fleet 的 registered_cognitive_root_opens_with_the_native_private_owner 源码位于 registry_tests.rs 第 353 行，受 #[cfg(windows)] 限制。Linux 程序未列出该项，两轮均未执行。没有将它记作通过。此次未验证 Windows、服务派发、实际模型采用或生产网络。

## 独立恢复

[已验证] 在 ROG 另存 3 个测试二进制、1 个联合库独立消费者和 2 个检查点。runners.zip 共有 24,244,190 字节，SHA-256 为 feab75f39cfc9cca1214af2b85e6229e65f2a67e09d8dea48481ce6df82e7aa7。解压到独立目录并回读后，从每个测试镜像选 1 项再次运行，3 项均通过。另由恢复的消费者读取两个检查点，load11 的输出和先前记录相同。以上额外 3 次测试和 1 次消费者重放不计入前表。消费者验证的是协调器未决状态，不代表真实请求使用。

## 离线复核

在独立目录解压，运行 `python3 -IBO validate.py`，需要 Python 3.11 或以上标准库。检查 SHA256SUMS 后以普通与优化模式重算 verified.json。原始查询按分片保存。完整构建 BEP 留在主机，离线包保存选定 BEP 事件、索引、各文件摘要、原生日志及路径去标识对照。离线复核不需要执行 Rust 程序，也不会独立重放大规模编译。原始二进制和压缩实物另存于主机。
