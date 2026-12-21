# Batch 32：provider 观察、证据恢复与进程交接消费者静态审计

## 1. 结论与接受边界

本批完成固定 main 9b849 的 50 个原始文件全文语义阅读，共 953,728 字节、25,951 行；其中实现 29 件、测试或测试支持 20 件、例子 1 件。201 个完整可见分段组成连续全文覆盖，另保留 4 个截断且零信用的尝试；这 4 段由 7 个完整补读段精确覆盖。正常 Git 取回、文件身份检查与元数据验算均不替代语义阅读。

ROOT 已接受的前置是固定树 1,543 路径、DD25 当前树 1,545 路径。本批提交后只有候选并集 1,593 / 1,595；在 ROOT 独立接收之前，不把新 50 路径写成正式接受。原队列文件保留了生成当时 B31 尚待接收的措辞，FINAL_PREDECESSOR.json 单独绑定后来的正常 ROOT 回执，不覆盖旧文档。全仓仍未完成。

本批最直接的产品结论是：provider effect、evidence、writer handoff 与 supervisor 生命周期源码确实存在，但它们主要管理请求结果、资格证据、日志和进程身份。本批没有新发现一个把原始文字、声音、图片、视频统一编码后，完成真实 forward、全局递归 NDU 选择、数值参数更新及 checkpoint 冷加载的产品闭环。已有研究实验或先前批次的真实训练代码不能用这些 fixture 的名称再次扩充为生产集成证据。

本批留下四项普通正确性修复建议：provider 恢复观察的时间与幂等身份应分离；资格分配回溯只撤销当前递归层拥有的集合项；qualification-only 恢复函数应保持错误原子性；paired-process 测试应拥有失败退出时的子进程收尾责任。另有一个资格写入/有界读取契约，需要明确产品决策。以下全部为静态结论，没有执行数据库、Rust、项目测试、进程或模型，没有修改原源码或 Git ref。

## 2. 固定身份与完整阅读证据

固定 commit：9b849ab60cb26677831b3fcac409317093e9585e；root tree：87bc796d1993c52fb13ebd1a45edd7b0cc446af2。

当前映射 commit：dd25ea192c1be82044066706d38d894f74865ee6；root tree：7dbed7e359f00a64af682449c248624fe734c2d7。既有完整树转换证明仅涉及四个 prompt 文件；本批 50 路径均不在变化集合内，仍须以同 blob 明确迁移，不能让旧阅读信用自动覆盖变化源码。

前置 CURRENT_COVERAGE 的 Git blob 为 1c83e62322e2d5e9dc5ecf78454108d724d31752。ROOT 的 B31 固定与 DD25 回执分别为 2ebf77342808242da17dc71a73d36aebd4572e68、08582f7881b449952be991a7eac4712f15fcda87；对应正常检查为 1,727 和 218 项。原 DD25 完整接受集合为 820ecea2c339a96e7a36ff4846e2042e5545a285。这些是 ROOT 原回执，本代理没有把元数据读取写成又一次 ROOT 审阅。

COMPLETE_READ_INPUT.json 保留每个文件的原始 SHA-256、Git blob、行数、读取段、逐文件语义结论和限制。SOURCE_FETCH_LEDGER.actual.json 保留原始传输身份，其 read_credit=0 表示取回本身不授予阅读信用；最终信用只来自完整分段和逐文件笔记。RANGE_PLAN 与两个补充计划保留顺序历史。

四个拒绝段及替换如下：

| 拒绝段 | 原路径与范围 | 完整替换 |
| --- | --- | --- |
| b32r003 | contracts/lib.rs 272–324 | b32r199 |
| b32r004 | contracts/memory.rs 1–174 | b32r200、b32r201 |
| b32r115 | evidence/qualification_tests.rs 850–1011 | b32r202、b32r203 |
| b32r116 | evidence/qualification_tests.rs 1012–1179 | b32r204、b32r205 |

7 件补充上下文源码只按列出的 8 段阅读，新增全仓信用为 0。整文件 Git 取回不意味着未展示的上下文也获全文阅读信用。上下文用途是核唯一键、Child 所有权和既有 nextest 配置，不扩大本批 50 件范围。

