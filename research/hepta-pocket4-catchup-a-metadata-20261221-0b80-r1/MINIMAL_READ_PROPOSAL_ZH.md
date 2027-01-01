# Pocket4 catchup INVALID：最小只读定位方案

状态：**待审方案，尚未读取新的 Pocket4 配置、凭据或 OMS 内容，未启动任何现场探针。** 本稿只使用已保存现场证据与安装 manifest 声明的固定源 `TrillionniumFoundation/heptatrader@9682ccade08f936c1ffe48952e3036d06244a684`。此前缺少独立 build receipt 的来源缺口继续保留，不能把该声明源等同于已独立证明的实际二进制语义。

## 1. 要回答的问题及两个阶段

现有证据只能说明 22:17:33（America/New_York）附近 execution 返回 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，随后 gateway readiness 超时、tools.sock 不存在、行情未形成新窗口。该错误有五个内层返回点及一个外层不变量复查点。旧 42 次 socket 失败没有保存 errno，仍不能反填为同一现场原因。

建议先批准 **A：一次有界的路径、配置投影与文件元数据读取**。A 不读取 HFX1、HFXR1 或 journal 正文；journal 只读固定前两字节判断存储格式。A 应确定能否取得当前有效进程配置、三个必需文件是否可读且大小是否落入诊断预算。A 无法决定具体 INVALID 分支。

之后按 A 的实际尺寸和身份另行冻结 **B：完整、稳定快照上的纯解析分支诊断**。B 才需要在 Pocket4 进程内读取账户关联及数值字段，向外只输出脱敏判定。B 不在本稿当前执行范围；如果配置或快照身份无法绑定，应以 `INSUFFICIENT_EVIDENCE` 结束，不用 tail 或猜测补齐。

## 2. 新核到的只读接口边界

固定 `oms_journal.cpp` 的 `OmsJournal::Replay()` 在读取前执行 `FlushQueuedNoLock()`、`FlushBufferedLocked()` 和 `SyncFileData()`，并改变对象的恢复统计。因此**不能调用生产 Replay、Init 或 execution 主程序来实现本次只读诊断**。也不调用 `PreparePrivateState()`，它会创建锁文件并申请排他锁。

可以研究复用的纯读组件是固定 `hepta_oms_archive::ReadSnapshot()` 和静态 `OmsJournal::ParseJsonLine()`；后者自身不打开 journal。若 B 实现采用这些组件，须以隔离程序、显式只读 fd 和完整 source closure 资格为前提，不创建 OmsJournal 实例，不启动 adapter。当前只做源码阅读，没有编译或运行这些组件。

此外，`.jsonl` 路径可能保存 gzip；不能凭扩展名直接按文本 tail。原 codec 要求所有 gzip members 完整、CRC/解码有效且无尾随垃圾，原 Replay 要先验证整个快照，再调用事件分类。JSON 也不是宽松的 `json.loads` 即可代替：原 parser 拒绝重复键、非法 UTF-8、整数溢出、非有限数和非零数静默下溢，并验证出现的整组 `broker_econ_*` 字段；`req_id` 缺省还会回退 `client_req_id`。这些都必须保留或明确诊断无法与声明源对齐。

## 3. 最小配置投影

首选从一次取得的实际 execution `MainPID` 读取受限 `/proc/PID/environ`，只在 Pocket4 内存保留白名单项。读取前后核 PID starttime、exe、服务 invocation 与文件元数据；进程消失不自动轮询或重启。

若该瞬间没有可绑定 PID，只能把磁盘 unit/env 解析称为 `configured_only`。不能据此断言已退出进程的实际环境，也不能让 B 进入“实际当前进程分支已确认”的结论。任何后续解释都要注明这个条件。

