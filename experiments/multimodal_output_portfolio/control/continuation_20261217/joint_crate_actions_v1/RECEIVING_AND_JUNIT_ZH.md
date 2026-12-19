# 新 Actions 原件与 JUnit 收件门

唯一工程 event commit 是 e85af9ebb13b8cf3196f0061ab999da97b67c5a1；实际受测 Rust source 固定 e8732f21ade84a250128a8cf9a8cb3cf168d1da7 / tree baf1251583cd220da0e597e4580f5a049231a74e；base b451a9adf7e1eebbb81626a421815dee7c0ad61d。后续研究 HEAD 不自动继承测试结果。准备者未查询本 run API、未运行工程命令；ROOT 负责同一 run 原件回收。

1. 取得原 run/job 的 head_sha、event=push、run_attempt=1、workflow path、步骤状态与最终结论。只对该 event 原 run 对账，不手动rerun。保存原 API JSON、原完整 job 日志与原 artifact ZIP 的 size/SHA256。
2. 解包时先核 ZIP inventory、路径、重复项和 CRC，保留原包；再按 gate/artifact_manifest.json 对实际成员的原 bytes/SHA256/Git blob 逐件验收。该 manifest 不自覆盖，也不覆盖 outer workflow metadata 与被排除的 gate/work build cache；这几类不能冒充已受其覆盖。
3. gate/execution_receipt.json 必须实际 accepted、tests_passed、fmt_exit_zero、worktree_clean 都为 true，且没有 error/final_observation_error/cleanup未知。逐命令原记录应包含 just_test 与随后 just_fmt，实际 cwd=source/codex-rs，source/e873、base/b451、工具版本与24pins均一致。收齐 raw stdout/stderr、NUL tree/diff/status 和 final_diff_exit；逐条核原group_absent观测及错误；这不是收件时重新读取Linux进程状态。外层 success 或摘要 bool 单独不够。
4. 既有 nextest.toml Git b4d157a15341bce7a32d6a1eb7003787d3ede138：local继承default，原 retries=1；slow-timeout period=30s、terminate-after=2；local.junit.path=junit.xml。预期生成位置 gate/work/target/nextest/local/junit.xml；helper若真实存在会原字节复制为 gate/junit.xml。缓存目录不上传，故应检查复制件而非假称 ZIP 内有原 target 全目录。
5. 真正取得XML后再解析，不预设用例数量。记录根/suite的 tests、failures、errors、skipped、time，与实际 testcase 元素交叉核对；不要把嵌套 testsuites/suite总数重复相加。按实际XML属性和case键报告重复条目、最终failure/error/skipped及存在的重试/先前失败信息，并与 nextest 原 stdout/stderr 的总计/失败/跳过/重试逐项对账。不得从最终通过推出每个测试首次通过；也不虚构该版本XML中没有的attempt字段。
6. 缺JUnit时可以据原命令日志报告“该crate命令退出0”，但不能捏造逐用例全通过报告。硬取消/存储/上传失败导致的缺件保持缺件，不由预期源码补出。构建或测试失败时保留实际错误；没有test/fmt的日志不得写成Rust失败测试。
7. 此门只验证固定crate的真实测试与指定base格式。它不覆盖Clippy/just fix、Bazel、全workspace、新科学试验或全局NDU接受。后续只需ROOT交同一run原ZIP/manifest/JUnit与日志路径，即可纯读验收，不重跑源码。
