# Agentd 既有工程运行：完整保存数据验收

## 实际结论

既有 run **50544147317** / job **155958411826** / artifact **17333249650** 的完整 ZIP 已收齐。独立本地纯数据审计正常退出 0，归档、原 gate 回执、源码身份、全部命令记录、JUnit、必需测试及全部后处理快照相互一致。原 gate 的 tests_passed、fix_exit_zero、fmt_exit_zero 和 gate_passed 均为 true。

JUnit 实际为 **349 例通过、0 failure、0 error、0 XML skipped**，分属 23 个 binary；原 RUN 的 **30 个必需测试全部唯一命中**。nextest 原 stderr 另外报告 **6 skipped**，其名称未出现在本次保存的 skip 摘要中；本报告不补造名称，也不把 XML 的 0 skipped 改写为 6。

原 gate 明确记录 **postprocessed_content_tested=false**。after_fix 没有任何字节变化；after_fmt / final 只有一个测试文件的一处格式化变化。两份完整后像相同，单 hunk 正反恢复全部 557 行原文件。这里交付该真实后像供 ROOT 审阅并独立发布，没有将后像说成已被旧测试重新执行。

## 固定身份与完整归档

| 项目 | 实际值 |
|---|---|
| 事件 commit | 732bccb3dcc3454a19b1910c0f706e9094021339 |
| 被测 source | 3605d2eb725526f64bc37e239706df2ba449bcfa |
| 被测 source tree | e0aa9073aac4ec02148263eb6816891c100863c5 |
| format base / 源码应用父 | 529bfacebcf1f6e5f4027675cf5a700294184c20 |
| 原 ZIP 长度 | 6,760,198 B |
| 原 ZIP SHA256 | b425292106224859858c9a805522b38c429d4feacfb27ffea623cae7bf252f88 |
| 原 ZIP Git blob | a6961b11a779c5151a342caf3bd05df032871d49 |
| ZIP 成员 | 1,658 个文件，0 个目录 |
| 全部展开长度 | 27,863,915 B |
| 最大成员 | 1,315,642 B |
| 压缩方式 | 全部 DEFLATE |
| gate manifest | 1,652 条，逐条完整长度、SHA256、Git blob 相符 |
| 完整对象去重 | 302 个不同内容，共 6,934,374 B；重复成员关系保留 |

原 ZIP 本地路径：

`/workspace/scratch/722d298732ac/.audit_tmp/Hepta_Agentd_Context_Lease_50544147317_Originals.zip`

所有成员均完整读取并核 CRC；拒绝重复名字、非法路径、加密、符号链接和越界长度。manifest、其自身和 5 个外层文件合成精确 1,658 个名字，未用抽样替代全文字节核。完整成员表及 ZIP 元数据保存在 ORIGINAL_INDEX.json。原 DEFLATE ZIP 自身另存，302 内容对象的去重表不声称能重建相同的压缩字节。

ZIP 经 35 个有界本地只读块进入 functions 后，重新计算整体 SHA256 与 Git blob，再通过正常 Git create_blob 上传。实际返回 a6961b11 与独立整字节 Git 哈希一致；没有尝试不支持的 binary fetch_blob，没有 H、凭据读取或替代上传通道。

## 源码、命令及测试的对应关系

原 RUN 的 210 个源码输入共 3,425,691 B，全部与归档正文相符。它们包括完整 Agentd crate 的 192 个文件和 18 个工程 / CLI 输入；这些针不等于整个 workspace 的所有传递依赖均逐行语义审阅。receipt 中 212 条 verified pins 是这 210 项加两份工程源。

六阶段各有 210 份完整快照。before_build、before_test、after_test 的内容均与固定源码完全相同；after_fix 仍完全相同；after_fmt 和 final 的唯一变化见下节。原 53 个命令的顺序、参数、完整 stdout / stderr、结果 JSON、退出状态、无 timeout 和 process-group 清理记录均逐项核对，没有执行任何归档命令。

| 原阶段 | 原命令范围 | 原回执时间 | 状态 |
|---|---|---:|---|
| build_codex | cargo build --locked -p codex-cli --bin codex | 879.262 s | exit 0 |
| just_test | whole codex-hepta-agentd | 900.645 s | exit 0 |
| just_fix | 仅 codex-hepta-agentd | 453.289 s | exit 0 |
| just_fmt | 原 formatter --base 529bface… | 0.214 s | exit 0 |

nextest 实际测试阶段摘要为 139.745 s；它与整个 just_test 命令中编译等工作的 900.645 s 口径不同。原预算 build 1800、test 1800、fix 600、fmt 120、command window 4500 s 保持原字，没有为验收修改限额。

