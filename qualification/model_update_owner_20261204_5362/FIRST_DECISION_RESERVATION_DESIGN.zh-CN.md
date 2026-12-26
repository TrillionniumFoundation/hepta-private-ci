# 首次合格决策的输入预约：原账本、实际 worker 与签名边界

日期：2026-12-04。作者角色：独立源码审阅与协议设计；没有修改被审生产源码，没有启动 Cargo/native gate、模型、GPU 或自动化任务。

## 1. 本文给出的可实施结论

现有代码可以支撑一个较窄、可验证的新协议：**在原 Learning writer 内永久预约同一 episode/run_id 的输入，只有首次写入并获得原 witness 确认的当次调用取得一次性 live permit；该 permit 随真实 canonical worker 消耗；随后新的 Decision 事件显式绑定预约及实际执行结果。**

这需要新增有独立格式的事件与签名域、实际 worker 的私有数据流和外部 Generator 的第二阶段签名接口。仅增加 `is_absent()`、时间戳、一个额外摘要或对旧 Decision 补签，不能建立这个因果关系。

建议第一版只接收**该调用刚刚在原 RunStart journal 新发表的 run**，用私有 `FreshRunStart` 标记阻止已有 run 在启用新能力后补入。重试、重启和提交不确定时可以查询历史；不能从查询结果重新铸造执行 permit。这个边界牺牲部分故障后的自动恢复可用性，但不用假装已经证明旧软件历史中的首次物理计算。若要让“新发表后崩溃、但尚未预约”的 run 自动继续，需要更完整的原 owner 激活 cut 和强制启动协议，见第 9 节。

当前输入观察只包含完整 `CalibratedDecisionRequestV1` 和 canonical run context。第一版的声明应限定为**这份 structured policy input 在该次合格 canonical worker 启动之前已经持久化并预约**。它不自动证明全部七个 owner 的所有输入均已保存，不证明外部老师之前没有见过答案，也不发出 Memory/ModelUpdate/FinalUse 许可。

## 2. 固定审查依据

源树：`/tmp/hepta-source-binding-5362`。

- 固定 base commit：`d2b83c515900ec7f7b67701344ea7ef72f12cb6f`。
- base tree：`2511499ba2abab869ee9ed9f0f6fab753ebab407`。
- 九文件输入观察候选 manifest SHA-256：`1cb1847853f9d60a69e6397783283ca3c0517bc63c67636e401cab42616ed97d`。
- 本次 27 个读到的源码文件、内容 SHA-256、长度和相对 base 状态：同目录 `FIRST_DECISION_RESERVATION_SOURCE_MANIFEST.json`，SHA-256 `d4619d9e09b9388fcc0f69c2271b734bfca102cade324a04fb40f61a06f43dfd`。

表内位置都是该固定 base 或上述未格式化输入观察候选的本地位置；后续合并/格式化会改变行号。文内所有新类型、域名、函数名都是**建议接口**，不是声称仓库已经实现。

