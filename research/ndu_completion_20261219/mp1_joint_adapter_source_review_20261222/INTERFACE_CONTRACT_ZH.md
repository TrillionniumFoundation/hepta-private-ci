# 原始输入、实际回执与类型责任

基线同 REPORT_ZH.md。下列 Proposed* 是待实现的合同名称；现有 Rust 中不存在这些类型。本表指定真实 producer 和验证责任，禁止用调用者自报的布尔值实例化“已验证”。

## 1. 从MP1和组合host提供的输入

| 拟议对象/字段 | 真实来源 | 必须验证 | 现存落点 |
|---|---|---|---|
| ProposedSnapshotBinding.session_id/version/phase/remaining/counts/latent_digests | 同一个SessionV1::snapshot | choose前完整一致；pending拒绝；不可仅joint_digest | SnapshotV1已有，config policy只读查询尚缺 |
| profile_digest/q_index/q_digest/policy_identity | 原owner固定Config及独立注册profile | 同会话不可换；旧profile只接受原固定费用/4输出 | Config部分已有，完整只读绑定待加 |
| requested_mask/completed_mask | 请求合同及实际输出observer | 旧MP1只能4路全要求；completed不能由prediction算出 | MP1无字段，rollout仅离线mask |
| state_encoding_digest/reusable_state_id | 对真实generator状态的固定编码器 | 编码足够且有joint模型支持；不以新sessionID假造新可训练状态 | 目前没有该producer |
| model/parameters/runtime/dataset/target/reward_contract identities | 实际装载/冻结记录和现有joint对象 | 同版本、同单位、同有效域；target正eta；净费用一次 | 联合估值回执含部分身份，其余待真实profile |
| action_map[Text,Audio,Image,Video] | 注册映射 | 名称一一对应、无重复模型action、不按外部数组下标推断 | MP1与rollout顺序不同 |
| ProposedEmitValue.value/source/state/unit | 实际当前终态估值/已核decoder条件 | 不缺省0、不借Refine后继或episode score重复累计 | MP1外部F64槽，未有真实来源验证 |
| error_admission | 独立适用的数值/统计/风险证据 | None保持Unknown；未满足profile要求即拒绝 | 原联合估值两界恒None |

LegalMenu 应由原owner产生，以 snapshot+profile 绑定五个具名条目：eligible、registered_cost、decoder_reserve、拒绝原因。adapter不得自行重算一套可漂移的policy。可以附backend支持信息，但后者只能再缩小为明确拒绝，不能把仍合法却无模型支持的动作悄悄置零参加比较。

## 2. 从真实effect/observer提供的回执

| 拟议回执字段 | 必须保存的实际来源/关系 | 不能采用的替代 |
|---|---|---|
| provider_id / exact_operation_id / idempotency_key / destination | 实际成功提交返回及注册target；所有查询同身份 | 计划中的job ID或新key重试unknown |
| request/payload/semantic/predecessor digests | ProductionDispatchRequest及durable owner原件 | 仅一个自报support digest |
| session_before/version / selected_action / expected_phase | 原choose及durable intent原件 | 预测模型next_state |
| model/runtime/source/parameters identities | 实际执行加载记录，与原freeze相同 | 版本名相同或未装载的文件manifest |
| started / terminal / exit / cancellation / output_complete | 真实provider和实际子进程各自观察，区分transport与科学exit | 运输exit0、提交成功或控制命令成功 |
| before/after_latents_by_name | 真实选中refiner返回；未选模态保持 | 事先填写的摘要数组 |
| output artifacts/codec/schema/shape/content identities | decoder实际产物与所需模态验证 | latent摘要重命名为output，非零但空/错误类型的hash |
| completed_mask / completion_profile | observer根据实际产物求得 | 直接等于requested_mask或操作成功布尔值 |
| actual_cost / measured_wall / failure_spend | 实际操作与planning完整记录，各单位独立 | 将3×atoms视为全部MAC或只计成功kernel |
| observer identity / binding / observation_time | 独立现有observer原件，绑定该操作 | 估值器自己宣布Applied |

VerifiedExecution 应为验证器返回的不可由普通调用者构造对象；其作用只是在已有合法pending下调用原confirm方法。它不能赋权，也不能改变所选动作或模型。现有 FinalUseProductionOutboxTarget 提供派发/观察方法，但没有上述模型专用验证实现。

允许真实refinement数值不变：不能以“hash变了”代替实际执行；反之“hash未变”也不自动拒绝合法执行。真实receipt和选中模态身份才是判据。

## 3. 状态转移与成本责任

| 阶段 | 可改变的状态 | 失败后的责任 |
|---|---|---|
| 初始化 | 在实际init证据或明确预留下建立固定session | init付费/失败记录不可丢弃 |
| 估值前预留 | session级planning work/MAC/wall责任账 | 失败同样留账；decoder reserve保持 |
| 完整估值 | 仅advisory表，owner未choose | 缺支持、None界要求不满足、超时：不改变动作phase |
| choose与持久intent | 一次扣选中费用、进入AwaitRefinement/AwaitOutputs | 两者必须定义同一持久事务或可验证恢复；内存clone不能代替 |
| actual dispatch | 在既有final-use授权后进入effect | unknown保持不明态，不重新choose/重发/退款 |
| refinement确认 | 独立实际receipt后改latent/Ready | 未选模态改变或旧receipt拒绝；已耗费用保留 |
| Emit确认 | 付费decoder真实完成后写输出/sealed | 缺任一required输出即未完成，不能改零成本abstain |

旧Session累计MAC只覆盖注册研究费用；新session级WorkLedger建议区分reserved/settled/uncertain，且关联operation和唯一累计前驱，shared deadline不可延长。这里不指定虚构的“实际work”算法：当前原函数失败不返回消耗，所以至少保守保留预留，实际测量另记；需新增接口才能安全退款差额。

## 4. 必须进入类型或验收的拒绝条件

- LegalMenu→EstimatedTable：全部合法动作唯一且支持齐全；非法零占位；canonical名字/成本一致；无缺省Emit。
- EstimatedTable→ProposedDecision：model/target/state/profile一致；全部需要的界已适用，None不是0；可以仅返回UnqualifiedAdvisory而不choose。
- ProposedDecision→PendingExecution：session CAS、planning责任和paid-STOP reserve一致；持久intent不会因进程重启重复扣费或重复effect。
- PendingExecution→VerifiedExecution：必须原操作actual terminal和匹配产物；wrong modality、stale generation、unknown、部分完成均不能解锁。
- VerifiedExecution→Ready/Sealed：一次性consume；重复receipt没有第二次变更；回滚旧状态不能恢复预算。
- 每一类成功/失败测试均应核原件身份、phase和累计账；字段fixture只验证接口，不得计作真实模型或四模态成功。

以上没有导入/执行科学代码，也没有构造新的授权或生产target。它把当前缺失producer的位置显式保留，供真实backend接口交付后直接实施。
