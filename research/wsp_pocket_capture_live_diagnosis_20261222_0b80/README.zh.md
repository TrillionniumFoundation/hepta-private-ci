# Pocket4 新输入阻断：现场采集源、客户端与运行日志

## 结论

截至保存于 **2026-12-22 12:04:39 EST（17:04:39 UTC）** 的采集状态，当前片段有 184 次失败、0 条有效报价，仍是 `CAPTURE_UNAVAILABLE`。新输入不能用于训练或新时间验证。此前 11:42 EST 的 278 次失败属于另一个片段，不能通过相减推断恢复或整体失败速度。

新取得的实际运行日志进一步显示：Execution 反复因 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 拒绝启动并退出 6；Gateway 等待执行事件通道约 240 秒后报 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`、退出 7，再由既有服务规则重启。它们与采集端的 `SOCKET_CONNECT_FAILED` 一致，支持“执行恢复检查阻断下游网关与新输入”的解释。此次没有取得每次连接的 errno，也没有重演每条失败调用，因而该因果连接仍明确标为运行证据支持的推断。

这条故障链发生在模型输入生成之前。权重编辑实验与这一运行故障分开处理；本次没有发起新的报价、订单、训练或模型调用，没有修改服务、账户历史、恢复检查或保护状态。

## 观察轴与来源

| 观察 | 实际结果 | 范围 |
|---|---|---|
| 10:40:05.685 EST 的完整模型/训练观察 | RUNNING=0、COMPLETED=114、FAILED=2；新训练处于前向窗口守卫 | 既有固定交付 `644d017…`；不是本次重新读取训练状态 |
| 11:42:38 EST 的采集读取 | 该片段 FAILURE=278、QUOTE=0，原因全部为 SOCKET_CONNECT_FAILED | 单个保存状态文件 |
| 11:50:15.376 EST 的失败诊断读取 | 保存记录序号 10、11、12，native 退出 4，stderr 诊断来源、stdout 为空 | 当前片段首尾窗口及状态；没有重新调用客户端 |
| 12:04:39.511 EST 的后续状态 | 新片段 FAILURE=184、QUOTE=0、连续失败184 | 原片段已变化；不是跨文件原子快照 |
| 原日志最后两轮 Execution 启动 | FX cash restart catch-up execution invalid，退出6 | 仅所读取的16条运行日志 |
| 原 Gateway 最近两轮等待 | execution event readiness timeout，退出7；按既有规则重启 | 独立读取12条网关日志 |

10:40 的 checkpoint 当前性与 12:04 的输入状态具有不同观察时间。本次没有将较晚的采集读取冒充较晚的完整 checkpoint 检查。`process_state=RUNNING` 只表示采集循环存在，不表示已取得有效数据或模型正在训练。

## 当前采集源已与服务绑定

当前 `heptatrader-laya-feed.service` 使用 `b7ac48…` 配置、`cfd9bff500eac0332dfcba2d51db254ed48c419291ca55bbb909b3266c53ee71` 发布目录；实际 `shadow_source.py` 为 14,741 B，SHA-256 `d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6`。三个源文件与配置声明的哈希均匹配。

读取的实际 quotes 文件头也声明相同 collector 哈希。这补上了早先保存源码审阅未具有的现场版本绑定。此前从训练配置取得的 `08082…` 发布目录及其 19,996 B shadow_source 仍保留为另一版本，未用于冒充当前 feed 的行为。

当前源通过既有命令调用 `heptatrader native … call market.get_quote instrument=EUR.USD`，将退出状态、有限错误码、来源以及 stdout/stderr 的长度与摘要保存为诊断。读取的三条记录均为：

- `exit_code=4`、`reason_code=SOCKET_CONNECT_FAILED`。
- `reason_origin=STDERR_DIAGNOSTIC`，stderr 长度22，stdout 长度0。
- 没有正常报价结果包；此处不能推断订阅授权、市场数据质量或交易执行质量。

没有尝试从 stderr 摘要恢复任何隐藏内容。诊断明确保留 `full_chain_verified=false`、`full_source_read=false`、`cross_file_atomic=false`。

## 实际命令入口与网关

已用只读 `readlink` 取得 `/home/alex/.local/bin/heptatrader` 的目标，然后通过正规文件读取接口完整读取该普通目标与两份声明文件；未执行该入口。

当前 wrapper 为6,879 B，SHA `1611e218c9b627b88d2336beea9492e5d86cbf5cf2233c2f423a9f2f22b39a51`；helper 为7,285 B，SHA `87a1be2e138e3a7e42d93de0f684682eef13f8e21d26409fb3cd93d3963dd036`。二者均匹配所读 manifest；manifest 本体 SHA 为 `559a7aa9022e8305bfb6d3397c417db7858cecc9cb4546f5f99c91a33b8bbd5d`。

wrapper 的 native 分支显式选择当前 operator 发布的 helper，使用 `${XDG_RUNTIME_DIR:-/run/user/UID}/heptatrader/tools.sock`。helper 按 manifest 中固定路径与摘要选择客户端；声明的 heptactl 是 `sdk-9682cca-20261027` 发布下的文件。此处是源与配置的完整读取，不是客户端二进制的重新编译或其运行镜像的证明。

当前 `heptatrader-gateway.service` 的实际 override 指向 `fullpush-observation-1877b20a2947-e17a4d871b512bec` 发布；Execution override 指向上述 `sdk-9682cca` 发布。已读取服务状态、FragmentPath/DropInPaths 元数据及所有列出的普通 drop-in 文件。某一瞬间的 `active/running` 不能证明网关已建立其服务端点：原日志随后显示其启动就绪等待最终超时。

另外存在的 `heptatrader-observation-gateway.service` 是停用的旧 WATCH 服务，不能据它 inactive 就认定当前 native 客户端使用该服务，也不能通过启动它替代当前路径。此次未修改或启动任何服务。

## 原事件及计量

| 原事件 | durable结果 | 完整stdout / stderr |
|---|---|---:|
| `1a29ea923b1-d253-ba2b`：保存失败记录读取 | succeeded / 0 | 2,999 / 0 B |
| `1a29eb0ad26-d253-bac1`：CLI链接元数据 | succeeded / 0 | 152 / 0 B |
| `1a29eb77f65-d253-bb53`：当前unit路径元数据 | succeeded / 0 | 1,409 / 0 B |
| `1a29eba8ed3-d253-bb97`：当前两服务16条日志 | succeeded / 0 | 7,880 / 0 B |
| `1a29ebb18a1-d253-bba1`：Gateway独立12条日志 | succeeded / 0 | 5,646 / 0 B |

五个原事件均已核完整终态、独立日志偏移与全字节，无超时、取消、截断或未知结果。最初一次仅返回上下文截断的 readlink 调用沿原 job 恢复，不另发新事件。

冻结诊断程序只允许读取固定状态树中的状态、8 KiB文件头和8 KiB文件尾；科研文件总读取19,215 B。其最终结果前内部CPU为0.000133110秒、wall为0.000771639秒；这是程序内测量，不是网络运输、整个H任务或所有现场诊断的总耗时。无模型/梯度/新BFS/DP/PMF调用。

公开目录保存诊断源、冻结合同、完整诊断结果、经核对的原H终态及日志，以及安装源身份与观察摘要。完整安装配置、原始工具返回和现场源副本保留在任务私有证据目录。`SAVED_SOURCE_REVIEW_ZH.md` 是较早的保存源码审阅，保留其当时的限制；本报告中的现场读取进一步补上 emitter 和当前客户端绑定，没有追改原审阅的观察时间。

## 对后续训练与权重工作的影响

恢复新时间验证，需要先用真实的执行恢复证据定位并修复 cash catch-up 拒绝原因，再确认当前网关就绪和采集得到有效报价。现有日志尚不指明哪一条恢复记录或哪一个字段不合法；不能由一个错误码推断可安全修改历史执行记录，也不能通过降低恢复检查来宣称数据恢复。

离线 checkpoint、固定世界、实际权重和原生事务仍可继续研究。其收益结论维持各自的数据与数值范围；没有新输入时，不能把旧样本重放称为新的交易验证。本轮也没有将静态源分析计入模型复现次数。
