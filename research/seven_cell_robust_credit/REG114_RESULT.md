# 同机优化构建完成全部交付，16 路仍超时

[早期八批失败](REG109_RESULTS.md) · [测试生命周期的修复](REG119_PROVIDER.md) · [正式两机对照](REG96_RESULT.md) · [同机重建](reg114_success.py) · [回放结果](reg114_verify.json)

与原同机开发构建相比，这次在 ci-test 上设 opt-level 2，用同一份 codex-rs 源树 cccead7ae1466f40fb228aa453cac84dae9a80dd 重新构建 CLI 和 Agentd。在此树中还没有加入后来的测试夹具释放修复。一次两路和一次 16 路都收到完整结果，各自通过 23 个离线变更拒绝检查。**16 路主窗口耗时 13.403953 秒，四秒验收失败。** 这组诊断没有再次交叉运行未优化二进制，不能归因到单独一处编译或源码改动。

## 同机测量的范围

运行端和评价端在同一台机器上各用独立限制组，均为 0.25 CPU、100 毫秒周期、2 GiB 内存、零交换和 256 任务，使用逻辑 CPU 1。主控在限制组之外。启用原空库模板、双评价和进程重启。任务仍是[合成输入](reg72_contract.py)，单批诊断不替换原预登记的[四对结果](REG96_RESULT.md)。启动与退出回收另计。

|路数|主窗口秒|全程秒|运行 CPU 秒|评价 CPU 毫秒|运行任务峰值|运行内存峰值字节|
|---|---:|---:|---:|---:|---:|---:|
|2|1.312988|1.515424|0.326057|2.897|32|83501056|
|16|13.403953|14.118102|3.305708|4.171|241|569462784|

16 路中，从运行端就绪计数点到 B1、B2、C 和完成帧发出前累计使用 1.793829、2.039442、2.773996、3.304459 CPU 秒。末次读数对应 3.305708 CPU 秒，期间有 130 次限流。到第一个 B 请求发出时，CPU 已超过四秒理想容量估计 1.025 秒。后续部分单独也需 1.511879 CPU 秒。即使把第一段的 CPU 减到零，在本次费用下仍不能过门。不能只靠降低评价端的代价或跳过冷读改善测量。

## 同树验证与复核

- 测试文件与 CLI 摘要分别为 9993c674d0fd23bb2868e5034b0986878c1812bdad028952bf0041b14567ff0a 与 2ad24dacb6255433caf0b1c9894164212ac054b75b85ab9f17c53b72e7d55ce0。使用独立输出目录，锁定依赖，离线，禁用增量，两路构建，四个测试线程，重试为零。CLI 构建及含构建的包测试各 4,907.69 和 4,433.49 秒，不能计为主动研究用时。
- [25 个测试二进制的清单](reg114_suite.json)与[核验代码](reg114_suite.py)。保留相同的 476 个参考用例并增加初始前沿测试。477 项通过、13 项跳过，测试执行 49.592 秒，日志有 104 个警告标记。核对了 JUnit 的用例集与逐条 PASS 记录。验证原始包清单还需要构建机上的二进制、原始日志和 JUnit。
- [两路全程](reg114_pilot.json)、16 路的[运行端与中转](reg114_actor.json)和[评价端](reg114_scorer.json)。复核器重组后先按完整原文件摘要检查，再比对 CLI、测试程序、阶段、时钟、版本和冷恢复输出。两个系统得到相同结果。所有回放均使用本轮原始输入。
- [中转](reg109_relay.py)和[服务时钟](reg109_peer.py)继续使用原来的配置。此前正式失败和原错误仍保留，测量条件不能证明生产服务已经启动自动学习。

复算已有交付记录。

~~~bash
set -eo pipefail
python3 -B reg114_success.py | cmp - reg114_verify.json
~~~

同树重新构建的核心选项如下。需要已有离线依赖和单独指定的新构建目录。

~~~bash
export CARGO_PROFILE_CI_TEST_OPT_LEVEL=2 CARGO_PROFILE_CI_TEST_DEBUG=0
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
cargo build --profile ci-test --locked --offline -p codex-cli --bin codex
HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/ci-test/codex" TMPDIR=/dev/shm just test -p codex-hepta-agentd --cargo-profile ci-test --locked --offline --test-threads 4 --retries 0
~~~