30 个必需测试包含两项修复后的真实边界：

- cognitive_context::core::tests::hnmf::final_use_preserves_success_while_original_lease_is_current
- cognitive_context::core::tests::hnmf::final_use_rejects_lease_expired_during_awaited_core_read

原执行对象是修复后源码。本次没有重跑旧版问题演示、测试、fix 或 fmt。原 lease 语义仍是返回检查时按同一个 plan_lease_key 查当前 registry；验收不把它提升为跨 await 的原 publication 过期时间原子保证，也不声称能回滚 core 已发生的副作用。

## 两条 CLI 路径的真实来源

CARGO_BIN_EXE_codex 与 HEPTA_COGNITIVE_TEST_CODEX_EXE 都指向原 gate 在固定 source 下构建的同一个路径：

`/home/runner/work/_temp/ndu-agentd-context-lease-v1/gate/work/target/debug/codex`

原 before_test / final 两份记录完全一致：1,452,845,088 B，SHA256 b368757f3430ff5a685f05a6ece5cb6f22c86fc1ffd3d4a44eda03f068dc290b，Git e7ba59035ae616a63a6f573cd7ee115c53bc5e92，reported version 为 codex-cli 0.0.0。构建参数、工作目录、source/tree 和两条环境路径闭合。

该可执行文件不在 artifact 中；本次没有重新读取或哈希这 1.45 GB 二进制。所核的是原完整记录和构建来源关系，不能把普通 unbound build 的版本字符串当作新的内嵌 release 身份。

## 唯一后处理变化与可应用原件

目标路径：`codex-rs/hepta-agentd/src/cognitive_context_hnmf_tests.rs`。

| 原件 | Git blob | 长度 |
|---|---|---:|
| before / after_fix | a4be9ba63351396590a31532ad67edad029da762 | 19,746 B / 557 行 |
| after_fmt / final | 0eb2a724ce9cfd433d2aae192e1e9320f1f207d5 | 19,746 B / 557 行 |
| 完整实际 patch | 5aa34c58c183a26722e855db2b8628ca1f031609 | 977 B / 1 hunk |

fmt 将同一 Store(Conflict(message)) 嵌套单字段模式的三行重新换行，把尾逗号移到内层字段后。message 绑定、let-else panic、assert、正常返回分支与 awaited caller 未变化。完整前后像和精确单替换均双向核对；control 的独立窄语义 peer 为 74a7ff2bb45ab79ceb28107e49b150704c796891。该 peer 不冒领本次 ZIP 或 JUnit 检查。

完整 210 份 after_fmt 源码正文已另存本地 verification/after_fmt_full，身份表为 AFTER_FMT_FULL_IDENTITIES.json；需要应用的产品差分只有上述一个文件。ROOT 应在应用时 fresh 核当前前像仍为 a4be9ba6…，本次不改 ref、不自动应用后像。原 Agentd helper 没有 NDU 门里的 protected_lines 函数，本报告没有移植或虚构该保护承诺。

## 独立 reader 与证据范围

运行的唯一新程序是 527 行 stdlib 本地保存数据 reader：ca51f4b478393ccfd81edbe76e3534131fe8ddd3。它只读固定 ZIP、解析 JSON/XML、核 CRC/长度/SHA/Git、做完整文本 patch 正逆重建并写到独立审计目录。原未执行 866 行 network receiver 仅作为部分纯数据 helper 文本来源，没有被导入或执行；网络、下载、publisher 与旧 main 均不在这个执行入口。

本次数据检查计数有三个明确时间点：报告落盘前 158,316；checks 文件记录 158,341；两个最终文件保存 / 回读后工具 stdout 158,366。增加的 25＋25 项来自报告文件的安全写入、读取和身份检查。82 类 predicate 的这些计数不是新增 Rust 测试或科学实验次数。原 DATA_REPORT / DATA_CHECKS 保留各自真实边界，不重写成同一个数。

reader 首次执行前发现的末尾 LF 与可选 SKIP 正则转义准备错误已修正并留在 LOCAL_READER_EXECUTION.json；真正数据审计只运行一次且 exit 0。后续封包读取 1 MB 索引时，一个工具返回的文本边界令 JSON wrapper 解析拒绝，已仅改为有界分块传输，整 SHA 相同，未重跑 reader 或工程任务。

本交付完成的是这个固定 run 的完整保存数据验收及单个格式后像审阅。它不等于全仓逐行语义审计、全模态默认生产链闭合、所有未执行分支验证或对现有 owner 权限的升级。
