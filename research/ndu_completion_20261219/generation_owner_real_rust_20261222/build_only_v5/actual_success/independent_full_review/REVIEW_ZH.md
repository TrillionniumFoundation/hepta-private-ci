# Rust v5 实际构建与八例测试：完整结果独立核收补充

## 结论与范围

本次已完整取得同一原始 RESULT 的全部 6,025,693 B，逐片核 SHA 后拼接，完整 SHA256 为 fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd。此前报告因传输未齐而保留的 source_tree_after 尾部、source_tree_before、test_executable、tests_receipt 和末端 wall 字段缺口，现在均已闭合。未发现与原有限构建/八例合同冲突的新确定问题。

该结论支持：固定真实 codex-hepta-ndu crate 在原 Cargo.lock、离线依赖和 Rust/Cargo 1.96.0 下实际编译，实际产物执行固定八例且全过。它不建立真实神经后端调用、物理 MAC、decoder 完成、反事实支持或完整策略列生产。

本补充保留前一 partial 报告及其读取记录，不改写当时的缺尾事实；只撤销“本独审尚未收到全部 RESULT”的当前限制。全部操作为 Git 文件读取、base64 解包、字节哈希、已保存 JSON 身份比较及文字审核。没有新 H、Cargo、测试、模型、安装或 Git ref 写入。

## 原运行与完整原件

- 仓库：TrillionniumFoundation/hepta-private-ci。
- 完整原件发表 ref：16e09e53ce079916997a5bb29e9bf5956d61961f。
- 路径前缀：research/ndu_completion_20261219/generation_owner_real_rust_20261222/build_only_v5/actual_success/。
- H：1a2ab434c79-d253-22c60；请求摘要 ccbbf550a53d80f37e98cfbd5a25e827558280c76c0bba555414cba78f2150fd。
- 已完整读取的 H 原件给出整数 exit_code=0、complete/durable/terminal 三真、双 EOF 241/0 B、无 timeout/cancel。
- 原始路径：/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json。
- RESULT：6,025,693 B，SHA256 fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd。
- FULL_RESULT_RECEPTION.json：2,140 B，SHA256 77aba59e60ec865b7154d840f1eb23c4a74e35039b83d480808476c657a365b1，Git blob 5977d1dbb3227eba6225e5f547990c714be4db81。

前七片沿用本独审已持有的完整原片，不重复传输；新增只读 part008..012 与 reception 六件。十二片原始区间严格连续覆盖 [0,6025693)，没有缺口、重叠或摘要补字。新增五片分别覆盖 3,670,016 起的 2,355,677 B。完整拼接 SHA 与原件 pin 相同，且与此前已解析的 28 个完整前缀字段逐项相同。Root 的 gzip 传输不是新编译；本独审不以 gzip 说明替代最终原始字节 SHA。

超过 JS 安全整数范围的原始 metadata 整数以精确十进制文本保存，不经浮点再序列化。READ_IDENTITIES.json 列出十二原片的编码和解码 pins、六件新增读取、原 partial 三件及原十份命令原件引用。

## 新闭合的完整源码观察

完整 RESULT 的 source_before/source_after 各 72 项，全部路径、bytes、SHA 相等；另与已核 SOURCE_FREEZE 的完整 72 项一致，总声明读取字节 17,203,992 B。此前 partial 审已完成该表，新完整结果逐字段确认没有变化。

source_tree_before/source_tree_after 各 10,453 项，现在完整逐项比较，键集合、Git mode、bytes、SHA 全同；保存的树文件总字节为 110,221,293 B。没有把目录项数量代替内容身份比较，也没有把缺失尾部推定为一致。

这里独立核的是保存的完整 before/after 内容身份表与其原 RESULT 字节；没有在本轮另开 10,453 个物理源文件重新哈希。原物化、source-freeze 与补丁的上游准入仍按各自真实 H 和独审范围引用。没有合并主分支，也没有改 BUILD/Cargo/锁文件以迁就测试。

## 真实编译产物与八例执行的接合

