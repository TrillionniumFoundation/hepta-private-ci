# Pocket4 行情入口：只读连接阶段定位

本次新增结论是：保存的采集失败应先按本机工具通道检查，现有证据不足以把它直接归为券商 TCP 入口未启动。Pocket4 的权重、服务、订单和运行门均未修改，未主动连接券商或重新请求行情。

## 当前可核查事实

V53 的三个完整独立状态文件仍显示 114 个 completed、2 个 failed、0 个 running、0 个 admitted；控制器等待新的成熟标签，成熟标签为 0。当前候选为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。这些是保存文件中的状态，三个文件不构成原子快照；此处没有重读完整 adapter。

新 `network_inspect` 只读取 Pocket4 的网络元数据。其原监听表包含 `*:4002` 的 Java TCP LISTEN 记录。因此“这个 TCP 端口没有监听”不符合这次观测。监听不能证明应用会话、市场数据权限、认证或到券商的连接健康，也没有把这个 Java 进程的用途仅凭端口号当作已证实身份。

对当前采集分段只读取了开头 4,096 字节。读取时文件总长 268,977 字节，返回 `eof=false`；不能称已读取全部日志。完整换行记录只有 5 条：1 条 HEADER 与序号 1 至 4 的 4 条 FAILURE，末尾不完整行未解析。分块 SHA256 为 `54c32731d97e875b7ac3f3798a11a7c40e3a72f9f83467dc4c8fd0f77d2ebd52`。

这四条完整失败均记录 `SOCKET_CONNECT_FAILED`、退出码 4、诊断来源 `STDERR_DIAGNOSTIC`、stdout 长度 0。stderr 长度为 22，其摘要与字面 UTF-8 文本 `SOCKET_CONNECT_FAILED` 后接一个换行相同。这里验证的是已经保存的诊断字段和固定字面量；没有重新运行 CLI、模型或采集器。

## 源码所指的连接阶段

读取的仓库版本为 HeptaTrader `ffec655e69c610e0c4af41c00e3565e84edeb940`。完整源文件与原 Git blob 已保留：

| 文件 | Git blob | 与诊断相关的行为 |
| --- | --- | --- |
| `HeptaTrade/tool_host/unix_tool_client.cpp` | `f05f97e45f7dc86c3f099716fda25c9a15cc8a7c` | 创建 AF_UNIX socket，`ConnectUnixSocket` 返回失败时设置该 reason；这段尚未进入帧写入与读取。 |
| `HeptaTrade/cli/heptactl.cpp` | `b51b81ea5f042ffc22e74e779714bf303e2d54a0` | 普通 call 路径将客户端失败原因写入 stderr。 |
| `HeptaTrade/cli/heptactl_command.cpp` | `580d9316bbeef0640a696ad169d71ceb0e9f26fa` | 本机 socket 路径来自配置环境或显式参数；token 与 socket 的缺失有各自的解析拒绝。 |
| `research/neuron_learning/laya_cell/shadow_quotes.py` | `a0523d9e0277b0532558478f8f665c5b28601f09` | 历史采集脚本使用普通本机工具 CLI 请求报价；该文件尚未与当前 collector 摘要绑定。 |

因此，在这份已读源码中，该 reason 指向 **CLI 到本机工具 Unix socket 的连接阶段**。这是一项源码与诊断对应的推断，仍以实际安装版本相同为条件；它没有证明具体 socket 路径、权限、进程或会话就是当前唯一故障原因。

主源码链接：

- [UnixToolClient](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/HeptaTrade/tool_host/unix_tool_client.cpp)
- [CLI main](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/HeptaTrade/cli/heptactl.cpp)
- [CLI parser](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/HeptaTrade/cli/heptactl_command.cpp)

## 未闭合的身份与数据条件

尝试用 regular-file metadata 接口读取已知 CLI 路径时，接口因符号链接返回 `OSError: [Errno 40]`。该接口明确拒绝符号链接，因此这条错误不能解释为已证实安装路径存在符号链接环，也没有提供实际目标文件的摘要。本次未换用执行命令绕过该读取限制，未读取 token 或其他凭据。

后续若要建立确定根因，仍需通过正常可用接口取得当前 collector 与 CLI 的完整版本身份，以及非敏感工具端点状态；服务恢复和券商订单状态必须遵循原有正式流程。旧 OMS 末状态未终结的问题保留，不能因本机通道诊断就推定历史订单已经成交、撤销或不存在。

本次定位说明为何不能用历史 32 行 PRICE 小样本上的校准改善，替代新的成熟标签和真实未来评价。直接改权重可以改善固定可观测问题；数据源不可用和当前候选缺少前向试验仍是独立的端到端阻塞。

原始网络表、文件路径与完整工具响应保存在私有证据包；公开文本仅保留必要的阶段结论和源身份。来源内部时间戳按其原值保存，不作为客户端当前日期的替代。
