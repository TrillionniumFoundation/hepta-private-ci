# Terminal attempt scope：实际 E0277 最小修复

## 实际问题与固定源

实际 aeea 工程门 run 50398509641 的原 stderr 为 Git 89e0520edaf5fd91047157fa27b60db4daac5117（64684 B，SHA256 17effe8003d32828775622c5b48b6a9f7286d3fa378fd4332777add7ae7f3294）。本次完整字节身份已核，仅相关编译诊断作语义阅读：Sha256Digest 没有实现 Display，cargo test --no-run 在编译阶段失败；没有执行测试，fix/fmt 未开始。

候选唯一生产前像固定于 f430cbd333d46f53f505372a935e78e062937b0c：codex-rs/hepta-agentd/src/shared_terminal_attempt_settlement.rs，Git ad753c1dcc4d6a61132198758b0e0b98eb1091f2。当前文件全文与已读 3ff 源及 ca42 V3 源相同；正常 Git 读取另外确认 aeea、fc46 Prompt 版同一表达式仍未修复。历史各版文件整体不同，不能以当前整份后像覆盖旧提交。

## 唯一代码变更

把 scope 格式化参数 workspace_binding_digest(&identity.workspace) 改为 workspace_binding_digest(&identity.workspace).as_str()。生产仅 +1/−1，新增 9 B；后像 Git d0a2a558ca394fd94a5f5cbedc6c87ee8b206dc4，9932 B，SHA256 91ddea45c00394c0d9ffde1783985da1bd66fd387b6e6c0d71b3c2b27b4a9014。

实际公开定义链已全文读取：hepta-memory/src/framing.rs 的 workspace_binding_digest 返回 codex_hepta_contracts::Sha256Digest；hepta-contracts/src/receipt.rs 的 for_bytes 用 SHA-256 的小写 hex 构造，as_str 借用原字符串。此处由 for_bytes 构造的返回值确为 64 字符规范小写 hex；不依赖 Debug 展示、不新增全局 Display 实现。

域前缀 hepta.terminal-attempt-owner.v1、分隔符、AgentId、workspace 算法和外层 Digest32::of_bytes 均原样。临时 digest 的借用只在同一 format! 表达式内使用，格式化结果立即提供外层 hash 输入，不将借用存出表达式。

## 范围和历史

这一修复使现有 scope 表达式具备正确的 Rust 格式化实参类型；未更改 store header、owner identity 检查、恢复规则、权限、训练、费用或任何历史原件。对已有 journal/witness 仍执行原 scope 一致性门，不进行迁移或重写。旧代码在本次已观察编译中失败，不能虚构旧成功执行的 scope 字节来声称逐运行兼容。

原 aeea 失败、后来候选中相同缺陷、修复后的新源码分别保留。此前 queued/其他固定源工程门不被这个候选追溯修好；后像尚未编译、测试或格式化，也不保证 whole Agentd 门没有其他问题。

## 验证

只做正常 Git 原件读取、完整字节 SHA/Git 校验、一处唯一文本替换及正逆还原、候选 create_blob 后原文读回。未 AST、import、执行候选、Rust 编译、测试、fmt、H 或 ref 更新。本次不添加镜像实现测试；真正编译验收仍由 ROOT 决定固定新 source 的正常 whole-crate 工程门。