## 3. F32-01：provider 内容幂等不能代替新的恢复观察

### 实现链

contracts/provider_effect.rs 的 record_ack_from_source 在 917–936 行，对内容全等的既有 ACK 直接返回 AlreadyPresent；记录新来源、清除 quarantine 和更新 status observation 的路径在 948–962 行。reconcile 在 1085–1091 行把 ACK 结果送回这个入口。971–1004 行的不确定状态路径同样需要区分“相同 payload 已存在”和“刚完成一次新的观察”。原 raw-dispatch 在隔离后被拒绝的边界仍是必要边界。

evidence/provider_effect_store.rs 的当前状态按不确定观察与 ACK 的 recorded_at 比较（95–111 行）。ACK 写入在 434–495 行采用 INSERT 冲突忽略，1026–1073 行核对既有内容；重复行不成为新的 recorded_at 或来源。uncertainty 的 547–618、1075–1119 行也按内容去重。reconcile 的 668–754 行执行追加后重新加载。

补读的 migration 0007 确认 ACK 唯一键是 effect、provider operation、status、payload，uncertainty 唯一键是 effect、payload、reason；0008 只增加来源列，没有为“新的状态查询观察”增加独立身份。旧 NULL 来源的保守处理不能被本修复放宽。

### 静态影响

同一外部操作的一次合法新 StatusLookup 可以得到与旧 ACK 相同的 operation/status/payload。内容行已存在并不证明此次观察已经记录，更不证明当前隔离状态已按此次观察合法收敛。反方向上，经历中间状态后再次出现相同 reason 的 Unknown，也不能仅靠第一次同内容行的旧时间表达最新观察。当前内存协调器和 durable current view 因此缺少一条统一的“内容幂等、观察追加、状态投影”契约。

这不是要求重发外部 effect，也不是把 AlreadyPresent 改成无条件清除 UNKNOWN。最小设计应为正常查询观察增加独立、有序、可幂等重放的身份和来源；payload 的去重、原历史、raw-dispatch 隔离、fence、最终状态的合法转移规则仍保留。涉及 durable 唯一键或新增观察表时，应走前向迁移并重新核验冷加载；不能更新历史时间来伪装旧证据为新观察。

### 测试证据与缺口

provider_effect_tests.rs 324–364 行明确断言隔离后重复 dispatch ACK 必须走 status lookup，但对新 lookup 的 AlreadyPresent 结果没有继续断言最终 current state 和 observation provenance。367–488 行覆盖的是 Accepted→Completed 等内容发生变化的正常路径。contracts/provider_effect.rs 1930–1960 行的恢复测试改变了 operation id，不能替代同 operation 的新观察。

这些测试在本批没有运行。本批只提出正常生命周期、同观察重放、冷开投影一致性回归，不提供外部攻击复现。evidence façade 注释还明确未注册到 Agentd/AppServer/automation；不能宣称这个静态缺口已经导致云端或真实模型请求故障。

## 4. F32-02：资格分配回溯应保持当前递归层的所有权

qualification.rs 1235–1289 行的递归候选分配使用集合保存已占用 principal 和 key。某次 insert 返回 false，表示当前层没有取得该项；随后的失败清理不应无条件 remove 并撤掉祖先层的状态。1253 与 1267 行之间的插入/撤销责任不对称，属于防御性的分支状态维护错误。

最小方向是把每层成功取得的项显式记录，只撤销本层项；或者在 principal 已占用时立即跳过该候选，在后续失败处仅回滚本次成功插入的 principal/key。递归返回失败必须保持调用前集合全等。现有角色独立性、签名验证、撤销历史、当前 admission 和阈值全部保留。

qualification_tests.rs 184–364 行覆盖常规两角色和单候选情况，不能单独证明多分支回溯的状态所有权。建议仅增加正常候选选择与失败分支集合恢复的单元契约，不构造权限绕过场景，不做攻击性复现。本批也没有分析密码保护强度或修改其算法。

## 5. C32-01：资格追加成功与有界冷读取的契约需明确

