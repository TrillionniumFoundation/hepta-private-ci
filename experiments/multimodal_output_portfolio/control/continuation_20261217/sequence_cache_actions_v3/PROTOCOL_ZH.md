# 固定 f6 缓存双 crate 工程门 V3

状态：源码候选；未 AST/import、编译、测试、Clippy、fmt、H 或 Git ref 操作。ROOT 审阅后才可唯一正常 push。
这是有真实失败依据的新工程合同；不修改旧 run、旧 receipt、旧 source，也不把六个必要测试曾通过说成旧完整门成功。

## 1. 固定源码与真实失败

source=f6c34307bdd884b577783bac6e5617779eaaaae9，tree=d0f02b1772c101b8aea870df5e1fe3b1b362dfce。
base=c3955df63675bcfdb759974d914d585e21980731，真实祖先距离5；完整原 workspace/Cargo.lock 保留，不建立替代小 workspace。
旧 cache V2 run50335953407/job155275664316 的全 ZIP 为1,021,398 B，SHA256 8c714eefbe22e33076da6f2ce28864a64e20ee865b9f6771fcf775ad6e9669f9。
原ZIP Git467954673b17494d8959e0a5f6f11ad9cb6d0455；完整只读接收报告d6d7460be27a83d312bb9f0bf677c0da5a270e1a。
旧编译实际成功，日志19m46s；整体 just test 在1200.051584秒超时、exit143、进程组消失。
原201/236已完成：200 pass、1 fail；另原profile1 skipped、35未跑。六个新增cache测试真实PASS，但完整门失败、fix/fmt未开始。
唯一已完成失败为 native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone，两次原profile尝试均找不到codex。
本版不把任何其他异常猜成该根因，不把旧owner的wiremock或SUN_LEN错误混进本cache实际结论。

## 2. 最小正常环境修正

新任务独占 /tmp/ht-*，由正常 tempfile.mkdtemp 生成，核本UID、非symlink、私有权限和路径≤24 B。
TMPDIR/TMP/TEMP 全指向该实际短目录，回执保存path/uid/mode；不创建冲突共享固定tmp，不删除未知目录。
短tmp内容不上传，与此前排除work/tmp相同；保留至CI job正常生命周期，不宣称其中内容已独立收件。
同一固定source、同一全workspace和同一独立CARGO_TARGET_DIR先实际运行：
cargo build --locked -p codex-cli --bin codex
完整build stdout/stderr、真实returncode、时间与group状态保存。成功后核实际regular executable的全字SHA/Git/大小与stat稳定，再运行该path --version。
只有以上成功才设置 CARGO_BIN_EXE_codex 为该实际文件；拒绝继承另一binary、release identity或Bazel runfiles绑定。
CLI内嵌身份仍ordinary unbound；源码联系来自固定checkout/真实构建命令/原binary hash，不能冒充发布签名。
最终再全字核binary不变。ELF本体留在排除的work/target，不把hash称为已接收完整二进制。

## 3. 正常命令和验收

1. 显式同source构建CLI，保before_build、before_test固定源快照。
2. just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host
3. 测试成功且source未变，保完整原JUnit，再运行 just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host
4. 记录fix真实返回和patch；在限定源码范围内运行 just fmt --base c3955df63675bcfdb759974d914d585e21980731
5. 两者均须exit0；保after_fix、after_fmt、final原字及完整binary patch。不得在后处理后重测并归给原source。

实际 justfile 的 test *args、fix *args 支持两个-p，仍用仓库原run-nextest/local profile与原自动retry，不增加测试过滤。
所有六个新增cache fixture必须在JUnit中唯一、真实pass且非skipped/error/failure；另明确要求上述旧native失败fixture真实pass，不删除它。
只按unique leaf匹配并保name/classname全部原属性；不凭预计Rust模块路径代替实际JUnit，也不虚填全crate总数。
完整JUnit固定源路径 source/codex-rs/target/nextest/local/junit.xml，不随CARGO_TARGET_DIR移动；拒绝测试前已有XML。
错误/超时也尽力一次完整复制XML及原logs，保.partial/preparing；来源/复制失败不伪造完整标记。
postprocessed_content_tested 恒为false，gate_passed只绑定原source测试和随后required fix/fmt流程。

## 4. 新有限预算及其含义

| 层次 | 上限 |
|---|---:|
| GitHub job | 90分钟 |
| gate step | 79分钟 |
| 共享绝对command准入/等待窗 | 4500秒 |
| build_codex单命令 | 1800秒 |
| just test单命令 | 1800秒 |
| just fix / just fmt | 600 / 120秒 |
| short / cleanup / final_capture | 30 / 2 / 90秒 |

这是ROOT依据实际18–20分钟冷编译接受的新预算；不是追改旧1200秒结果，也不预言新门必通过。
每命令取自身上限和剩余绝对窗减5秒的较小值；4500秒包括build、version、test和Git命令，不是四个独立累计放大窗。
Python哈希/快照/发布并不受同一严格4500秒计时；外层79/90分钟仍是实际硬边界，须原平台终态核实。
setup与上传也占job，硬取消或平台故障可能缺最终receipt/artifact；always上传不是无条件完整保证。
CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS=1，继承Rust1.96.0、just1.51.0、nextest0.9.143、CPython3.12.16。
这些线程配置不是物理CPU quota或总RSS强限；self/reaped-child CPU和各maxrss分别保存，不把峰值相加或冒领未回收后代。
进程组仍2秒TERM/KILL并观察absent；清理未知则禁止后续命令，不启动额外test/fmt。
8GiB磁盘只作准入观测，不是预留或构建峰值保证。

## 5. 来源、补丁与唯一事件

34源针共778,174 B：旧30项tuple不变，新增实际f6的CLI Cargo/build.rs、cargo-bin与build-identity四源；六个产品Rust身份保持不动。
新构建可能需要编译数据，source sparse为完整 .cargo/codex-rs/docs/scripts；MODULES.json及module_catalog.rs原两针继续保留。
完整NUL ls-tree与base..source变化清单仍验仅六个Rust formatter owner变化；pin表不冒充全部传递依赖逐件语义审计。
原root AGENTS faa57cc完整身份相同；原tree范围只有不相关tui/bottom_pane嵌套AGENTS，本次不修改其源码。
fix/fmt只能改六个固定Rust文件且不改DENY_ALL/grants_any/cfg行；其他tracked或untracked变化失败并保实际patch，不删测试/权限。
新workflow只由sequence_cache_actions_v3/RUN_ACTIONS.json触发；独立concurrency且cancel-in-progress=false，旧门与其他job不动。
engineering checkout绑定实际event SHA，source另固定f6；工程发布头不能代替测试source身份。
新workflow/helper/source原字、完整raw日志/阶段RC/所有source前后/原JUnit/平台metadata都保留；Cargo缓存、target与临时内容明确排除。
没有源码科学变更，没有模型/RNG实验，也不继承Bellman/privateV2/旧cache的成功或失败作为本门结果。
