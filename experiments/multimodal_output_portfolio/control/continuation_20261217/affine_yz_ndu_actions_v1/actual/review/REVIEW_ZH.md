# 仿射 NDU 工程门 50501371957：实际原件验收与最小格式后像

## 结论

原工程门仍是 failure，gate_passed=false。完整归档显示：固定 source 4e336548538f5fce0751622efe953872c9a4bad2 的 whole codex-hepta-ndu 实际运行 176 个测试，176 成功、0 失败、0 跳过；37 个 required keys 都唯一匹配原始 JUnit。fix 和 fmt 均实际 exit 0。最终拒绝来自 fmt 后受保护行的整行字符串变化，不是测试失败，也不是越界修改其它文件。

独立纯数据检查 3,745 项全部通过。检查对象为完整 ZIP、全部成员、原始 manifest、源码/工程针、五快照、50 命令原日志、JUnit 及 25 处原始差分的正反重建；没有执行 Rust、模型、归档内 helper 或测试，没有 AST、H、ref 操作。这些检查不将原 gate 改判成功。

## 固定身份及完整收件

| 对象 | 精确身份 |
| --- | --- |
| run / job / artifact | 50501371957 / 155825261147 / 17316223137 |
| event | 76385558c524bd9fdaf1db88920c2c35104934e2 |
| tested source / tree | 4e336548538f5fce0751622efe953872c9a4bad2 / 37daa4a5fb3482e775fcee68203fe7c41572302b |
| format/history base | 85399b21ad734277bd969a55d9e6491fc4c35b84 |
| ZIP | 2,250,577 B；SHA256 cce27da265480c32b4ad1364df670ea25bae6a452f6cedb168c3a43e5ab67941；Git 6ccf8f4bdfc526eec86080003a7f92874fb604e4 |
| 原 execution_receipt | d1e3aa200a69406d7f57290effe6caf2273efff0，287,763 B |
| 原 JUnit | fae1a131402ac9f26dad5b2c74a61765dfa54b36，33,761 B |
| 原 artifact_manifest | 237e7a5a90f557ff8fe952e4e765f0eb4a419772，143,512 B |
| 原完整平台日志 | 6b449be44bea8b22f4b19c9ad94fc5597bcaccee，56,266 B |

ZIP 的 620 个成员均完成 CRC、完整字节 SHA256、Git blob 身份及本地读回核对，展开总量 8,835,004 B。内层 manifest 的 614 条全部逐件相符；另外六条仅是 manifest 本身、两份 rustup 流及三份外层 workflow 元数据，均在独立 MEMBERS 中列全。外层两个 JSON 的原 sha256sum 文件也核同。

本地原 archive：/tmp/hepta_ndu_20261217/affine_yz_ndu_50501371957.zip；完整展开原件：/tmp/hepta_ndu_20261217/affine_yz_ndu_50501371957_originals/。正常 Git create_blob 已返回与本地完整 SHA1 一致的 ZIP ID；当前 fetch_blob 接口仅支持 UTF-8，二进制回读因此拒绝，不能声称做过 Git 二进制往返。完整本地 ZIP 保留，ROOT 挂树后可按路径使用 base64 正常读取。

## 三阶段与真正失败谓词

| 阶段 | 实际结果 | 与原 source 的关系 |
| --- | --- | --- |
| just test --locked -p codex-hepta-ndu | exit 0，55.05235838890076 s | before_test 与 after_test 都完整无变化 |
| just fix -p codex-hepta-ndu | exit 0，21.522921800613403 s | after_fix patch 0 B、74 针全同 |
| just fmt --base 85399b21… | exit 0，0.2653024196624756 s | 只产生下列两文件格式后像 |
| after_fmt / final 捕获 | 完整，二者 patch 相同 | allowed_fix_scope=false，postprocessed_content_tested=false |

JUnit 的 176 个完整原 case 分属 codex-hepta-ndu 170 个及 ndu-modality-portfolio binary 6 个；XML 没有 failure/error/skipped 子项。原 nextest stderr 独立报告“176 tests run: 176 passed, 0 skipped”，176 条 PASS 行也一致。平台 post-setup 的 skipped 步骤不是测试 skip。