| 配置项 | 为什么必需 | 允许导出 |
|---|---|---|
| `HEPTA_IB_EXECUTION_MODE`、`HEPTA_IB_PAPER_OBSERVATION_ONLY`、`HEPTA_IB_PAPER_USER_SCOPE` | 判断该 catchup 路径是否启用 | 固定枚举和布尔；非法值只报 INVALID，不回显原文 |
| `HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID` | 构造 `agent.tool:<id>` 与 `agent:<id>` 来源匹配 | 非空/格式及匹配布尔，不导出 ID |
| `HEPTA_IB_EXECUTION_DOMAIN_ID` | domain 匹配；空值在源中取 PAPER | PAPER/PAPER_SCOPED/INVALID 枚举及匹配布尔 |
| `HEPTA_IB_PAPER_ACCOUNT` | 与基线、提交、受理及回调做相等性比较 | 只保留非空、格式/相等性结果；不导出账户或账户散列 |
| `HEPTA_IB_PAPER_CLIENT_ID` | 严格 zero-fill 身份检查 | 是否有效、是否相等；不导出实际 client ID |
| `HEPTA_IB_PAPER_MAX_GROSS_POSITION` | 累计现金变化的原阈值 | 是否有限且为正、相对阈值判定；不导出账户金额 |
| `HEPTA_IB_PAPER_QUOTE_CONTRACTS` | CASH anchor 集合与独立 crypto 过滤 | CASH/CRYPTO 数量、结构合法性、匿名 instrument 匹配关系 |
| 两个 `HEPTA_EXECUTION_EXTERNAL_*_LMT_DAY` 模式键 | `UsesExternalLimitDay()` 参与 `UsesUserCrypto()`；避免错误过滤 | 是否存在和固定合法模式枚举 |
| `STATE_DIRECTORY`、`CREDENTIALS_DIRECTORY` | 精确绑定三个文件路径 | 文件角色、受限路径/身份摘要；不回显凭据目录内容 |
| 三个 `HEPTA_OMS_REPLAY_MAX_*` | 记录原恢复的字节/行数/单行上限及默认值 | 已验证的整数上限；不改变生产值 |

两个模式键的确切名称是 `HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY` 与 `HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY`。三个 OMS 键是 `HEPTA_OMS_REPLAY_MAX_BYTES`、`HEPTA_OMS_REPLAY_MAX_RECORDS`、`HEPTA_OMS_REPLAY_MAX_RECORD_BYTES`；固定源默认分别为 64 MiB、65,536 行、256 KiB/行。A 的独立较小读取上限不代表修改服务恢复预算。

仅在实际进程环境无法取得时，有限读取已经绑定的 `EnvironmentFile` 与 fragment/drop-in 来说明静态配置；不得 shell `source`、执行插值或导出整份 environment。只解析白名单键，遇到不支持的引号/续行/重复覆盖语法就拒绝该配置绑定，不用自定义近似语法冒充 systemd。绝不请求 `systemctl show Environment`、`SetCredential*`，不访问 authorization、fence、token、密码、broker 登录资料。

## 4. 必需状态与 OMS 字段

三个文件角色是：精确 `hepta-fx-cash-baseline` 的 HFX1 现金基线、`STATE_DIRECTORY/ib-fx-cash-restart-attestation` 的可选 HFXR1、`STATE_DIRECTORY/oms-journal.jsonl`。HFX1 名称含 credential，但本案所需的是现金 attestation 数据，不是授权或登录秘密；它仍包含账户和金额，A 仅 stat，B 若被批准也不得原文导出。

HFX1 要在本机检查 8 字段及 proof；HFXR1 要检查 9 字段、外层 proof、原 anchor proof、原 baseline 不变、时间不倒退、CASH instrument 覆盖和有限性/余额恒等式。缺少 HFXR1 时原程序使用 HFX1；不能把“checkpoint 不存在”本身认作 INVALID。若 HFX1 无法合法读取，仅凭 HFXR1 可作条件性线索，不能声称完整验证了初始/外层不变量。

B 分类需要的最小 OMS 语义字段共 21 项：

