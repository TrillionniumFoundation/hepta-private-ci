# 同一 CLI 与 Agentd 子树的整包结果

[受测提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1f5c8f41899485f98e215260e9824a323360657b) · [定向运行](reg72_build.json) · [本轮复核](reg83_suite.py) · [逐二进制结果与跳过名单](reg83_suite.json) · [上次失败](BLANK_FULL_RUN.md) · [双机任务](REG72_RESULTS.md)

**本次四线程、零重试、真实 CLI 的 Agentd 包整套默认测试通过。** 25 个测试二进制，本次运行 476 项，通过 476 项，13 项按配置跳过。没有扩大到全工作区。日志与 JUnit 逐项对齐，另用受测二进制的只读列举功能核对运行与忽略集合。第 72 轮的原始实测继续使用当时记录的 CLI，不因这次重建而回填。

## 受检内容

本地索引复原的 codex-rs 子树为 c900ea4076c01ef2268afdc0066a858e373ea042。GitHub 受检树及之后的研究分支提交均核对了这个子树。工作副本其他目录未等同于整个 GitHub 根树。CLI 和 Agentd 同树，测试二进制 SHA-256 与原定向运行相同。日志摘要、测试名单和 CLI 哈希写入 JSON。

|ROG 阶段|用时|结果|
|---|---:|---|
|重建 CLI|3308.06 秒|退出 0，430,512,600 字节，76 个 warning 标记|
|整包命令，含构建|1217.32 秒|退出 0，日志中 104 个 warning 标记|
|其中测试阶段|38.164 秒|476 通过，0 失败，13 跳过|
|独立干净副本的包级 lint|473.40 秒|退出 0，122 个 warning 标记，自动处理两个旧文件|
|格式化|0.22 秒|退出 0，未增加差异|

上一版两次失败的 475 个用例名都在本轮，涉及的 12 个不同失败用例本轮均通过。新增一项检查两个旁路提案先于观测。上次失败的复现条件没有被唯一识别，单次通过不能证明消除了时序波动。测试阶段之前出现过主机内存与 I/O 压力，保留整包墙钟时间。

13 个跳过项包括四项预测资格、两项真实记忆计算、四项模型或实际认知服务、外部题目刷新、子进程入口和显式训练负载。仅凭包级通过不能宣布这些资格通过。此次没有重新运行独立签名场景，未改变 16 路限额失败的结论。

## 范围和复算

先执行测试。之后用独立目录恢复相同 Git 索引，确认 codex-rs 相同、状态干净，使用独立构建目录运行 just fix -p codex-hepta-agentd 和 just fmt。Clippy 改动 compaction_checkpoint_host.rs 中两处冗余闭包和 intelligence_cell_test_support.rs 中一个重复的 Send 约束。它们不在受测九个差异文件之内，与已有范围复核相符，未混入本轮提交。lint 日志仍有警告，包括 SQLite 方法提示。没有在 lint 后重跑测试。对现有测试二进制只执行列举以核对忽略项。fix 的日志 SHA-256 为 7ecad9086f254431801c314c89cca130aa24e3d4eb39b8aed67b12e4a565f3d3，fmt 为空输出。

Linux、offline、locked、两路 Cargo 构建，不启用增量。以下建测命令位于 codex-rs。TARGET 为本次指定的 Cargo 目标目录。复算程序从研究目录读取包含本轮 relay72Cli.txt、relay72Full.txt、relay72Full.xml 和[之前两次整包的留存文件](blank_run_review.py)的目录。新构建要重新记录日志与二进制身份。

~~~bash
set -eo pipefail
export CARGO_TARGET_DIR="$TARGET" CARGO_BUILD_JOBS=2 CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
export TMPDIR=/dev/shm HEPTA_TEST_SOCKET_TMPDIR=/dev/shm
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$TARGET/signedcheck/codex"
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~

~~~bash
python3 -B reg83_suite.py "$LOG_DIRECTORY" "$TARGET/signedcheck" | cmp - reg83_suite.json
~~~
