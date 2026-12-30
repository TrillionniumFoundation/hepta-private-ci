# Native typed Replay：分阶段实现状态

## 固定基准与范围

基于 `faf4a2c7230e7c7a120e1cff7d92eff14751792d`，独立分支 `feature/native-typed-replay-20261230-b949`。

第一阶段新增 worker 的 `native_turn_replay.rs` 与最小公共导出。它保留真实 live driver 私有产生的 `NativeObservedTurnV1`，由 source owner 明确保存；独立 Memory Replay grant 仍负责 consumer、workspace、parameter scope、精确 Memory revision 与当前撤回状态。普通 CLI 没有自动安装采集、保存或授权训练。

`NativeStoredTurnV1` 和 `NativeReplayTurnV1` 的字段私有，无反序列化或普通 DTO 构造能力。完整 document 同时保存原 request、terminal、output 字节和全部原始 operation / App Server binding；穷尽解构使未来 binding 字段变更成为编译检查义务。返回观察时重新调用真实 source Store。

保存前完成 64 KiB 有界序列化，符合当前 Memory 的文档上界；超限不会截断原观察。source append 和 Memory create 是两个真实持久步骤。Memory 调用未返回成功时，`SourceAcknowledged` 保留已确认的 source revision 与原 Store 错误，不声称未知或失败提交完全没有写入，也不返回可消费的 Replay 能力。

## 依赖与 Bazel 门禁

仅增加仓库已有 `codex-hepta-memory` 的直接内部依赖；没有第三方新依赖或版本变更。当前普通路径原本已有 `worker → Agentd → Memory`，新边只缩短它，没有给 Agentd 增加反向 worker 依赖。

`codex-rs/Cargo.lock` 仅在原 worker package 的 dependencies 数组增加一个 Memory 名称，包数量与其他包记录保持相同。本地 Python TOML 对比验证了这个范围；这不是 Cargo resolution 通过记录。

`defs.bzl::codex_rust_crate` 通过 `src/**/*.rs` 和 `all_crate_deps()` 接入 Rust 文件与依赖，通过 `tests/*.rs` / `tests/**` 自动发现集成测试和 support。因此不手工添加重复 BUILD 依赖列表。

AGENTS 要求的 `just bazel-lock-update` 必须由唯一 Mac 队列在当前受测任务之后，对 root 审查合并的固定后继执行。应保存生成命令与结果，若 `MODULE.bazel.lock` 发生变化将其随本变化提交，再进行 `just bazel-lock-check`。此阶段没有假造或手写生成器结果，也不声称 Bazel 元数据门禁已通过。

## 验证状态

第一阶段仅持久化生产源码与明确的依赖变化；真实 Native driver + Memory / Replay 回归将在独立测试文件加入下一阶段。尚未运行 Rust 编译、原生回归、格式化或 Bazel 更新。现有唯一 Mac checkout 与队列未被修改。

本模块只连接历史观察与当前来源读取许可，不证明教师正确性、完整 token/tool 轨迹、模型质量提升、Cell 发布/采用授权或 proof-of-useful-work 收益。
