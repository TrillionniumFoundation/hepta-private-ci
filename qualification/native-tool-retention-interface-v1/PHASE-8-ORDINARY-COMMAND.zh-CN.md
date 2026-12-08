# 显式普通保留 / 读取命令：PRETEST

`hepta-learning-research` 新增 `operation=retained_tool_history`，schema 为 `hepta.research-tool-retention-command.v1`。外层仍要求完整请求 SHA、原 namespace 外部 pin、原 data/custody 路径及实际 protected clock policy；绝不自动 create/re-enroll。新增命令没有执行或启动子进程。

task 共同字段为 `operation_id`、`host_config:{path,sha256}`、`request`。host_config 必须是原完整十文件 Tool producer profile；只由其构造期望的 authored 空根字节来核对并打开既有 Tool Memory，不发布新根或运行 producer。

- `request.action=retain`：另给 `retention_key`、完整 `sources:[{policy_id,revision},...]`（1–16 个不同真实 grant）与明确 `retain_until_unix_seconds`。先通过原实际 Host/SQLite 当前读取，再进入独立 A custody/新显式 retention permission/SQL H ACK 流程。已过期或撤回的旧十四单 grant 仍拒绝；不按相同 body SHA 替换 grant。
- `request.action=read`：另给同一个 `retention_key`、新 `request_key`、`lifetime_ms`（最多 30000）。只打开原 Available floor，经新的短 U 现场读取；固定完整内容预算 4 MiB、协作读取窗口 15 秒，仍受更早的原 owner/A/namespace 期限限制。

两个 action 都有 create-only operation journal。完整原管理员、SQL、A、U 返回在错误传播前放入 progress 与各原阶段文件；末端 RESULT 保存错误仍返回原完成值及独立归档错误。CLI 先保存完整 public receipt，再报告 completion 拒绝。新 `completed_retention` 只是由实际返回与各后查结果计算的回执状态，未被当作任何权限输入。

grant 数与 batch 中公开 body 数分开：命令不擅自推导 body 数，也不把读取旧正文算为新 Tool 调用、训练、独立 GoalError 或科学样本。后续模型与 ACT 仍须独立原生门；本命令不改变已派生 Artifact 的原祖先约束。方法计时明确不含外层请求解码与 namespace open，完整进程成本应由实际执行器记录。

新增一个纯命令解码测试源码覆盖 Retain/Read 两个闭合 action、重复字段与调用方自称 CURRENT 字段拒绝；真正 owner/到期/冷开/撤回测试已在上一阶段。此次仅 `git diff --check`，0 Rust/命令/Tool/训练执行，等待父线冻结实际 gate。