compile_real_crate 的固定命令是原 cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 2 --message-format=json。五份命令回执全部 actual returncode=0、双 EOF、wait 返回、ECHILD 和 process_group_absent 为真，first_error/cleanup_error 均空。

完整编译 stdout 81,806 B / 2f7e80503b7f7819723b2343bfb8bd66d3985a9c6092097c2401a6ff5bbe6914 已在前审独立完整读取，含 83 行：70 compiler-artifact、12 build-script-executed、1 build-finished success=true。不是只凭 stderr 的 Finished 字样判断编译成功。stderr 的 unused imbl patch 警告保留，未据此修改 Cargo.lock 或重跑。

唯一对应真实 crate 的 test artifact：

- manifest：/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/checkout_v1/codex-rs/hepta-ndu/Cargo.toml。
- target source：同 checkout 的 codex-rs/hepta-ndu/src/lib.rs；edition 2024、lib target、test=true、ci-test opt_level=0。
- executable：/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/execution_assets_v1/target_v5/x86_64-unknown-linux-gnu/ci-test/deps/codex_hepta_ndu-9235140a1a1a3e8d。
- 运行保存的 executable pin：7,313,008 B / 00c7657c45738efc9b329f6ec9cf3677b24f0af413a6021547e6271e18cec4a6。

完整 RESULT.test_executable.compiler_artifact 与前审全 stdout 的实际 artifact 相接，且 tests_receipt.argv[0] 是同一路径。完整 RESULT.compile_receipt/tests_receipt 与已单独发表并全文读过的回执完全相等。本独审没有另读 7.3 MB 可执行文件正文，因此 executable 内容 pin 的资格明确来自固定 runner 的实际保存观察。

八例调用只有过滤前缀 generation_completion::execution_evidence::tests::，并固定 --test-threads=1 --color never --format pretty。完整 stdout 1,101 B / 33c1dd0d5798d0426fd9400d3b357d892cb8554ed55243d2f438b4aca83a63af，八个名称逐项与 CASE_PLAN 和 RESULT.actual_tests 一致：

| 用例末名 | 实际结果 |
| --- | --- |
| admitted_model_projection_preserves_float_words_and_separates_context | ok |
| begin_records_the_returned_decision_and_actual_post_state | ok |
| completed_handshake_retains_all_transitions_but_not_decoder_authority | ok |
| indeterminate_stop_preserves_begun_charge_and_has_no_completion | ok |
| maximum_admitted_horizon_has_exactly_66_successful_transitions | ok |
| one_realized_branch_never_becomes_counterfactual_support | ok |
| readonly_plan_does_not_fabricate_an_event | ok |
| rejected_api_calls_do_not_become_success_events_or_erase_spending | ok |

实际结尾为 8 passed、0 failed/ignored/measured、179 filtered out，测试自身显示 0.01s。未把 179 个未运行测试计作通过，未用旧 Python 40 例替代 Rust build。

## owned 缓存与配置两遍

完整 RESULT 的两遍 owned_cache_checks 各 1,278 行；每个原 relative 都 read_attempted/read_returned=true，expected/observed bytes/SHA 与原成功物化清单一致。第一遍完整建立 run metadata，run_before 和 matches_run 留空；第二遍逐项与第一遍 metadata 严格相同，不重新设基线。两遍原文件总字节各 159,399,464 B。

1,268 普通单链接和 10 对固定 owned pack/idx hardlink 均在原白名单；每对两个 owned 名称闭合、nlink=2、inode/bytes/SHA/metadata 一致，十对彼此分离，首末也一致。每遍对十个 alias 另计 77,310,790 B，合计 236,710,254 B，未因 inode 相同省略原账。

全部 2,556 个缓存行和两个顶层 pass 都保留 personal_current_read_attempted=false、personal_current_observation=null。个人路径及原 stamp 仅为物化历史，当前运行输入是已物化 owned 快照。没有将原个人 fiat-crypto 缺件吞成成功读取；该 owned 原件仍为 600,542 B / 64cd1e32ddd350061ae6edb1b082d7c54915b5c672c389143b9a63403a109f24，实际两遍通过。

