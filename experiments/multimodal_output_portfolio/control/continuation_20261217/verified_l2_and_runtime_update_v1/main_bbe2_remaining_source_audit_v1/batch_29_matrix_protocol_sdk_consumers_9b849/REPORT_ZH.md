# B29：Matrix 协议、SDK、持久存储与实际文本消费者审阅

## 1. 本批结论与证据范围

本批完成固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 下 **50 个新路径、924,994 字节、25,649 行**的完整静态语义阅读，确认一条已有的文本产品调用链，并确认两项普通功能一致性问题。完整源码取回、逐段可见阅读、元数据核验、实际项目执行是不同证据层次；本批只有前三项，**没有运行 Rust、SQL、SDK、测试、模型、H 或云端作业，也没有改生产代码或 Git refs**。

| 范围 | 完整文件 | 字节 | 行 | 主要作用 |
|---|---:|---:|---:|---|
| hepta-matrix-protocol | 2 | 61,633 | 1,673 | owner-local 类型、控制消息、同步 decision 合同 |
| hepta-matrix-sdk | 29 | 317,812 | 8,919 | 真实 SDK 封装、同步 composer、最终发送门与控制夹具 |
| hepta-matrix-store | 18 | 521,884 | 14,388 | SQLite 持久队列、原 identity、claim、恢复和同步游标 |
| hepta-matrixd/runtime | 1 | 23,665 | 669 | AppServer admission 与文本输出投影 |

本批有 35 个 implementation candidate、15 个 test/test-support 文件。它们都是完整阅读；测试源码中的断言没有被计为测试通过。四段显示截断分别是 `b29r005/006/088/089`，信用均为零，已用 `141–148` 八个精确、连续、完整可见分段补回。最终有效阅读段为 **144**，覆盖每个文件从第一行到 EOF，既无空缺也无重叠。

正式前置为 ROOT 已接受的 **fixed 1393 / DD25 1395**。本批候选并集为 **fixed 1443 / DD25 1445**，须由 ROOT 独立验收后才成为正式数。全仓仍未审完。DD25 迁移只依据已独立重建的四个 changed ancestors 的同 blob 证明，本批 50 路径全部在四个变更叶子之外；不把未知版本或已变更 blob 继承为新版本阅读。

## 2. F29-01：等待流依赖的候选先占 LIMIT，可能推迟独立到期输出

### 已确认的正常调用链

`hepta-matrix-store/src/store.rs:1629–1749` 的 `claim_outbox` 先从 sendable view 取已到期 Pending/RetryScheduled 或已过期 InFlight，按 `next_attempt_at_ms, outbox_id` 排序并执行 SQL `LIMIT`。随后才调用 `logical_stream_dependency_tx`。该函数在 `3031–3086` 将同一 logical output 的首个 revision 作为 root；root 尚为 Pending、InFlight、RetryScheduled 时，后续 revision 返回 Waiting。主循环在 `1680` 对 Waiting 执行 continue，没有继续向 SQL 申请后面的候选。

`hepta-matrix-store/src/claim/store.rs:19–28` 的 fenced wrapper 原样调用此函数；返回空向量时立即返回。它的后续 capability/lease publication 事务没有补取候选。

真实 SDK worker 在 `hepta-matrix-sdk/src/outbound_v2/mod.rs:269–284` 每次调用 `claim_outbox_fenced(..., limit=1)`，返回空即结束本轮 pass。这项“一次只领取即将发送的一条”的设计能避免后来消息在等待期间预占 lease，应当保留。

以上顺序意味着：某个较早到期的 edit 仍等待其 root 时，即使后面存在没有依赖且已经到期的另一 logical output，领取结果仍可为空。本轮 worker 会结束，后续调用可能再次看到同一 Waiting 候选。这个结论是查询顺序、分支及真实消费者组合的静态结果；没有进行运行复现，也没有声称发生过历史生产丢信、任意发送或资格绕过。

### 影响与限定

问题是普通调度活性和公平性。每条流内部的 root→edit 顺序本身正确；UNKNOWN、Accepted、旧 attempt、房间 tombstone 和 authority 资格不应因此放松。特别是原 root 等待远端观察或处于合法退避时，不能把它或后续 edit 伪造为完成来腾出位置。

现有 `durable_core.rs:371–606` 验证同一流首条发送后 replacement 正确，`dispatch_recovery_regressions.rs` 多数使用单一 logical output。SDK optimization 测试验证“后续消息不预占 lease”，这与本问题是互补要求；它们没有覆盖“Waiting child + 独立到期 root + limit=1”的混合队列语义。完整文件阅读依据见 SOURCE_READ_NOTES，不能从测试名称推断额外覆盖。

### 最小功能修复方向

在应用 LIMIT 前排除**已证明仅因 root 尚未完成而 Waiting**的候选；仍由原 helper 做独立一致性检查和精确状态分流。保留 due 排序、sendable view、legacy hold、root failure 的原终结逻辑、所有 claim/lease/fence 校验及一次领取一条的 SDK 行为。缺失或不一致 lineage 不能被新 SQL 静默过滤为“无工作”，原错误语义应保留。

