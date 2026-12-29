# 复核归档

依次合并各段，核对摘要后解压。离线步骤见下文。

~~~sh
sha256sum -c SHA256SUMS
cat part*.bin > replay.zip
echo '02643fd2d2fcb2f8766c4d9eac59ed724ebbc4ae386f9e70dac23564feae3c62  replay.zip' | sha256sum -c -
~~~

# 六包联合复验与同树可执行程序

[已实现] 私有分支 feature/hepta-chain-8d7d-ce49，提交 8b55e4b7b6cce47fc5825d29f8b66f8d045d5183，唯一父提交 8d7d743a8cce00a82eb8fce79445aab0b9f8cc85。保留上版 119 个路径，另加两个 Worker 调用参数修改，均未与这两段上游差异中的 116 条记录重叠。4 个 Bellman 源码路径物化，112 条研究与实验记录在 Git 索引中核实。全树 23,812 项，物化 23,088 项，724 项只复核对象及模式。原主线未修改。

[已验证] ROG 本地运行。46 个程序中 1,294 条通过，42 条跳过，零重试，nextest 报告执行段 195.429 秒。原 1,288 条按程序名和测试名全部保留，新增 6 个 moment_ndu 用例。独立 Neuron 旧回执的 387 个用例完全匹配。工作副本和保留程序置于内存文件系统，测试临时目录仍在 /var/tmp。执行器保留 CLI、Agentd、Worker、Cell 和本版的 B04 调用程序，同树硬件执行记录与离线核验分开。观察到的 54 个可执行文件含辅助工具，不等于 54 个测试目标。

运行 sha256sum -c SHA256SUMS 和 python3 -IBO verify.py。合并源码的脚本片段为 inmemory.py，仅用于追溯受控运行环境。完整测试、编译、Worker、Client 输出和程序清单封入 exact.zb64，离线脚本验证与原始作业摘要一致。

[未解决 / 纯概念] 发布后首次回读未出现托管 CI 记录。没有把该树与旧版 Bazel 结果或别的候选会话合并为产品验收，不代表生产采用。