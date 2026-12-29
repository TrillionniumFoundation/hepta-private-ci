# 正常格式入口：第一次实际尝试在 Git 拉取阶段失败

固定 base 为 `114e61e566e16f945b99fe5f12085bbbf27de7af`，固定 head 为 `98898ccd5608ab49821c09b44d8cd6f991742034`。原样使用既有 Git 配置建立独立 checkout，随后执行普通 `git fetch --no-tags --depth=54 origin <head>`。

远端实际作业 `rog/1a2c301fd8e-49c7-18c4d` 的 H 退出码为 1，完整输出已持久化且没有截断。初始化与添加 origin 成功；fetch 在 240 秒期限被 SIGTERM 终止，返回码 -15，fetch 的标准输出与标准错误均为 0 字节。owner 总耗时为 240.0996679269956 秒。

`fmt_attempts=0`、`fmt_completed=false`、`complete=false`。因此这不是格式检查通过，也不是格式规则报告了代码缺陷。未执行模型、参考计算或测试；没有自动重试。

原始 stdout、完整 H 状态和读取记录保留在同目录。原先 SOURCE_ONLY 的 145 项输入检查及 203 路径格式归属分析仍只是前置分析，不能替代这次未执行的 `just fmt --base <base>`。

接下来检查现有授权连接的正常 Git 传输与证书配置；保留本次失败。该故障不是自动审批拒绝，尚无证据将其归因为凭据失效。