窄回归应只使用正常本地生命周期：独立两条 logical output，第一条有待 root 的 edit，第二条已到期；领取一条应得到第二条，同时第一条 edit 不增 attempt、不获 lease。root 后续按原合法流程完成，再允许其 edit。补充 cold reopen、确实没有其他 ready message、RootFailed 原语义和 SDK 下一条仍不预领的断言。具体生产改动在独立后继包准备，本批不含 patch 或执行结果。

**原源码身份：** store.rs `8eecbc31fd3a8d01ccf865441ba94c506259f1af`；claim/store.rs `9d3bfa9dc1b3f0812deb405f20c6d2757779e40f`；outbound_v2/mod.rs `6ec2fff5685d41c853bcf28f5b5ce5cccc773fbc`。

## 3. F29-02：V2 允许的 opaque token 与实际 checkpoint reader 不一致

V2 类型校验 `hepta-matrix-protocol/src/sync_v2.rs:273–279` 接受长度 1–4096、每字节在 ASCII `0x20..0x7e` 的 token。store V2 helper `sync_v2_tombstone.rs:604–606` 使用同一范围，包括空格。新 V2 commit 从完整 decision 校验进入，按原字符串写入 account checkpoint，见 `sync_v2.rs:110–118, 223–315, 623–668`；V2 replay 和 unchanged observation 同样依据该 V2 合同。

主 store 的既有读取接口却在 `store.rs:3350–3353` 调用 `validate_sync_token`，其 `4217–4222` 使用 `is_ascii_graphic()`，不接受 ASCII 空格，并将不匹配视为 Corrupt。真实 SDK `sdk_implementation.rs:267–319` 每次同步先调用该 `store.sync_checkpoint`，读取错误转为 Store 并 fence 当前 SDK 实例。

因此本地 V2 合同中的合法 token 集并不闭合于“写入→读取→继续同步”这一正常 roundtrip。问题不是某个未授权输入被允许执行；这两套接口的 owner、generation、revision 和 cursor CAS 没有变化。也不声称任何实际 homeserver 已返回过带空格 token。本批只确认仓内公开类型合同与实际消费者存在不一致。

最小兼容修复应让 durable checkpoint reader 与已存在 V2 writer 使用精确同一 opaque token 合同，保留长度限制、原字节、owner/fence 和 CAS。不能 trim、替换、URL encode 或重新生成 token 来“修复”，也不能删除原 cursor 重新登录掩盖已提交状态。只在 reader 拒绝已被 V2 正常接纳的数据时对齐校验即可；若产品未来要收紧 token 合同，须单独处理已经存储的合法值，不能把收紧作为此次往返修复的隐式副作用。

普通回归应经 V2 typed API 提交同一合同许可的 opaque token，核原 checkpoint、unchanged observation、下一次精确 expected-token CAS 及关闭/重开后的逐字一致。继续保留空串、超长、控制字节的原拒绝行为，以及旧 revision/generation/owner 的拒绝。现有 `durable_core.rs:296–369`、`sync_mutation_v2.rs` 与 `sync_observation_v1.rs` 的正常样例主要为 `s1/s2`，未覆盖该 writer/reader 全域一致性。

**原源码身份：** protocol sync_v2.rs `cf4433b4a84d4dde79cee45313fca2f938bbff4b`；store sync_v2.rs `e80de4e48af6db18576e2b5166005faba4c0728a`；sync_v2_tombstone.rs `0552350759943268cf896b5112ca8a9d6576b771`；SDK implementation `593d226fac775fd1a09e42a199bc4be185b6a2cc`。

## 4. 本批能够确认的已有功能

### 4.1 真实同步消费者与有限范围

SDK 的 `sync_durable_once` 使用 Hepta 的持久游标构造实际 SDK sync settings，再把完整 processed response 交给 `MatrixSyncComposer`。composer 在 normalized mutation 入库前核 config/owner/room、数量/字节上限和结果 identity。出现不完整的 limited timeline、不能处理的 room 状态或未完成解密等情况时停止当前同步，而不把不完整响应当完整提交。成功才解开 SDK 实例的 sync fence。依据：sdk_implementation.rs:263–321；sync.rs 全文，尤其 149–236。

同批 `gap_fill.rs` 有有限分页逻辑和测试，但 SDK lib.rs:48–49 把该模块置于 `cfg(test)`。该源存在不能证明生产 backfill 已接入；当前 production composer 仍拒绝 limited timeline。这里只判断现有调用与编译条件，不评价密码保护或尝试绕过任何数据处理边界。

### 4.2 Entered 之后保留 UNKNOWN 与历史证据

最终发送门在真正 kernel enter 后保留不可混淆的 Entered 状态；动态 revocation/epoch/identity/clock 检查继续覆盖 transport future 构造与每次 poll。进入后的错误进入 Indeterminate 路径，不能走未进入时的释放分支。不可变内容 pin 只缓存不可变输入，不代替当前资格读取。依据：outbound_v2/gate.rs 全文；admission.rs:95–155；permit.rs 全文。

