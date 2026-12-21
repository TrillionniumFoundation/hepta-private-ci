# pocket4 数据就绪供给链：2026-12-21 只读根因诊断

## 结论与观察范围

在 **2026-12-21 02:06–02:28 EST（America/New_York）** 的限定观察中，24/24 `INPUT_UNAVAILABLE` 的直接原因已从“数据不够”缩小到：**原权威行情入口没有成功产生新报价。执行服务因 FX CASH 重启追赶校验拒绝启动，工具网关等不到执行事件就绪，采集器所用的 `tools.sock` 不存在，持续只写入连接失败记录。** 当前证据支持这条服务依赖链，不足以确定哪一笔原始订单/成交或哪个校验分支导致财务恢复失败。没有修改该准入，没有修复或重启服务，数据阻塞仍未关闭。

该诊断补充此前 01:53:47 EST 状态刷新。那次刷新中训练资源门已为 true；本次没有重新评估资源门，也没有把 00:18–00:28 的旧内存/PSI 状态当作当前状态。实际模型与已保存科学数据不变，没有读取完整基座、执行模型、追加候选或训练。

## 证据链

| 环节 | 实际观察 | 含义与限制 |
|---|---|---|
| readiness | 02:06:26.836 EST 取回状态：24 个 probe 全部 `INPUT_UNAVAILABLE`，各自 `input_failures={}`，usable=0 | 没有近期输入锚；不是已经进入特征解析后 24 个不同算子都失败 |
| 最近权威报价 | 原状态记录 `latest_source_quote_ms=1793768352990`，即 2026-11-03 23:59:12.990 EST | 这是来源状态中的最后有效报价时间；没有据此断言整个 47 天间隔都由同一重启错误造成 |
| 当前采集段 | 02:22:43.770 EST，进程仍在，50 次 FAILURE、0 次 QUOTE；全部 `SOCKET_CONNECT_FAILED` | “采集文件仍增长”不代表市场数据在更新 |
| 前两个完成段 | 每段约 30 分钟，各 362 次 FAILURE、0 次 QUOTE，同样全部为 socket 连接失败 | 故障跨段持续；这些是采集重试次数，不是独立行情或性能样本 |
| CLI 与实际环境 | 已解析实际 CLI 符号链接及脚本文本；feed/collector 进程均使用 HOME `/home/alex`、XDG_RUNTIME_DIR `/run/user/1000`，相同 release 的 PYTHONPATH | wrapper 选择的 socket 与采集器环境一致，没有证据支持另一个 XDG 路径误绑定 |
| 工具入口 | 02:25:08.210 EST，`/run/user/1000/heptatrader/tools.sock` 不存在；execution/events socket 是现存 socket | 文件节点和监听状态不等同于服务能够处理请求。未主动连接任何 socket |
| execution | 同窗 `activating/auto-restart`，MainPID=0，退出状态 6/NOTCONFIGURED | 服务没有处于可用状态 |
| execution 日志 | 02:22:09–02:24:43 EST 多次 `IB PAPER runtime startup rejected: IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` | 这是当前启动失败的明确错误族；错误码复用，不能单靠它选定具体事件 |
| gateway 日志 | 02:24:51.301 EST，`TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`，随后 7/NOTRUNNING，再自动重启 | 瞬时 `active/running` 只说明重启过程中的进程已创建，不能证明行情工具就绪 |

原件分别保存在 `PHASE1_CAPTURE.json`、`FEED_STATUS_READ_RECEIPT.json`、`PHASE3_CAPTURE.json`、`PHASE4_CAPTURE_SANITIZED.json`。这些跨调用观察**不是原子快照**。所有用户侧时间按纽约时区转换；systemd 原输出里的 PST 字样原样保留在私包中。

## readiness 为什么没有把失败记录当成 READY

已读取正在使用的 `source_readiness.py`、`readiness_heartbeat.py`、`resident_feed.py`、`shadow_source.py`、`shadow_quotes.py` 和 `feed_health.py`，没有运行其采集入口。

原规则要求 24 个相隔 60 秒的输入 probe、300 秒未来覆盖、60 秒输入宽限、5 秒端点容差、30 秒最大路径空档、至少 20 个可用且至多 4 个缺失，来源 TTL 为 5 秒。当前结果同时报告 `INSUFFICIENT_COMPLETE_HISTORY_SPAN`、`LATEST_AUTHORITATIVE_QUOTE_NOT_FRESH`、`INSUFFICIENT_ENDPOINT_AND_PATH_COVERAGE`。这些是原规则在无新报价情况下的后果，不能通过缩短历史、放大 TTL 或允许更大空档来称为修复。

`probe` 在没有符合时间窗的近期报价锚时直接返回 `INPUT_UNAVAILABLE`；这解释了本次 24 个 probe 的空 `input_failures`。尚未到达“输入已有，但格式/特征算子失败”的分支。