| 已存在的能力 | 精确源码依据 | 可复用部分与限制 |
|---|---|---|
| 原 writer 的互斥所有权 | `hepta-agentd/src/intuition_policy.rs:83–117` | `IntuitionPolicyLearningSink::with_writer` 不允许借用逃出同步闭包；`with_current_writer` 在取得锁后读时钟。不能把远程签名等待或整个七 owner 计算塞入此锁。 |
| 原 owner 实例绑定 | `intuition_policy.rs:310–324` | `require_learning_sink` 使用 `Arc::ptr_eq`，能拒绝看似同 scope 的第二个 writer。不能用同名文件/同摘要替代原实例与其持久化路由。 |
| 历史 episode 唯一性 | `hepta-learning-ledger/src/ledger.rs:69–88, 358–388, 450–488, 783–882` | `decisions` 按 episode 建 replay 索引；V1/V2 Decision 都拒绝已经存在的 episode。Revocation/Unlearning 只增加 `revoked`，不会删除历史 `decisions`。因此无需每次复制/扫描全部历史。 |
| 真实 run 对应 episode | `hepta-agentd/src/state.rs:675–714` | 完成可信 provider 校验后，`episode_id = request.run_id.clone()`。它比可变 `decision_id` 或进程 spawn generation 更适合作为永久去重边界。 |
| 原独立 witness | `hepta-learning-ledger/src/production.rs:659–713` | 原 `commit` 检查 ledger/witness，只容许一条精确滞后重放；ledger 落盘后 witness 失败返回 `IndeterminateAfterLedgerCommit`。需要在新路径区分首次 Appended 与历史重放。 |
| 冷历史查询 | `hepta-learning-ledger/src/historical_append.rs:32–110, 155–221` | 现有查询绑定原 request、evidence、predecessor、event 和 witness；不续签、不前进 witness、不授权重试。可按同样语义新增预约/V3 查询。 |
| 实际计算入口 | `hepta-agentd/src/intelligence_product_runner.rs:39–59, 92–173` | `spawn_owner_work` 的 slot 随 blocking worker 持有。真正调用是闭包内 `prepare_intelligence_run(request, &mut ports, &mut oracle)`；超时 abort 无法取消已开始的 blocking 计算。 |
| 原 Generator 验签 | `hepta-learning-ledger/src/production.rs:325–371, 749–770`，`signed_evidence.rs:23–96` | 现有 role、root 激活的 verifier、独立签名 payload 机制可复用。当前 V2 payload 没有输入预约引用。 |
| 信任轮换 | `hepta-learning-ledger/src/trust_distribution.rs:60–173` | root 认证分发、scope、generation、authority epoch 的单调约束可复用。它不是“新输入预约协议已在所有 worker 上启用”的证据。 |
| 原 RunStart 出处 | `hepta-agentd/src/objective_runtime.rs:237–304, 335–394` | 在原 journal 锁内得到真实 `published.publication`；离开锁并重验 AuthBus 后进入 canonical 路径。适合在首次 Appended 的分支铸造不可重建的私有 live 标记。 |

这里必须区分两个持久化 owner：当前编入 `lib.rs:43` 的是 `objective_runtime.rs`，它使用独立 `DurableRunStartJournal`；Intuition 的 Decision 在 `IntuitionPolicyLearningSink` 的 `LedgerWriter`。目录内旧 `objective_ingress.rs` 没有被 `lib.rs` 编入，其旧 `LedgerEvent::RunStart`/witness 代码不能当作当前能力。

## 3. 因果证据应当准确声明什么

对原 writer 的一个 episode $e$，目标顺序是：

$$
\operatorname{InputAck}(e)
\prec\operatorname{ReservationAck}(e)
\prec\operatorname{ConsumeLivePermit}(e)
\prec\operatorname{EnterActualPrepare}(e)
\prec\operatorname{ActualResult}(e)
\prec\operatorname{DecisionV3Ack}(e).
$$

其中 `InputAck` 来自原输入观察文件及其独立 witness；`ReservationAck` 和 `DecisionV3Ack` 来自**同一个原 Learning writer 和原 witness**；中间的两条执行边来自私有且不可复制的数据流，不来自调用者填写的时间戳。

最小保证分为两层，不能混用：

1. **账本顺序**：被接受的 V3 Decision 引用已经存在于原事件链中的精确预约，且该 episode 之前没有历史 Decision。撤销不抹除这个历史。
2. **合格执行连续性**：可信 Agentd 路径只有消耗当次新预约的 permit 才能进入 worker，并由该 worker 产出的私有 completion 才能调用 V3 提交。

第一层单独不证明第二层。对账本签一个“我执行过”字段不能代替实际私有控制流；反过来，只有进程内控制流但不把预约写入原事件链，也无法在崩溃后排除重复或事后补签。

## 4. 永久身份与输入承诺

### 4.1 以原 writer 的 episode/run_id 为已用索引

新增 `reservations_by_episode: BTreeMap<StableId, ReservationIndex>`，与现有 `decisions` 一样由全历史回放构造，**不因撤销或失败而删除**。

主去重键不得包含进程 `spawn_generation`、新 `decision_id`、新签名 key、profile、预算或随机 attempt ID。否则同一个原 run 的 UNKNOWN 可以通过更换这些字段变成“新尝试”。这些值可以也应该进入首次不可变绑定，但不能成为绕过 episode 已用状态的命名空间。

在 Agentd 真实入口已经有 `episode = run_id`。`intuition_policy_record_id_v1` 当前还包含 Agent、spawn、decision_id、policy 和 sequence；新预约不能仅依赖这个记录 ID 的唯一性。RunStart 的 supervisor generation 与 daemon spawn 是不同概念，`intelligence_product_runner.rs:90–105` 已明确说明。

