# Dataset currentness：固定 learning-ledger 全包工程门

状态：候选未执行。完成正常 Git 原件读取、哈希与纯文本差分；没有 AST/import、Rust 编译、测试、Clippy、fmt、H 或 ref 操作。
ROOT 审阅后唯一正常 push；既有 NDU、Bellman、Agentd、缓存门不覆盖本修复。

## 1. 固定源与实际依赖

source=4989800740e6e2935a5f4c2c3973fa960e23717c，tree=fb4dc3e4633a357f8d963f990d8edb15192cc1ab。
base=f60f82132080aec361d4d1c40734c493c015d8c0，是实际直接父提交；工程 event 必须另从 checkout 和 GITHUB_SHA 核对。
四个 Rust 变更为 production.rs、production_dataset_currentness.rs、production_tests.rs、dataset_currentness_tests.rs。
新私有准入函数只收紧 dataset 使用时的已确认 frontier；构造、正常追加及精确恢复入口保留。
测试须证明未确认数据拒绝、原签名 operation 的恢复不重新追加，以及已确认 correction 继续使旧 dataset 失效。

64项固定输入共1,220,547 B：45个本 crate src、1个原 example、5份相关 crate Cargo、root AGENTS 与12项工程输入。
45件完整取字节及字面搜索不等于45件全文语义审计；本门保存这些固定输入，并在完整原 Git workspace 上运行。
实际正常依赖涉及 intuition、memory-retrieval、hepta-types、cognitive；不以手造小 workspace 代替。
逐文件检索实际 Command/current_exe/cargo_bin/include 路径，生产及 segments 测试的外部子进程是自己的测试二进制。
可选 ack-only-recovery 测试也使用 current_exe；本门不启用该 feature，不把未选择的测试算通过。
example 的主函数会调用 git rev-parse；原 Git 工具保留。正常本门没有启动该 example 的命令。
本范围未发现测试需要独立 codex 业务 CLI 的证据，因此不引入另一 CLI 构建或伪造 CARGO_BIN_EXE。
完整 .cargo、codex-rs、docs、scripts、原 Cargo.lock 与根文件照原 source checkout；完整 NUL tree 随原件保留。

## 2. 三条真实命令与测试选择

1. just test --locked -p codex-hepta-learning-ledger
2. 测试 exit0 且 source/pins 未变后，just fix -p codex-hepta-learning-ledger
3. 保存 fix 原返回码及变更后，just fmt --base f60f82132080aec361d4d1c40734c493c015d8c0

实际 justfile 的 test/fix *args 支持上述范围；test 使用原 run-nextest.py、local profile 和 --no-fail-fast。
没有新增过滤、忽略、skip 或 retry；原 local profile 的默认 retry=1 保留，完整原 JUnit 保存其真实结果。
两项必要测试必须在原 JUnit 各唯一且非 skipped/error/failure：
- production::tests::dataset_currentness_tests::dataset_use_waits_for_exact_acknowledgement_and_recovers_without_reappend
- production::tests::dataset_currentness_tests::acknowledged_correction_still_invalidates_the_old_dataset_after_recovery

正常默认 features 不包含 qualification-legacy-write/qualification-ack-only-recovery，门不擅自扩成全 features 验收。
原 production::tests::growth::signed_product_history_curve_append_lookup_reopen_and_exact_retry 已有 target-host 专用 #[ignore]。
本门保留该原声明，不新增 --ignored，也不把该用例当已运行或通过；所有正常被选择的测试仍须使 just test exit0。
静态识别137个默认域 #[test] 声明（含上述1个 ignore）只是源码观察，不是实际发现/执行数；43个 feature 条件声明另账。
实际 case 数、skip、retry 与两个必要项只从本次完整 JUnit 认定，不用这些静态计数作为假定成功条件。
JUnit 路径是 source/codex-rs/target/nextest/local/junit.xml，不随 CARGO_TARGET_DIR 改变；已有旧 XML 则拒绝。
原 XML 一次完整复制并核原字身份；解析失败也保留原件或已复制的 partial，不伪造通过。

## 3. 有限资源与生命周期

| 层次 | 固定上限 |
|---|---:|
| GitHub job / gate step | 45 / 36分钟 |
| 共享 command 准入与等待窗口 | 2040秒 |
| test / fix / fmt 单命令 | 1200 / 600 / 120秒 |
| short / cleanup / final capture | 30 / 2 / 90秒 |

这是沿已审 NDU 单包门的有限合同，不预言冷编译或全部测试一定在窗口内结束。
每条命令另受共享剩余减5秒限制；Python 哈希、快照与发布不全属于2040秒硬时限。
外层36/45分钟由平台实际约束；setup/upload占job，硬取消、IO或磁盘失败可能留下不完整终态，不能保证always上传必定成功。
原 TERM/KILL 仅作用于本次 owned 进程组；清理观察未确认 absent 则不准进入下一命令。
CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 都为1，不等于物理CPU quota或RSS硬上限。
self/reaped-child CPU 与各自 maxrss 分别记录；峰值不相加，未回收后代及外层安装成本不冒领。
8GiB free-space 仅启动时真实观察，不是预留空间或峰值承诺。

## 4. 环境、源码变化及原件

ubuntu-24.04、CPython3.12.16、Rust1.96.0、just1.51.0、nextest0.9.143和四个 action commit 保持原门固定身份。
拒绝继承执行覆盖项，显式绑定已观测 rustc；独立 Cargo home/target；不改全局工具环境。
TMPDIR/TMP/TEMP 使用正常 mkdtemp 生成的私有 /tmp/ht-*；核UID、非symlink、权限与长度≤24B并记录实际路径。
临时目录内容不归档；不删除未知目录，不把这个环境接线当产品代码修复。
root AGENTS 原文固定；本次 workflow/experiment 父路径的嵌套 AGENTS 正常读取均404，既有 crate 祖先检查范围保留。
完整 source/base NUL diff 必须只有四个指定 Rust owner；所有64针在真实 tree 及磁盘逐项核对。
测试后全部 source/pins 不变；fix/fmt 仅准改四个指定 Rust；DENY_ALL、grants_any、cfg原行保留，任何额外变化失败并保全。
postprocessed_content_tested 恒false；后处理字节必须独立审阅，不重测后冒充原 source 的测试结果。
三阶段真实 returncode/stdout/stderr、完整 JUnit、before/after/final 原字、binary patch、工具版本与平台 metadata 均保留。
Cargo缓存、target和tmp不上传；所存64针并非声称把整个外部依赖下载都归档。
新独立 workflow 只监听本目录 RUN_ACTIONS.json，concurrency 不取消其它运行，原 attempt==1 门保持。
没有 dispatch/rerun/ref 操作；失败先取回实际证据，再由ROOT决定必要下一步。