每遍配置门均完整，12 个固定配置文件共 3,495 B、29 个固定缺省位置、339 次 lstat，完整首末记录相同。只覆盖已冻结正常 Cargo/Git 配置范围，不宣称 OS 级隔离任意 build script。

唯一允许 symlink 为固定 nucleo commit 4253de9faabb4e5c6d81d946a5e35a90f87347ee 下 matcher/LICENSE→../LICENSE。实际 ls-tree 两行保留 mode/blob：matcher/LICENSE 为 120000/ea5b60640b01f74e295037aa8a6b7d4ea278a739；LICENSE 为 100644/a612ad9813b006ce81d1ee438dd784da99a54007。本轮没有扩大 symlink 许可，也没有跟随任意外部链接。

## 费用、收尾与原失败保留

| 命令回执 | elapsed_ns_before_receipt | stdout / stderr B |
| --- | ---: | ---: |
| rustc_version | 7,443,206 | 196 / 0 |
| cargo_version | 12,807,351 | 339 / 0 |
| nucleo_license_tree | 3,676,428 | 130 / 0 |
| compile_real_crate | 14,856,940,634 | 81,806 / 2,674 |
| eight_owner_tests | 53,278,006 | 1,101 / 0 |

完整结果首次闭合 wall_ns_before_result=20,537,677,447；它是写最终 RESULT 之前的程序计时，不是全 H 最终 wall，也不是 CPU 计时。全部五阶段 completed，first_error=null、cleanup_errors=[]；无失败被补成通过。

磁盘 root 仍是旧 execution_assets_v1，保留旧失败 target 并纳入本轮 target_v5。18 次采样完整，峰值 538,290,832 B；最后 strict_closed_scan=true，12,114 entries、2,633 dirs、9,481 regular paths，共 526,341,934 B。唯一 symlink 10 B，followed_symlinks=0。低于原 2 GiB；这是按名称保守计费的采样/闭合扫描，不是任意瞬间的原子峰值保证。

bootstrap_IO 为 22 次 / 228,387 B。RESULT.IO 是读 2,314,976,792 B / 70,342 次、写 9,836 B / 15 次；IO_before_result 是读 2,321,002,271 B / 70,349 次、写 6,035,315 B / 16 次。读差 6,025,479 B / 7 次对应 PRE_RESULT 保存读回；其后最终 RESULT 写/读不能倒填进这个快照。该账是 Python byte_inputs 显式 IO，不包括 Cargo 内部全部 OS IO。

原 8 GiB/200,000 读、1 GiB 输出、2 GiB owned 磁盘，以及 H600/工作540/最终580秒、4 GiB/CPU200 未改变。v2 owned_file_symlink 与收尾 ordinary_file_link_contract、v3 原个人 metadata 漂移、v4 个人 fiat-crypto 缺件和未完成末遍均在谱系保留；没有重物化、删除旧失败 target 或归零历史费用。

## 接入资格仍缺的证据

RESULT.static_fixture_scope 的固定用例范围声明是 10 个 finite model projections、10 个新 owner、82 个成功记录转移、单 owner 最多 66 个事件；该字段不是独立采集的神经执行轨迹。physical_model_backend_calls=0、physical_MAC_records=0、decoder_calls=0、counterfactual_execution=0；RESULT 的 physical_MAC_evidence、counterfactual_coverage 也均 false，physical_decoder_calls/planned_neural_backend_calls 均 0。

因此本次关掉“候选 Rust 未真实编译/八例未实际运行”这个阻断。下一处要核的是原 owner 成功转移如何接真实神经执行回执及 decoder 完成权威；它需要现有实际 backend 的来源与事件，不能把单条 observed path、预算扣费或 ModelComplete 握手改名为完整 policy column、物理工作量或反事实覆盖。后续只读接口定位另行给出，不在本报告预填成功。
