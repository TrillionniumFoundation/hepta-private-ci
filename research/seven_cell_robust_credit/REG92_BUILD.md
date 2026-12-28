# 双机比较的候选已完成同树签名配置回归

[源树锚点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/463026415dd19cc6c093bb0b1e0f6e19aac48859) · [工程协议](REG96_PLAN.md) · [复核器](reg92_suite.py) · [清单及日志摘要](reg92_suite.json)

**477 通过，13 跳过，25 个测试二进制，0 次重试。** 测试阶段 38.007 秒，四线程。包含原 476 个执行标识，并增加 fresh_owners_check_the_same_external_frontier_independently。按每个二进制的完整清单、忽略清单、JUnit 及日志逐一取交集验证，确认忽略集合未变。记录 104 个警告标记。本次未执行 13 个默认忽略用例。该结果只使候选具备参加第 96 轮的条件。尚需按原协议完成两路预跑、四对 16 路的签收与时限核验。

## 固定对象

- codex-rs 子树 cccead7ae1466f40fb228aa453cac84dae9a80dd，独立工作目录与构建输出，运行前后核对子树。采用 signedcheck，同树 CLI 和单测文件 SHA-256 分别为 d464dc7d30e6b276438c8432d9b89dabfb893be89543fd3b1c1b433e6459e9d0、92fa27c7ac7d0d1869ec8d94e11b45f39513a3dc2a7b43e03082cec142202360。
- 与[参考](REG83_SUITE.md)的文件名可能相同，实际用不同目录和内容摘要区分。重新核对了参考 CLI 与测试文件。两端 15 份协议脚本和中转配置的验证结果摘要均为 091897533b8bdfbc706b21a14277ecb67af638ae6447c3153edf27711006c346，原预跑目录保留。
- 本轮用于固定第 96 轮原候选。后来的[测试生命周期修正](REG119_PROVIDER.md)另有测试树和独立的 478 项结果，不能混为一次回归。

## 中断和恢复

初次构建与第一次续编均未取得完整 JUnit。两份不完整日志的 SHA-256 为 7904908b25fee7e4fcf46837f5d01b17a7dba198f7f29bca63689a96d2a00e63、9e7c63a50269aa986e5339cd01cf9edc3c0a06d2b1f68ffd1bdc8b812190fffd。连接恢复后原工作目录无对应编译、运行或测试进程，没有重启已提交的服务测量。一次续编在启动 just 之前失败，输出文件为空。补全本进程的工具搜索路径，并核对 just 1.58.0、cargo 1.96.0、cargo-nextest 0.9.154 及各自文件摘要。构建任务数为一，最后一段含编译和测试共 1,275.72 秒。没有把前段中断计作工作时长或测试重试。

按原构建配置，在相应 Rust 工作目录执行下列命令。复核器还需要同一主机留存的参考 JUnit、两份构建日志与原生二进制。只下载数值清单无法独立重建运行现场。

~~~bash
HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/signedcheck/codex" TMPDIR=/dev/shm CARGO_BUILD_JOBS=1 just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~