`ts_ms, event, source, order_id, trace_id, req_id, account, strategy, execution_domain, instrument, side, venue_correlation_id, qty, price, broker_service_epoch, broker_connection_epoch, broker_client_id, broker_execution_id, status, broker_callback_type, broker_remaining_quantity`。

同时须保留 parser 级 `schema_version` 与 `client_req_id` fallback。其余字段虽不参与该分支判定，原 parser 对其类型、全部经济证据及 commission 特例的有效性检查仍不可跳过；只是不把自由文本 `reason`、`broker_message`、reject JSON 等导出。

完整遍历 journal 的原顺序；先取有效基线各 `observedAtMs` 的最大值，再实施原 time/source/独立 crypto 过滤。事件分三次处理：提交汇集、受理匹配、成交与取消检查，不能改成单条流式贪婪更新。提交 map 的数值 order ID 排序、执行 ID 去重、已完成订单短路也要保留。

## 5. 分支判别所需最小证据

| 诊断标签 | 声明源中的判断 | 最小脱敏输出 |
|---|---|---|
| B1 correlation mismatch | 已通过成交身份/数值预筛选，非空 correlation 与提交不同 | 原事件序号、匿名订单、预筛选全通过、correlation 不等 |
| B2 side mismatch | 规范化 BOT/SLD 后方向不同，或不在 BUY/SELL | 两个合法方向枚举/OTHER、执行 ID 去重/完成短路状态 |
| B3 missing CASH anchor | 满量成交对应 instrument 不在 advanced baseline | 满量相等判定、匿名 instrument、anchor 不存在 |
| B4 arithmetic/budget | nextDelta 非有限、超过原 maxGross+1e-6，或 baseline+nextDelta 非有限 | 三个原判定的布尔和分支顺序；不导出现金/数量 |
| B5 unresolved accepted | accepted 没有原函数认可的 full completion 或严格零成交取消 | 匿名订单、完整窗口、accepted/full/zero-fill 状态及相关跳过原因计数 |
| B6 outer invariant | Apply 返回成功，但外层 CASH 覆盖/身份/有限性/时间/proof/余额恒等式失败 | 每项不变量布尔、匿名 instrument、Apply 原 reason 为空 |

遇到更早的 BASELINE/SUBMISSION/ACCEPTANCE/JOURNAL/NOFILL 原错误，照实报告该原 reason；不得为匹配历史日志强行输出 B1–B6。B4 使用声明程序的 double 解析和算序，不以实数 Fraction 结果替代；实际已安装 binary 的编译/归约身份仍存在独立来源缺口。

特别保留原 full-quantity 语义：多笔部分成交的数量之和等于订单量，不自动等于此版本函数的 completed。B5 若发现只有多笔部分成交，可以报告该版本语义与事件形态的冲突线索；不能据此删除 journal、伪造 full fill/零成交取消或改写现金基线。

## 6. 固定读取、算量及输出上限

### A：提交根审的第一事件

固定 host Pocket4，原用户权限，独立目录，只读元数据；1 CPU、nice 15、CPU 5 s、Python guard 8 s、外层 wall 10 s、AS 256 MiB、NOFILE 32。输出最多 64 KiB，单文件最多 32 KiB，写前检查合计；不声称 cgroup 资格。

| 读取 | 固定上限 |
|---|---:|
| 精确 execution unit 的一次 `systemctl --user show`，只选安全属性 | 8 KiB；超限停止 |
| 精确 unit 的一次最后 8 条 journal 日志，远端过滤为固定错误枚举/时间/invocation | 16 KiB；不回显原 message |
| 已绑定 fragment/drop-in/env 文件 | 最多 4 个，每个 16 KiB，合计 64 KiB |
| 同一 PID 的 environ | 64 KiB；读到 cap+1 即拒绝，不保存原字 |
| PID stat 前后 | 每次 4 KiB，最多两次 |
| 路径 lstat/fstat | 最多 16 个精确对象，不递归枚举目录 |
| journal 格式探测 | 2 B；HFX1/HFXR1 正文均 0 B |
| 本事件所有内容读取 | 192 KiB；不含固定程序源码装载 |

