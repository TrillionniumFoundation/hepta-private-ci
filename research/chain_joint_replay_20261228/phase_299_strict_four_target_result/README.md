# 299 严格双锁下四项原生构建与归档核对

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel299primary.zip
echo "5d545a66dda9dde08ae63ba1755d8f74a6c71f404c3c50ec0cbbdda734426e53  bazel299primary.zip" | sha256sum -c -
~~~

# #299 严格四库构建和物理留存

[已验证] 私仓 8b55e4b7b6cce47fc5825d29f8b66f8d045d5183，树 2a16934a1858beaec3a866a0193c14d663d655be。公仓依赖 878b8f9bbdd03b642ff9745283126232fa83210e。联合树索引 23,812 项，独立物化 23,088 项，研究与实验资料 724 项仅索引。完整源树差异证明另见 bazel299proof.zip。

[已验证] ROG 原生 Bazel 9.2.0，MODULE.bazel.lock 格式 28，Cargo.lock 同步核对。严格锁模式，两个作业，禁用远程执行、磁盘及远程动作缓存，复用本地工具及外部依赖。通过的目标为

- `//codex-rs/hepta-fleet:hepta-fleet`
- `//codex-rs/hepta-neuron:hepta-neuron`
- `//codex-rs/hepta-agentd:hepta-agentd`
- `//codex-rs/hepta-infer-worker-host:hepta-infer-worker-host`

[已验证] H 主作业 1a2c193b198-49c7-15249 退出 0，严格构建 14,135 个动作，包括 2,958 个 internal 和 11,177 个 processwrapper-sandbox。Bazel 原日志报告耗时 7,949.636 秒。4 个主目标在构建期间各自独立复制。核对终态及三路回读，另记录 1,024 件持有文件、13 个归档中 221 个成员。保留 19 份过程记录、4 条 Bazel 警告及 4 条 Rust 诊断。数目与摘要见 validated-299.json。

## 离线复核

解压到独立目录，运行 `python3 -IBO validate.py`。复核文件清单、两份 H 终态、路径去标识对照和普通及优化模式下的四目标判定。Python 3.11 或更高版本标准库即可。四库的路径和字节数与 BEP 摘录逐一匹配。本包保留事件摘录、主机回执、清单和归档成员摘要，未收录原始数 GB 产物和原始 BEP 全文。物理回读是当次观察，离线程序验证其证据关系。

[未解决 / 纯概念] 不用本包证明单测通过、跨版本缓存命中、真实 Hepta 使用或生产验收。消费者执行、压缩解压回读和单测结果分别留证。
