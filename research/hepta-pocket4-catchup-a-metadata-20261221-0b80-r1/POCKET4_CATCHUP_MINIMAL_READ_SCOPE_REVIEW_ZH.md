# Pocket4 catchup A 阶段最小读取：独立范围静审

本审只读 MINIMAL_READ_PROPOSAL_ZH.md、PROTOCOL_DRAFT.json、SOURCE_INPUT_PINS.json；未读取 Pocket4 现场、未导入生产程序，0 provider/socket/模型调用。草案仍不可执行。

## 结论

A 与 B 边界清楚，A 的配置白名单、journal 仅两字节、HFX 正文零字节、禁止生产 Replay/Init/PreparePrivateState，以及 raw identity/environment/OMS 不外传的合同自洽。读取上限的逐项最坏和小于 192 KiB；配置缺少实际 PID 时只可 configured_only，不能据静态配置证明历史失败分支。未发现需要扩大 A 数据范围的问题。

## 编码前须保持的具体边界

1. `systemctl --user show` 和 `journalctl` 是明确允许的两个只读系统命令；通常前者需与 systemd 的本地 IPC 通信。`forbidden_calls: socket connect` 应精确写成禁止探针自行连接 broker/production tools.sock/任意 socket，而不能同时把已授权系统命令的内部 IPC 宣称为零。不得为此改系统权限或增加业务请求。
2. 8/16 KiB 命令输出上限须在读取管道时 enforce，不能先无限 `communicate()` 再检查。超限原命令终止/失败一次，不保存 raw stdout/stderr；错误只导出固定码。journal 输出中自由文本也必须在远端内存过滤。
3. 5 CPU 秒若只设置 Python 的 RLIMIT_CPU，不能称 Python 加两个子命令的严格共同 CPU 帽。最终代码应明确子命令限额/总 CPU 口径，10 秒外层终态仍是完整事件验收条件；不添加未观察的 cgroup 资格。
4. `/proc/PID/exe` 是已声明 proc 链接的身份读取例外；其他配置/状态路径仍不能沿未知符号链接。一次 systemctl 快照的 InvocationID 与两次 PID starttime/exe 核对只能证明这次观察的绑定，不能当成历史失败输入快照。
5. 当前无源代码，故尚不能验证异常文本不泄漏、上限实现、最终 fsync/输出计账；这些应随实际 DRAFT 源冻结后审查，不能把范围审阅当成执行资格。

对 B 未作授权或解析器等价资格结论。没有依据该方案改动任何现场文件、服务、订单或模型。
