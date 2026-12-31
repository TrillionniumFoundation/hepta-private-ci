# Ubuntu 8c 固定源码资格：测试通过，最终修复关卡失败

## 不可变身份与终态

- 仓库：TrillionniumFoundation/hepta-private-ci。
- 实际受测 commit：`8c0964a9f1c156b17030dd0df975b90290415d75`。
- 实际受测 tree：`998aac181ab37e217ebef6192d1f63f65ec5615c`。
- [Actions run 52861619810](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52861619810)，job `163644320714`，push，attempt 1。
- 终态为 **failure / failed_or_incomplete**。七个原生阶段均成功，但随后原 `just fix --tests` 失败；不得将本次写成完整资格通过。
- 原 4010 工作流编译失败、cbb3 Native fixture 失败和未知 Mac 作业不由本次覆盖。没有重新派发 Mac，也没有补跑来填充报告。

## 实际执行

| 阶段 | 用例结果 | 阶段墙钟秒数（包含编译） |
|---|---|---:|
| Python orchestration controls | 11 passed，独立于 Rust 计数 | 0.286387349 |
| semantic/publication/campaign 三目标 | 32 passed，0 skipped | 415.264600882 |
| Neuron 全 crate | 457 passed，0 skipped | 22.886755335 |
| learning-artifacts 全 crate | 219 passed，2 个既有 ignored | 35.562546763 |
| Agentd lib | 330 passed，0 skipped | 49.180345864 |
| 同源 CLI build | 成功；不是测试项 | 257.891199239 |
| Native trajectory / Replay / Cell 三目标 | 3 passed，0 skipped | 20.059169096 |
| Worker capture 指定筛选 | 2 passed，176 filtered | 24.450698724 |

合计 **1,043 项实际 Rust 用例全部通过，0 失败**；11 个控制测试另计。不把 2 个既有 ignored 或 176 个筛掉的 Worker 用例计为通过，不把 Agentd lib 与指定 integration 目标称为全 Agentd 测试通过。

此前失败的 `actual_native_replay_reaches_current_head_and_writable_cell_update_owner` 本次实际 PASS，nextest 记录 3.556 秒；该阶段共 7.241 秒测试时间，阶段总时长还包括编译。原 SparseConfig fixture 仅修 width 4→5，真实生产配置拒绝没有放宽。

保留原 257 次真实发布的 node-bound 回归通过；日志记录第 257 次发布后 elapsed 17.132700837 秒，随后第 257 节点拒绝检查结束于 17.242948144 秒。原 60 秒配置没有增加。这是该受控 fixture 的实际结果，不是生产吞吐基准。

## 最终 fix 与 fmt

`artifact_records/08-fix.json` 为退出码 101。Cargo 自动发现 `tests/cell_head_snapshot_reuse_tests.rs` 为独立 integration crate；原文件依赖父模块的 `use super::*` 在 crate 根报 E0433，连带 23 个解析错误。该文件此前作为 `cell_head_publication` 子模块已经参与并通过指定目标，二者不是同一种编译入口。

原 `just fix` 已实际做一处 Clippy 方法引用改写。随后 `just fmt --base a1aeb3e753f6ee8e2054cd3b082c493fb7c4a73b` 实际退出 0，产生 **56 路径**原始补丁。按仓库规则，fix/fmt 后没有重新测试；因此原测试身份和后处理派生源码明确分开。早期通信曾误写 55，已由原 stat、SUMMARY 和 patch 三方核对更正为 56。

- 原 POSTPROCESS.patch：385,026 bytes，SHA256 `48a78233bba922a8494a81ec256fd606277ab94c43018793289669a0a680b93b`。
- 56 个固定 8c 原 Git blob 在隔离副本通过 `git apply --check`，应用后 56 个完整文件的字节数和 SHA256 均等于原 SUMMARY 的 derivative identity。
- 该隔离副本仅重放补丁，不是完整 Cargo workspace，也没有运行原生验证。
- 分类见 [PATCH_REVIEW_ZH.md](PATCH_REVIEW_ZH.md) 与 [PATCH_REVIEW.json](PATCH_REVIEW.json)。原补丁只作为证据保存，没有覆盖后续 strict/Q24 encoder 源码。
- 布局最小修复代码另存 `2f4eee7e02d584ae7e0876002d1b68d98bb8dce6`；其 docs 更正后继 `290637fb69513cd8d0489ca3e022a9db21a2da5c` 不改变 Rust。该修复尚待下一固定源原生/Clippy 资格。

## 原始产物完整性

[原 ZIP](cell_ubuntu_8c0964_52861619810.zip) 为 GitHub artifact `18289465322`，198,122 bytes，SHA256 `19c1e8e6625617467a59c5e90e629ed657f9f9e087b091108550251517049778`，Git blob `4002711b544e64104b0cc1c77fed9661f0782ecf`。

实际读取了全部 31 个成员，校验 CRC、展开字节数与 SHA256，并拒绝重复、越界或 symlink 路径。8 个控制/原生阶段 JSON 与原作业 stdout JSON 完全一致，每项原始 log 的长度和摘要都匹配自身阶段收据；SUMMARY 也与原 stdout 一致。原 ZIP 保留所有分阶段原始日志，本目录另保留完整作业日志及原 JSON/patch/stat。

**原 ZIP 没有 JUnit XML。** 本报告只根据实际日志和阶段 JSON 计数，不补造 JUnit，不为此重跑测试。

实际同源 CLI 为 563,573,520 bytes，SHA256 `07cf57528cc502636478cf98e9b59210d7231b55f939323076f8d42c0539d565`。Native 前后完整文件身份相等。产物保存的是二进制身份记录，没有保存该 563 MB 可执行文件正文。Cargo.lock 与 MODULE.bazel.lock 前后摘要相同。

下载工具的 file reference 保存在 ARTIFACT_DOWNLOAD_REFERENCE.json；临时签名下载 URL 没有写入 Git。

## 能力边界

这批固定源没有后续 strict Q24 接受门、完整实际 base/adapter Q24 encoder 或同次二者组合的新源码。Native 用例中的受控 teacher/encoder fixture 不能替代生产模型质量数据、所有 MCP 中间轨迹或用户来源授权。这里验证的是明确的原生调用、当前 owner、来源窗口、发布/冷载及失败关卡；不构成通用 foundation model、整数全局最优、自动收益发放或真实生产部署已经完成的证明。
