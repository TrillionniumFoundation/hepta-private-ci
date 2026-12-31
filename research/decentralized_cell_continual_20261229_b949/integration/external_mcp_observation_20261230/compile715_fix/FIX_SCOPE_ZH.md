# External capture：原 715 编译诊断的两行修复

固定生产父为 `1c8fd07d2ebb044cb909b44277afbf24723068c4`，tree `46af7dacc3263299623b727ed9628d871983ccc6`。原资格源码为 `715eeac661dd2f7ecabdb610117ea41c7b3f591c`，原 run `52906582492`。本次独立 GET 读取其终态为 completed/failure，未重试或改动该运行。原完整日志、ZIP、四个 Agentd 编译失败记录由原队列管理者保全；本补丁不是那些目标已通过的证据。

## 精确差量

1. `external_mcp_public.rs:139` 的 bounded 函数从 `pub(super)` 改为 `pub(crate)`。现有 `external_mcp_capture.rs:20` 本来就把它以 crate 可见性重导出给 sibling Replay 模块，原声明不能支持这一重导出，触发 E0364/E0603。新范围只到当前 crate，未增加 crate 外 API、执行权限或观察能力。
2. `external_mcp_capture.rs:133` 的 context tuple 使用 `self.namespace.to_string()`，与同源 Replay Document 的 namespace/observation digest JSON 边界一致。Core Digest32 没有 Serialize，本来不能直接放进 Serde tuple（E0277）。它的既有 Display 合同给出完整规范 64 位小写 hex；原非零 namespace 验证和最终 opaque Digest32 字段保持。

完整补丁为 `CAPTURE_COMPILE_FIX.patch`。两个原 blob 分别是 `c68a9db167f50246db26ee4841c5363d7e26c546` 和 `adfcbfd987e5c887ec733246fe8efa2f806b131f`。除上述两处文本替换，两个生产文件其余字节保持；没有改测试输入、model-only 工具门、效果 owner readback、来源 Store/Replay、Core Digest32、费用或容量门。

## 同模块序列化复核

已从精确父全文读取 capture/public/types/effect/replay 五个源。public 的 MCP 身份 tuple 只含 server/tool/arguments；PublicItem/PublicResult、结束 lifecycle JSON 也不含 Digest32。effect 序列化原已定义的 owner receipt，保持其原值。types 的 opaque observation 不具备 Deserialize 或任意 DTO constructor。Replay Document 的两个 digest 已在父提交使用规范字符串；其独立 source/consumer/purpose 检查不变。

这次没有新增笼统 Serialize 实现，没有把任何内容摘要转成权限。只修了实际编译日志与原源共同确认的两项，未借机改其他行为。

## 验证状态

两份原源、候选、精确差分和执行状态先保存 functions store，再发布独立 feature。当前执行器 offline；本次 **0 Rust 测试、0 CLI 构建、0 CI 激活、0 模型/MCP 执行**。因此只报告静态修复并逐全文远端读回，不报告编译通过。后续沿根管理的固定新源码资格执行；仓库要求的同源 `just test`、最后 scoped `just fix`/`just fmt` 也应在该明确新源中完成，不能借原失败运行补写成功。
