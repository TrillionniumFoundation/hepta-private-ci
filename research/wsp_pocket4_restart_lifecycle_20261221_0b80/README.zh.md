# Pocket4 在线验证阻塞：执行账本的只读定位

日期：2026-12-21。观测窗口为 15:09–15:16 EST（20:09–20:16 UTC）。本报告接续 Weight-Space Programming 实验；所有生产服务、订单、账本和模型均保持原状。

## 结论

执行服务在观测时持续自动重启，最近四次失败均报告 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。完整保存账本中，在现金恢复 checkpoint 之后，配置 agent 的一笔订单具备发送、接收与 PreSubmitted 状态，但没有成交回报，也没有 Cancelled 或 ApiCancelled 状态。对应源码要求已接收订单具备完整成交或满足严格身份条件的零成交取消证据，才能闭合恢复。

这是与错误码相符的具体证据缺口。日志没有成交记录不等于实际没有成交，也不代表当前账户没有持仓。本次未查询券商当前状态，未执行完整 C++ 恢复重放；同一错误码还可能由其他恢复检查返回。结论保持为“发现与恢复拒绝条件一致的账本闭合缺口”。模型权重修改不能补造缺失的订单事实。

## 固定观测

| 项目 | 结果 |
|---|---|
| 15:09:13 EST 服务状态 | activating / auto-restart；ExecMainStatus=6；MainPID=0 |
| 当时重启计数 | 49,250 |
| 二进制大小 | 5,811,816 bytes |
| 二进制 SHA256 | `a7f08557daff9e07eac0b3c8cad2644bdf5710c274fbfae97f4900e28d7d5172` |
| 安装 release | `12b68ec-fx100k-gateway` |
| manifest 对应源码 | `f7fdb01d1bdeb1e23e0c9d730ddc408dd91ee006` |
| 完整账本 | 53,092,563 bytes；47,519 行；0 无效 JSON |
| 账本 SHA256 | `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80` |
| checkpoint 时间戳 | 1793743883318 毫秒 |

发布清单中的二进制大小与摘要均与实际安装文件一致；该对应关系不等于独立重建二进制。HFX1 基准为119 bytes，HFXR1恢复记录为192 bytes，各一行，行内摘要均匹配；摘要用于完整性核对，不代表券商事实证明。

## checkpoint 后的生命周期

| 配置 agent 范围内的事件 | 行数 |
|---|---:|
| order_intent | 1 |
| place_send_attempt | 1 |
| place_sent | 1 |
| broker_order_accepted | 1 |
| broker_order_status：PreSubmitted | 1 |
| broker_execution | 0 |
| flatten_sent | 0 |
| Cancelled / ApiCancelled 状态 | 0 |

发送、接收、状态各涉及一笔订单；按订单分组，一笔已接收订单未发现任何成交回报。事件时间为1793745120568–1793745122709毫秒。checkpoint 后另有七条其他来源 broker_error，没有被解释成取消或成交。

首次结构探查采用 eventType/event_type/type 候选字段，得到47,519个 <none>；发现实际 schema 使用 `event` 后完成上述统计。两份原输出均保留，首次探查不作为业务事件结论。

## 固定源码与判断边界

[恢复函数源码](https://github.com/TrillionniumFoundation/heptatrader/blob/f7fdb01d1bdeb1e23e0c9d730ddc408dd91ee006/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)的 Git blob 为 `2c25816274a91aa33021b3b5a4d39cbd92aaa503`。它核对发送与接收的订单、命令、关联编号、会话、账户、执行域、策略、品种、方向、数量、服务/连接 epoch及时间。零成交取消另外要求正确回调、客户端、数量、价格、剩余数量且无矛盾成交证据。最终未闭合的已接收订单被拒绝。

调用方 `ib_paper_execution_runtime_state.cpp` 的 blob 为 `44ce2580409cb00cd8040b8f4285793c29c83950`，按配置 agent 来源过滤，并在适用时单独排除 crypto contract。配置源码 blob 为 `02a0880bf6419e3f935f366dffe9c7b262413d09`。本次读到相关实现，但未逐项重建完整运行时上下文，也未进行任何权威经济状态核对。

## 对 WSP 工作的影响

固定 checkpoint、缓存表示与离线实验仍可继续。新行情与在线执行收益须等待正式恢复流程取得该订单的权威终态、完成身份与账本一致性核对，再采集新的前向数据。缺失成交记录、错误文本和 PreSubmitted 都不能替代完整成交或零成交取消。

五个只读任务均exit 0、未超时、输出完整持久保存，依次为：
`1a29a38f033-d253-5960`、`1a29a398960-d253-5972`、`1a29a3c2f8e-d253-59ad`、`1a29a3d3a3f-d253-59c7`、`1a29a3f9eb9-d253-59fc`。

证据包包含脱敏完整输出、正式任务终态、固定源码和逐文件manifest。生产写入、券商调用、模型调用、拟合与新增科学样本均为0。未提供可归属的完整CPU计时，因此不虚构成本数字。原始账户、订单和授权值未上传；未修改现金基准、跳过恢复检查或启用交易操作。
