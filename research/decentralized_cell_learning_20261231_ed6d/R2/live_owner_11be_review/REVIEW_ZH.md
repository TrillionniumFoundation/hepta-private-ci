# Agentd live owner 增量审阅：固定 11be353d

## 核心结论

固定审阅提交 `11be353d9d636efbe2f99703c68902706542cc8f`，对照 `e06730e5416b708598fc3e6968afcb005a75b6a5`。本轮两个实际进展必须分别记账：

1. **Credit / HistoricalCredit 已接入既有 SharedTerminalRuntime 的同一个 live LedgerWriter。** 这不是另开账本：runtime 与生产 intuition host 核对同一 `Arc<IntuitionPolicyLearningSink>`，其内部是同一个 `Mutex<LedgerWriter>`。新的 Credit 分支在取得该锁后复核 admission、读取原生毫秒时钟并调用原 `append_credit_batch`；HistoricalCredit 走同一 writer 的历史回执函数。[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) [sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/intuition_policy.rs)
2. **parameter admission 的 snapshot core 已提取，但同一 live writer 的 parameter producer 尚未安装。** core 接收 `&LedgerSnapshot`，不取得 writer guard、不刷新 snapshot，也不检查一个可由类型系统强制的 owner guard。原公开入口仍从自己的 `DurableLedger` 取 snapshot；原 `PlasticityRuntimeOwnerV1` 仍持有 `DurableLedger`。不能把此次提取写成普通轨迹到新权重 proposal 已闭环。[snapshot core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/plasticity_admission_snapshot.rs) [parameter runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/plasticity_runtime.rs)

两组资格声明的 **10/10 个源码 SHA256 与字节数均精确匹配此提交**。下面的38/42测试数来自上游资格回执，本次没有运行测试、修改生产源码或推送远端。

## 资格身份与逐文件结果

Credit 资格基线为 `f25c2162f232cf465fdef2f5d3611442e92595ec`，Rust1.96.0，原190成员工作区、原manifests/lock，记录 **38 passed / 249 skipped / 1 binary**。原首轮 test-only `pretty_assertions` 导入编译失败保留，移除未声明依赖的导入后通过，随后 scoped fix 未改变6个候选源。[Credit资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_shared_credit_20261231/QUALIFICATION.json)

snapshot core 资格使用同一固定基础，加 Credit overlay `cb1e2feb2485e917822c8f76b384d2d315d8c618`，记录 **42 passed / 246 skipped / 1 binary**；scoped fix 未改变4个候选源或manifests。两组过滤范围重叠，不能相加成80个独立测试，也不能称为整个11be或全工作区测试通过。[snapshot资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_live_ledger_20261231/QUALIFICATION.json)

| Agentd 源文件 | 字节 | 已匹配资格 SHA256 前缀 | 本次实际变化 |
|---|---:|---|---|
| native_terminal_owners_test_support.rs | 10,343 | `f200f69b2607` | 增加独立合成 CreditAllocator 测试角色 |
| plasticity_admission_snapshot.rs | 6,372 | `78ec900e4b53` | 提取 resolve/propose 的 snapshot core |
| plasticity_admission_snapshot_tests.rs | 2,728 | `700a20e0214c` | 新增原ledger推进后拒绝旧admission的fixture |
| plasticity_cell_source.rs | 6,645 | `0470f2d3c31c` | 仅修正cell_history/legacy descriptor说明 |
| plasticity_host.rs | 45,664 | `22cdda555be4` | 两个既有入口取snapshot后委托新core |
| plasticity_runtime_lifetime_tests.rs | 39,963 | `3e4d68443772` | 注册snapshot测试模块 |
| shared_terminal_runtime.rs | 20,438 | `141523d5573b` | 增加Credit及历史Credit的owner执行分支 |
| shared_terminal_runtime_credit_tests.rs | 13,029 | `e2eb32f7ac2c` | 3项Credit资格测试 |
| shared_terminal_runtime_protocol.rs | 10,979 | `36fc726e02c3` | 新增typed请求与入队前allocation边界 |
| shared_terminal_runtime_tests.rs | 13,328 | `64355236acee` | 注册Credit测试模块 |