append 在 qualification.rs 523–554 行按既有数据、单条引用等进行准入；查询/冷核验使用另一组更窄的 512 行和 256 条前驱遍历边界（610–656、806–830、1015–1048、1171–1233 行），写路径还有 8192 行边界。store.rs 344–352 行显示 qualification verification 参与正常打开流程。

不能把这简单写成“测试漏掉了上限”。qualification_tests.rs 1172–1219、1222–1274 行明确测试先追加超出查询/遍历界限的记录，再要求 query/verify 关闭失败。这是已写入测试的保守读取策略，本批不声称这些现有断言失败，也不通过扩大读边界修复。

产品需要决定：普通追加返回成功，是否同时承诺以后同版本冷开仍可使用该资格集合。若需要该承诺，应在写前计算投影容量和历史责任，设计保留撤销/终止空间的准入；若不承诺，应把这一结果明确反映到 API 与可用性状态。两种方向都不能删除历史或把读取失败变成允许。此项是明确的接口契约决策，单列于四项最小功能修复之外。

## 6. F32-03：qualification-only 恢复错误应不改变状态

supervisor_qualification.rs 429–457 行的 recover 在部分后续 checked_add 失败之前，已经改写 last_receipt 和 authority_epoch。状态 digest 的更新在 532–535 行，校验在 679–681 行，因此失败返回不能保证 state 及其 digest 仍是原来的一致对象。436–439 行构造预期 epoch 的表达式也需要使用一致的可失败边界处理。

修复应先完成所有整数耗尽检查和候选合法性验证，再一次替换状态；任一 Err 都保持原对象全等。当前源码只是 qualification/shadow 模型，production authority 标记为 false。本批不把它提升成生产 supervisor 的已观测故障，也不把整数边界测试写成攻击流程。现有 769–856 行测试没有覆盖该错误原子性契约，本批未运行它们。

## 7. F32-04：paired-process fixture 的失败出口缺显式子进程收尾所有者

paired_process_product.rs 89–205 行的两个场景在成功路径调用 shutdown。PairFleet 在 250–256 行拥有临时目录、registry、代理配置、release 与 Option<Supervisor>，全文没有自身的 Drop 清理。163–176 行的故意 supervisor drop 后 adoption/recover 是场景的一部分，不应被全局 kill-on-Drop 改写；但发生普通早退时，fixture 仍需要保留收尾责任。479–510 行已有有界显式 shutdown，也会在遇到错误时提前返回。

补充上下文确认 Runtime/AgentSlots 持有进程句柄，UnixManagedProcess 持有标准库 Child 或 adopted pid。Child 本身没有“drop 即终止并等待”的语义；官方文档链接见 OFFICIAL_CHILD_REFERENCE.json。HealthProbe 的 Drop 仅管理探测线程，不能替代子进程终态观察。因此从源码可以确认失败路径没有本 fixture 提供的完整收尾保证；不能声称本批已经观测到泄漏、超时的根因或任一远端存活进程。

最小方向是在第一次 spawn 前建立独立的测试资源所有者，在 supervisor adoption 的空窗中也保留责任；所有已获得的子进程逐个请求正常停止、必要时按既有身份合同收尾并观察结束，某一项失败仍处理其他项。只有已证明的终态才可写入证明，未确定状态保持 UNKNOWN。保留原健康、drain、stop 和测试总 deadline，不跳过测试，不增加全局生产析构副作用。

### 已撤回的串行调度疑点

原逐文件笔记在读取 nextest 配置前提出待核问题；补读固定 nextest.toml 后，该疑点已排除：95–96 行已有 hepta_durable_capacity 的 max-threads=1，126–129 行已把 hepta-supervisor 的 paired_process_product binary 映射到该组。118–124 行还包含既有 HOL 容量场景。

因此本批不提出新的 paired-process test-group 修复，也不把 static Mutex 的跨进程局限作为该文件当前的调度缺口。F21 的 agentd 分组修复是其他路径，不能混为当前 paired-process 缺失证据。最终判断以本节和 CONTEXT_RESOLUTIONS_ZH.md 为准，原笔记的“待核”历史保留。

