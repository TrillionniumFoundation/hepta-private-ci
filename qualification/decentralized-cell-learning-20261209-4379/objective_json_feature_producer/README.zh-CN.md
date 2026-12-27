# 原认证目标正文 → canonical JSON → 共享 Encoder 输入

本批在原 `objective_feature_producer` 的二进制语义正文之外，增加独立的 `ObjectiveFunctionV1` canonical JSON 输入路径。它使用同一个原有认证入口、持久化 RunStart 读回及当前 Memory Replay source。5 个独立定向合同测试全部通过，测试使用显式未训练 fixture driver；真实预训练模型调用、用户 Episode 和新效用样本均为 0。

## 可复核的输入合同

`AgentdObjectiveReplayInputV1::encode_json_body_for_cells` 从已准入的 owner 记录取得 `objective_function_v1_bytes`，用原 `decode_objective_function_v1` 解码并验证 re-encode 字节一致，原协议 SHA 与历史 record 一致，同时另核 native semantic bytes 与原 `snapshot.objective_digest`。JSON 协议和二进制正文的 digest 不能交换。

实验输入限定 1..4096 字节，每个原始 UTF-8 字节按原序映射成整数 `byte × 65536`。拒绝超限，既不截断也不补齐。输入 profile 的完整固定串为 `hepta.objective-function-json.exact-u8-q16.v1;UTF8;scalar=byte*65536;length=1..4096;no-padding;no-truncation`。这一表示可逆；它不是生产 tokenizer、旧 3072D embedding 或一份经过训练的共享 encoder。

当前实际的 `SharedEncoderOwnerV1` 必须匹配 profile 的 encoder digest 和 generation。私有 witness 同时绑定历史 owner observation、链和记录、run、native/JSON 两个摘要、源 epoch/generation、请求 ID、模型 scope、ordered cell roster、输入和返回的 feature digest。调用前验证当前 Replay，调用后验证实际输出宽度、再次读取原 Replay；后续 `read_features` 也要重验当前 profile 和授权。执行中被撤销的请求即使 driver 已返回一次结果，也不会形成可用 witness。

这里闭合的是当前授权下原历史目标正文的来源与调用边界。既有正文产生于动作之前，不表示 encoder 在动作之前物理执行；也不包括动态记忆、完整 prompt 或全部工具动作。独立源审计见 `source_audit/DYNAMIC_CONTEXT_SOURCE_AUDIT.zh-CN.md` 及其 7 个文件的 SHA pin。没有把 Recall 租约改作模型 Replay 授权，未补造教师概率，也未授权模型采用。已导出的特征副本无法靠后续撤销物理收回。

## 如何复核本批源码

固定基线为 `3ffe1e370c2759322f6598b1221e11e7521f4c8e`，先应用 `episode_pipeline` 及 `objective_feature_producer` 的既有补丁，得到 prior source tree `e506bc53c5b44b7083be2cbd41b105b301c6cfda`。本目录 `patches/01_...` 与 `02_...` 依次包含 292、303 个变动行，也可以只应用 `COMPLETE_INTEGRATION.patch`，两条方法均已在独立 Git index 核验得到 `f95acaf565993909922f5896ae519e2c6b138548`。完整 patch SHA-256：`9111c7ba640cadab9ef49296469ab436fd8244df164ce6d35bb67b29ed38a90c`。

`source/` 中的 5 份 Rust 文件是原后置 gate 的最终字节；两份原基线 `Cargo.toml` 仅提供 formatter 所有权和 Rust edition 上下文，不能独立构建。实际 build 使用另行准备的完整 3ffe Linux 工作树；同期已资格的研究源在 `SOURCE_INPUT.json` 逐项冻结，30 项未改源码前后 SHA 均一致。这里的 source tree 是本集成补丁链的身份，不能替代实际组合构建的 complete source guards。

## 原始验证记录

唯一 desktop job `1a25ed2cfdf-10ced-1bb4` 真实终态 exit 0；归档 `validation/originals/objective-json-feature-v1-originals.tar.xz` 为 56,260 字节，SHA-256 `a6480e6ac672a21dd95c5c10f8f2d5aa537637d4523202450726ebe2fb89b7c2`。原命令和完整日志在归档同目录及 `validation/host/`。

| 命令 | 结果 | 墙钟秒 |
|---|---|---:|
| `just test -p codex-hepta-agentd --lib -E 'test(objective_json_features)'` | 5 passed、269 skipped；nextest 实际测试 17.104 秒 | 1470.887218 |
| `just fix -p codex-hepta-agentd --lib` | exit 0 | 789.286538 |
| `just fmt` | exit 0 | 4.243466 |

nextest run ID `5c17f8f4-2c86-43f7-b97a-1821f2183934`。五项覆盖精确 canonical body、请求身份与撤销；错误源或 owner 的前向前拒绝；真实超长捕获正文拒绝；前向中途撤销的完成后拒绝；实际输出形状漂移拒绝。包括真实原 owner、签名、SQLite 和 Replay 调用，但测试中的 Encoder 返回的是显式 fixture 数据。

5 份源的测试前 SHA 与 Clippy 后 SHA 完全一致，formatter 仅改变两个新增文件的布局。Clippy 意外触及的既有 `cell_split_owner_tests.rs`、`cognitive_context.rs` 已完整保存 before/after 并恢复，见 `EXCLUDED_UNRELATED_CHANGES.json`。遵照原仓库要求，fix/fmt 后没有重跑测试。原 9 项 Objective 和其他旧 suite 不计入本轮结果。
