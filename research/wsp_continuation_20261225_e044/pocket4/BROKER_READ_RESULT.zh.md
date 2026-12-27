# Pocket4 独立 PAPER API 读取结果

2026 年 12 月 25 日 22:07:10（America/New_York），按封存源码及根审查授权执行了一次隔离、只读探针。进程退出码 0，2376 字节原 stdout 完整、持久化且未截断。CPU 为 0.095579461 秒，wall 为 2.575794766 秒。原 stdout SHA256 为 `04ccede4229aacbb538b50211b05e263e8ba3794fab9a930fb13de86f7dea5ee`。

## 实际闭合与仍未闭合的边界

| 层级 | 本次观察 |
|---|---|
| TCP / API | 实际连接 127.0.0.1:4002，收到 nextValidId。此前的 TCP listener 证据已推进到实际 API handshake 证据。 |
| PAPER 账户门 | passive managedAccounts 包含精确预绑定账户，且返回账户均满足 PAPER 前缀；通过后才发业务读取。 |
| outbound | StartApi、AllOpenOrders、CompletedOrders(True)、EUR/CASH 原账户/owner 执行过滤四帧各一次；没有追加请求或换 client 重试。 |
| 返回组 | open、completed、EUR executions 三组 End 齐全，没有 error；仅有 2104、2107、2158 状态通知。 |
| 订单 / 成交记录 | 没有收到 openOrder、completedOrder 或 execDetails callback，精确目标 callback 与 late callback 均为 0。 |
| 输入稳定性 | helper、四 SDK 源模块、配置和原 OMS 的固定摘要均通过前后核对。OMS 仍是原 53092563 字节、SHA256 `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。 |
| 变更 | 没有订单、取消、行情订阅、账户/持仓查询、OMS/基线/权限写入、服务启动或重启。 |

本次结果证明当前 gateway 的相应 PAPER API 可达，且三项只读请求在这次连接中到达 End。它没有返回可用于闭合 11 月 3 日原 E5 生命周期的历史正证据。该生命周期此前只记录了 durable acceptance、place_sent 与 PreSubmitted；缺少的完成/取消记录没有被本探针补回。

End 只界定本次 API 返回组，不能证明穷尽旧历史。空结果不证明零成交、已取消或允许重新发送。当前 API 的可见历史窗口与 11 月 3 日的原事件跨度必须明确区分。因此，当前 API 连接失败不再是这个阻塞的解释；未决项是能够准确绑定原账户、correlation、owner 和订单身份的终态/成交历史证据及既有 reconciliation 流程。

即使将来找到正证据，也仍需通过原 identity-chain/native reconciliation；本次没有导入回调，没有修改 journal，也没有令 catchup guard 绕过 E5。可观测性补丁已推送至 HeptaTrader `a30c4dcde5282fdf09f7b50f6752e6f6858ff5fc`，仍未部署。

公开数值投影见 `BROKER_OBSERVATION.public.json`。完整账户/订单字段只保存在私有输入、原工具回执与私有 stdout 中。根审查、独立 HIA 复核、已封存请求和所有原始退出/输出证据一并保留；未执行第二次 broker 探针。

## 已有恢复索引的有界核对

随后只读核对了两处已安装 recovery 目录的文件名，以及既有 operator-evidence 中四份相关报告，没有再次发 broker 请求。两处安装目录均只有三个 Python helper，没有订单终态报告。

在既有记录中，11 月 3 日 08:37 的 passive recovery 与 restart precheck 都早于当前 E5 的 17:32 发送，四份所读报告也都没有当前 req_id 或 correlation。另两份 11 月 18 日的 `terminal-unavailable` 索引属于 weight-shadow 研究的 `FINAL_UNAVAILABLE_NO_SELECTION`，不属于当前订单的 broker 终态证据。

所以这次限定目录和四份报告的检查没有找到可绑定当前 E5 的历史正证据。它不是全主机或 broker 历史的穷尽搜索，也没有读取凭据文件。目录读取最初曾有一次 SSH session refusal，随后同一只读目录请求成功；这次元数据读取重试与 broker 单次调用分开记账。详细摘要见 `PRIOR_RECOVERY_REVIEW.public.json`。