完整64位SHA、精确字节与逐项匹配结果在 `QUALIFICATION_HASH_MATCH.json`。共读取20份11be原件（10个增量源、6个必要调用链上下文、4份README/资格）及7份e067对照源，**27/27 Git blob 已按原字节复核**。另将已固定e067原件与11be的 lib、plasticity_runtime、plasticity_process_bootstrap 比较，三者字节完全一致。

本次只读取公开在仓库内的资格文本和日志摘要，没有下载或重放其私有原始作业日志。因此这是“当前源与所报受测源一致”的核查，不是对上游测试过程重新执行的证明。

## Credit 已闭合的精确调用边界

`SharedTerminalRuntimeHandleV1::call` 接受进程内typed请求，不是通用外部JSON/MCP接口。Credit与HistoricalCredit的allocation数量在入队前被限制为1–256；队列容量仍限1–64。端点自身不持有writer、签名者或权限发行能力。[typed协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs)

runtime启动时以 `Arc::ptr_eq` 核对自己和intuition product使用同一个learning sink。Credit在原同步writer锁内再次检查 `automation_admission_ready` 与cancellation，然后用锁内读取的原生毫秒时间调用原writer API。新分支继承原CreditAllocator角色、Outcome关联、守恒、重复提交和witness语义；没有自行制造签名或绕开原账本函数。

HistoricalCredit调用 `historical_credit_receipt(predecessor,batch,evidence)`，没有重新读取当前时间来续期原证据，没有新增ledger/witness写入，也不产生当前执行权限。已入队操作不因等待reply的future被丢弃而取消；原receiver继续执行，调用方应凭原完整意图查询历史回执。操作后的admission变化仍会返回带已有receipt的恢复事实，不伪装为“没有提交”。

新增三个测试实际表达的范围是：

- 同一个原writer、Decision/Outcome/Credit的三条持久记录、角色分离、守恒拒绝与exact replay；
- 丢失reply后仍提交，原证据到期后拒绝新写入、允许核对已有历史事实，并比较ledger/witness字节不变；
- 对0或257个allocations在入队前拒绝，甚至在owner停止后仍先报边界错误。

它们使用合成角色凭据与真实临时ledger/witness文件。不能据此称真实外部任务已产生独立Outcome或已有生产CreditAllocator endpoint；也不应把三项测试扩大为新的全部Credit故障矩阵。[新增测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/shared_terminal_runtime_credit_tests.rs)

## Snapshot core 的实质：复用算法，不自动拥有当前性

去除旧 `resolve_agentd_plasticity_admission_v1` 中的一条 `ledger.snapshot()?` 读取后，新resolve主体与旧主体忽略空白完全一致。propose主体也只把内部callee和ledger实参改为snapshot版本，其他逻辑一致。静态文本比较原件保存在 `EXTRACTION_COMPARISON.json`；这不是编译器等价证明，但与逐段读取结果一致。

保留的检查包括：artifact存在、eligible及Parameters/Model类型；content/objective/generation绑定；非零artifact与ledger frontier；NDU/owner evidence集合；generator coverage与mutation grammar；重算admission必须等于原signed admission；最后仍由原authenticated parameter adapter提交proposal registry与独立anchor。没有放宽这些门。

新core函数只获得 `&LedgerSnapshot`。模块头明确要求将来的live caller在取snapshot、witness检查和proposal提交期间保留同一同步writer guard；core本身不能判断一个传入snapshot是否在别处推进后已过时。新增fixture是先用原签名no-change请求成功提交，再推进同一个 `DurableLedger`，取**新的**snapshot重提旧admission并拒绝，验证registry仍1条且anchor不变。它没有验证一个已安装的live LedgerWriter producer，也没有证明随意传入旧snapshot会自动刷新。[snapshot测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/plasticity_admission_snapshot_tests.rs)

## 参数生产链仍断在哪里

