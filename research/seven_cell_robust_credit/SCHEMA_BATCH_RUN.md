# 合并核验查询后的整包复核

[六个改动文件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cf4145074e39e9816dd75623e21952cb3ec8edc6) · [测量与改动理由](SAMPLE_TICKS.md) · [执行记录](schema_batch_run.json) · [核对程序](schema_batch_run_check.py)

**Agentd 新构建的命令行和同一子树的全包测试通过。** 475 项通过，13 项跳过，JUnit 的 475 项均无失败或错误。原始日志中按目标和用例名去重，前 12 份结果的并集为 475 项，与本次通过集合相等。通过集合相等只验证用例标识，不能替代断言内容审查。两版 26 项定向集合相同。两次改正后的 Evidence 包均有相同的 142 项通过、1 项跳过。核对包含原 4 项失败和中间版本 3 项失败的名称，它们都出现在最终通过集合。

|项目|核对值|
|---|---|
|命令行构建|1177.93 秒|
|CLI SHA-256|f7041d8b89387ce049b333cbba6d8a2d94428a0f64e8314f3f03d7a8f147d514|
|Agentd 的 nextest 窗口|37.704 秒，另有测试构建时间|
|codex-rs 子树|8eebeb35077daf024df98989ae196e8659674d1f|
|跟踪路径 / 不同对象|10630 / 10501|
|通过名称集合 SHA-256|c342a6aba6904c80c5eb4f4fc0e3af62ba2d8e79f8f0268dadfe44c87f062d91|

重新从远端按提交获取子树，与本次测试的 Git 索引相符。逐项核对了测试工作副本的路径、内容、六项更改、CLI、12 份早期记录、本轮日志和 JUnit。分别对相同来源的独立副本执行两个改动包的 just fix 及 just fmt，均返回成功。工具建议的两项修改没有带进测试树。一处是已记录的 intelligence_cell_test_support.rs 冗余 Send 限定，另一处是范围外的 compaction_checkpoint_host.rs。构建仍有警告。测试目录的命令行与另存的受限采样程序有独立的摘要。此处未取代服务总时限、基准比较、生产接线或全仓 CI。

本目录第一行验证 Git、历史摘要与记录之间的对应。第二行还需要实际运行主机的日志与 CLI，原始日志可能含本地路径。LOGS 下保存 account36/codex-rs/target/nextest/local/junit.xml 和记录所列各日志。后两行说明编译和运行方式，须在仓库的 codex-rs 下按同一构建配置执行。

~~~bash
python3 -B schema_batch_run_check.py cf4145074e39e9816dd75623e21952cb3ec8edc6
python3 -B schema_batch_run_check.py cf4145074e39e9816dd75623e21952cb3ec8edc6 --logs "$LOGS" --cli "$CLI"
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
HEPTA_COGNITIVE_TEST_CODEX_EXE="${CARGO_TARGET_DIR:-$PWD/target}/signedcheck/codex" just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~
