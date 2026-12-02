# pocket4：启动失败的原生离线归因

## 已确认的因果分支

在只读且输入稳定的实际快照上，原版 C++ JSON 解析器和原版 `ApplyCatchUp` 都返回 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。只增加原因位置标记的同构副本将失败定位到原 `catchup.cpp` 第 308 行：已接受的提交在重放结束时既没有完整成交闭合，也没有严格零成交取消闭合。

原始 OMS journal 含 47,519 条记录。按原生恢复代码使用的时间、来源和事件类型筛选，实际进入本次恢复的三条生命周期记录依次是 `broker_order_accepted`、`place_sent`、`broker_order_status:PreSubmitted`。没有符合条件的 `broker_execution`、完整成交闭合或严格零成交取消记录。三个事件均匹配实际 CASH 基线的品种身份。

因此，这次失败不是本地日志中多笔部分成交的合并错误；被检查的窗口没有这样的成交事件。`PreSubmitted` 也不能被改写为取消或零成交结论。以上结论描述的是存储证据缺口，不是对经纪商端真实最终状态的猜测。

## 实验与身份

运行中的 pocket4 候选来自 HeptaTrader 源码提交 `9682ccade08f936c1ffe48952e3036d06244a684`。捕获的可执行文件 SHA-256 为 `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`。本研究在隔离位置编译原函数及原解析器；未连接经纪商、未启动完整 daemon、未修改生产状态。

`RESULT.json` 绑定原始 journal 的完整 SHA-256、47,519 条记录计数、实际 C++ 源码以及生成的诊断程序。私有输入包保留实际基线、恢复证明和选出的原始 JSON 行；公开到本私有研究仓库的摘要省去账号、金额和订单标识。

| 检查 | 实际结果 |
|---|---|
| 原版 pure function | 拒绝，原因与实际 daemon 一致 |
| 仅加原因行标记的副本 | 同样拒绝，原原因行 308 |
| 基线状态 | 全部字保持不变 |
| 错误 acceptance trace、错误 side、缺失 baseline | 三个固定负对照全部拒绝 |
| Broker 连接 / 生产文件修改 | 0 / 0 |

只读远端捕获耗时约 0.397 CPU 秒。编译耗时 2.667 CPU 秒 / 2.675 wall 秒；实际输入及三个负对照的整个 harness 耗时 0.00223 CPU 秒 / 0.00361 wall 秒。原函数实际输入一次、原因标记副本实际输入一次，不能把这算成完整服务重放或线上恢复成功。

## 与权重研究的关系

该故障使实际交易执行证据不完整，但不是神经网络权重缺陷。离线开发图上的 Q147 改进不能用来关闭这个运行时故障，更不能据此声称实盘收益提升。下一步需要对同一订单身份取得权威的成交、取消、订单终态或账户对账证据，并通过原恢复条件验证。

IBKR 当前文档说明，普通 `reqCompletedOrders` 的范围是当日；execution 查询通常是当日，TWS 配置和相关日期过滤最多支持过去一周。故障记录距本次检查约 28 天，不能假定一次普通重连即可返回历史闭合证据。官方 Flex 报告接口提供按日期生成报告的途径，但实际报告权限、模板、订单匹配和取消信息完整性尚未验证。没有调用这些账户接口，也没有把“报告中没看到成交”当作零成交取消证明。

官方来源：

- https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details
- https://www.interactivebrokers.com/docs/tws-api/doc/order-management/completed-orders
- https://www.interactivebrokers.com/docs/tws-api/protobuf/execution-filter
- https://ibkrcampus.com/docs/web-api/api-reference/send-request

## 仍未关闭的运行时条件

权威订单闭合证据、当前行情和 gateway readiness、训练与 forward 时间窗、可用内存，以及候选晋升链路仍须分别验证。本报告关闭的是“这次原生恢复究竟拒绝在哪里”的诊断问题，不是这些外部条件。未重启执行服务、重写基线、补造 journal 事件或改变订单开关。

完整实际输入、源码、二进制、编译与运行收据已归档为 `Pocket4_Native_Cash_Startup_Diagnosis_Complete_20261202_v1.zip`，SHA-256 `747cfad49c0518a6ea6c77dec1d72fc038a3b48439cfbed05841389a30fe8dca`。
