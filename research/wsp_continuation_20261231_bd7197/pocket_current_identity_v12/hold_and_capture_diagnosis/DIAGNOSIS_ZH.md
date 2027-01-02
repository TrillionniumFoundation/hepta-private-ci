# Pocket 训练暂停与报价采集失败：只读定域诊断

## 结论与证据等级

原 controller 的 **HOLD_NEW_TRAINING_FORWARD_WINDOW 是正常的完整前向窗口门**，本次保存的运行数为 0。报价采集的 **CAPTURE_UNAVAILABLE 则是另一条真实故障链**：该 segment 的 16 条失败全部为 SOCKET_CONNECT_FAILED，没有成功报价。这两个事实不能合并成“周末所以没有训练/报价”的单一解释。[E1,E2,S1–S5]

本次新执行仅四次 H 只读调用：两批共八个部署源码文件读取、一次五服务 purpose-built status、一次 launcher symlink 读取被能力门拒绝。没有远端进程、broker RPC、quote request、账本 Replay/Init、模型、训练、算术实验或生产修改。Git 源读取与本地 JSON/字节封存另外计为元数据工作。新服务状态和旧 status/feed 不是跨文件原子快照；没有使用执行主机时间替换原记录时间。[E3]

## 1. 为什么 RUNNING=0 与成熟标签未知可以同时成立

原状态文件 at_ms=1798856521439 对应 2027-01-02T02:22:01.439Z，即 America/New_York 的 2027-01-01T21:22:01.439-05:00。这里是**原件时间**，不是把当前会话日期推为这个日期。

原 preflight 的 candidate_window_ms 为 [1798856521247,1798942921246]，即至随后 24 小时的窗口；它完全落在该软件声明的周末闭市区间。open_intervals_ms 和 feasible_start_intervals_ms 均为空，calendar_regular_session_open=false。原前向计划还需 36,365,000 ms 的完整长度，120,000 ms 的 lead；培训及 dispatch 预算为 660,000 ms。真实拒绝原因为 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT / NO_CONTINUOUS_OPEN_WINDOW_FITS。[E1]

resident.step 的顺序是现有工作/存储/队列与窗口 preflight，然后才 collect。窗口门返回时没有刷新训练数据、预留 rows 或分配新 trial。保存字段均明确为 false。因此没有新的 mature count，正确状态是 **未刷新、UNKNOWN**，不能写成成熟标签数 0，也不能把历史 114 个 COMPLETED 当作这次新训练。[S1,E1]

原状态还记录 MemAvailable=8,179,458,048 B，低于配置的 8 GiB；full PSI avg60=0.28 高于 0.1，avg10=0.14 未超过 1。这是保存快照里的额外资源诊断，不把它改写成本次 calendar 分支的触发原因，也不当作本次新读取的主机资源测量。[E1]

部署 calendar 原字 SHA=16cca0a7…8562，与实际 wrapper 指定来源相符。其 NY ZoneInfo 规则是周日至周五的普通 FX 时段，日内 17:00–17:15 关闭；完整计划区间、创建时点和剩余候选窗口分别检查。新增 upcoming_regular_openings 只是下一次**新候选**的提示。保存建议时间 1799014500000 是 2027-01-03T22:15Z/NY17:15，必须重新采集和准入；不是给原过期 trial 续期，也不证明节假日、broker 或未来数据可用。[S2,E1]

未发现由当前源码/原快照支持的 UTC/NY 混用或陈旧路径继承缺陷。旧 Git a871 的 calendar/data 与部署新版字节有区别，本次使用实际部署的八原件，不拿旧 main 冒作安装版本。[S2,S6]

## 2. CAPTURE_UNAVAILABLE 的直接原因及上下游位置

保存 feed at_ms=1798856535008；当前 segment 16 FAILURE/0 QUOTE，reason 全是 SOCKET_CONNECT_FAILED，最新 quote 为 null、quoteFresh=false。collector RUNNING 仅说明采集子进程存活，不说明有有效报价。feed_health 将最后一次非 QUOTE 判为 CAPTURE_UNAVAILABLE；calendar 开闭与此状态分列。[E2,S3,S4]

源链为 resident_feed → shadow_source → 原 heptatrader native market.get_quote → UnixToolClient。UnixToolClient 在 ConnectUnixSocket 失败时返回 SOCKET_CONNECT_FAILED，尚未进入请求帧写入或响应帧读取。因此这批错误先于 bid/ask、TTL、subscription、标签或分数校验；它不是“价格数值不合法”的证据。[S3–S5]

本次新 purpose service_status 仍显示 user execution.service=activating/auto-restart、MainPID=0、ExecMainStatus=6；gateway/feed 进程 active。仅有 gateway process active 不能证明 execution event readiness 或工具端点已就绪。[E3]

较早 v11 的有界原日志于 2027-01-01T21:18:58Z（NY16:18:58，软件普通时段仍开）读到 execution 的 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID 和 gateway 的 event readiness timeout；同次 lstat 发现 tools.sock/supervisor.sock 缺失。该开市时间证据排除了“只有周末导致所有失败”的解释。[E4]

在固定 executiond / composition 源中，Start 的 foundation/catchup 检查先于 broker snapshot 和 IPC ready 发布；拒绝使 daemon exit 6。已读调用顺序与日志相容：execution 未就绪 → gateway event readiness 无法闭合 → 默认工具端点不可用 → quote client socket connect 失败。这是由原日志和固定源码支持的链路解释；本次没有重新读取当前日志/端点或当前进程环境，不能声称已证明所有实时边缘同时成立。[S7,E3,E4]