store 冷开核 schema、外键、dispatch/claim/content/use-entry 关系和原 owner。旧 Accepted/Indeterminate 不因新 attempt 的明确拒绝而消失；服务器观察没有相应 entered-use 证据时保持 ObservedUnqualified，不能提升为 qualified success。依据：dispatch.rs 全文；store.rs:3731–4134；dispatch_recovery_regressions.rs、sync_mutation_v2.rs 中相关既有测试定义。上述是代码语义，未报告测试执行成功。

### 4.3 account cursor、房间 fence 和物理清理分别建模

V2 commit/cancel 使用明确 operation identity；原 durable replay 先于当前容量检查。account checkpoint epoch 不跟随某个房间 rebind 改写；每个 mutation 单独检查自己的 room revision/generation。logical tombstone 和 cursor 同事务，所以物理 scrub 只完成固定预算时，后续 reader 仍受逻辑 view 约束。empty unchanged observation 不写 journal，但仍要求 ordinary commit 的 capacity 和原 cursor 当前性。

因此不能以“空同步成功”证明存在新 durable decision，也不能把 CapacityExhausted 当成一次可无限盲重试的普通临时错误。依据：sync_v2.rs:137–315, 566–690；sync_observation.rs 全文；sync_v2_tombstone.rs:156–249, 515–582。

## 5. 对全模态 NDU 训练目标的实际含义

本批的真实产品路径是：

- SDK 按现有 Matrix 消息类型处理文字；同步 composer 消费文本消息和必要的 room/撤销观察。
- owner-local store 持久化 inbox、原 event identity、dispatch、游标和输出队列。
- matrixd runtime 把支持的输入交给 AppServer bridge，匹配 room/project/thread/client message identity，再记录 Queued/Admitted/Completed。
- AppServer 文本 delta、final 和 turn terminal 进入 outbox；canonical Matrix 内容经最终发送资格门进入 SDK。

runtime.rs:281–360 明确走 supported_text_input 与 admission；344–350 在 Scheduled+Begun 时允许 AllowIfAbsent，其余恢复尤其 Projection 走 ReconcileOnly。runtime.rs:490–598 只投影非空 agent text 与 turn terminal。它不能单凭某个 turn notification 为历史责任创造新 admission。

这一链条可作为未来研究模型的文本交互和可靠输出承接层，但本批未见连接到实际 NDU utility/adjoint、数值 shared head、optimizer update 或模型权重 checkpoint loader 的调用。源中的 canonical content “encoder”是消息序列化；store/model.rs 定义数据库记录；MatrixSyncCheckpoint 是同步游标。不要将这些名称当成全模态神经编码、模型训练或数值 checkpoint 完成。已有研究实验和其他批次数值实现不因本批静态审阅而增减其原证据范围。

后续接线应让实际数值运行产物、明确的输入/权重 identity、训练更新和 loader acceptance 能被产品消费者逐项引用；Matrix 输出不能只靠状态名称代表真实模型 forward。该接线仍须与 owner/admission/lease/UNKNOWN 合同并存。具体范围见 TRAINING_CONSUMER_CHAIN_ZH.md。

## 6. 尚未升级为缺陷的两项阅读问题

1. protocol/lib.rs 的“最大合法 snapshot/event”测试采用字母型 ASCII 填充。它证明该 fixture 序列化在帧内，不能独自证明所有允许字符串经过 JSON 转义后的最大长度。实际控制发送端及完整 size handling 尚在下一批，当前不把此问题写成已确认生产失败，也不提供网络构造或复现。
2. SDK public restore 在 build 上使用 startup timeout，但其 restore_session await 没有 login_or_restore 路径中的同一 timeout。B29 runtime 文件没有建立该 public restore 的实际启动消费者，故当前只保留接口差异，下一批 runner 读取后再判断；不据此猜历史超时原因。

这些问题与 F29-01/02 的完整跨接口证据不同。逐文件笔记按阅读发生顺序保留原“待确认”措辞；本报告和 FINDINGS.json 给出本批最终集成判断，不回写已保存原笔记。

## 7. 封存、验证与后续

独立 metadata-only 程序逐一核固定 tree、原 source bytes/Git/SHA、完整分段、四段拒绝和八段补回、1393 个继承 blob、50 个新路径及精确并集。正常执行 `1a48af` exit 0：**4040 个内容/范围/集合检查**，另16个输出字节回读检查。首次元数据执行 `21fd0a` 因小型 transport identity 表缺少 `local_exact` 字段而退出1；保存原程序和错误，只改输入针至完整正常 fetch/materialization ledger 后通过。没有改审计源码、原范围或语义信用。

下一固定候选队列是 50 个未读 Rust 路径、**830,385 字节**：Matrixd 余31、agentd 余13、Codex-adapter 余6。它们尚无语义信用；example/fixture/test 的具体类别须沿用既有分类。ROOT 已优先授权在独立目录准备 F29 两项普通修复，本批冻结原件不修改。

本批不含生产 patch、Rust gate、H 调用、远端资源变更或 Git ref 写入。正常 immutable blob 创建/全文回读仅保全本批文件，不代表已经提交分支；提交和实际 gate 仍由 ROOT 执行。
