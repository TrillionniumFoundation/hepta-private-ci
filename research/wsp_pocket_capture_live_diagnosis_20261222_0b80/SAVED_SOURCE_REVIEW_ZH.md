# Pocket 捕获阻断：已保存源码与状态的限定诊断

## 结论

现存材料能具体解释新训练为何被保留在 HOLD，也能把较早一段行情失败定位到 **`SOCKET_CONNECT_FAILED`**。它们还不足以证明 15:40 UTC 那一段 249 次失败仍由同一种底层连接错误造成，或确定应修改哪个捕获器函数。

当前没有证据支持一项无需新增现场诊断即可安全实施的采集修复。应保留资源、窗口与来源准入规则；本次没有修改代码、参数、配置或服务，没有请求报价、连接 broker、读取新的现场文件，亦没有模型、训练或前向调用。本说明使用固定本地源码及原已完成快照；不是新的运行状态观察。

## 1. 三条需要分开的因果路径

| 路径 | 已保存证据支持的条件 | 对工作流的含义 |
|---|---|---|
| 新重任务资源准入 | 固定 `resident_resource_guard.py::assess_resources` 在 memory PSI 的 `full.avg10 > 1.0` 或 `full.avg60 > 0.1` 时给出 `HOST_FULL_MEMORY_PSI_PRESSURE` | 拒绝新的重任务；函数明确 `existing_workers_interrupted=False`。这不是停止报价 collector 的指令。 |
| 新训练与前向窗口 | 固定 `resident.py::training_forward_window` 要求同一可行登记区间同时容纳起点、600 秒训练超时和 60 秒派发余量，并保留原两分钟前置时间 | 不能容纳时给出 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。日历时间本身不是训练或报价授权。 |
| 行情捕获 | 早期完整快照中，`resident_feed` 的输入状态记录 collector 的 42 次失败均为 `SOCKET_CONNECT_FAILED`，0 条 QUOTE | 这将该历史段定位到连接失败这一诊断层；没有保存可用于区分连接拒绝、超时、地址配置或访问权限的底层异常明细。 |

三条路径可以同时存在。不能由 PSI 阻塞推导它导致了 socket 失败，也不能把打开市场日历等同于连接、订阅或报价新鲜度已经合格。

## 2. 资源与窗口条件的源码依据

已保存 guard 源为 65,558 B、SHA-256 `2eb29494f25e7c94c7d9b109e36479e01044c5d5e846aee252634f97ebea1cc7`，相邻 guard 配置记录了同一 SHA。其 `RESOURCE_RULE` 使用 `ROLE_MEMORY_PSI_V2`：一般重任务至少 8 GiB `MemAvailable`，`forward_registration` 使用 2 GiB；swap free 只作诊断。`assess_resources` 仅接受 trainer、evaluator、value-predictor、owner-advisory、forward-registration 等角色，返回是否允许新 worker。

`parse_full_psi` 要求唯一 `full` 行、唯一字段、有限且处于 [0,100] 的 avg10/avg60；触发比较是严格大于上述阈值。旧 00:52 UTC 快照还保存了 `full avg10=0.00 avg60=0.18`，所以该旧瞬时数据符合 avg60 阈值这一原因。15:40 UTC 的新投影只有阻塞码，没有 PSI 原数，不能把旧 0.18 写成新时点数值。

guard 的 trainer 分支将原始历史训练资源资格与即时行情分开：`admission_scope=HISTORICAL_TRAINING_RESOURCES_ONLY`，历史数据及成熟标签仍在 resident 内验证。对 prospective evaluation，资源已拒绝时直接保留拒绝，不刷新来源、不发送 broker 查询；资源通过也仍需独立来源资格。因此不能把缺少新报价简单写成所有历史训练必然被直接拒绝的唯一原因。

已保存 resident 的 `training_forward_window` 用原 `calendar_admission` 给出的可行起点区间判断，条件为 `lo <= start <= start + budget <= hi`，其中 start 保留 120 秒 lead，budget 为训练 timeout 加 dispatch margin。这里只审其调用条件，没有执行日历、构造新的窗口或推算新的最早启动时刻，也没有将其判据认作实现 bug。

## 3. 捕获失败的历史证据与当前缺口

### 已知的历史段

