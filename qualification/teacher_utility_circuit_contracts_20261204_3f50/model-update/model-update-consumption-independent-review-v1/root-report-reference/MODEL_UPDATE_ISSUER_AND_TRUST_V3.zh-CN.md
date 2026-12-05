# ModelUpdate：真实消费链、签发边界与生产信任接线

## 结论

当前 Q3 源码有可审查的训练许可消费链：训练器检查外部 owner 的精确 lease，训练 journal 在 admission 与 fit 启动前分别检查当前来源和模型权限，实际数值拟合与结果落盘另有边界。它没有把 AuthBus 的 Allow、teacher 的 FinalUse、文件摘要或训练完成记录直接升级为 ModelUpdate。

仍没有在本次已核实的生产调用链里完成“运营方当前政策 → 独立签发 owner → 真实训练器安装 → 当前 Memory Replay → 一次 fit → 当前采用”的整段装配。不能把测试中的 `AuthorityLeaseRegistry::put_lease` 当生产签发服务，也不能因有一个名为 authority-signer 的程序就认为它能签发训练许可。

另一个确定的源码接线差距是：`UnixFinalUseAuthorizer::from_config` 实际使用 `FinalUseAuthority::open_state_dir`。后者明确是兼容构造器，使用进程系统时钟且没有外部反回滚 frontier。强构造器确实存在，但这条现有 Worker 配置入口没有传入它们要求的 protected clock/frontier。这里证明的是该入口缺失这项生产信任组合，不是已经复现了攻击，也不是断言整个仓库或某个未检查部署不存在其它正确实现。

这是一份源码与语义审计，没有读取签名私钥、签发/撤销许可、改写 authority registry、调用 teacher、执行模型训练或启动项目测试。

## 1. 证据范围和失败记录

本次基准是 Q3 的 10,337 项原生源码输入映射，逻辑摘要为 `6d8ff1fb6bcc2399fc290a8a98d0620e881df517fccf429c658866d9b174adba`，压缩映射 SHA256 为 `4d6929c1ad09b9219c59614137c9114909d54567a5696c99513bda7d59b47ffb`。它不是整个 Git 仓库所有文档、所有分支或外部部署配置的集合，也不能由元数据匹配推导整仓语义已审完。

`SOURCE_READ_SCOPE.json` 记录 25 个实际正文、原路径、完整 SHA256/Git blob 和逐项阅读范围。全文阅读、生产部分阅读、仅调用位置/模块门检查明确区分。旧版本取回的正文只有在与当前 Q3 映射逐字身份相同时才用于当前结论。Worker 训练器的完整独立消费审计另行记录，不能把其结果伪写为 root 新读了全部正文。

调用定位保留以下真实状态：

| 操作 | 实际结果 | 能支持什么 |
|---|---|---|
| 文件服务初次有界搜索 | 到达时间限制，只读到部分文件 | 只作定位，不能作不存在证明 |
| 第一版只读正文定位程序 | 25 秒预算用尽，退出 1，无完整结果 | 保留失败，不从空 stdout 推导无调用 |
| 第二版正文定位程序 | 全部 6,580 个选定 Rust 文件、92,145,091 字节已逐项匹配并完成字面搜索；在最后一遍目录扫描时到达 55 秒限制，整体退出 1 | 可以使用已完整输出的具体匹配；整个作业仍为 FAILED |
| 独立的只读目录收尾 | 退出 0，核对 6,580 条路径及 mode/size/nlink；4.394 秒墙钟、1.619 秒进程 CPU | 补上后续目录观察；不重新读取正文、不改变前次失败、不声称两个作业是原子快照 |

第二版定位的三个字面量是 `AuthorityLeaseRegistry`、`.put_lease(`、`open_state_dir_with_trust`。63 条结果中，8 条为定义或文档，54 条落在已核对的 `cfg(test)` 模块路径；剩下一条来自 `final_use_nonce_tests.rs`，本次没有完成它的模块可达性证明，保持单独未分类。该文件名不是资格证明。

搜索也不覆盖任意空白分隔的调用、别名展开、宏语义、动态链接或外部服务。特别是它没有完整解析所有其它强构造器。不能把这个字面定位结论写成“全仓绝对没有 issuer”。完整原输出、失败状态和后续观察见 `CALLER_SCAN_REVIEW.json` 及它引用的原始记录。

