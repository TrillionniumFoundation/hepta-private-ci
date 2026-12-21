# F29 outbox 调度与 cursor 往返：独立静态 peer

## 结论与范围

在已固定的正常存储类型、迁移与生命周期合同下，未发现这两处最小修复的静态正确性阻断。已完整审读实际格式化后的四项回归源码504行，以及两处生产改动、完整 claim/dependency 对应函数、普通 checkpoint reader／writer、V2校验和真实SDK消费者相关段。没有执行Rust、SQLite、项目测试、模型或H，也没有改任何ref。ROOT负责实际门禁及发布；本peer没有独立验收原测试作业最终日志，因此不写测试通过结论。

基准main为9b849ab60cb26677831b3fcac409317093e9585e。原生产blob为8eecbc31fd3a8d01ccf865441ba94c506259f1af；候选及实际格式化生产blob都为7fd5ebb5ae5eb77a340aac7c2095baf341d5a410，172,439 B／SHA e261d02ab237bef3abeb661e47d26fe42669c7dbc3ae6fe9c0b39c0545a589d1。这里只对受改函数和必要调用链做独立peer，不把4,355行生产文件的全部内容记作本轮全量语义审阅。

## 1. LIMIT之前的Waiting筛选与原helper等价

新相关NOT EXISTS沿用原logical_stream_dependency_tx的同一关联：

stable_txn_id找到current_txn；以logical_outbox_id和MIN(revision)找到root_txn；再以root_txn.outbox_id找到root_message。原0001规定txn_id唯一、logical_outbox_id/revision唯一、revision正、root状态取固定五值；在这些原准入前提下，该链至多有一个根结果。

令C为原查询经过sendable view、hold、due条件后的候选集合。对C中的正常记录，新谓词恰好排除current revision不等于root revision且root状态属于Pending/InFlight/RetryScheduled的行；这正是原helper返回Waiting的情形。其他分支仍入选并由原helper处理：

| 原helper结果 | 新查询和后继行为 |
| --- | --- |
| Root | current=root，因此保留，继续原attempt/lease更新。 |
| Waiting | 在ORDER BY/LIMIT之前暂不占窗口；不改变attempt、lease、记录内容。 |
| Replace(event) | root Sent时保留，仍由原parser核event并设置replacement。 |
| RootFailed | root PermanentFailure时保留，仍走原cleanup更新与change log。 |
| lineage未得到结果 | NOT EXISTS为真，仍进入原helper；其原错误没有被内连接静默吞掉。 |

此处没有拿outbox_messages中新加的nullable逻辑字段替代原stable transaction；合并片段时仍继承原helper的定义。BEGIN IMMEDIATE、稳定排序、limit、checked_add、精确state/attempt更新和rows_affected检查都不变，没有引入另一个事务观察窗口。同批领取root后它变成InFlight，后继仍应等待。

原fenced wrapper先调用base claim；空结果直接返回。SDK实际worker每次limit=1，空claim会结束当前pass。因此把Waiting排除在LIMIT前，直接使后面的独立due消息有机会被领取，且不改变最终fence/lease准入。这不是对全局调度公平性或数据库查询延迟的证明。RootFailed cleanup仍可能消耗一次窗口，这是原有语义，本补丁没有声称消除所有空pass。

## 2. cursor合同统一的实际影响

普通validate_sync_token现在复用现有pub(super) sync_v2_tombstone::valid_sync_token。子模块在store.rs明确声明，父模块可用该可见性；没有新增public API、dependency或schema。

该predicate与原protocol V2规则均是1–4,096字节、每字节ASCII 0x20..0x7e，包含空格。原0002的正常ASCII CHECK也允许这一范围。此前普通helper用is_ascii_graphic排除了空格，造成V2合法写入后普通reader不接受。SDK真实sync_durable_once在网络sync前先读这个普通checkpoint，因此这处读写不一致在实际调用链中有消费者。

影响不限于reader：旧commit_sync_batch的next和expected也共享这个helper，现在同样与既有V2范围一致。没有trim、编码变换或大小写归一化，opaque token逐字保留；空串、超长、控制字节与非ASCII仍拒绝。普通row parser仍把不合法存储值映为Corrupt。owner、account checkpoint revision/generation、expected token精确CAS以及V2operation identity/journal流程均未修改。

本结论只针对仓内owner-local typed persistence合同；protocol源码明确它不认证外部服务器来源或完整性，不能据此声称任何真实服务器会发送特定token。

## 3. 实际格式化后的四项回归

完整测试文件为15,962 B／SHA 0516b794597f654fb3193049609318dd1c21859e6145829406e26976f58f2e46／Git f3c4bb35b7e4f087222d4390c83e8090e0fb7081。两段全读拼接与正常immutable Git full-fetch完整相等。

| 回归 | 独立审到的真实接口和断言 |
| --- | --- |
| waiting_edit_does_not_displace_an_independent_due_message_after_reopen | 正常base claim root，排入edit和独立消息，close/open后用真实fenced wrapper的limit1领独立消息；比较完整记录，确认root/edit未变；root正常Sent后edit仍replacement同一event。 |
| retrying_root_keeps_its_edit_idle_and_root_failure_still_terminalizes_it | root正常retry到未来，独立消息可先领；edit attempt/lease保持，空窗口后到期root可第二次claim；root正常永久失败时edit仍进入原cleanup。 |
| v2_opaque_tokens_roundtrip_through_checkpoint_and_cold_recovery | V2 commit→ordinary reader→unchanged observation→operation lookup→冷重开→精确V2 CAS→legacy writer→再次冷重开，比较完整checkpoint与实际空格字节。 |
| opaque_cursor_boundaries_and_exact_checkpoint_fences_remain_enforced | 单字节空格和4,096字节合法值走真实API；普通无效token在V2 validate阶段拒绝且不写decision；stale token保持Conflict，stale revision/generation保持AccessDenied，checkpoint不变。 |

上述测试只使用局部临时store和typed/public lifecycle API；没有SQL直写、网络调用、mock授权、环境变量修改、sleep或故障复现。它们是功能回归，不代表全部fence、UNKNOWN或外部Matrix服务链重新验证。

测试从476行格式化为504行。已全文读其格式差异：换行、缩进、方法链和可选尾逗号调整，断言和字面值语义保持。生产文件格式化后全字节不变。原AGENTS将测试排除在500行目标之外，因此504行测试不触发无关拆分。新增测试在独立tests/*.rs；Cargo未关闭autotests，现有Bazel规则实际glob并建立integration rust_test。未新增构建期文件读取，原迁移compile_data保留。

## 4. 字节与补丁证据

只读metadata工具917fab正常exit0，共1,046项文本／身份检查：原PATCH的生产两hunk和新增476行测试全部精确应用到原前像，所得字节分别等于作者冻结postimage；实际格式化生产文件也全字节等于该postimage。生产diff确为16新增、1删除。格式化后独立测试504行，因此最终总增删量为521行，其中504行来自测试，不能继续把格式化后的总量写为旧493。

已核真实SDK consumer、fenced wrapper、原checkpoint验证、protocol predicate、三份迁移和module/build连接。读取范围与精确blob列在READ_SCOPE。此peer不新增全仓审计覆盖数字，不把Matrix的store或cursor当成神经encoder、训练weights或NDU模型已接线的证据。

没有发现需要修改冻结补丁的独立问题。ROOT可以继续其已授权的原生门禁和独立发布流程；本peer不重新运行已在进行的作业，也不替代实际完整输出接收。
