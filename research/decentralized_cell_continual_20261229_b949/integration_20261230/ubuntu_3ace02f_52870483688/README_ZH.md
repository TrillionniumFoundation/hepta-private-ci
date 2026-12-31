# 3ace02f Ubuntu 原生资格：1070 通过，final fix/fmt 成功

本目录保存唯一 push 作业 run `52870483688`、job `163674417225`、attempt `1` 的原始证据。受测源码为 `3ace02f432189cd09e35619469708c59909ab342`，tree `b35d6166765054c8a7d9a3855ddab08d383f8028`。GitHub 于 2026-12-31 00:53:58 UTC 更新为 success；没有手工重派或重跑。

## 实际范围

| 阶段 | 实际结果 | 含编译用时（秒） |
|---|---:|---:|
| semantic/publication/campaign 三个集成目标 | 32 通过 | 394.476 |
| hepta-neuron 完整 crate | 472 通过 | 21.178 |
| hepta-learning-artifacts 完整 crate | 219 通过，2 项既有 ignored | 33.928 |
| hepta-agentd 完整 lib | 330 通过 | 46.693 |
| 同源码 codex CLI 构建 | exit 0，非测试计数 | 257.575 |
| 四个 Native 集成目标 | 15 通过 | 52.379 |
| 原 Worker capture filter | 2 通过，176 项筛出 | 25.969 |

Rust 合计 **1070 passed / 0 failed**。Python 编排控制另为 **12/12**，其 stdout 中打印的 mock 命令不是额外的真实 Rust 执行。日志没有 RETRY/FLAKY 记录。15 个 Native 函数逐一与运行前固定名单匹配，每项恰好一条 PASS，见 NATIVE_TEST_ROSTER_COMPARISON.json。

真实矩阵→Native→双目标 Cell owner→原 publication 的物理用例 `physical_tests::actual_selected_tensors_execute_for_original_native_request_under_real_owners` 为 22.920 秒；独立 dual Replay 用例为 3.813 秒。原 257 节点 owner 边界在原 60 秒限制内完成，全部阶段结束于约 18.679 秒；这个 fixture 观察不是生产性能基准。上述测试不证明自然任务质量、自动采用后的改进或 useful-work 奖励。

## 原件与核验

原 ZIP `cell_ubuntu_3ace02f_52870483688.zip` 为 260537 字节，SHA256 `3a9a9b60186bed98414b81c849e65335fcf0958c750b861f8cb593ee7367e049`，Git blob `b22eda712d20928323418075603da326166a462d`。31 个成员展开为 1463473 字节，实际检查了整体 SHA、全部成员 CRC、路径与大小边界。八阶段原日志 size/SHA 均与各自 JSON 收据一致；八份 JSON 和 SUMMARY 与 GitHub job stdout 原记录一致。

`artifact_records/` 保留原 ZIP 的 21 份 JSON/文本/patch 原件；完整阶段日志在 ZIP 内，另保留完整 job 日志。下载 URL 含临时签名，不写入 Git；保留官方 artifact/file 身份。SOURCE.json 记录实际稀疏范围及源码/锁身份。原包没有 JUnit XML，本目录没有伪称存在 JUnit，也未为补文件重跑。

## 同源 CLI 和实际 final fix/fmt

实际 `cargo build --locked -p codex-cli --bin codex` 成功。CLI 为 563573520 字节，SHA256 `07cf57528cc502636478cf98e9b59210d7231b55f939323076f8d42c0539d565`；Native 阶段后完整二进制身份未变。这里只保存身份收据，没有归档二进制正文。

全部七阶段通过后，实际 scoped `just fix --locked`（agentd/neuron/learning-artifacts/infer-worker-host）exit 0；实际 `just fmt --base a1aeb3e753f6ee8e2054cd3b082c493fb7c4a73b` exit 0。Cargo.lock 与 MODULE.bazel.lock 前后完全相同。POSTPROCESS.patch 为 **89** 路径、701167 字节，SHA256 `59b77159aa8263e8f50766892139acba3b11f29e34cea972f3c4b21bbe3cb7e7`。

原 fix.log 明确标记四处代码修复：

- cell_head_semantic_record.rs：len 闭包改为 `<[i64]>::len` 方法引用。
- native_q24_encoder_owner.rs：clone 闭包改为 `std::clone::Clone::clone`。
- native_cell_artifact_fixture.rs：移除 action_ids 的冗余 clone，改为移动。
- owner_snapshot_reuse_tests.rs：移除 original 的冗余 clone，改为移动。

其余还包括格式化的导入整理、分行、尾逗号和表达式括号/代码块改写。原件不能笼统称为纯空白 diff；完整 89 路径尚未在后继 adoption/MCP 源上验证可直接应用，不可无条件覆盖新源码。此证据提交没有应用任何生产代码 patch。

依仓库要求，fix/fmt 后没有再次测试，未自动 commit/push。测试通过身份是格式化前的 3ace；最终工作树导出是独立、未后测的派生物。Linux 结果不改写旧 Mac 未知派发。

## 本批未覆盖的后续项

本批不包含之后的同 owner adoption、公开 MCP 投影和配对价值研究。这些源码、原生执行与科学质量需单独证据。本批闭合的是固定 3ace 调用链的编译/原生回归、旧 integration 子模块布局修复和 final fix/fmt 门；没有宣称去中心化 foundation model、全面替代 BP 或奖励闭环已经成立。