同一个真实 owner 若换一个空 ledger 文件，就能绕过任何单文件索引。因此原 owner 的文件路由、不可回退 witness、scope 与生命周期仍由实际 host authority 决定，不能由请求方任意选择。`Arc::ptr_eq` 只防止本次进程内误接第二个 sink，不能独自证明跨进程的 owner 连续性。

### 4.2 第一版输入预约应包含的内容

建议新 `ProductionInputReservationV1` 至少固定以下字段；所有长度、枚举和摘要非零约束在签名之前和冷 decode 时都重验：

| 字段组 | 内容 |
|---|---|
| 原事件身份 | 固定域派生的 reservation record ID；episode/run_id；原 ledger binding；预计 predecessor chain digest |
| 原 RunStart | 原 owner；publication sequence、record digest、chain digest；objective semantic digest；原 AuthBus/RunStart authentication 的承诺 |
| 原输入材料 | 输入 profile；实际 capture owner scope；capture anchor；完整 request 与 run context 的各自长度及内容摘要；绑定上述全部字段的总摘要 |
| 冻结运行上下文 | canonical snapshot、policy/profile、authority epoch、lifecycle generation/fence、完整 run budget 的承诺 |
| 已认证产生者 | 由原 writer 的 verifier 得出的 Generator principal、controller、credential chain、key、scope、authority epoch、trust distribution/generation；签名 evidence 的原认证摘要 |

建议 payload 域为 `hepta.learning-ledger.production-input-reservation.v1`。不得把这些内容仅塞进旧 `support_digest` 并继续走 V2 验签。

预约应当只有输入与边界字段，不含 selected candidate、结果分数、老师给出的后验终态或“训练成功”布尔值。若某些已经在请求中的分数本来就是 structured policy input 的组成部分，应如实承诺它们；这不等于证明外部老师未提前计算这些分数。

### 4.3 不重复保存大块原始输入

原 `durable_codec.rs:26` 的 `MAX_EVENT` 是 64 KiB；当前输入观察允许单记录至多 128 KiB，request 自身至多 64 KiB。新预约事件应保存有界的摘要、长度和原 anchor，原始字节继续由原输入 owner 保存。顺序必须是：

1. 输入 owner 编码真实借用的 request/run context，写原文件并获得独立 witness 确认。
2. 原 Learning writer 接受对这些精确字节和锚点的预约。
3. 仅在两者都成功后考虑 worker permit。

两个文件之间没有现成分布式事务。崩溃在第 1、2 步之间只留下输入观察；不能据此补发执行许可。崩溃在第 2、3 步之间留下已用 episode 和未知的执行延续；也不能从冷读推断“尚未计算，因此可重跑”。

## 5. 最小新事件与原 core 的校验

建议增加两个新事件，暂用未占用 tag 10 和 11；旧 tag 0..9 的字节编码保持不变：

- `AuthenticatedInputReservationV1`。
- `AuthenticatedDecisionV3`，包含现有完整 Decision 内容以及显式 `reservation_binding`。

V3 的新签名域建议为 `hepta.learning-ledger.production-decision.v3`。此处的 V3 指 Learning ledger 事件版本，不是现有 Agentd `prepare_v3`/Intuition 算法的版本，命名和文档应避免混淆。

`reservation_binding` 至少包含预约 record ID、event digest、sequence、chain digest、输入总摘要、实际 canonical result/trace 承诺与真实 prepared-policy 承诺。后续 Decision 的签名必须覆盖这些字段及全部现有 Decision 字段。不能根据旧 V2 `support_digest` 猜出绑定关系。

### 5.1 同一 writer/core 中必须成立的规则

在原 writer 锁内、原时钟与当前 verifier 下完成以下检查和原持久化提交：

1. 新预约：不存在该 episode 的任何历史 Decision，也不存在任何历史预约；Generator、scope、trust、expiry、输入 profile、全部绑定合法；签名覆盖精确 predecessor。
2. 精确重放：可以返回原历史事实，但不得重新产生 live permit。
3. 同 episode 的任意字段变化：拒绝；变更 record ID、spawn、预算、profile 或证书不产生第二次预约。
4. 旧 V1/V2 Decision：若此 episode 已预约，拒绝不带绑定的提交。否则一个旧 worker 仍可能在预约后落下无绑定 Decision。
5. V3 Decision：原预约存在且历史顺序在前；输入、run、objective、policy、Generator 和 scope 精确相符；预约当前未被撤销；该 episode 无任何历史 Decision；实际 private completion 来自该预约的 worker。
6. 原 witness 落后或提交不确定：沿用原 writer 的失败语义，不能切新文件、换 key、换 record ID 来“恢复”。