实际 helper Git ed5f09e7ac9a58a82b4eedb9b51ebbd540a6a5d4 的 protected_lines 对含 DENY_ALL/grants_any/cfg 的每一行 strip 后逐字比较。测试文件原第 271 行是：

```rust
(None, None, None, None, AuthorityPosture::DENY_ALL));
```

fmt 后第 386 行及下一行是：

```rust
(None, None, None, None, AuthorityPosture::DENY_ALL)
);
```

原 assert_eq! 的两端、四个 None 和 DENY_ALL 都保留；括号与分号仅移动到下一行。但 helper 的整行集合已经不等，因此 after_fmt 的该文件 protected_lines_unchanged=false。其它所有保护行保持相同，没有 untracked 文件，dirty 集合只含两个允许 Rust 文件。原错误全文为 ValueError('format preserves protected lines and only the three permitted affine Rust paths')。

report 的 tests_passed、test_source_unchanged、fix_exit_zero、fmt_exit_zero、final_capture_complete、junit_original_complete 都为 true；allowed_fix_scope=false 且存在原 error，故按原合取逻辑 gate_passed=false 完全一致。没有 final_observation_error 或 junit_retention_error。

## 两个精确后像与静态差分分类

| 实际目标 | 测试过的前像 | 未测试格式后像 | 差分 |
| --- | --- | --- | --- |
| codex-rs/hepta-ndu/src/affine_yz_step_shadow.rs | 50f1b908055209ad623d9c8eaef60e2391af949e；14,148 B / 359 行 | 1504ec8113fdb711c79f2dd6a654448e18d07fd4；14,603 B / 400 行 | 9 hunks |
| codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs | 39c6ac9d77fc065cfefb39e274e54cf051b5d6f7；14,631 B / 294 行 | 6df6f0eb023c7aa87d05ca60d83fa4a977a1f288；16,003 B / 424 行 | 16 hunks |

实际完整 patch e2309eadd622ef26528ded172af3c9f7fd78fed4 为 26,225 B。独立 EXACT_POSTIMAGE_DELTA 727ca7e1038df39404e6451a4bbc6655ed76dd00 保存每个 hunk 的完整 before/after；所有位置、上下文、行数、Git index 和 25 块双向重建都吻合。lib.rs 在五份快照中原字不变。

全文逐 hunk 静读所见：core 是链调用、数组/结构体字段和 if/match 表达式展开；KnownAtLeftMicros 的单表达式 match arm 加了等价块括号，未改变算式、分支条件、错误类型、Q16/Q32 边界、费用时点、输入摘要或 DENY_ALL。tests 是宏参数、数组和闭包换行，所有 11 叶名称原样；assert! 1 处、assert_eq! 32 处、assert_ne! 3 处前后相同。未发现数值断言、非法费用拒绝、moment 检查或权限检查被删改。这是源文本审阅，不是对未测试后像宣称已通过。

## 可应用的最小修复与后续验证

正常 Git fresh 观察研究 branch 返回 65765581b3effd8d5ede08dc45baf936ab9f8e6a；随后固定该 SHA 完整取得两路径，均与上表旧前像原字相同。FRESH_PREIMAGES 43e35c1b45e44e1219c15b48fdd856f08bfc2ed2 保存正常取回内容和身份。ROOT 若再次推进 branch，应在应用前重新核这两前像。

建议直接应用这两个真实 fmt 后像，独立形成新源码提交；不修改原 protected_lines、allowed_fix_scope、测试集合或时间/磁盘预算。原失败包及旧 event/source 保留。新普通 whole-NDU 门必须绑定新源码和新针，在规范化源码上执行原 test→fix→fmt 与同一保护比较；本次 176 成功不能自动移作新源码成功。

本轮为 bytes/JSON/XML 和差分接收工作；3,745 检查不是全仓语义覆盖，也不评估一般 BSDE、真实模型质量、生产 owner 或权限效果。

## 收件工具的负记录

独立纯数据脚本首轮漏一处右括号，第二轮把原绝对 runner metadata 路径当归档相对路径；二者均在接收器自身修正，未运行归档 helper 或候选。最终严格限定原绝对前缀后运行全部检查成功。一次整段本地 base64 stdout 达到工具输出限制，改为 12 个有界纯读取块，完整 SHA/长度核对后才提交 ZIP。所有记录在 READER_NEGATIVE_HISTORY，未覆写原 CI 失败。
