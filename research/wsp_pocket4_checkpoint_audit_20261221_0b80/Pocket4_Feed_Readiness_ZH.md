# Pocket4 HeptaTrader：真实前向验证的数据入口阻塞

日期：2026-12-21。以下为本轮只读实机观察，时区 America/New_York。所有时点分别记录，不把多次读取称作原子快照。

## 已定位的故障链

| 层级 | 实际观察 | 对当前研究的影响 |
|---|---|---|
| Laya quote capture | 13:22:30，新 capture segment 为 0 条有效 quote、43 条失败，状态 CAPTURE_UNAVAILABLE；最近失败码 SOCKET_CONNECT_FAILED | 当前片段不能构成未来验证样本 |
| 本地工具入口 | 13:46:55，配置指向 /run/user/1000/heptatrader/tools.sock，文件不存在 | capture 的连接失败发生在本地 Unix socket 入口 |
| tool gateway | 日志反复记录 TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT，然后 exit 7；systemd 重新启动 | gateway 尚未完成 execution/event readiness，不发布完整工具入口 |
| execution service | 13:56:11，activating/auto-restart、MainPID=0、上次 exit 6/NOTCONFIGURED、NRestarts=49108 | execution 服务不能完成启动 |
| execution 原因码 | 实际日志为 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID | 启动被 FX cash 的 journal/checkpoint 一致性检查拒绝 |

NRestarts 是当时服务累计计数，不解释为本日发生次数。另见到 BLOCK_RISK_INCREASE_ONLY；它不是本次证明的唯一退出条件。13:22 新片段的43失败也不能和此前片段356失败直接当作下降趋势。

当前仓库源码显示 gateway 先进行240秒有界 readiness 等待，成功后才启动 Agent OS 和工具入口；这与约245秒一次的超时/重启日志相符。捕获客户端在 Unix connect 失败时报告 SOCKET_CONNECT_FAILED，因此不能直接把这个码等同于外部 broker 网络错误。

## 一致性检查的范围

固定仓库源码中，同一个 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID 可由多个条件返回：成交 correlation 或 side 不匹配、缺少对应 baseline、现金增量越界，或存在已接受但没有完整成交/可信零成交取消证据的订单；外层 baseline 校验也可返回此码。日志本身没有区分这些分支。

因此当前结论是“执行服务的重启追账一致性检查拒绝”，而不是已证明某条账本损坏、某笔订单的经济状态或具体账户余额。实机安装二进制与此仓库 commit 的完整构建身份尚未证明，源码用于解释同名检查路径，实际故障码来自现场日志。

## 对权重实验的约束

当前候选之前登记为 NO_FORWARD_TRIAL、future_observations=0；这次只读检查进一步说明，等待真实新报价的试验不能由修改模型权重解决。离线冻结数据实验和解析模型实验可以继续，但不能据此填补真实交易前向成绩。

本轮没有重启服务、清除执行队列、修改 journal/checkpoint、补造取消证据、更改交易权限或应用模型候选。修复该故障需要对真实执行记录和可信 broker 状态进行独立对账；更改参数不能替代这一步。

## 证据与复现

完整选择性字段、日志摘要哈希、原只读脚本及机械失败回执保存在 Pocket4_Feed_Readiness_20261221_0b80.private.json。脚本仅查询 systemd、journal、明确路径的状态和配置字段，没有采集凭据值。早期一次读取因服务正处重启间隙而获得 PID=0，另一次因未展开 unit 中的 %h 路径失败；两次失败均保留，后续只读版本修正读取方式。

固定来源：TrillionniumFoundation/heptatrader，commit ffec655e69c610e0c4af41c00e3565e84edeb940：

- HeptaTrade/tool_host/tool_gateway_runtime_composition.cpp，blob a9b0ee9919d29d3b1d2bbbda2f043b8610aa7993。
- HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp，blob 2c25816274a91aa33021b3b5a4d39cbd92aaa503。
- HeptaTrade/execution/ib_paper_execution_runtime_state.cpp，blob 44ce2580409cb00cd8040b8f4285793c29c83950。
- HeptaTrade/tool_host/unix_tool_client.cpp，blob f05f97e45f7dc86c3f099716fda25c9a15cc8a7c。

只读现场 job：1a299d73cd2-d253-5086、1a299dc17c0-d253-5118、1a299dce16e-d253-512c、1a299df1189-d253-515d（失败）、1a299e1f37f-d253-51b4（失败）、1a299e612b6-d253-5218、1a299ed98a0-d253-5291、1a299ee94e7-d253-52b0、1a299f6163f-d253-5353。