原 `LedgerWriter::commit` 在 witness 滞后一条时允许**精确原事件**对齐；这不意味着可借其 `IdempotentReplay` 路径重新赋予执行权。新预约 API 必须把 `Appended + witness acknowledged + 当前 live 调用` 与所有历史路径分开。

### 5.2 撤销需要传递到依赖事实

当前 `ledger.rs:883–942` 中 outcome、credit、delivery 的活动性主要检查 Decision 自身是否在 `revoked` 中。若新增预约依赖，不能只给 V3 分支写一句 `true`：预约被撤销后，V3 Decision 及其依赖的 outcome/credit/delivery 应在相同 active predicate 下失活，历史去重索引仍保留。

建议为 `DecisionIndex` 增加可选 reservation record identity，或提供统一的 `decision_is_active` 私有 helper，并让 `decision_for_episode`、`record_is_active`、authenticated lookup、生产 append/freeze 共同使用。不要只修投影视图，却让 `append_outcome` 或 `append_credit_batch` 仍通过旧的直接 `revoked` 检查。

新的 reservation 不是已完成 Decision，不得独自进入训练 dataset、观察结果或 credit 的合格 episode 集。无改变、显式 abstain、slow-path 和 worker 失败都不能伪装为 selected Decision；第一版可以保留其 episode 为已用，只报告历史预约及当次已知结果。完整失败尝试结算需要独立语义，不能把预约次数当有用工作量。

## 6. 私有 live permit 必须落在实际 worker 上

以下是接口约束草案，不是已经编译的 Rust：

```rust
// Opaque, owned, !Clone by omission, no Serialize/Deserialize or public constructor.
pub struct FreshInputReservationV1 { /* original owner + exact acknowledged receipt */ }

// Agentd-private. Only the fresh authenticated RunStart + fresh reservation path mints it.
struct CanonicalInputPermitV1 { /* original Arc owner, input binding, one fresh token */ }

// Agentd-private. Only actual prepare completion can construct it.
struct ReservedCanonicalCompletionV1 { /* consumed reservation, actual outcome, binding */ }

// The real bounded worker closure owns both its scheduler slot and the permit.
let worker = spawn_owner_work(move || {
    permit.run_actual_prepare(|| {
        prepare_intelligence_run(request, &mut ports, &mut oracle)
    })
});
```

关键要求如下。

- 原 writer 仅在首次 `Appended` 且 witness 确认成功的返回路径构造 fresh token。普通 `AppendReceipt` 本身可 clone，不能把它当 live token，也不能提供 `from_receipt`/`from_anchor` 的公开构造器。
- `readback`、`historical_reservation_receipt`、exact retry、冷 decode 都只能构造可观察数据。它们不能调用 fresh 构造函数。
- permit 消耗函数只在实际 worker 中调用，并包住真正 `prepare_intelligence_run`。先对空闭包消费再在外部计算，会重新断开证据边。
- 真实输入和 permit 同时 move 进 worker。不要允许取得许可后替换 request、budget、候选顺序、scope 或 owner。
- 进入时重验原 owner/当前 generation/trust/预约活动性。进入后的异步撤销不代表 CPU 能被瞬间停止；最终提交还必须再次验当前状态。协议应明确授权检查的线性化点，不能声称“检查后每条 CPU 指令都原子地受锁保护”。
- 执行 permit 和 `OwnedSemaphorePermit` 是不同资源。前者约束同一 episode 的一次合格计算，后者约束并发数。两者都应由 worker 持有；caller 超时不能释放一个仍在运行的 blocking worker 的 slot。
- `timeout`、panic、取消或跨进程恢复之后，无法取得原 live completion 的情况保持 UNKNOWN/不可续算。不得因原结果通道丢失而再次发出 permit。
- `PreparedAgentdIntuitionDecisionV3` 当前可 clone。新协议必须把它放进不可复制的私有 completion 流程；只给一个可复制 prepared object 加 reservation 摘要，不会自动变成一次性执行能力。

原 runner 的公共 `prepare`、`prepare_for_composition` 和 qualification 路径可以继续有自己的明确用途，但不能产出这个新协议的 completion。进入强 profile 的生产入口不得绕回旧路径。

## 7. Generator 签名：现有 verifier 可复用，现有预签名不可复用

