# 有限观察头接入原预算与时钟所有者的源码审查

## 1. 结论与范围

固定源码：`d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。本轮只读源代码和既有接口：**新增科学/模型/provider/native 执行 0，Rust 编译/测试 0，生产源码和分支修改 0**。以下分别标明现有状态转换性质与下一接线尚需实现的合同。

**现有框架已有真实预算所有者，缺的是有限观察头与一次有效观察、原尝试和原预算的生产组合。** 原 AuthBusAuthorityHost 已有持久化额度保留、派发围栏、未知结果占额、认证终结结算、重启恢复与独立检查点。原 ControlRuntimeOwnerV1 管尝试及自己的时钟；原 Cell 管模型请求、pending、checkpoint 和精确重试；原 FinalUse 管最后使用授权及本地边界。它们各自的事实不可互换。

真实组合已存在于 BaoClient::consume_kv_v2_with_authbus；这不等于 Cell/有限观察头默认入口已组合。现在不应增加一个接受裸 h、snapshot 或自造 receipt 的薄包装声称闭合。下一最小工作是在**已有操作/Control owner**保存“原尝试—有效符号—原有限头状态”的消费关系，复用原 AuthBus 和原 Cell；不增加第二个活 writer。

来源：[AuthBus host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/host.rs)、[Control owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/control_runtime_owner.rs)、[Cell/SequenceReader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[Bao 消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-bao-adapter/src/https_consumer.rs)。

## 2. 原类型、事件与数学量的准确映射

| 量 | 定义 | 原类型/事件 | 不能推出 |
| --- | --- | --- | --- |
| h | 还可接受的有效观察数量 | finite row.remaining；observe 检查 child.remaining=h−1 | 剩余免费尝试、实际余额或当前派发许可 |
| S | 原 owner 去重接受的有效正/负符号数 | 当前有限头只有数值转换；未见完成其与真实 terminal 的持久化消费关系 | 所有 Cell commit、Settled 行数或模型成功数都等于 S |
| A | 必须指定记账点的保守尝试计数 | ExecutionAttempt 的原 ID/phase；AuthBus DispatchAttempted；worker intent | 围栏落盘后失联不能确定物理调用是否已发生 |
| C | 原 quota.unit 下认证结算的消耗 | QuotaSnapshot.consumed、observed_cost、settlement_digest | 银行已付款、模型参数 c 或成功观察次数 |
| R | 未结算/未释放的保留量 | QuotaSnapshot.reserved、QuotaReservation | 超时/丢 ACK/客户端取消即退款 |
| P | 未解决的观察尝试与成功槽位义务 | Cell pending、Control 未知尝试、worker/control 原记录 | queue=None 就是 queue=0 或“未执行” |
| D | 原绝对截止及其时钟域 | Cell deadline、Control attempt deadline、FinalUse expiry/owner clock | 恢复/rebase 可重新 now+预算 |

有限数学模型每次 observe 都支付 c 并得到一个符号。真实失败/未知尝试可能付费却没有符号；h=1 可以在不断失败时一直保持 1。因此只限制成功观察 H 不能限制尝试或实际费用；还需真实尝试上限、费用额度和绝对 D，或在新控制模型中显式加入失败/重试。不能把现有有限模型的最优性直接扩展到有这些未建模分支的生产过程。这是语义推论，本轮未执行实验。

来源：[有限头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)、[QuotaSnapshot/QuotaReservation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/quota.rs)、[Cell cost/receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_types.rs)。

## 3. 原 AuthBus 和 Bao 已完成什么

### 3.1 原额度状态机

reserve 在原 SQLite 事务中验证原 policy、principal/scope、quota revision、operation ID、effect digest、amount 和 expiry，减少 available 并增加 reserved。operation 查重包括热表与归档；精确重试返回原 reservation，冲突不生成新额度，归档也不释放原 identity。

mark_dispatch_attempted 先核 effect、当前 policy 和原状态；围栏必须在外部接触前提交。Held 的明确取消/到期可释放；DispatchAttempted 超时或重启转为 Indeterminate，**不释放占额**。结算需要认证终结，cost≤原 amount；同一完整结算可以幂等返回。重启先协调遗留派发，再允许新保留。

所有生产变更应走 AuthBusAuthorityHost：finish 在返回前同步独立 authority checkpoint。若 SQLite 已提交而外部检查点/ACK 失败，Err 不等于“无变更”，须沿原 identity 读回协调。

来源：[reserve/归档/查重](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/quota_store.rs)、[派发/未知/结算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/settlement_store.rs)、[重启和检查点恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/recovery.rs)、[finish/sync_checkpoint](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/host.rs)。

### 3.2 Bao 的真实组合与成功计数边界

consume_kv_v2_with_authbus 的生产顺序是：原认证时间 → policy → reserve → 再取认证时间 → dispatch fence → 原 FinalUse/HTTPS → 原终结 → 独立签名结算。operation ID 由原宿主提供，effect digest 绑定该 operation 和完整 FinalUseBinding；adapter 不创建新的操作身份或签名根。

Bao 对成功和明确 provider 失败都可能以 Completed 结算 admission.amount；这是成本结清，**不是有效观察成功**。含糊结果保留占额。SettlementEvidenceClaims 不含有限头 artifact、原 row、正负符号、Cell semantic request 或成功序号；Settlement 还是 DENY_ALL。Cell cost 只含延迟、排队和内存/输入字节。因此不能由 Settled 数、consumed、checkpoint sequence 或 FinalUse nonce 数推导 S；paid 的货币含义还要由原 unit/独立计费证据合同明确。

原 settle_observed 也提示新接线必须保留已知事实：取得 trusted_time/settlement_evidence 的部分失败通过 ? 返回，未必经过携 receipt 的 SettlementPending 分支。不能把这段 helper 的所有错误都解读为“未成功消费”；新观察闭环需完整 ACK/outbox 通道，而不是复制这种推断。这里是静态错误路径边界，未修改 Bao。

来源：[consume_kv_v2_with_authbus/settle_observed](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-bao-adapter/src/https_consumer.rs)、[settlement claims](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/settlement.rs)。

### 3.3 不能跳过的原接口限制

同一 operation 在 reservation 表/归档中查重，不能不经新合同就同时当“成功槽位 quota”和“费用 quota”的两个 reservation。若确需两个单位，必须由原操作 owner 建立有域区分的子保留身份与共同父操作，或扩展原 AuthBus 事务中的多额度合同；不能临时换 ID 绕过冲突，两次写入未齐也不能派发。

replace_quota 是真实账户管理：同 period 保留 committed 部分；换 period 在 reserved=0 时可重置 consumed/limit。数学 rebase **不得调用它、创建新 quota key 或换 period**。

public QuotaSnapshot/QuotaReservation/Settlement 是数据，不能当不可伪造的 admission token；要向原 host 重取当前 identity。SettlementIssuerRegistration 也应从原 host 的 issuer registry 获取，不能由新消费者自造 trust。

来源：[reservation_matches/replace_quota](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/quota_store.rs)、[settlement_issuer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/trust_store.rs)。

## 4. Cell、Control 与 FinalUse 的原事实

### 4.1 Cell 的原 pending 和只读恢复

原 staged 路径分开纯准备与变更：prepare_deferred_step 只读并可返回原已完成 receipt；admit_deferred_step 持久化原 snapshot/op/semantic request/model request/deadline，queue 初始 None；sample_deferred_dispatch 在真实 backend entry 前验证原 pending/版本/截止并取实际排队样本；record_deferred_dispatch 在 backend 返回后记录，错误也保留。恢复只读原 control/worker，不 acquire/dispatch。

recover_cell_inference 对 queue=None 返回 UnmeasuredQueueCost，不能补零；reset 拒绝 pending。晚结果可以保存真实成本并 commit abstain，不授新观察许可。CellDecisionReceiptV1 是 advisory/DENY_ALL。模型计算并不天然就是有限统计头计数的外部观察；必须约定哪个原 provider/feature receipt 的哪个字段构成一次有效符号。

来源：[Cell staged](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_population_staged.rs)、[infer/recover](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_inference.rs)、[reset/commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_owner.rs)、[原 feature readback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs)。

### 4.2 两种 Control 的恢复语义不同

ControlRuntimeOwnerV1 使用自身 TrustedClock，持久化原尝试的授权、派发、终结、未知结果，并保留未完成 publication。ExecutionAttempt 在 Authorized/Dispatched 超时转 Indeterminate，未知期间禁止重试；原 dispatch 的晚终结可以记录。它的 record_terminal_observation 接收 digest/outcome，不替代正负符号的认证解码。

DurableInferenceControl 是另一状态机：其 Indeterminate 被视作 terminal；现有 settle 对不同的新 observation 拒绝冲突。不能把前一个状态机的晚终结能力搬过来。它的 Reservation.quota_units 和 TerminalObservation.usage_units 是原 request/reservation/worker/model 记录，不自动等于 AuthBus 全局 reserve/结算。

Planner ResourceReservationV1/candidate_within_resources 是资源轴输入的可行性筛选，不执行 AuthBus reserve。所有这些接口都可复用，但不能从名称里的“reservation”推断已经扣住同一全局余额。

来源：[ControlRuntimeOwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/control_runtime_owner.rs)、[ExecutionAttempt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/execution_attempt.rs)、[DurableInferenceControl::settle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/durable_control.rs)、[Planner 资源轴](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/planner.rs)。

### 4.3 FinalUse 不是费用或终结

原 FinalUse 绑定、issuer/epoch/revocation、持久化 nonce burn 和实际 owner clock 可守住最后使用边界。remaining_claims 只是防重放容量；nonce 已烧录后可能因后续过期检查而没有可用 token，更不能据此确定远端调用完成。

with_dispatch_boundary_witness 提供原锁内本地边界事实；with_verified_effect 的 guard 管本地消费期间撤回。二者均不证明远端已经完成、取消后未执行、观察符号正确或成本已结算。新的观察接受与费用消费者仍分别核原证据。

来源：[FinalUse 原 token/guard/witness](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-contracts/src/final_use.rs)、[原 claim](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-contracts/src/final_use_claim.rs)。

## 5. 时钟必须保留原域与原绝对 D

| 来源 | 实际事实 | 不能替代 |
| --- | --- | --- |
| Cell monotonic_micros/deadline_micros | 原 tick、admission、backend entry；宿主须保同一 epoch | checkpoint tick 不是外部 effect 时间 |
| Control SystemTrustedClock | Unix 微秒锚点 + Instant 经过时间，进程内不倒退 | 重启仍须原 journal/expiry，不自动新开窗口 |
| AuthBus TrustedTimeSample | 原活跃 TrustedTime issuer 验证的不透明样本与单调 floor | claims 无独立 max-age/expiry；来源认证/不倒退不等于样本就是此刻 |
| FinalUse AuthorityClock | claim/entry/guard 真正读取的 Unix 毫秒 | 本地门时刻不是 provider 完成时间 |
| HostAnchoredAuthorityClockV1 | OS wall+Instant、年龄/偏差策略、独立 CAS floor | 不构成通用远端时间认证 |

异域只能在原宿主已有可验证锚点、单位和保守误差转换下比较，不能把任意 Cell monotonic epoch 与 Unix 毫秒裸取 min。await、fsync、排队、后置签名之后仍复检同一个 D；计算更小 remaining 不能变成 now+原预算。rebase 不修改 D、epoch、费用或 pending。

来源：[Control clock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/trusted_clock.rs)、[trusted-time claims](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/trust.rs)、[advance_time](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/authority_store.rs)、[host clock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-contracts/src/authority_clock_host.rs)。

## 6. ProgramCell 的确切容量与 no-match

原 NumericProgram 限制 state_width=1..=32、event_width=1..=16、rule_count=1..=128、output_width=1..=32，numeric JSON≤128 KiB；runtime width=max(event_width,state_width+output_width)。

这是单个程序局部上限。有限头 H≤64 最多有 2145 行；32 个 state 位不是“32 个状态”，也不证明这些行已经按 128 条受限规则、有限事件及输出完整可编译。要另证编码、转换、输出精度和资源成本；本轮不声称域包含或不包含。

规则接 one-hot Q24 事件、零 prediction，并取首匹配。无规则匹配时：

- state bits 保留；
- 规则输出段为零；
- activation 前段仍有 state bits×Q24，整个向量未必为零；
- step 返回 Ok，仍生成新的 sequence/tick/predecessor/input-bound checkpoint；
- kernel step 在 decide_cell 消费已取得的模型 output，发生于原 inference/admission 之后。

因此 no-match 不能作观察前预算拒绝，也不能在未核候选映射时推出“必 abstain”。ProgramCell 可表示预算认知状态或输出下一动作建议，但真正 gate 仍在原 owner 的 pre-dispatch。split 出多份计数表示不等于复制观察额度。

来源：[ProgramCellConfigV1/step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/program_cell.rs)、[decide_cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell.rs)。

## 7. 最小闭环合同与真实改动入口

以下是开发合同，**不是已发布类型或已完成 API**。

| 绑定内容 | 原生成方 | 核验/消费方 |
| --- | --- | --- |
| 原任务/scope、operation、attempt、request、observe effect digest | 已有操作/Control 宿主 | 原 AuthBus、Control 和真实 provider host |
| 固定 head artifact、原 (k,h)、objective/统计模型、observation-source/decoder | 已认证配置 + 原操作 owner | 完整有限头验证与真实观察消费者；禁止裸 row 冒充历史 |
| 原 Cell scope/op/完整 semantic input、definition/runtime/model、checkpoint 前驱/必要的原 frame | 原活 Cell owner | 原 admission/commit/readback；不第二次打开活 run |
| quota key/unit/period、reservation、amount、policy revision、原 frontier/checkpoint | 原 AuthBus host | 原 host 重读、dispatch fence、结算 |
| 原绝对 D、时钟域/epoch、父取消与撤回 | 原宿主 owner | admission 前及所有等待后的真实 provider entry |
| 原终结内容、有效符号、decoder 版本、原 request/attempt | 真实 provider/observer + 原独立证据 producer | 原 owner 验证后恰好一次接受；成本另核 |
| pending/outbox、ACK/indeterminate | 各原 journal | 同 identity 读回协调，部分成功不重新派发 |

### 7.1 可开发的顺序

1. 原操作 owner 读取自己的真实观察状态，核完整有限头及当前 row。拒 h=0/策略不 observe、未知前次观察、尝试上限/费用不足、D 过期或 authority 失效。若检查自身有费用，也须入原账。
2. 原 owner 记录一个观察意图和一个成功槽位；原 AuthBus 保留真实费用。跨既有 owners 是可恢复协议，不宣称原子跨库事务。任何部分提交都成为保守 pending，全部满足前不可 dispatch。
3. queue/fsync/grant 等等待后，在实际 provider entry 复检原保留、currentness、D/FinalUse；原 dispatch fence 先提交。Cell 继续使用既有 admission/sample/readback，不把 owner 送进纯 worker。
4. 认证成功终结先保留完整原关系，再恰好一次把原 row 推到 child、h 减一；费用独立结算。失败可以收费但不产生假符号。未知仍占成功槽位和费用；不得换 ID 重试。
5. 接受终结、Cell commit、费用结算任一步 ACK 已知，成功/错误都携该事实及待协调身份。恢复沿原 journals/terminal，不再执行外部观察，不改 D。
6. rebase 只改数学 head/坐标。原 quota key/unit/period、历史成本、尝试集合、未决义务、D 和 epoch 沿用。

### 7.2 建议的最小 patch 分工与退出条件

| 增量位置 | 实际职责 | 合并退出条件 |
| --- | --- | --- |
| 原 `hepta-control-plane/src/control_runtime_owner.rs`，配小型私有观察消费模块 | 在原 attempt owner 持久化原 head/state、原 provider request、成功槽位与接受终结关系 | 无 public snapshot 造状态；重复/晚到/部分 ACK 不重复接受；冷恢复不新建 owner |
| 原 `planner_journal.rs` / `planner_journal_store.rs` / publication 编解码 | 若现有记录不能装下完整关系，显式版本化同一原 journal；保留旧记录读取 | 真文件重开、旧版本、原 publication/witness、丢 ACK 全部通过；不可只存脱离内容的 caller digest |
| 原 `hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs`，配独立观察入口 | 只有选定真实 feature/provider 并有注册 decoder 后，组合原 Cell + 原 AuthBus + 原 FinalUse | dispatch 前绑定完整 input/请求；无重开 run、无第二次未知 dispatch，queue=None 不补零 |
| 原 `hepta-authbus/src/host.rs` 与 quota/settlement 接口 | 优先直接复用；仅在真正需要多额度同父操作时扩展原事务合同 | 保持守恒、原归档幂等、Indeterminate 占额、原 issuer 与独立 checkpoint |
| 有限头 loader/consumer 边界 | 原完整 artifact/row 验证，不凭 numeric ABI 或裸 h 推 currentness | 明确 Python research loader 到实际 Rust/native host 的来源和完整验证；新数值桥不自动获得原 owner 权限 |

上述是**具体入口和验收条件，不是本轮变更清单**。目前仍缺一个真实注册的观察来源/decoder、原 terminal 到符号的合同、其接受关系的持久化位置，以及研究 Python 有限头到实际消费端的验证边界。因此不宜把全部工作压成一个“几十行 h>0 gate”。原 APIs 已够用来保留费用、阻止未知重试和恢复 Cell 子动作；还不够无新增合同地完成整个观察闭环。

对现有 Bao 路径仅复用架构与错误语义，不能把秘密读取结果随意改称二元观察，亦不能把其 caller 提供的稳定 operation ID 误称已经由新观察入口证明。对现有 SequenceReader 也不能把模型成功自动归入某个已校准观测分布。

来源：[原 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/control_runtime_owner.rs)、[原 journal 文件（增量入口）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-control-plane/src/planner_journal.rs)、[原 Cell host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[研究 loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)。

## 8. 不变量与证明边界

### 8.1 已有额度守恒

固定同一 period，令 L=limit、B=available、R=reserved、C=consumed。原读取使用 checked arithmetic 验证 B+R+C=L。保留 m：`(B−m,R+m,C)`；认证消费 d≤m：`(B+m−d,R−m,C+d)`；合法释放是相应 d=0 转换。逐式相加仍为 L，原约束/checked arithmetic 拒绝负数和溢出。转 Indeterminate 不改三者。

这是原接口状态转换的代数证明，依赖实际执行遵守“先记派发围栏”的协议；不证明部署无法绕过 owner。授权账户管理可以改变 L/period，数学 rebase 无此权力。

### 8.2 待接线的成功额度

固定原任务 H，S 是原 owner 已去重接受的有效符号数，P 是仍占成功槽位的未决观察数，要求 `h=H−S` 且 `0≤P≤h`。

新尝试仅当 P<h 才令 P 增一；认证成功令 S 增一、P 减一、h 减一；明确无有效符号的终结只释放成功槽位并独立结算成本；未知不变；重复原 terminal identity 不变。代入即可归纳保持不变量。

此为**下一合同的证明，当前组合尚未实现该成功账**。并行 Cell 共用任务额度时，该保留必须在同一原 owner 序列化，不能各自拿本地 h 批准。即使成功计数满足 H，A/C/D 仍要独立限制。

### 8.3 rebase 守恒

原 propose_finite_rebase/verify_finite_rebase 要求新 belief=旧 row belief、新 maximum_observations=旧 remaining，p/c 不变，并核预算可行的完整后续状态。这只是数值续接，不读真实 owner。

运行态还须保持 `(S,P,A,C,R,D,clock_epoch,quota_period)` 不变，并由原 owner 验证 old row 真来源。新 head hash、genesis、writer epoch 或 split 均不是充值。

来源：[quota_from_row](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/quota_store.rs)、[settle_completed/release_reserved](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src/settlement_store.rs)、[finite rebase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)。

## 9. 下一切片的必要实测

以下均为待执行门，本轮未新增/未运行：

1. h=0 前拒绝，原 Cell/Control/worker/AuthBus/provider 未新增执行事实。
2. h=1 两竞争尝试只保留一个成功槽位，另一方不派发。
3. 围栏后失联/重启保留费用及成功槽位；timeout/new head 不给原 operation 第二次执行。
4. 成功后的接受、Cell commit 或结算丢 ACK：重开原文件精确恢复，h 只减一次、费用只结算一次，保留原 receipt。
5. 明确收费失败：S/h 不变而 C 按认证成本变化；Completed 不误计成功。
6. queue=None 保留原 UnmeasuredQueueCost/pending 义务，无补零/清 pending/第二次模型 dispatch。
7. head、row、decoder、request、checkpoint、quota period 替换在对应真实执行前被拒绝。
8. 排队/fsync/签名期间 D 到期或撤回不重开窗口；已进入 effect 的 ACK/indeterminate 完整保留。
9. rebase/split/reset/恢复不改变原任务 H/S/P/费用/尝试/D。
10. 真 Program journal 证明 no-match 仍有新 checkpoint，并区分状态段与规则输出段，不当成前置拒绝测试。

Stage11/12 的静态审查或候选 CI 不自动覆盖此合同。现有源码已支持预算守恒、未知占额和原 Cell 执行恢复；本次确认的下一断点是**有效观察接受关系及其在原 owner 中的真实消费**。