heartbeat 仅允许在原观察与来源版本条件满足时复用 HOLD；追加的 FAILURE 记录可以维持 HOLD，新 QUOTE 的时间提示会触发完整重评。缓存 READY 被明确禁止。因此持续的 `STALE_HOLD_HEARTBEAT` 与当前只追加 FAILURE 的采集行为一致；没有证据表明删除缓存即可恢复数据，更不能把 HOLD 复用改成 READY。

采集源码使用 `market.get_quote instrument=EUR.USD` 的只读路径，并校验原权威来源、订阅状态、stale 标记、时间及 bid/ask。当前失败发生在 socket 连接阶段，尚无成功收到的报价可供这些格式和跨度条件检验。日历“常规交易时段”只影响重试调度，源码没有将日历当作市场可用或交易授权。

## 重启恢复错误的源码含义

实际 execution 的 release 目录名包含 `sdk-9682cca-20261027`。GitHub 上可解析到 commit `9682ccade08f936c1ffe48952e3036d06244a684`，已原字保存两个相关文件；其 Git blob 与此次查询的当前 head 同名文件相同：

- [ib_paper_fx_cash_restart_catchup.cpp](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)，blob `2c25816274a91aa33021b3b5a4d39cbd92aaa503`。
- [ib_paper_execution_runtime_state.cpp](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp)，blob `44ce2580409cb00cd8040b8f4285793c29c83950`。

该代码把原基准之后的 OMS 事件与提交、经纪商接纳及成交/取消证据关联。共同错误码可由关联或方向不一致、缺少 instrument 基准、非有限/超限的经济变动、已经接纳却既无完整成交也无可证明零成交取消等情形触发；上层推进后的基准验证也可返回同一代码。代码要求零成交取消具备完整身份、时间、数量及经济冲突检查。缺少证据不能当作零成交。

**来源绑定限制：release 名称与 commit 缩写匹配，尚未取得该部署二进制的干净构建证明。** 两个文件可解释错误族，不能声称已证明 pocket4 实际二进制每一个分支都等于该源码。此次只检查 release 目录的直接条目，没有扫描完整目录树或重新计算大型二进制摘要。

网关相关的 [tool_gateway_runtime_composition.cpp](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/HeptaTrade/tool_host/tool_gateway_runtime_composition.cpp) 在当前 head `ffec655e69c610e0c4af41c00e3565e84edeb940` 显示：等待 `ProbeRemoteService` 成功，超过期限则产生上述 readiness 错误并附带最后连接错误。尝试按网关 release 缩写读取未取得文件，因此这里只把当前源码作为依赖机制的佐证；当前失败事实由实际日志证明。

## 已定位的阻塞与仍需保留的未知

数据阻塞的当前位置已经定位至执行恢复与网关供给链；无需再把训练守护进程在线、失败段增长或空 probe 当作模型训练进展。现有证据可以排除“仅凭修改权重便能使这批缺失行情成为有效输入”的说法。权重研究可以继续使用原冻结资料，但不能冒充本次在线数据门已通过。

尚缺少的材料是：与当前部署二进制绑定的构建记录，以及当前恢复所用原始 OMS journal 与原财务基准的完整、一致离线证据。取得并核定这些材料后，才能区分缺失经济事件、关联不一致、基准不一致或实现问题，并在独立副本重放特定失败分支。本次没有读取凭据文件、扩大访问到未知业务记录、生成修正财务状态、重置 journal、重启 live 服务或触发经纪商操作。

这是**诊断完成、供给链修复未完成**的结果。只读检查证明了故障位置，不能将未恢复的源数据阻塞登记为已闭合。

## 成本、失败与完整性

四个限定只读 shell 任务各完成一次、exit 0：`1a2976c4966-d253-2b74`、`1a2977c0975-d253-2c01`、`1a2977d6663-d253-2c12`、`1a29780d9cd-d253-2c3c`。它们只执行元数据、已知配置/源码读取，以及 systemctl、ss、journalctl 的查询。Python 主进程累计自报 CPU 为 **0.121168283 秒**；该数不包括未单独量测的操作系统查询子进程、传输或远端服务的既有工作，不能当作全系统总费用。四次 stdout 共 156,463 字节。GPU、训练、模型 forward、HIA kernel、行情请求、新 socket 连接、checkpoint 全量读取、产品状态修改均为 0。没有可据以报告云账单金额的计费回执。

保留以下准备故障：一次分块读取参数错误仅重取同一既有 job 的输出，没有重新执行任务；CLI 小文件工具拒绝符号链接后，用限定只读脚本解析并读实际目标；一次 GitHub 网关 release ref 未返回文件。phase4 的环境选择脚本误用了字面反斜线零分隔符，导致工具响应包含拼接环境串；本地已重新按实际 NUL 分割，仅保留事先请求的三个字段。**未把其他环境值写入交付物**；私包保存这一脱敏原因、原响应长度与 SHA256，避免假称逐字原件。没有读取 token/env 凭据文件。

私包包含取证脚本、已保存的限定输出与工具回执、来源源码、来源 SHA、报告及完整成员 manifest。公开研究分支采用单独白名单，仅报告、摘要与验证脚本；逐条原始运行环境和详细业务配置保留在私包。