当前 `AgentdIntelligenceInvocationProviderV1::build` 返回 `AgentdIntuitionProductInvocationV1`，其中已经带 `expected_ledger_head` 和可选 `decision_evidence`（`intelligence_ingress.rs:24–36`）。`intuition_policy_serving.rs:121–161` 在真实 canonical 计算之后才准备策略、比较 parity、提交这个预先提供的签名。

新 V3 Decision 引用尚未产生的 reservation chain anchor、真实 result 和 prepared-policy digest，因而不能复用旧 V2 的预签名。必须增加可信 host 的两阶段签名 seam：

1. 对只含输入的 reservation challenge 签名。
2. 在真实 worker 完成、parity 检查通过之后，对包含原 reservation 的 V3 Decision payload 签名。

可参考现有 `AgentdFinalUseGrantProvider` 的设计原则：host 提供精确 payload 的外部签名，不把私钥交给 Agentd。它的现有 FinalUse 签名能力本身不是 Generator 签名能力，不能互相代替。

目前审到的生产代码只持 `VerifyingKey`/activated verifier；`SigningKey` 出现在测试夹具，不能把夹具 key 安装为生产发行者。新 provider 没有显式安装，或当前 root 分发不授权该 Generator/新协议 scope 时，必须拒绝。现有 role 名称可以复用签名认证机制，但 role 标签不自动授予新操作权限。

签名前可在 writer 内生成只读 challenge，然后释放锁请求签名；返回后重新在原 writer 内校验完整 payload、当前 clock/trust 与 predecessor CAS，再提交。若别的合法事件推进了 head，签名不能被默默改绑。只有能够证明确实未写入的拒绝才可按相同 episode/input 重新准备；任何提交不确定都走原历史观察，不自动续签。

最终 Decision 写入与预约之间可以有其他合法事件。V3 必须引用精确 reservation record/event/chain，不能假设 reservation 一直是最新 head。最终提交的 expected head 仍独立执行原 CAS；旧 head 冲突不能通过丢弃预约引用来“修复”。

## 8. 崩溃状态与可证明性质

### 8.1 状态表

| 持久化状态 | 进程内状态 | 允许动作 | 禁止动作 |
|---|---|---|---|
| 无预约、无 Decision | fresh RunStart 标记仍在当次调用 | 有界预检、输入 ACK、签名、首次预约 | 用调用者 self-claimed 标记跳过原 publication |
| 只有输入 ACK | 无 fresh 标记或调用已丢失 | 读取该输入观察 | 视观察为 permit；对已有旧 Decision 补因果签名 |
| 预约已落盘、witness 未确认 | 无已确认的 live token | 在原 owner 查询/恢复原事实 | 改 key、改 episode 派生字段或另建文件重试同工作 |
| 预约已确认 | 同一调用持有唯一 fresh token | 一次真实 worker 入口 | 从 cloneable receipt 再铸 token |
| 预约已确认 | token 已消耗，worker 在运行/超时 | 由原 worker 完成或保持 UNKNOWN | 因 request future 取消而释放实际 worker slot、再次启动 |
| 预约已确认 | 原 live completion 存在 | 当前校验、外部签 V3、原 writer 提交 | 使用另一 worker 的结果或改变输入 |
| V3 Decision 已写、ACK 不确定 | 原 completion 不能继续解释为新尝试 | 原签名/事件的历史观察与既有专用恢复边界 | 重算、续签替代记录、发出第二次执行许可 |
| 原预约或 Decision 已撤销 | 任意 | 历史查询；当前活动证据拒绝 | 删除历史已用 episode，复活相同尝试 |

### 8.2 一次性执行的归纳证明骨架

令 $R(e)$ 为该原 owner 的完整、不可回退历史中成功追加的新预约数，$P(e)$ 为 fresh permit 产生数，$W(e)$ 为通过新合格入口实际进入 prepare 的次数。

若满足：

- 历史索引拒绝同 episode 第二次预约，即 $R(e)\le1$；
- 只有当次首次 Appended 且原 witness 确认才产生 fresh permit，历史查询与重放不产生 permit，即 $P(e)\le R(e)$；
- permit 不可复制且必须由实际入口消耗，所有合格入口无旁路，即 $W(e)\le P(e)$；

则有

$$
W(e)\le P(e)\le R(e)\le1.
$$

崩溃只丢失 live token/completion，不增加这三个数。撤销只减少当前可用证据，不清除历史已用键。因此该性质可按事件序列长度归纳。

