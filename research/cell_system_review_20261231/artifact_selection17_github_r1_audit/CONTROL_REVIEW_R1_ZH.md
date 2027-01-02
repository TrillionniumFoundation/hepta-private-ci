# Artifact selection R1：五份源码、二十个精确用例

## 修订目的与原失败边界

原 R0 的 `just fix -p codex-hepta-intelligence-eval --locked --offline --no-default-features` 实际退出 0，原 stderr 报告 `structural_comparison_tests.rs` 有两处自动修复。随后完整源码守卫在该文件的 Git blob 比较处拒绝，外层退出 1，17 项测试均未开始。该结果不是 Rust 编译失败，也不是测试失败。

原归档 SHA-256 为 `bfd1047e3b608c6147ece40cefeb7c95be3187d82fc99ea249ad014a7ee2d70f`。原控制在 `capture_source_mutation` 内先执行严格 `guard.inventory`；该异常发生在写出 scoped_fix 的 capsule/diff 之前。因此 `exact_post_fix_modified_bytes_available=false`。本修订没有猜测或复原那两处修改，也没有改写旧原件。

## 新输入与源码范围

执行基线仍固定 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`，codex-rs tree 为 `ba2c908a3895ad835326007b50756eba099f0f2f`。

四份原候选逐字使用原 R0 的 `fmt_initial.source-capsule.json`，其 SHA-256 为 `c31f23ebb9a2e605b1ef9e9f05b1772cf26258a6e116be3e625201fa683aaa53`。相对最初输入，三文件字节不变，只有新 self_evolution_artifact_tests.rs 的已保存格式变化；完整 13,146 字节差分随包提供。已全文核对，属于 use 展开/顺序、布局、尾逗号与表达式闭包块布局，原调用、常量、字符串、签名流程和断言未改。R1 不声称保留了原 scoped_fix 后的四份字节。

第五份输入是固定基线的 `codex-rs/hepta-intelligence-eval/src/structural_comparison_tests.rs`，原件 7,439 B、Git blob `96536cf71b38bf36fa9b2d4ece9bed7dc06fc2dd`、SHA-256 `a9b4b078ea932c927f13efc85ea996f2e6bd3afc29dca483ab21224bf9489737`。它在本轮输入中完全不改。该文件及原四份才允许由本轮原 fmt/fix 命令修改，必须保存本轮真实末态和差分，之后另审。完整胶囊含五候选、三份完整基线父像、两项新增；没有依赖、feature、锁或 HIA 注册变动。

## 精确验收名单

原 17 项保持顺序、名字与断言不变，追加该第五文件全部 3 项：

- `structural_comparison::tests::matched_compute_and_ablation_are_strict`
- `structural_comparison::tests::frozen_plan_future_window_and_observations_are_signed`
- `structural_comparison::tests::independent_signatures_bind_the_same_structural_design_and_later_observation`

模块路径由固定 lib.rs 的 `mod structural_comparison` 和固定 structural_comparison.rs 的独立 `#[path = "structural_comparison_tests.rs"] mod tests` 核定。新总数 20；实际 listing、原 JUnit 与原 nextest 汇总须同时吻合。被过滤/ignored 仍由实际 listing 分列，不能计作运行通过。

## 保存后仍严格拒绝的控制变化

`capture_source_mutation` 先在原完整路径集合内读取全部字节身份，然后保存完整源码清单与 changed/out-of-scope/mode 观察。现有读取大小、总量、路径限制和非预期新文件拒绝规则不变。五份候选全文及意外变更的原字节（base64）在最终范围判定前保存；完整捕获的原始 payload 上限为 8 MiB。若超过上限，保留已观察身份并拒绝，不声称完整保存了内容。

任何第五份之外的变化、任何 mode 变化仍然拒绝。拒绝发生在 `EXPECTED, MUTABLE_TEXT` 替换之前；被拒绝的观察不会成为后继接受基线。正常 `source_check` 与 `source_guard.inventory` 函数逐字未变，所有非允许路径和锁的最终完整前后核验仍在。

其余变化仅为五源/三父/20 用例的固定计数、完整来源、R1 schema/key/path/唯一 push marker 与必要说明。最外层 launch_ci.py 全文件逐字等于 R0；qualifier 28 个函数逐字不变，仅 mutation capture、listing 固定计数和 main 接线有差异；source_guard 11 个通用函数逐字不变，仅 prepare 的胶囊 schema/父数/路径数变化。

## 原资源与终态合同保持

原 13 条命令不增加、不缩小；仅 list_selected / selected_tests 的原过滤表达式追加 3 个精确名字。仍为完整 Eval 含 tests 的 scoped Clippy、同源普通 library build、实际完整 listing、先保存完整原 test ELF、原 just test，之后完整源码/ELF/tool 守卫。前一失败的成功命令不冒充 R1 成功。

Ubuntu 24.04、Rust 1.96.0、just 1.58.0、nextest 0.9.143、DotSlash 0.5.9 保持。2 CPU、12 GiB、Tasks 4096、7185/7200/7240 秒、零 retry、60 GiB 初始/8 GiB 剩余空间、45 GiB target、6 GiB Cargo home 与原 stream/evidence/product 限额未变。外层 0、RESULT、无 FAILURE/CUSTODY_FAILURE、原组与 cgroup 闭合、完整上传保管共同决定资格。

新唯一 key 是 `a77714-artifact-selection17-github-r1`，push marker 为 `[ARTIFACT-SELECTION17-R1-ONCE]`。本包未发布 workflow、未改 ref、未派发。

## 已实际完成的本地核对

只运行标准库源码构造和静态核对：五源/三父完整 bytes/SHA/Git blob、固定树父像与新增缺席、四个 Python AST、八段 shell 的 bash -n、全部 13 命令/资源对照、28+11 原函数逐字比较。完整候选树为 58,634 文件、1,525,136,164 B，最大文件 22,313,323 B，仍低于原 250,000 文件/3 GiB/64 MiB 门。

静态材料不导入资格控制，不运行 Rust、fmt、Clippy、测试或原生代码。R1 执行计数均为 0。Artifact-plan join 的既有限定保持：合成 Prepared 与独立 selector 验签流程，不等于实际纵向评估、真实 task use、Gaussian issuer 或业务采用。

私有检查点另保留原小日志、工具回执和本地转录多余 LF 的拒绝/更正记录；该转录发生在候选构造前，已按原 Git blob 恢复，不是远端源码漂移。