`pocket4_weight_status_refresh/SNAPSHOT.private.json` 的观察时间是 **2026-12-22 00:52:32.488325 UTC**。原完整输入状态 SHA 为 `89cbd4b5d0c04a88570f5dee92b5c98cd31bd458b1ec45e55d6134ac5f49d9bf`，读取时 fd 身份稳定。其白名单诊断字段为：

- `data_state=CAPTURE_UNAVAILABLE`；FAILURE=42、QUOTE=0。
- `failure_reasons={SOCKET_CONNECT_FAILED: 42}`。
- `probe_schedule.last_failure_reason=SOCKET_CONNECT_FAILED`；重探间隔为 5 秒。
- 日历记录 regular window open，但明确 `realtime_quote_subscription_admitted_by_calendar=false`。
- 同次有限进程模块观察包含 `laya_cell.resident_feed` 与 `laya_cell.shadow_source`。这只是当时的模块观测，不能证明后来仍运行同一代码或进程。

这里可以确认“历史捕获链报告 socket connect 失败”，不能进一步断言 socket 的 errno、哪一个网络端点异常、登录/订阅权限失效、服务未启动、或必须等下一市场窗口。原材料没有这些细分证据。报价研究控制器 `pocket_label_semantics/source_binding/capture_controller.original.py` 不是这个生产报价 collector，不能把它的逻辑用于填补缺口。

### 15:40 UTC 的已保存新投影

`pocket4_currentness_delivery_v2/RESULT.json` 对应原 H `1a29e68e7be-d253-b4dd`，记录观察时间 **2026-12-22 15:40:05.685359 UTC**。该投影的输入状态原 SHA 为 `f47ef63bf468be5cf9321737cf84a76518f99154acd41e824494c465ab3d7219`；FAILURE=249、QUOTE=0、连续失败249、`quote_fresh_now=false`，并保留 `prior_regular_session_outage_unrecovered=true`。

该次固定 probe 只选择 `collector_progress` 的时间、总数、连续失败、completed 与 freshness 字段，**没有选择 `failure_reasons` 或 `probe_schedule.last_failure_reason`**。这由 `probe.py` 的 input projection 原码直接可见。因此无法从该已公开投影恢复新段错误原因，也不能将两个不同段的计数相减来评估修复。`process_state=RUNNING` 只是状态文件记录；该次没有 `/proc` 存活核验。

当前本地保存的 Python/Rust 源中，`CAPTURE_UNAVAILABLE` 的出现点是投影读取代码，未发现其生产发出函数。按文件名也没有已 materialize 的 `resident_feed.py`、`shadow_source.py` 或原 `resident_plan_calendar.py`。这只是本项目已保存源码覆盖不足，不是证明运行环境没有这些模块。没有扩大到全机扫描，也没有补读生产现场或可变仓库 main。

## 4. 是否可以直接修复

**目前不能据此实施一项可信的采集修复。** 已能确认的 PSI 和日历行为符合原设计，改阈值、删 guard、重启服务或替换来源会改变原准入条件；没有证据表明这样能解决 socket 问题。旧错误码也不足以安全选择地址、端口、权限、重试或服务操作。

最小后续若另获安排，应当是一个明确的新只读诊断轴，而不是重放已完成 15:40 事件：先从已绑定的原运行版本取得 `laya_cell.resident_feed`、`laya_cell.shadow_source` 及实际 socket 适配函数源码；再只读相同输入状态中有界的 `failure_reasons`、`probe_schedule.last_failure_reason` 与其来源/时间身份。错误类别可以严格限制为大写枚举与整数计数；不读取 credentials、报价正文、订单、原始异常字符串，也不试连 socket。若需进一步区分 errno，应先在源码确认是否已有被保存的非秘密诊断字段。

这一步首先回答当前失败是否仍属连接阶段。只有证实具体实现缺陷，才能提出相应最小修补及隔离验证；若是外部可用性或权限条件，应保留条件性阻断，不用代码补丁伪造 source readiness。

## 5. 可审计范围

本次只读已有本地文本、JSON 投影及文件名，并记录所用文件 SHA。未运行任何目标模块、科学资格或模型；未读取新现场数据、未修改生产源、未开启服务或 socket、未生成新的行情/PMF。源码版本身份与新时点现场身份没有在本次重新绑定，结论分别标注为“固定源码条件”“旧完整快照”和“15:40 已保存投影”。具体输入路径、长度、SHA 与引用函数见同目录 `SOURCE_REVIEW_PINS.json`。