这个证明的前提包括原 owner 路由不可被请求方替换、原 witness 没有被共同回退、私有入口没有旧路径旁路，以及所有新事件的冷恢复确实重放同一约束。它是协议证明骨架，不是 Rust native 证明，也不是跨恶意机器的全球 exactly-once。

### 8.3 为什么 UNKNOWN 不能自动当成“未计算”

考虑两个历史：

$$
H_1:\quad R_{ack}\to\text{crash before worker entry},
$$

$$
H_2:\quad R_{ack}\to W_{start}\to W_{finish}\to\text{crash before result persistence}.
$$

两者冷读都只有同一条已确认预约。如果恢复算法只读到该预约就重新启动，它在 $H_2$ 中会重复工作。除非新增一个能解决这一歧义的真实 owner 协议，否则保持 UNKNOWN 和不重铸 permit 才能维护上述 at-most-once 性质。增加一个调用者填写的 `started=false` 没有帮助。

## 9. 首次历史与启用边界

### 9.1 推荐的第一版：只接受当次新发表的 RunStart

在 `ObjectiveRuntimeHost::submit` 的原 journal mutex 内，从真实 `published.publication.disposition == Appended` 分支铸造一个 private、non-Clone、不可反序列化的 `FreshRunStartV1`。它绑定原 publication 的 sequence、record/chain、完整 RunStart identity 和原 host owner。把它 move 到 `start_canonical_intelligence` 的强 profile 路径。

该路径要求 fresh 标记、已安装输入 owner、原 Learning sink 与新签名 provider 全部存在。`IdempotentReplay` 只可查询旧 Decision/预约或返回不确定状态，不进入新 worker。已有 run 在关闭 capture 时执行过，也不能后来拿一个新观察冒充初次输入。

这项限制是明确的可用性取舍：在 RunStart 已写入但预约尚未完成时丢失当次调用，即使实际计算从未开始，也不能自动恢复计算。实现时可以把廉价容量检查和 worker-slot 预留前移，减少发布后才发现 Busy 的浪费；slot 必须在所有退出路径有明确所有权，不能靠重新执行来补偿。

### 9.2 若要允许既有未预约 run 继续

仅在原 Learning writer 中检查“没有 Decision”仍不充分。旧 worker 可能早已开始计算但未提交；旧软件也可能没有写任何 Learning Decision。要求更强的恢复可用性时，应至少具有：

- 原 owner 持久化的新协议 activation/enrollment cut，绑定实际 RunStart frontier 与 Learning frontier；
- 对新 epoch 的所有实际 worker 入口强制预约；旧路径不再产出合格 completion；
- 对此前 worker 的代际切断/已停止事实，或只把新 epoch 的执行称为“首次合格执行”，不追认物理历史；
- 原 RunStart 与 Learning 以及输入 witness 的恢复关系；不能把进程内缓存中的观察当独立持久化证据；
- 最终 V3 提交还拒绝同 episode 的旧 V1/V2 竞争记录。

当前 `objective_runtime.rs:519–526` 以 `RunStartRecovery::Unacknowledged` 恢复 RunStart journal；不能直接宣称它已经有独立 anti-rollback witness。输入观察的新 witness 和原 Learning witness 各有自己的范围。对新的 causal 协议，应明确哪些 cut 是被谁独立确认的，不能将一个 owner 的 ACK 等同于另一个 owner 的完整历史保障。

## 10. 可反驳的具体失败轨迹

以下均是源码语义/协议状态反例，没有运行模型或用 toy 分数代表真实训练。

