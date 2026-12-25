# Pocket4 FX restart catchup：固定安装来源的拒绝分支定位

## 结论与范围

已在实际配置所引用的 SDK release 来源提交 `9682ccade08f936c1ffe48952e3036d06244a684` 中定位 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。这条调用链有六个同码赋值点：五个在恢复评价器中，一个在调用方最终基线检查中。现有短日志只保留顶层 reason 和 exit 6，没有分支、记录轴或字段判据，不能据此指定某条订单、缺失字段或现金数值为根因。

本次只读取固定源文件和已经保存的观察记录；新现场读取仅为已知 517 B systemd unit 源文件，原 SHA 与 B0 记录一致。没有调用生产 `OmsJournal::Replay`、启动或重试服务、请求 broker/行情、读取授权或 fencing token、修改账本、执行模型或训练。原生 `Replay` 会 flush 和 fsync，不能当作纯只读诊断接口。

## 安装身份对应到哪里

既有安装 manifest 为 8,530 B，SHA256 `559a7aa9022e8305bfb6d3397c417db7858cecc9cb4546f5f99c91a33b8bbd5d`。其中 `inactive_owner_runtime.source_commit` 指向上述提交，execution binary 声明为 `/home/alex/.local/share/heptatrader/execution-candidates/sdk-9682cca-20261027/payload/bin/hepta-ib-executiond`，声明 SHA256 为 `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`。已保存实际 execution drop-in 的 ExecStart 指向同一路径。manifest 的历史字段名含 `inactive`，这里以实际 ExecStart 对应关系说明使用范围，不能仅根据字段名判断当前运行状态。

从固定 Git 提交读取的 `ib_paper_execution_runtime_composition.cpp` 为 32,136 B，SHA256 `95dc891cc63d8cb96fd13f4349dc9ecd183241412f5d970dc31e0d0636b4f8fd`，与 manifest 单独列出的 leaf 相等。`oms_journal.cpp` 和 `ib_paper_execution_profile.cpp` 也按同一 manifest leaf 核验。catchup、runtime-state 和 CLI 文件通过同一固定 source commit 绑定，但不在该 manifest 的独立 leaf 清单中。这不是一次新 binary 重哈希或构建证明，也没有读取当前进程内存；不把当前仓库 main 当成已安装二进制的来源。

完整源身份、Git blob SHA 和原观察身份保存在 `SOURCE_REVIEW_PINS.json`。源文件正文只作为本地只读审阅证据保留；公开交付可引用以下固定 URL，不必重复复制整个运行库。

## 入口、输入和失败传播