## 2. 六种边界不能互相替代

| 边界 | 当前实际证明/约束 | 不能据此声称 |
|---|---|---|
| AuthBus 签名、replay 与政策判断 | issuer/subject/scope/payload/time/revision 等当前条件；policy result 和 verification receipt 保持 `AuthorityPosture::DENY_ALL` | Allow 本身签发 ModelUpdate 或最终副作用权限 |
| FinalUse | 独立 issuer 对精确请求签名，本地验签、当前撤销检查、nonce 消费和 effect/dispatch 边界 | 可以回放训练数据、写模型或采用候选 |
| Memory Replay | 真实 store/consumer/purpose 的当前数据使用条件；原私有 Replay 在读取时再检查 | teacher 使用权、模型更新权或永久数据许可 |
| ModelUpdate lease | 受信行政 owner 发布的精确 lease，由只读 verifier 检查 owner、epoch、revision、绑定、时钟及撤销 | 测试 fixture 等于生产 owner，或 grant 等于实际发生了一次 fit |
| 训练 journal / completion | 一次请求的 admission、执行、完成或 Unknown 历史以及精确候选身份 | 跨多个 owner 的瞬时原子授权、当前采用权、质量改进证明 |
| 候选采用与 useful-work 奖励 | 需要另行检查当前模型/来源政策、候选质量与对应结算规则 | 有一份训练 receipt 就证明全网模型改进或应支付训练收益 |

这组区分使实现可以逐步接线，而不会让普通用户输入、旧历史票据或可编辑 JSON 自行变成权力。

## 3. 训练器实际检查的 ModelUpdate 是什么

当前 `native_cell_training_dual.rs::lease_domains` 是封闭分派：

| fit profile | scope domain | operation_class |
|---|---|---|
| 原 action-only ridge | `hepta.native.finite-cell.model-update-scope.v1` | `cell.action-only.fit.v1` |
| action-only dual | `hepta.native.finite-cell.dual-model-update-scope.v1` | `cell.action-only.dual-fit.v1` |

两者都将 destination 绑定到 `hepta-neuron.cell-head-training`，但它们不是可互换的同一权限域。`required_binding` 还把 training owner、agent/cell/run、principal digest、workspace、实际 parent artifact、finite profile、数值训练 binding，以及既有 numerical-input recipe 纳入 scope。payload 绑定 `preview.use_digest()`。一个 profile 名称或 preview 仍只是待批准提议。

`read_model` 的当前路径是：

1. 要求 preview 的 update owner 与 verifier owner 相同，检查 payload、operation、destination 和 numerical recipe。
2. 读取 verifier 的当前 frontier。
3. 按 preview 中的授权 ID 读取当前 lease；store revision、authority epoch 和完整 binding 必须与本次预期相同。
4. 用精确 lease ID/revision/binding 调用 `verify_use`。
5. 通过 `with_verified_use(token, expected, || ())` 再检查实际时钟和撤销状态。
6. 再读 frontier，要求前后相等；将当前 owner/lease 的实际内容纳入 authorization readback。

这条路径返回的是一次当前读取的证据。实际时钟每次都检查，但不放进稳定 equality 字段，否则同一合法 lease 在两个不同毫秒读取会被误判成不同权限。源代码明确释放 owner mutex 后才返回空 consumer，不把该锁保持到 Memory await、磁盘 journal 提交或数值拟合结束。

训练 journal 的设计另有 admission 与启动前复查。因此应当评估它是否遵守自己声明的 start-admission 语义，而不能凭空给它添加“多个 owner 必须全程同时锁住”的合同，再把没有那把锁当新增漏洞。后续撤回仍应阻止新的使用/采用；已开始计算的历史事实不会被一个后来撤销事件自动抹除。

## 4. 谁拥有签发权

`AuthorityLeaseRegistry` 是不可廉价 Clone 的行政对象。`AuthorityLeaseVerifier` 是可 Clone 的只读/验证句柄，不能 create、replace、revoke、prune 或 advance lease。`LeaseVerifiedUseToken` 非 Clone、非序列化，绑定实际 owner；一个外部 JSON 中看起来相同的 lease 不等于该 token。