| 错误设计 | 最短反例 | 正确约束 |
|---|---|---|
| 只读 active Decision 判定首次 | 旧 Decision → revocation → active lookup 为空 → 新预约 | 查历史 `decisions`；revoked 不删除已用键。现有 core 已提供正确的历史索引基础。 |
| 只在提交时检查没有 Decision | 旧 worker 开始 → 新预约检查通过 → 旧 worker 晚提交 | 旧 append 必须拒绝已有 reservation；实际 start 必须受新协议约束，必要加入 epoch/fresh publication 边界。 |
| 用新 decision_id/spawn 构造 attempt key | 旧预约 UNKNOWN → 改 decision_id/spawn → 新预约 → 再计算 | 原 episode/run_id 永久唯一，其他字段只能作为绑定。 |
| witness 失败后把精确 replay 当 fresh | 原 append 成功、witness ACK 丢失 → exact retry → 再发 live permit | exact replay 永远是历史事实；live permit 只从首次 ACK 的当次分支出发。 |
| 先消费 token，再单独调用计算 | token 包住空闭包 → 外部两次 prepare | token 必须处于实际 prepare 闭包内，实际 completion 私有构造。 |
| 只保护新函数，保留旧可合格路径 | 预约一次 → public/compat prepare 两次 → 用结果伪装同一次完成 | 新 profile 所有合格路径都必须持 permit；旧路径不能产出新 completion。 |
| 旧 V2 Decision 加事后 relation 签名 | 旧 run 已决定 → 后来保存输入 → 新签名把两个摘要连接 | 新 payload/tag 明确引用先存的预约；旧 V2 不能被升级为新因果证据。 |
| 只修 V3 自身的 revoked 判断 | 撤销预约 → V3 inactive → 旧 outcome/credit 检查仅看 Decision 自身 revoked 而继续 active | 所有依赖使用统一的传递活动性判断。 |
| 将整个 capture JSON 塞入旧 ledger event | capture 合法但 >64 KiB → 原 frame cap 拒绝或被放大绕过 | 新事件只持固定承诺与原 anchor；材料留在原 bounded owner。 |
| 把 snapshot pins 当全输入 | 相同 pinned artifact、request/run context，不同 neural tick/utility/context request | 窄 profile 只声明已保存字段；全输入必须另做原生完整 canonical commitment。 |

## 11. 最小源码变更清单

这是能指导实际 patch 的接口依赖清单；不是建议一次性放行所有下游功能。

| 文件/模块 | 必须的实质变化 |
|---|---|
| `hepta-learning-ledger/src/model.rs`，`error.rs`，`lib.rs` | 两个新事件、精确 payload/record/binding 类型、明确冲突/历史状态错误；导出 opaque fresh admission 与只读历史类型。新 live 类型不实现 Clone/Serde。 |
| `ledger.rs` | 新历史 reservation 索引；原子 episode 条件；旧 V1/V2 fence；新 V3 验证；索引回放；签名事实对应的结构非零/边界；统一传递 active predicate；规范化和 event 编码。 |
| `durable_codec.rs`，`checkpoint.rs` | tags 10/11 的有界 decode/encode 与 inspection kind；旧 tag 字节不变；冷恢复重跑完整约束；checkpoint 仍只是可重建缓存。 |
| `production.rs` | 两个新独立签名 payload；原 Generator current 验签；same-writer reserve + witness ACK；fresh vs replay 分支；V3 append 精确引用原预约。不能把原通用 commit 的重放返回当 fresh。 |
| `historical_append.rs` | 新的原事件/原 evidence/原 predecessor 精确查询；不使用当前续签来“恢复”历史；不发 permit、不推进 witness。 |
| `intuition_policy.rs` | 在原 sink 内接 reserve/current check；保留 `require_learning_sink` 实例检查；V3 commit 只接真实私有 completion，不能仅接受 raw reservation tuple。 |
| `objective_runtime.rs`，`state.rs` | 当次 fresh publication marker；显式新 profile；mandatory owner/provider；重试/冷恢复不得走新执行；真实输入捕获完成后再预约。 |
| `intelligence_product_runner.rs`，`intelligence_product.rs` | 实际 bounded worker 消耗一次性 permit；actual output 产出 sealed completion；timeout/取消保留 slot 与已用 episode；不以无关 dummy closure 代替实际计算。 |
| `intelligence_ingress.rs`，`intuition_policy_serving.rs`，config/runtime wiring | 两阶段外部 Generator 签名 seam；旧 invocation pre-signed V2 evidence 不自动升级；当前 trust/expiry/parity/final owner checks 保留；默认未安装时拒绝强 profile。 |
| `production.rs` 的 dataset/outcome 路径，`protocol.rs` | 初版若未完整定义 V3 的后续含义，应显式拒绝/不纳入，而非 wildcard 忽略。扩展时必须将预约及必要引用纳入 dataset source records 与 provenance。 |
| `shared_terminal_source_binding.rs`，`shared_terminal_cell.rs` | 原 V1 relation 只识别 V2 Decision；新增 V3 必须显式拒绝直到新的 input→Decision→Memory-source 适配完成。不能把 V3 case 简单转成旧 V2 后丢掉预约引用。 |
| `ack_only_recovery.rs`（qualification feature） | 原来只认识 V2/outcome；新类型默认拒绝，除非同时扩展 exact original event/evidence、独立授权和 replay-only 恢复证明。 |

