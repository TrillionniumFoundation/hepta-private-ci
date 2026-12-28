# 同一 Agentd 子树在两种并发度下的整包复核

[受检提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4ee4e2b78dfc7393ea7d2182959eeedc5c594850) · [逐项差异与日志摘要](blank_full_run.json) · [核对程序](blank_run_review.py) · [此前的专项计时](BLANK_TICKS.md)

**两次整包都失败。** 此处的受检对象只含上一轮空库模板及其以前的修改，不含后续两次观察的开发版本。命令执行于 ROG。两次非重试运行的 test 名单、JUnit 用例和上一版整包全部 475 个测试名一致。13 项仍按原配置跳过。两次使用同一真实 CLI、同一 signedcheck 构建和同一版本的 nextest 启动脚本。临时文件与套接字目录位于 /dev/shm，没有启用样本模式。

|测试线程|通过|失败|跳过|执行测试阶段|
|---|---:|---:|---:|---:|
|4|468|7|13|218.922 秒|
|1|470|5|13|301.227 秒|

|四线程结果|串行通过|串行失败|
|---|---:|---:|
|通过|463|5|
|失败|7|0|

四线程运行中，四项 learning_fit、一次冷恢复、一次五代理守护进程重启和一次双代理队列恢复失败。日志有超时、观察器未持久化和真实队列内容断言失败。串行中出现两项发布测试失败、一次组合读超时测试失败、一次滚动升级退出失败、一次原生终态驱动失败。发布测试中的一个在签名检查点之后拿到零条评估记录，另一个在控制通道读超时。失败集没有交集，仍需独立干净运行。仅观察到高 I/O 压力，不足以区分真实状态竞争、主机停顿和超时之间的因果关系。

串行启动前曾重复传入 --no-fail-fast。仓库脚本已附加该标志，启动器退出 2，没有执行测试，前后 JUnit 文件相同。随后去掉重复参数，按原测试期限执行。未更改失败判据，保留两次整包的日志和 JUnit 摘要。命令的超时上限与每项内部的服务截止时间分开。

## 复核

CLI 的 SHA-256 为 `7d6f27b97a7c1173b5e268a3fd467a7d68fec3442b45f77110cec881cc981737`。codex-rs 子树为 `f2e6e41d97538458219fe93c2f4db61ebbc9c083`。使用同一主机受检提交中 codex-rs 的 signedcheck 目标目录，CLI 用 cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex 构建。每轮执行后独立保存 JUnit。日志摘要包含本地路径和时间形成的差异，新运行应另报结果。核对已有本地日志的程序在研究目录运行，入参目录包括两次运行各自的日志和留存 XML，以及启动参数错误的记录。提交到仓库的是摘要与逐项差异。

~~~bash
export TMPDIR=/dev/shm HEPTA_TEST_SOCKET_TMPDIR=/dev/shm
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$TARGET/signedcheck/codex"
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 1 --retries 0
~~~

~~~bash
set -eo pipefail
python3 -B blank_run_review.py "$ORIGINAL_LOG_DIR" | cmp - blank_full_run.json
~~~