`put_lease` 的 CAS、revision、epoch、撤销/retirement 和持久化约束保护行政状态的一致性。其授权前提是调用方已经持有受信行政 owner。它本身不应被误读成“验证了用户是否有权要求此次训练”的政策服务。把 fixture 里的行政 registry 安装到一个公开 agent 请求处理器，并让请求者随意提供 lease 内容，会把这个前提直接暴露出去；本报告没有这样接线。

实际 Fleet 生产入口 `FleetAuthorityPort` 也只接收 `AuthorityLeaseVerifier`：它从 allocation 请求计算预期绑定、验证当前 lease，在原 dispatch boundary 中调用 ledger。该文件里的 registry 创建和 `put_lease` 位于 `cfg(all(test, unix))` 模块。Fleet 能消费 lease，不证明它在生产中替训练签发 lease。

`hepta-authority-signer` 的实际 CLI 要求显式 `--sign` 和外部 key-file 或 key-fd，拒绝默认签发；本次只读其源码，没有执行它，也没有打开任何 key source。它的 tagged request 与 `signed_authority.rs` 所示协议针对 H7 envelope / H7-H89 production transition。生产 grant 绑定 source/target release、supervisor generation/epoch、H7 envelope/artifact 等字段。这个域与 Cell ModelUpdate lease、`runtime.codex.turn_start` FinalUse 都不同。

所以“仓库里有 signer”只能说明存在某些签名协议的实现，不能替代本次训练 owner 的政策、私钥托管、身份验证、撤销分发和安装证据。

## 5. FinalUse 的已有保证与明确未接好的部分

`FinalUseAuthority` 校验独立 issuer 的签名和精确 operation binding；claim 持久烧掉 nonce。持久日志不确定、取消或丢 ACK 不能退还一个可再次派发的 nonce。外部信任构造器会先推进外部 CAS frontier，再持久化本地变化；在任一步不确定时保持拒绝后续使用的状态。active dispatch guard 与更新撤销的边界也与普通只读 admission 不同。

持久 store 使用受保护目录句柄、相对私有文件、单链接/owner/权限检查，nonce journal 按固定宽度追加。检测初始化后的 state 丢失不能悄悄重建一个空 replay registry。以上是局部状态和正常恢复的明确约束。

但 `open_state_dir` 的文档和实际构造同时说明：它使用 `SystemAuthorityClock`，且 `frontier_store: None`。它不提供独立于这份本地可恢复状态的回滚见证。`open_state_dir_with_trust` 要求外部 protected clock 与 `AuthorityFrontierStore<FinalUseFrontier>`；`open_state_dir_with_issuer_keys` 还支持有界、epoch 窗口约束的 issuer key ring，并明确要求部署验证具体信任实现。

当前 `UnixFinalUseAuthorizer::from_config` 选择的仍是前者。`FinalUseRevocationFeedVerifier::open_authority_from_feed` 也用这个兼容构造器；签过名的 fresh revocation feed 可以帮助约束撤销头，但不能自动补出 protected time 和独立 frontier。

Worker 的可选 Linux issuer process pin 则检查另一类事实：实际 peer UID、issuer executable、cgroup、boot identity 以及连接后的复查。它不等于 protected clock，不等于外部单调 frontier，也不会因为 executable digest 固定就证明被签发训练的经济效用。

因此生产验收应把以下两种陈述分开：

- 当前连接到了预期 issuer，并验过它为当前 payload 签的 grant。
- 本地 authority 状态在重启、整份私有状态恢复/回滚、时钟异常和外部 frontier 不可用时，仍满足声明的 fail-closed 恢复合同。

后一个合同在已有强构造器中有接口和检查，但这条 CLI 配置路径尚未提供具体的生产信任组合。没有对实际部署做破坏性回滚测试，本报告也不据此声称发生过权限绕过。

## 6. 一个可评审的生产闭合顺序

接下来应沿真实边界补齐，而不创建只返回“已授权”的适配器。

### 6.1 先确定真实 source producer 与 Memory 生命周期

本地控制的状态必须来自原实际 L1 handle/observation 或单独定义的受信 initial-task 状态。teacher 标签必须来自真实 FinalUse 路径后的私有 final producer。Wire 上的 action JSON、exit code、state digest 和 Agentd 当前 cut 都不足以单独构造原 `NativeObservedTurnV1`。

