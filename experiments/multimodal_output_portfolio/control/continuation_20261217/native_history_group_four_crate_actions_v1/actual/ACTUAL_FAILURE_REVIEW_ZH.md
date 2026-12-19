# 四 crate 实际失败接收与修复定位
## 固定身份
- run 50466428852 / job 155717516002 / attempt 1，工程 event 67e13bb020d20175f796afa5e7bdf8af41a12e16。
- 产品 source e096905059ce961ff6c96b56d84f7b17aefd5a56，tree cb899b00fa2cd0150ac91fb9597b598b93a0f8de，format base e47f45d15d08381d606d7f10c87109f3b0358979。
- 原 ZIP 5,783,903 B；SHA256 0afa38d9ddaf3801f3e26c5190de63cfdebfc7fec994a71fb11af2331707aa66。
- 原 ZIP 仍保存在 /tmp/hepta_ndu_722d298732ac/ndu_four_crate_50466428852.zip。本交付上传的是完整选定文本原件及审阅文件；ZIP 的计算 Git 身份不是声称已上传该 ZIP。

## 实际接收范围
- 完整读取 1,436 个 ZIP 成员，24,031,522 展开字节；路径唯一且安全，逐件 CRC、大小、SHA256、Git blob 身份均核。
- 1,430 个 artifact_manifest 条目逐字对应；其余六项为 manifest 自身、两 rustup 流、workflow context/steps/metadata。外层 metadata 两条 SHA 同原字。
- 独立语义/结构核共 2,447 项全部通过：329 个 verified pins（327 source 与 2 engineering）、36 command 记录及完整 stdout/stderr 身份、三个完整 327 文件快照、source/event/base、JUnit 与 required 观测。
- before_build / before_test / final 的所有 327 针原字相同，各 source.patch 都为 0 B，tracked_changed 与 untracked 均空。Cargo 与生产源码没有本轮后处理后像。
- helper 原字段 test_source_unchanged=false、tests_passed=false、gate_passed=false 保留。源码快照相同的独立观察不能替换原失败字段。

## 实际工程结果
- 同源 codex CLI build exit 0，用时 1304.8412346839905 秒；whole 四 crate test exit 100，用时 1350.7713186740875 秒。两命令 timeout 1800 秒均未命中，进程组确认已退出。
- JUnit 687 项：685 成功、2 失败、XML skipped 0。nextest 另报告 7 skipped，未包含在 XML；不能称 694 全部执行或零跳过。日志未给出七项的独立清单，本报告不推断其各自原因。
- 两失败均在 hepta-intelligence/src/vertical_tests.rs:68:23，原错误 Ndu(IncompleteScalarization)。原 nextest 重试各一次后仍失败。
- 失败叶为 vertical_facade_selects_only_a_legal_objective_action_without_authority 与 vertical_receipt_is_stable_under_canonical_input_reordering。
- fix 与 fmt 均 not_started。postprocessed_content_tested=false。该旧 event 未重跑，后续源码均未从这次结果获得通过声明。

## 根因与最小修复
- 实际成功 fixture 只有 quality.ratio 一轴，baseline_weight 却为 Q32 的 1/2。Objective 单项准入允许 [0,ONE]，vertical 原值转交；NDU 组合配置要求完整唯一轴集且精确权重和为 ONE，并在唯一 Pareto 分支前检查。
- 生产拒绝正确。单测试文件候选改有效 fixture 为 ONE，并新增真实 public facade 的 ZERO/half 拒绝回归；重新构造 objective context/compile/digest，不让陈旧身份错误掩盖权重校验。
- 候选 REVIEW_PACKAGE bb6379429d9fdfd0f1d4ef2f283023da549c4696，单 Rust d5dd7470e3689bf252775fcb36abf93d73ae3e9e，+31/−1；尚待正常新工程执行。

## 独立发现的下一门映射缺口
- 原 helper/RUN 使用 classname native_terminal_capture_durable_history；实际原 XML 是 codex-hepta-agentd::native_terminal_capture_durable_history。
- 对应 cold_history_preserves_outcome_ack_without_claiming_relation_admission 实际成功且唯一。其余 32 个原 required 也逐项在原 XML 成功。
- 该映射不是本次 exit 100 的原因：whole test 已先失败，retain_junit 未完成。下一门必须仅将此键改成完整实际 classname，仍做精确比较，不接受后缀放宽。
- 首个纯数据 checker 因严格旧键匹配而停止的事实保留；最终接收器将该差异列为 declared_required_binary_mapping_gaps，不把它偷偷改成原门通过。

## 限制
本次仅执行 stdlib 数据读取/CRC/hash/JSON/XML 与纯文本差分；归档源码只作字节，未 AST/import/编译/测试/formatter/H/ref。327 针是该工程门的固定选定输入，不代表全仓或全部传递依赖已完成语义审计。新 SharedFeature main 回移源码 04fd2c6 及候选 fixture 需要新的 source-bound whole 四 crate 门；公共 Fenced 枚举的仓外穷尽匹配风险继续保留。