只请求 MainPID、ActiveState、SubState、InvocationID、ExecMainStatus、ExecMainStartTimestampMonotonic、FragmentPath、DropInPaths、EnvironmentFiles；不读取全属性/全进程列表。若需要 `LoadCredential` 才能定位唯一 HFX1 源，当前 A 只记 `credential_path_unresolved`，不自动扩大属性读取。

文件只允许 regular file 或被明示的 proc 文件；路径各组件不得隐式跟随未知符号链接。正常文件优先 `O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NOATIME`，不能使用 `O_RDWR/O_CREAT`、锁 production journal 或修改权限；NOATIME 权限不足就记录不可读取，不静默退化。只在隔离输出目录创建记录。

### B：尚未授权的后续建议上限

只有 A 明确实际大小/权限后，才冻结 B 的源与实际输入身份。建议上限为 journal 物理 32 MiB、解码 64 MiB、65,536 行、每行 256 KiB，HFX1/HFXR1 各 16 KiB；超过任何上限就 `READ_BUDGET_EXCEEDED`，不自动扩容或仅取 tail。暂拟 1 CPU、10 CPU s、20 wall s、512 MiB AS、256 KiB 脱敏输出，但这些不是本稿已授权的资源。

B 需在本机先打开所有只读 fd，记录 dev/inode/size/mtime_ns/ctime_ns，再完整读取并于末尾复核全部 fd/path。任何身份、长度或时间变化均丢弃分支结论。完整快照验证完之前不得发布“未见 full fill/取消”之类负证据。无锁多文件读取仍不是生产事务快照；除非时间/调用证据能绑定历史失败对应的输入，结论应为“此固定保存状态在声明源下触发的分支”，不能自动追溯到 22:17 或旧 42 次。

## 7. 隐私、留存和停止规则

账户、agent/session/order/execution/correlation/command 的真实标识、完整 environment、凭据、原 OMS 行、金额和 proof 不进入工具 stdout/stderr、Git 或普通报告。比较在 Pocket4 内存中完成；输出只使用事件序号、本事件局部匿名标签、固定枚举、计数及布尔。匿名标签按首次出现或原 map 排序编号，不导出映射，也不使用低熵真实 ID 的裸 hash。

所有异常通过固定错误码输出，禁用把原 JSON/环境行插入 traceback、repr 或断言消息。原工具终态/请求本身保存，但其中不会包含输入原文。源码、协议、脱敏结果及文件身份记录可归档；默认不新建含账户/凭据的原始副本。这个最小化选择意味着原账本变化后，单凭导出报告不能完整独立重算原身份匹配；如需完整私有原字留存，必须另行冻结受限快照方案，不能暗中把私有账本复制到 Git/Library。

所有 UNKNOWN 只恢复原 request/job，不换 key。权限不足、PID 消失、当前模式变化、源身份不匹配、格式不支持、读取超限、文件变化、无法绑定有效环境，都保留失败且不做第二次自动探针。无 broker/socket connect、服务操作、hold 解除、交易请求、生产状态写入、模型/encoder/训练/DP；不读取 643 MB 模型 base。

## 8. 来源入口

完整源身份在 `SOURCE_INPUT_PINS.json`。关键固定源包括：

- [catchup 五个内层拒绝点](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)
- [HFX1/HFXR1 装载、窗口与外层不变量](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp)
- [实际环境键与 quote contract 解析](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_config.cpp)
- [Replay 的 flush/fsync 和严格 JSON parser](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/oms_journal.cpp)
- [有界 gzip/plain 完整快照读取](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/oms_archive_codec.h)

原 552 尾部的 CPU/NOOP FAILED、模型 future-window 缺口及生产未恢复的状态均不因这份诊断计划而改变。
