# 学习请求必须通过普通运行时的准入检查

[状态检查](../../codex-rs/hepta-agentd/src/state.rs)让参数与拓扑两条学习路径共用 automation_admission_ready。保留原本同一把锁保护的运行代次。除 Running、App Server 就绪、未隔离之外，还要关键存储、撤销、必要端口与全局准入均已就绪。协议、存储结构和授权来源没有改动。

[上游准入组合](ADMISSION_RUN.md)在独立旧基底验证过。本次在[已有宿主](COMMITTED_RUN.md)上单独移植学习准入改动，复用[先前重建](ADMISSION_MERGE.md)的测试。没有用另一棵树覆盖本分支已有的代次读取。仍需单独测试预算、清理和这条分支的宿主同时启用的结果。

## 可观测的行为

[回归测试](../../codex-rs/hepta-agentd/src/plasticity_runtime_admission_tests.rs)在每个子例重新建立实际文件账本、参数与拓扑写入方、登记表及锚点。夹具使用测试签署与有限授权。在已构造请求后单独关闭一项前置条件，启动队列所有者并分别送入参数及拓扑请求。8 次均得到 Unavailable。每次请求后及停机后将五个文件与初始字节逐一比较。没有发生持久内容变化。该测试不会证明并发撤销恰好落在检查和提交之间时也能撤回已发生的效果。

## 构建与复核

ROG 上使用锁定离线依赖及 signedcheck 配置。CLI 构建 1004.68 秒。Agentd 整包命令 1404.64 秒，运行部分 32.283 秒，433 项通过、13 项跳过。JUnit 433 项，错误、失败均为零。和之前的 432 项逐个比较，新增 1 项，无缺失。两份日志的 warning 标记数为 76、103。检查了 codex-rs 的 10603 个路径及 10474 个不同文件对象。

[运行清单](readiness.json)分别绑定原始测试树 7653c424 和格式化树 e7520c07。独立副本执行 just fix 与 just fmt，保留测试文件的换行及一个尾逗号变动，舍弃无关的 compaction_checkpoint_host.rs 修正。生产代码与测试时完全相同。格式化之后未重跑同一套测试。[核对器](readiness_check.py)从最终提交回退这两处测试排版，要求四个文件的前后摘要与整个测试子树均相等。可用 --logs 和 --cli 比对留存的日志、JUnit、CLI 和原始测试名集合。

~~~bash
REV=$(git log -1 --diff-filter=A --format=%H -- readiness.json)
python3 -B readiness_check.py "$REV"
cd ../../codex-rs
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/signedcheck/codex"
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~