## 8. 与全模态 encoder → forward → NDU → 权重 → 恢复目标的关系

| 本批实际源码 | 可以确认 | 不能据此确认 |
| --- | --- | --- |
| contracts memory/provider/receipt | typed contract、证据字段、公开模块与 feature 条件 | encoder 数值执行、完整训练消费者已接线 |
| evidence provider store/reconcile | SQLite 内容与观察记录、恢复投影入口 | provider 已在 Agentd/AppServer 生产注册，或全局 NDU 已决定请求 |
| EvidenceRecoverySnapshot | 迁移、qualification、Authbus 等证据 frontier | 数值张量 checkpoint、优化器状态或 encoder 权重加载 |
| cognitive_store_perf.rs | 真实 CognitiveStore API 的性能例子源码 | 新运行的性能结果、媒体 encoder；数据是合成文本项 |
| paired_process_product.rs | 真实 UnixProcessDriver、registry、OS 子进程测试代码 | 完整 agentd/matrixd 模型产品；release 是当前测试 binary 的 ignored child fixture |
| paired_child_process | 手写 Health/Drain/Matrix ready 协议 fixture | admitted work、模型推理、训练或媒体解码 |
| writer_handoff_production.rs | 真实 CognitiveStore 与 ProductionDurableWriter 的日志/租约调用 | 通用数据或张量迁移；测试用 AllowVerifier、固定摘要与 fake authority |
| HOL qualification | Fake/QualificationProcess 的队列、超时和隔离模型 | 256 个真实模型 worker 的吞吐或资源验证 |

paired_process_product.rs 276–290 行明确用 current_exe 构造 release；562–777 行实现 fixture 子进程服务。writer_handoff_production.rs 28–38、59–71、181–189 行明确限定 verifier、authority 与 snapshot/migrate/validate 的测试实现。文件名中的 product/production 或注释中的 real pairs 不能覆盖这些实际调用。

本批新读内容加强了控制、恢复和证据层的审计，但没有关闭此前的原始多模态输入实际消费、全局 NDU 与候选采样一致性、数值更新后 checkpoint 加载以及生产预算执行的未证链路。它也没有否定 ROOT 已完成的独立研究实验；研究执行回执与产品集成证据应分别引用。

## 9. 与既有批次的关系

F32-01 是新读 provider/evidence 路径的观察顺序与内容身份问题，不是 F29 Matrix opaque token 或 outbox 公平性补丁的重述。F32-02 是新读回溯函数的集合所有权修复，不调整任何权限规则。F32-03 与 F28 “先检查、后提交”的错误原子性原则相同，但作用于另一 qualification-only 对象，不能计作 F28 已覆盖源码。F32-04 与 F21/F26/F30 的资源所有者原则相关，但 PairFleet 是新路径，而且有必须保留的 supervisor-drop adoption 语义；已有修复不能自动覆盖它。

所有建议均另存 FUNCTIONAL_REPAIR_DESIGN_ZH.md，当前没有生产 postimage、patch 应用或项目 gate 回执。后续如获派修复，应遵守实际 AGENTS 的 just test / just fmt 等规则，由 ROOT 调度原门；本批不自行用 cargo test 代替，也不继承其他分支的成功状态。

## 10. 后续范围与未完成量

元数据候选并集后，固定仓库 12,636 个 blob 中尚有 11,043 路径未获本次累计全文信用；正式接受数仍应等 ROOT 接收本批。剩余不是可由文件名、目录扫描、Git 取回或测试数替代的工作量。

NEXT_SCOPE_PLAN.json 固定下一批 50 个不同未读路径、762,263 字节：14 个 wire 源/普通测试、16 个 operator target-host/runtime/receipt 消费者、20 个 audio/image/realtime/model metadata 与 protocol 文件。选择用于追踪实际输入传递与模型调用边界，不预先赋予任何语义信用，也不读取凭据或开展密码分析。

本包只交付静态全文审阅与字节/集合验证。科学结果、云资源可用性、原 UNKNOWN 作业和所有正式生产测试终态仍由各自原回执说明。
