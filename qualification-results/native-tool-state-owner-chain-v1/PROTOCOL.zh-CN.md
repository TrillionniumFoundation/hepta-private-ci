# 真实 Tool 原生状态链：工程协议

本协议在执行前固定。当前状态 PRETEST，0 Rust 测试、0 Python 学习进程、0 新工具调用、0 科学样本。根代理统一冻结源码，运行 `just test`，最后 `just fmt`；这里不启动第二个 Rust gate。

## 固定输入与身份

仅使用既有 14 条完整公开 v2 Tool bodies 与两个原始 read/stage/read 窗口（5/6/7 和 10/11/12）。两窗口的原 PLAN SHA 为 afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21。全部原 private attempt 审计仅由 Rust owner 读取，Python 只得完整公开正文、三 public SHA 窗口和完整 prior。当前宿主的 CPython/17 标准库模块身份是新明确 runtime epoch，不改旧 Python 成果身份。只使用固定 10 个 public 文件。

配置为 `HEPTA_TOOL_STATE_NATIVE_CONFIG`，schema `hepta.tool-state-native-host-config.v1`，完整字段 schema/python/python_sha256/project_root/source_pins/runtime_sha256/maximum_elapsed_seconds/identity。运行根 `HEPTA_TOOL_STATE_NATIVE_REALM` 必须原本不存在，任何失败或未知均保留原目录，不自动重跑。

## 固定实际顺序与判据

1. 在持久独立目录初始化实际 protected-clock/registry/frontier/SQLite Memory；Replay scope 来自完整 typed Tool identity。独立新 ResearchLearningNamespace 提供真实 root/custody、Observer/Evaluator，不使用软件签名适配器。
2. 固定空 v2 prior，由显式 Tool fixture Artifact writer 发布为 DatasetIndependent Policy。全部完整 manifest、签名和 owner 原返回保留。
3. 14 个旧 public sources 经真实 Memory grants、实际 Artifact CURRENT，与原窗口形成完整 proposal，真实双方签名冻结。调用既有 ModelUpdate dispatch 和固定 Tool worker，模式 migrate。要求 14 正文、2 窗口、6 条功能事实；这不增加原映射辨识度或科学样本。
4. 仅原实际 capture 全部后置检查通过，才能产生 Derived Policy material。以实际 Frozen digest、真实前代 ID/generation、完整原请求/输出/租约/proof 发布；独立 writer 真实签署 CURRENT，不授采用。
5. 真正丢弃并重新打开 Artifact writer，重新读取完整 payload 和保留的原签名 head；对新的 prior pin 重新冻结。第二个独立 Python 进程 restore，要求完整 Artifact 字节相同且 PID 不同。
6. 撤回实际首个 Replay grant。第三次请求必须在进程 prepare 前拒绝，不产生新 attempt 目录，前两进程原文件保持逐字节相同。保留原撤回与拒绝原因。

固定预算：Memory 原租约 120 s；本轮 Replay grants 90 s；独立签名每次 60 s；ModelUpdate 租约 60 s；同一既有 Replay callback 上限 30 s；child 上限由预先冻结 host config 给出且受原 1..25 s gate 限制。不修改生产期限以追求通过。所有失败、超时、UNKNOWN、部分结果保留，不能将后置失败改写成未执行。

## 结论边界

这是显式 Tool 配置的工程 fixture；只有 2 个新 Python 状态进程和真实 native owner 操作，没有新工具环境调用/神经前向/独立 GoalError 标签/DatasetV3/采用/新任务收益。Native writer 在同一 Rust 进程真实冷打开；不把它称为完整 daemon 重启。生产普通入口仍需封闭 Tool owner factory 与 v3 planner 连接。相同算法向强普通 adaptive agent 开放。

旧 CountPublisher 的 Counts 分支保留所有原 id/schema/单头原件文件名；新增 ToolState 为封闭独立变体。既有 Context::new 保留原 scope，只有本 fixture 使用新持久根/明确 scope。共享变化必须连同旧 Count 实际两 worker 回归门验证。