本次已定位的生产装配尚未确认真实 CognitiveStore/Access、training journal、独立 witness 与 ModelUpdate verifier 的完整安装链。这里记录的是尚缺装配证据，不能据本轮 25 个正文的限定阅读范围宣称已经证明所有 CLI/bootstrap 都没有这条路径。已冻结的 L2 分片设计另外列明了 Agentd Memory owner 与 Worker 私有观察跨进程的接线问题；应沿实际 typed producer / owner bridge 完成验证，避免倒置生产 crate 依赖形成 Worker↔Agentd 环，也不能用冷 JSON 冒充已有 live Replay。

### 6.2 再接当前政策到独立行政 owner

一个外部 owner 应从当前身份、scope、quota、数据政策与精确 preview 产生授权决定，然后由它持有的 registry / 签发域执行有界变更。learner 只拿 verifier。具体协议须保留现有 scope/use digest、fit profile、parent/generation 和明确的到期/撤销语义；没有审批条件的 demo issuer 只能留在测试。

新授权接口应有自己的域名和 schema，不能把 H7 release grant、FinalUse turn-start grant 或 AuthBus policy receipt 复用为训练票据。当前 exact operation domain 已存在，优先复用这个被消费端检查的精确含义。

### 6.3 完成真实 host trust/bootstrap

实际 authorizer/registry 安装必须提供受保护的时间与独立恢复 frontier，并验证 owner ID、现存 durable head、外部锚点和具体失败行为。既有系统状态应有明确迁移或拒绝路径，不能静默换 key-ring 或在不一致时创建空 registry。

没有给出实际部署的 protected time/frontier 服务、当前 owner 配置或私钥托管安排时，可以完成源码、隔离测试和可审配置格式，不能宣布部署信任已经闭合。这里的限制是缺少真实外部对象，不是要求普通读代码或继续推导反复等待用户许可。

### 6.4 最后让一次真实 fit 与当前采用成为可对账事件

在真实 current Replay 和 exact ModelUpdate 下，沿现有 journal/permit 启动一次有限 fit；取消 waiter 不产生第二次 fit。Unknown 保留查询与恢复路径。每个 input、teacher call、拒绝/失败、源读取、solver、certificate、retention、落盘和采用的成本分别计量。

候选产出后仍在独立采用门检查当前 parent、来源政策和实际回归/效用规则。来源撤回不能被宣传成已从权重中可证明删除了所有影响；需另定删除/回滚/重新训练策略。链上记录或奖励也应绑定这一事实层级，不能用一次数学拟合的成功代替独立 held-out useful-work 检验。

## 7. 当前关闭与未关闭的项目

| 项目 | 本报告状态 | 具体理由 |
|---|---|---|
| AuthBus / H7 / FinalUse / Replay / ModelUpdate 的协议区分 | 源码论证完成 | 真实类型、域和消费字段已区分；无自动权限升级 |
| 当前 finite training 的 lease 消费绑定 | 静态核心已核；完整独立消费审另附 | owner、operation、destination、scope/payload、当前读取和 frontier 一致性可见 |
| “搜索不到所以整个系统没有 issuer” | 拒绝此结论 | 搜索是有界字面定位，含失败、单独目录收尾及未分类模块 |
| 独立生产 ModelUpdate issuer 与 learner 装配 | OPEN | 不能从 fixture、registry API 或 H7 signer 推导实际部署存在 |
| shown Worker CLI 的 protected time / external frontier | OPEN，缺口已定位 | 当前入口调用明确的兼容构造器 |
| 真实 local-state / teacher / Memory / Replay 的跨进程桥 | OPEN，L2 已有分片设计 | 需要原私有 producer 与实际 owner 生命周期，不能传 DTO 代替 |
| 一次实际在线训练后的自主采用与 useful-work 支付 | OPEN | 仍需当前采用、独立质量和结算证据；本报告没有执行这些步骤 |

这份结果把缺口缩小到具体构造器、owner 对象和真实调用边界。它既不把诚实的 Unknown 变成成功，也不把库中已经存在的 verifier、journal 与强构造器说成完全没有实现。