原 launcher 默认 tools.sock 路径来自已保全 v11 源；本次 symlink capability 读取被拒绝，没有用 shell 解引用绕过。未读取 feed 的实时 environment，因此保留实际自定义 endpoint 是否相同这一小缺项，不能凭默认值证明当前环境。[E3,E4]

## 3. 不把历史 E5 当作本次已证根因

EXECUTION_INVALID 是多个固定拒绝分支共享的公开错误：correlation、side、baseline、cash delta、accepted 缺终态等。exit 6 本身更宽。已有 2026-12-25 完整、固定 hash 的 OMS/baseline/checkpoint 只读诊断确证当时首拒绝为 E5_ACCEPTED_WITHOUT_TERMINAL_EVIDENCE；那不是本次完整账本或 invocation 的证明。[S8,E5]

因此本报告的当前结论停在原 v11 catchup 通用拒绝和本次 execution exit6；**不升级为当前 E5，不把 Accepted/PreSubmitted 当 Filled，不把账户空或流 End 当严格零成交终态**。现有 evidence 不能授予删账本、伪造取消、重置 checkpoint 或放行生产的权限。

上游已有诊断专用最小源：在原拒绝点输出 E1–E6 固定枚举，保留原 reason、return、现金与权限判据。header 使用一次 MSG_NOSIGNAL|MSG_DONTWAIT stderr socket send、恢复 errno，不重试，不做 fallback write。它可丢失，所以没有诊断行也不能证明该分支没发生。该源码已归档，但本次不编译/部署、不声称当前二进制包含它。[S8]

最小下一步是以实际安装 binary/source/配置身份为先决条件，读取现有诊断输出；若安装版本没有此可观测性，另审该纯诊断补丁的安装与验证。**缺失经济证据不能靠源码补丁修复**。没有提出任何跳过 gate 的修订。

## 4. 怎样才可以正常补取成熟标签

部署 resident_data 只接收 period、完整前缀 hash 与原链一致的报价，按原 known_at≤read_asof 合并；同时间戳价格冲突拒绝。标签要求原输入 history 有 6–24 个因果点、间隔符合规则，原 anchor 精确存在；300 秒到期后第一个真实 quote 必须落在 due..due+5000 ms，且路径无大于 30,000 ms 的缺口，已知时间不得晚于读时。输入迟于 anchor+60,000 ms、越界收益或缺少原 quote 都不能变为有效标签。[S6,S9]

原 collector 已经及时捕获并保留的有效追加前缀，可以在到期后按原合同读取、核验和形成标签；这不是重做模型。可是本 segment 0 quote，并没有可由“等待到期”自动补出的原 anchor/outcome。若历史期限内报价没有被原合法来源及时捕获，后来下载历史价、插值、合成报价或回填 known_at 都不满足该合同。

新训练还需原 24 小时 recency、未预留 row、固定最少新行、成熟池和资源/窗口/源 readiness 全部通过。当前暂停发生在 collect 前，本报告没有执行 collect，也不报告任何新可用样本数。[S1,S6]

## 5. 费用、行为标识与确认集是另外的门

financial_episodes 要求原成交数量/价格、完整币种对应佣金、有效 flat-to-flat 结算与原 opening command input binding；缺失/冲突/未结清不能按零费用或零回报算。financial_value_data 还要求唯一原请求标识、请求前缀 hash、prompt/model/input 身份；结果或费用不可进入原输入特征。[S10]

已存状态中的少量 execution/eligible value 计数只是历史结算证据；不等于当前 Laya parent/child 的 on-policy 归因。源中 laya_on_policy=false 与 policy_gradient_allowed=false 保留。只有真实原 broker 终态/成交/佣金和原行为输入可正常补齐该证据链；“接口没返回成交”不等于无成交证明。[S10,E1]

形成新的未暴露确认集至少需要：
1. 在未来标签可见前冻结候选/父模型/程序、完整收费位置和目标、样本纳入及统计规则。
2. 按原窗口和 queue/ledger/power policy 新准入；不延长已过期 trial、不复用已见标签或按结果挑样本。
3. 用原订阅、原 instrument、原权威状态/TTL、完整 period/prefix 和预测 seal 绑定输入与输出；registration 后再次核原 quote expiry。
4. 原到期 outcome、费用、行为与方案标识全部可追溯，missing 明示 missing；数据数及偏差范围按预注册规则处理。
5. 如果目标是金融收益/完整 NDU，另须完整 payoff/cost law 与策略行为归因。当前 PRICE/ACT 探针或历史 PAPER value 不能代替该绑定。[S9,S10]

本次没有创建确认集、补取报价、读取新标签或作策略效果判断。

## 6. 可执行后续边界

CONDITIONS_AND_NEXT_STEPS.json 区分 calendar、resource、capture、economic evidence、confirmation 五组准入。当前能直接实施的只是读取已存在固定身份状态/诊断与保存原件；normal source gate 必须由真实新证据闭合。若仍需新的只读 OMS 快照，应另冻结文件身份、大小/条数上限、无 Replay/Init 的 parser 和输出/时间界，交 Root 唯一派发。禁止将本次报告作为生产恢复或新 scientific run 的 admission。

本报告是独立源码与保存证据诊断。原 COMPLETE/FAILED/UNKNOWN、已有 Library 版本与旧身份均保留。证据与来源精确身份见 SOURCE_BINDINGS.json 和 OBSERVATION.public.json；完整原工具对象及八部署原文件只放私有保全包。