现有非test产品facade并非不存在：`AgentdState` 保留 `AgentdLearningPlasticityProducerV1`，其 `submit_parameter` 转发到 `PlasticityRuntimeHandleV1::propose_parameter`。原bootstrap会安装该facade，原owner继续持有proposal writer和独立anchor。因此不能再笼统写“没有producer类型或没有参数提交API”。[State](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/state.rs) [producer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)

实际未闭合的是它通向哪一个ledger owner：

| 层 | 11be现有事实 | 尚需连接的范围 |
|---|---|---|
| SharedTerminalRuntime | 同intuition sink的live LedgerWriter处理Decision/Outcome/Credit/历史回执 | 独立Observer/allocator的普通任务来源与生产调用 |
| parameter产品facade | State→既有PlasticityRuntimeHandle | 尚未选择/安装共享live writer的参数producer |
| PlasticityRuntimeOwner | `ledger: DurableLedger`；调用原host入口，由该ledger取snapshot | 应由同一live sink的writer guard提供snapshot并保持到proposal/anchor完成 |
| process bootstrap | 从descriptor恢复独立DurableLedger及其anchor、固定dataset与artifact快照 | 不是从现有intuition sink注入共享LedgerWriter的组合 |
| snapshot core | 复用原artifact/evidence/coverage/admission/anchor算法 | owner同步锁、witness及当前性必须由真实caller兑现 |
| 新Cell模型 | core仍要求有效Model/Parameters artifact及正确身份 | 新候选的有效权重、状态、成本、数据/单位、代次与原action身份绑定；后继adoption另验 |

源码明确：`PlasticityRuntimeOwnerV1::run` 的Parameter分支仍传 `&self.ledger` 到 `propose_agentd_plasticity_v1`；`load_plasticity_process_bootstrap_v1` 仍 `load_ledger`→`DurableLedger::recover`。此两文件与e067字节相同。新增SharedTerminalRuntime请求枚举也没有Parameter/admission提交通道。该断点与上游 `live_parameter_producer_wired=false` 一致，不是从“只有文档”作出的猜测。[process bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs) [上游范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_live_ledger_20261231/README.md)

下一项最小实质工作应是在显式owner组合中选择live parameter路径：在同一个 `learning.with_writer` 同步闭包中取原snapshot、核对witness并调用已有snapshot core，保留原proposal writer/anchor的唯一拥有者与错误传播，再把State/实际生产调用接到这条路径。仅导出core，或把一个预先取出的snapshot传给旧异步producer，都不满足该原子边界。本审阅不实现该下一步，也不替它声明资格。

## 不能遗漏的已有能力与边界

`plasticity_cell_source.rs` 此次只修正两行注释。e067已具有 `cell_history` 与legacy `neuron` 互斥的process descriptor路径；11be没有新实现一次相同能力。原history resolver仍需真实typed owner、原action查询、对应NDU投影，以及与原action有效组合权重/代次相符的artifact；构造resolver不等于新proposal或采用。

SharedTerminalRuntime原有 `Train/TrainBound/Publish/Load/Predict` 以及 `LoadPenPhase/PredictPenPhase` 分支仍在，本次Credit接线没有删除它们。既有terminal训练/模型端口能力不能被写成空stub，也不能反过来推断上述通用parameter producer或新Cell权重采用已完成。

上游两组资格均保留 external outcome、新模型adoption、Temporal eligibility derivative等未闭合声明。观察到的本轮改动不改变这些边界，不支持全模态、foundation model或系统自我升级已经实现的结论。本审阅只处理固定11be的本轮增量及所列必要调用链，没有把其他分支的独立实验资格移植过来。

## 本次留存

`SOURCE_INVENTORY.json` 保存27份已核Git blob与SHA256；`QUALIFICATION_HASH_MATCH.json` 保存10项资格匹配；`E067_TO_11BE_KNOWN_SOURCE.diff` 保存7份存量源的精确差分；四份fetch receipt保留固定commit与GitHub路径。`READ_ONLY_AUDIT.json` 为机器可读结论。生产修改0、Rust测试运行0、远端push0。