1. `Start()` 先调用 `ValidateStartupContract()` 和 `PrepareExecutionFoundation()`。foundation 中在 journal 初始化之后、`RebuildRecentBrokerOrders()` 之前调用 catchup。若 catchup 失败，此次启动不会进入后面的 `StartAdapterAndBuildSnapshots()` 或 `StartIpcAndPublishReady()`。[固定 composition](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_composition.cpp#L423-L460)
2. runtime-state 的 catchup 对 `userScope=false` 直接成功；实际评价路径先验证已有 CASH 基线。它取所有基线 `observedAtMs` 的**最大值**作为共同 checkpoint，只保留时间更晚、来源为当前 agent tool/broker、且不属于单独处理的 crypto 合约的事件。不能把它简化成每个合约各自的时间窗口。[固定输入筛选](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp#L383-L444)
3. evaluator 分别建立 submission、acceptance、execution、status 集合。submission 和 acceptance 的身份门失败使用另外的错误码；合格 acceptance 才将订单标为 accepted。时间、来源、epoch、策略和订单关联共同决定哪些 execution 可作为完成证据。[固定评价器](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp#L64-L315)
4. CLI 对 `runtime.Start(reason)` 的失败只打印顶层 reason，除明确取消外返回 6；它不在这里打印六类分支细节。[固定 CLI](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/hepta_ib_executiond.cpp#L160-L165)

因此，这条启动拒绝与既有 gateway 的 execution-readiness timeout 在控制流上相容。跨服务日志不是同一原子观测，不能据此排除 gateway 还有别的故障。

## 六个同码位置

下列 E1–E6 是本报告的定位编号，不是现场已经保存的子错误码。它们按原函数顺序说明，尚未对实际 OMS/HFX 正文求值。

| 编号 | 原源位置与精确条件 | 最小区分信息 |
|---|---|---|
| E1 | catchup 194–198：execution 已通过前置身份/数值筛选，但其非空 `venueCorrelationId` 与 submission 不同。空值本身不在这里拒绝。 | correlation 是否非空、是否相等；此前身份筛选通过与否。 |
| E2 | catchup 204–209：尚未按 completed-order / execution-id 去重跳过的事件，正规化方向不同，或正规化结果不是 BUY/SELL。仅 BOT→BUY、SLD→SELL。 | 两侧方向正规化后的有效性和相等性、是否被去重。 |
| E3 | catchup 211–216：达到完整数量的 execution，对应 instrument 不存在于 advanced baseline。 | 完整数额条件、instrument 在 baseline 中是否存在。 |
| E4 | catchup 218–226：`nextDelta = campaignExecutionDelta ± qty` 非有限，或 `abs(nextDelta) > maxGrossPosition + 1e-6`，或 `baselineCashBalance + nextDelta` 非有限。 | 三个判据各自布尔；不需要导出账户、现金余额或实际数量。 |
| E5 | catchup 303–309：某个 accepted submission 既不在 `completedOrders`，也不在 `zeroFillCancellations`。 | accepted / completed / zero-fill 三个布尔、相关事件计数及前置跳过原因。 |
| E6 | runtime-state 437–440：evaluator 返回成功后，`ValidateFxCashBaselineRecords(advanced)` 失败。 | CASH 合约集合/记录覆盖、账户/合约/币种相等、数值有限、时间非零、proof 格式和余额恒等式各自布尔。 |

E6 是调用方保留的防御性后置检查。原 evaluator 不修改 key、账户、币种和 proof，并在更新数值时已有检查；这里列出实际代码赋值点，不据此断言正常单线程路径必能触发所有子项。

### E5 尤其不能解释成“没有成交”

execution 的 epoch、session、account、strategy、domain、instrument 不匹配，execution-id 为空，数量非有限/不正/超过原数量，或价格非有限/不正时，代码先 `continue`，这些记录不会直接发 E1–E4。若最后没有其它足够证据，accepted 订单仍可能在 E5 被拒。

合格但 `qty < submitted.quantity` 的 partial callback 也不加入 completed 集合。该实现要求一条合格记录的 `qty` 达到原数量；不在 catchup 中把多条 partial 的数量相加。缺 callback、被身份门跳过、只有 partial、去重后没有完整记录，都是不同的证据形态，当前顶层日志无法区分。这里没有判断现场实际属于哪一种。

零成交取消也有严格条件：状态只能为 Cancelled/ApiCancelled；原 command、correlation、session、account、strategy、domain、instrument、方向、`orderStatus` callback、service/connection epoch 和 client 身份须一致；时间不得早于 sent；qty 和 price 必须为有限零，remaining 只允许零或原数量，execution-id 为空。另有冲突 execution/status 便返回独立 `NOFILL_*` reason。错误消息、缺 callback 或 reconnect 不能自行变成零成交证据。

## 需要保留的字段组

在本机诊断中，原值只用于比较，不需要外传：

| 字段组 | 必要字段 |
|---|---|
| 窗口/来源 | ts_ms、event、source、原基线 observedAtMs；当前 tool/broker source 和单独处理 crypto 的合约判定。 |
| submission/acceptance 身份 | order_id、trace_id、req_id/client_req_id、account、execution_domain、strategy、instrument、side、venue_correlation_id、qty；accepted 的 broker_service_epoch / broker_connection_epoch / broker_client_id。 |
| execution | 上述对应身份、broker_execution_id、qty、price；按原顺序的 completed / execution-id 去重状态。 |
| zero-fill status | status、broker_callback_type、broker_remaining_quantity，加上原 command、epoch/client 和 qty/price 零值判据。 |
| baseline/context | CASH 合约集合及 symbol，account/instrument/currency 的相等性，baseline/observed/delta 的有限性与原公式，observedAtMs，proof 格式，maxGrossPosition。 |

缺字段须按原 JSON parser 的缺省值和别名规则处理：例如 req_id 为空会使用 client_req_id；未知字段不是缺字段；JSON 错型、坏数值、截断和重复 key 不可当作业务谓词 false。诊断应单列输入不完整/不支持，不能报告“六类均未触发”。

## 当前证据能回答与不能回答的内容

已保存 17:08 UTC 的 execution 短日志以及 18:38:18.097109 UTC（13:38:18.097109 America/New_York）的最新只读观察都含该顶层拒绝/exit 6；后者原 H 为 `1a29f0c1002-d253-c1f2`。最新 capture 仍是 SOCKET_CONNECT_FAILED，gateway 在瞬时状态为 running，但短 tail 含最近的 readiness timeout。它们没有保存导致 catchup 判定的 journal/HFX/config 快照摘要。

所以，新的普通只读采样即使所有 fd 前后 stat 稳定，也只能绑定**本次当前持久化快照**。不能把该快照冒称此前某次 exit 6 的同批输入；多个文件分别稳定也不是全局原子快照。若要严密绑定原调用，运行库需要保存该调用的输入身份和失败子谓词；本任务没有更改、重启或重新调用运行库。

## 当前持久化状态诊断的限定设计

源中路径关系是：`STATE_DIRECTORY/oms-journal.jsonl`、`STATE_DIRECTORY/ib-fx-cash-restart-attestation`；原 HFX 基线是 `CREDENTIALS_DIRECTORY/hepta-fx-cash-baseline`。根授权的新增诊断可在本机从固定 `/home/alex/.config/heptatrader/execution.env` 取得必要 context/path，原账户、现金和订单标识留在本机内存。授权/fence/token 文件不在读取集合。

固定 unit 原文件再次正常只读取得 517 B，SHA `ec505dd42f21d843740e11c1b25e3f80067f97fb4ab8971420aecfd131da2e32`，其 EnvironmentFile 指向 `%h/.config/heptatrader/execution.env`。已保存 B0 的该 env 身份为 1,162 B / `75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a`；B0 本身没有导出路径值或形成完整有效环境。因此新增 reader 必须明确“固定配置来源快照”，不能假定已经还原当前进程完整环境。

新诊断必须使用独立的 `O_RDONLY` 解析，拒绝 symlink、变化、截断、超界和不支持格式；不实例化生产 journal、不调用 Replay/Init。只输出六类谓词的真假/未到达、前置跳过原因计数、字段缺失计数、完整性/资源计数和文件身份。空/部分读取或预算失败为 UNKNOWN，不把它们作为没有冲突。

目前没有证据支持自动修改某个字段、删除账本记录、合成取消/基线或放宽身份与风险门。可在独立源码中准备更具体的只读诊断；这和恢复交易服务是不同权限与行为，本次没有执行后者。