`LedgerEvent` 是枚举，新增两个变体会触及多个 exhaustive match。只在一个 validator 里加检查无法完成这个协议。后续 native gate 应以实际最终 diff 为准，不能把本设计文件或这些类型名当作编译/执行证据。

## 12. 有界资源与最小验证集

原单文件 durable ledger 当前上限为 8 MiB/8192 条（`durable.rs:30–31`），纯 core 的上限是 1,000,000 条，segmented backend 另有独立拓扑限制。一次正常新合格决策至少增加 reservation + Decision 两条事件，历史索引与存储成本必须按两条计。不能把 core 的百万条限额当成原单文件容量。

预约验签、原输入持久化、fsync/witness、外部签名往返、锁等待和失败尝试，都在原 numerical fitter receipt 之外。新协议应有自己的并发/材料/签名时限和账本容量边界；不得把这些成本归入未改变的数值预算并宣称已被覆盖。签名请求或编码不能无限占用 async worker，也不能在原 writer 锁内等待远程系统。

建议下一次有界 native gate 至少验证以下具体性质；由 root 合并到唯一 gate，我不另行编译：

1. 真实新 RunStart → 原输入 ACK → 原 reservation ACK → 恰好一个实际 worker entry → V3 Decision，所有引用可从原文件恢复。
2. 已存在 legacy/V2 Decision（包括已撤销）拒绝预约，worker entry 为 0。
3. 已存在 reservation 下，改变 decision_id/spawn/profile/budget/signing key 仍拒绝第二次预约；worker entry 不增加。
4. 同 run 两个并发请求：最多一个 fresh marker/permit；原 writer event 数与实际 entry counter 相符。
5. ledger 写前、ledger 写后 witness 前、ACK 后 entry 前、entry 后 completion 前的真实进程退出：冷恢复不发第二个 permit；文件恢复结论区分 acknowledged/indeterminate。
6. 超时后 blocking work 仍运行时，原 scheduler slot 不释放；同 episode 不重入；第二个不同 episode 只受明确并发预算影响。
7. reservation 后旧 V2 append 拒绝；V3 改一个 input digest、anchor、episode 或 canonical result digest 均拒绝。
8. 完成时 Generator epoch/trust/expiry 或原 reservation 被撤销：V3 拒绝；原历史仍保留。
9. 预约撤销导致相应 V3/outcome/credit/delivery 在统一投影失活，但不释放历史 episode。
10. tags 0..9 固定 fixture 字节完全不变；新两种 event 的冷 decode 保持 cap、引用顺序与索引约束；超限在分配/执行前拒绝。
11. 旧 V1 DecisionReplayBinding 不能消费新 V3；原训练 Replay/ModelUpdate/FinalUse 权限没有因因果记录而自动增加。
12. 测试子进程精确执行指定 helper，父进程校验确实运行一个目标 test；不能仅看子进程 exit 0。

## 13. 本切片之外仍然不可替代的真实能力

本协议能减少一个具体的事后补签和重复执行漏洞，但不会独自建立用户原目标的生产闭环。下面这些仍须来自实际 owner，而非文档中的布尔声明：

- 原 AuthBus/RunStart 发行者的真实身份与当前权限；这不是教师轨迹的训练许可。
- 原 Generator 对两个新 payload 的真实签名与 scope 授权；测试 SigningKey 不是替代品。
- 原输入 owner 的真实持久化路由与独立 witness；冷缓存不产生 live consumer-entry 权限。
- 实际 Memory source 对训练 rows、retention rows、scope 的当前授权；同 context 不等于同用户/同 grant。
- 真实 ModelUpdate lease 在实际拟合与持久化闭包内消费；因果预约不把 Replay 权升为 ModelUpdate 权。
- 实际 CellAction runtime adoption、最终效果边界的 FinalUse，以及独立的 held-out usefulness/cost 证明。
- 完整七 owner 输入或外部 token/tool trajectory 的原生、合法、可预算采集；当前 structured policy input 不能替代这些。

因此完成这个新协议后，恰当的资格描述是“指定原 owner 和新 profile 下，已证输入预约先于一次实际 canonical 执行，并由新的原账本 Decision 引用”；不能写成“所有用户轨迹都已授权、所有模型知识都已蒸馏、全局 PoUW/foundation model 已成立”。
