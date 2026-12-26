# Pocket4 恢复门：只读对账方案与权限边界

日期：2026-12-25（America/New_York）。本次是固定源码与已存在本地证据的只读审阅。**没有连接 broker、发起行情或订单查询，没有改变 journal、checkpoint、guard、服务、交易授权或订单。**

## 当前证据支持的结论

此前绑定原始字节的结构审计发现：固定的 47,519 行 OMS journal 中，checkpoint 之后有一个 accepted 提交，却没有满足原恢复谓词的 completed 记录或有效零成交取消记录。关键行是 accepted 第 47,511 行、place_sent 第 47,512 行、status 第 47,513 行。摘要见 PUBLIC_RESULT.json。本次定向核验的后续记录仍未提供该提交所需的终态。

这是“固定证据中缺少恢复所需证明”，不能推断 broker 端没有成交、已经撤销或已经结算。实际 execution 来源 9682ccade08f936c1ffe48952e3036d06244a684 的 ib_paper_fx_cash_restart_catchup.cpp 第 303–309 行拒绝谓词为：

`accepted && !completedOrders.contains(order) && !zeroFillCancellations.contains(order)`

该拒绝与已记录启动错误吻合。实际 gateway 必须先等 execution readiness，随后才创建工具 socket；单独修改行情 collector 参数不能关闭这一入口阻塞。本报告不提出删除记录、前移 checkpoint、补造 completed 或绕过 guard。

检查范围仅为源码确定的状态路径、四个已知安装前缀、已知 operator-evidence 目录的有界元数据及少量定向文件，未全盘搜索。已有账户缓存是账户观察，不能替代特定订单终态。源码默认 statement-sources 目录不存在，不代表其他位置没有历史报告。一个名称含 terminal 的研究文件实际表示研究选择不可用，并非 broker 终态。历史 recovery 目录的部分文件只查看名字与元数据，内容未作为证明。

## 现有恢复下载器的请求范围

已阅读固定提交 f897bdb82071939c530e5c3c55ccadcbcb97a6b6 的 scripts/hepta_broker_recovery_snapshot.py，Git blob f178456f64219ae7f6a031c071b6da5ace734f03。**本次没有运行它。** 检查的四个实际安装前缀没有该 helper，不能声称现网已具备同字节可执行入口。

| 请求 | 源码约束 | 范围与副作用 |
|---|---|---|
| StartAPI | 新非零隔离 client，排除两 owner 和既有 observer | 建立客户端会话，具有网络与会话资源副作用 |
| reqAllOpenOrders | 未绑定读取 API 可见开放订单，回调后按 account 过滤 | 请求没有 server-side account 参数，可能先接收其他 API 可见记录 |
| reqCompletedOrders(True) | API 可见 completed orders，回调后过滤 | End 不是完整历史证明 |
| 两次 reqExecutions | 各自固定 owner client、account、instrument | 空时间过滤仍受 API 可提供历史的限制 |
| positionsMulti | 固定 account 和请求 ID | 当前仓位不能独立证明历史订单来源 |
| 两次 accountUpdatesMulti | 固定 account，分别 ledger 与 aggregate | 账户余额不能补出缺失执行回报 |
| 三次 cancel subscription | 只结束本次自己的 positions/account subscriptions | 不是 cancelOrder，不取消交易订单 |

源码 wire gate 拒绝 place/cancel order、报价请求、client-zero 订单绑定、自动绑定和未知帧。实际使用前仍需独立核对 SDK：程序记录 SDK 文件 hash，但没有与预先批准的 SDK 身份比较。未来若授权查询，应先固定实际 helper、SDK 闭包、隔离 client、账户范围、新输出目录及资源预算。

收集路径有 8 秒 handshake、15 秒 collection、1 秒 settling、20,000 个事件数量上限。数量上限不是总字节上限，可变长度 broker 字段仍需外层约束。七个 End 仅表示各读取屏障到达。输出明确保持：

- execution_history_scope = API_AVAILABLE_CURRENT_DAY_NOT_ALL_HISTORY
- broker_history_complete = false
- full_execution_started = false
- strict_nav_eligible = false

