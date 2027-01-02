# ACT preparation-only R0：审阅后唯一执行的绑定封套

此目录准备实际生产源码和两份正式 B3 产品。它不是 ACT 数值资格结果。源码/控制当前仅已构造与静态、普通文件机械核验，尚未派发此工作流。

## 绑定

- 生产母本：f9357e12607725ac29e957b7dc683a20b9009025。
- 完整生产 tree：5ed8d3e28c275e4c5eafe3f0d786552c7adccc37。
- 原 canonical23：095b02d7e6dd90dce74ed092c0882b721d0efab8。
- 主审完成的 f935 三方 overlay：b8c52f81566628334e097d14663595c301f5981d；23 unique，22 候选原字节不变。
- 触发父：0294711298298ee0b8916fffa9efc39633e600d2。
- 唯一 marker：[ACT-PRODUCTION-PREPARATION-R0-ONCE]。
- 仅 GitHub push / main / attempt 1 / job qualification。主审最终核对后发布；不得 dispatch 或 rerun。

CAPSULE_MANIFEST.json 绑定所有输入全文与命名空间；BINDING.json 列出本次精确新增路径。生产父、触发父、路径集合或完整源不匹配都会在准备前拒绝。只在主审批准的这个生产像准备，不对工作流触发时的其他并发主线代码作未经审核的覆盖。

## 实际准备范围

完整 B3 → scoped fix → 全仓 fmt → Bazel lock update → fmt check → Bazel lock check → 完整最终 B3 → scoped clippy → 保存件 reader。ACT/forecast 应用调用 0，测试运行 0。正式 compiler/bootstrap 工作据两个原 B3 报告单独记录。

所有格式后源码、Git mode、锁变化和完整差分必须保管。仅准备产物经主审审定后，才能建立另一个正式 qualification 源版本和执行身份。原 8,633 回归 + 40 typed ACT + 3 forecast、9 注册与 5 纯 Rust 测试仍未由本任务完成。

## 保管与终态

仅当原 service 身份、原 pidfd、held cgroup、原成功终态、全部阶段、保存件 reader、原 Actions run/job/steps 及全部 artifact 字节共同通过时，准备才可接受。原失败清理的 E 扩展不改变成功条件。完整 archive 缺 receipt 或未全核时，collector 保留原未闭合文件并在原预算内尝试另名 partial，不重建结果。

两 B3 原始数据加清单 512 MiB，独立 ZIP 256 MiB，全 evidence 512 MiB，工作 native 树 4 GiB。完整容量依据与 A–F 差分见 CONTROL_REVISION_SCOPE_R1_ZH.md。原 unbound 正式控制、全部旧失败及机械测试首失败均保留。

reference/ 中旧 R0 checklist/README 保持历史原文；它们不是本 preparation 的当前验收声明。当前条件以本 README、PROTOCOL.json、BINDING.json 和完整 manifest 为准。
