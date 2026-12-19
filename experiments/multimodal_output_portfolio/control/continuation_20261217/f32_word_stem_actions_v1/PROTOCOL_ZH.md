# F32 原字投影与 NDU 回归：固定两个完整 crate 工程门

状态：候选仅静态审阅、完整字节身份及文本差分，尚未 AST/import/编译/test/fix/fmt/候选执行。
ROOT 唯一审阅和推送触发；不重发既有门，不把既有 NDU 153/153 用于本次 source。

## 1. 固定源码和实际范围

source=925d28ba8460d035da489a6ea8a583b942d1a0a7，tree=20071745c4491097e07aee5d128bb2b8b0e45c20，base=7b34b68349dbfc167581f166f1772cc92c842468。
正常 Git compare 确认 base 是唯一直接父提交，ahead=1、behind=0；Rust 恰为三个量化层文件。
新增 f32_word_stem.rs / f32_word_stem_tests.rs，lib.rs 仅接模块和明确导出；工程 event 必须不同于 source。
第一层保留完整 F32 words，按明确 ties-even 转 Q24，并真实调用冻结的 MultimodalStem；仍 DENY_ALL。
没有默认 projector、producer 认证、校准、daemon 激活或动态 NDU 新主张，也未改变旧 cfg 或维度上限。
fmt/fix 可修改的原始集合只有以上三个 Rust 文件，NDU 源作为本次真实回归输入不允许被后处理修改。

197 个固定原件共 5,124,545 B：Neuron 的全部 91 个 src、8 个 tests/fixture、4 个 examples、21 个 fixture；
另有全部 54 个 NDU src，以及 19 个 Cargo/工程输入（含实际 Neuron BUILD）。
124 个 Neuron 文件按完整字节读入核 SHA/Git；binary fixture 通过正常 base64 文件接口读取，不解码或执行模型。
当前 NDU 53 个 blob 与已核旧表逐项相同；唯一 evaluator_tests 后格式化 blob 已本轮完整重新读取和计算 SHA。
197 项身份绑定及完整 NUL Git tree 不等于 197 文件的逐行语义审计；本次只对编译输入、调用、入口和新改动作相应阅读。
保持完整 .cargo、codex-rs、docs、scripts、Cargo.lock 及原 workspace；不建立替代小 workspace。
Neuron 的 include_bytes/include_str fixture 全部留在原路径，原 HCSN 权重/golden 不重建、不下载另一套替代数据。

## 2. 三个真实阶段及必要叶

1. just test --locked -p codex-hepta-neuron -p codex-hepta-ndu
2. 原 source 测试成功且工作树/pins 不变后，just fix -p codex-hepta-neuron
3. 保留 fix 的真实返回码与修改后，just fmt --base 7b34b68349dbfc167581f166f1772cc92c842468

实际 justfile 的 test/fix 接受 *args；test 使用原 scripts/run-nextest.py 和 unchanged local profile。
同一次 test 不添加 fixture filter、不修改 ignore/retry、不因已知用例成功删掉其他用例。
必要测试精确为旧 NDU 两叶加新 Neuron 七叶，完整名称在 RUN_ACTIONS.json；每叶必须唯一、未 skipped/error/failure。
旧两叶是 evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape 与 owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store。
先前 ROOT “旧六 required”是其他源码计数与 gate 清单的混淆，已明确更正；原 stem 文件实际有五叶，不虚构第六叶。
旧 NDU 153/153 是别的固定 source 和实际运行；本门两个 crate 的合计 case 数必须从本次 JUnit/nextest 原件确定，预留 unknown。
原 #[ignore] 和正常平台条件保留，不能把 XML 中无 skipped 扩称所有源码测试均执行；完整 stderr 一并保留。
原 JUnit 位于 source/codex-rs/target/nextest/local/junit.xml，不随外置 CARGO_TARGET_DIR 改址，原有 XML 则拒绝。
一份完整原 XML 只复制一次，含全部属性与重试/失败/部分结果；必要叶以唯一 leaf 匹配，同时保原 name/classname。

## 3. 执行预算与清理

| 层次 | 上限 |
|---|---:|
| GitHub job / gate step | 45 / 36 分钟 |
| 共享 command 准入与等待窗口 | 2040 秒 |
| test / fix / fmt | 1200 / 600 / 120 秒 |
| short / owned-group cleanup / final capture | 30 / 2 / 90 秒 |
| 单份 source file / 单阶段 source snapshot | 8 / 64 MiB |

所有上述执行时间、文件字节与观察准入预算逐字沿用旧 153 门，不因增加第二 crate 自动扩大。
每命令还受剩余 command window 减 5 秒限制；final capture 从 finally 开始另有 90 秒窗口，清理仍计在实际外层时间。
2040 不是整个 Python 程序的硬总时限；哈希、JSON、快照和发布受实际 36 分钟 step/45 分钟 job 边界，强取消仍可能缺最终原件。
为完整保留两 crate 的 197 个固定文件，snapshot 路径条数从旧 160 改为明确 224；仅证据条数容量，64 MiB 字节门不变。
这项容量变化不加运行时长/内存/CPU 配额，不将原 70 项表错误沿用为新源码完整身份表。
正常退出或超时均观察本轮独占进程组，TERM/KILL 2 秒清理未确认即不准下一命令；不终止其他任务。
单线程 build/nextest/RUST_TEST_THREADS=1；这不是 OS CPU quota。self 与 reaped-child CPU/maxrss 分别记录，RSS 不相加。
8 GiB free-disk 是开跑前观察，不是预留或峰值保证；没有严格物理内存或聚合 CPU 上限主张。

## 4. 已读依赖、来源和失败保全

固定 ubuntu-24.04、CPython 3.12.16、Rust 1.96.0、just 1.51.0、nextest 0.9.143 及原 pinned actions。
完整 Neuron src/tests/examples 文本搜索未发现 cargo_bin/CARGO_BIN_EXE/codex CLI 调用；唯一 Command 是 journal 测试重新启动 current_exe。
该实际 parent/child 范围已读；NDU 当前源同已核调用范围，故没有额外 codex CLI 预构建，也不假造二进制 env。
若实际构建暴露另一依赖，只收完整真实失败；不静默安装、补 build 或重试，更不挤出原 whole test 范围。
TMPDIR/TMP/TEMP 为普通 mkdtemp 生成的短 /tmp/ht-* 私有路径；核当前 UID/权限/非 symlink/≤24B，完整记录实际路径。
独立 Cargo home/target，保留正常工具版本/位置原件并显式固定 rustc；拒绝旧 helper 原有执行覆盖环境。
root AGENTS 已按固定 source 复核；正常目录与精确 404 未发现新 gate 路径祖先的嵌套 AGENTS。
完整 base diff/owner guard、源码 Git tree/pins、工程 event 与 source 分离身份均在命令原件中复核。
测试后必须 clean 且全部 197 pins 原字不变；fix/fmt 后保完整前后原字、所有 RC/stdout/stderr、binary diff 和保护行检查。
postprocessed_content_tested 始终 false；不在 fix/fmt 后再跑测试并算作原 source 成功。
后处理越过三个 Neuron 源、修改 DENY_ALL/grants_any/cfg 或出现 untracked 都失败，同时尽量保留原件，不偷偷抹除改动。
原 manifest 排除 build/cache/tmp；source、各阶段、命令、JUnit、receipt 与外层 workflow 原件全保留。
独立新 RUN_ACTIONS 路径、新 concurrency，cancel-in-progress=false、run_attempt=1；旧队列、失败和成功任务全部保持独立历史。