待核提交早于当前 API 当日范围，今天的空 execution 返回不能关闭缺口。查询失败、空返回或 End 齐全都不能自动转成 completed、零成交、恢复许可或交易许可。

## 本地副作用和必要证据

恢复下载器会创建并锁定 download lock，新建证据目录，写入 plan、broker raw 与 journal/checkpoint 前后副本。它不修改原台账，但不是零文件写入。按本次 journal 大小，仅前后两份 journal 副本就需 106,185,126 B，尚未包括 broker 返回。外部查询前应明确磁盘、输出、内存和时间限制。本轮未运行或安装该 helper，未建立 API 会话、未读取 token。

同提交 scripts/hepta_recovery_identity_chain.py（blob b6c822c5f140c94ade60eadec4d40e58b020002e）是离线身份连接器。它核对原 intent/send、account、owner client、instrument、orderRef/correlation、permId/execId 和经济字段，并绑定 raw/plan、前后台账及 period 身份。

该实现要求 owner-attributed native receipt；历史未绑定回调只作佐证。下载外部 execution 本身不会产生原 owner 权限。它明确保持 owner_transfer_performed、all_historical_orders_reconciled、full_runtime_recovery_qualified 为 false。缺失历史执行是 UNKNOWN，不能当成零成交。

下一步证据目标应是：覆盖原提交时期、能唯一关联原发送链的真实终态与完整执行/费用记录，以及恢复合同要求的 receipt。当前仓位、现金或相等余额都不足以替代该链。取得证据后仍需另行设计权限不变的恢复状态转换；本报告没有实施任何恢复变更。

## Statement 与恢复失败后的状态观察

已安装且 hash 对齐的 hepta_account_activity.py 解析已有 Flex XML 的 ChangeInNAV/CashTransaction，并把 XML 与 activity index 写入 statement-sources。它不连接 broker，但导入会写本地文件，本轮没有调用。现有解析器不是 Trade/execId 订单级对账器，不能把 PnL 导入成功当成恢复证明。若有历史官方报告，应先离线核其来源、覆盖时期及关联身份；获取新的外部报告须另列具体权限和范围。

| 既有路径 | 固定源码行为 | 本轮结论 |
|---|---|---|
| progress --format json | 本地状态/元数据、systemctl 属性；marker 分类函数不解除 hold | 未执行；可以观察失败原因，不给恢复权限 |
| CLI status | systemctl status、progress、cached PnL | 未执行；复合入口仍须保留依赖身份边界 |
| pnl --cached | 该版本走缓存而不调用 collect，不写 snapshot；base-reader 构造源码无 I/O | 未执行；实际完整导入闭包本轮未全部逐字核验 |
| inactive-owner-audit | 实际来源要求存活 execution 身份与 IPC | 当前启动拒绝阶段不能假定可用，不是 guard 替代入口 |
| maintenance-status / resume-check | maintenance 会创建锁/目录；resume-check 属恢复流程 | 不属于本轮零状态变更操作，未调用 |

已定向核对 progress 主文件与 prepared guard；部署差异涉及 operator helper 身份及 required 标志，没有把只读分类函数改成解除控制。非 cached PnL 会调用 native 工具通道，不能与缓存读取混同。

## 尚未闭合的内容

在本次限定本地范围中，没有取得可接受的该提交终态。当前日 API 历史限制、实际 helper/SDK 身份，以及缺少 owner-attributed receipt 均保留。不能通过改 journal、跳过 startup guard、把外部空结果解释为零成交来关闭这些缺口。

本研究完成了拒绝谓词定位与只读对账方案，没有恢复行情、启用交易、修改模型质量或产生收益。时间、关联字段摘要、安装路径及原始回执留在私有包；公开件只含必要行号、内容 digest、源码身份和权限说明。

## 固定源码引用

- [恢复下载器](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_broker_recovery_snapshot.py)
- [身份连接器](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_recovery_identity_chain.py)
- [账户导入器](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_account_activity.py)
- [progress](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_progress.py)
- [cached PnL](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_pnl_report.py)
- [native reader](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/scripts/hepta_native_reader.py)
- [实际 execution 来源的恢复谓词](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)
