# 最小 staged public-trace 接口设计

状态：INTERFACE_DESIGN_ONLY / UNIMPLEMENTED。下列新增名称是下一候选的明确设计，不是仓内现有 API，没有 stub 成功路径。本次不改 final533bf 或任何生产文件。数学依据见 PROOF_ZH.md；已有签名逐字定位见 SOURCE_AUDIT.md。

## 1. 第一批范围与边界

第一批只接“同一真实已选 committed action，prepay 与 service 期间可有有限公开 mark”的 fixed-policy 条件服务。等待时没有新增可选控制；公开 Done 后只有事先声明的合法固定后缀。Stop/Refine 的共同根比较另须两个动作的受控来源和原 Plan 前缀，不能由本接口自动生成。

同一包内区分三种对象：

| 对象 | 可以证明的内容 | 不能证明的内容 |
|---|---|---|
| LiveCapturedTraceV1（owner 私有构造） | 原 owner 实际看见并保留的 clock、payment、发布/ACK、顺序、已付前缀 | iid、未执行 action 的 law、统计充分性 |
| DeclaredPublicTraceInputV1（显式外部输入） | 可审的有限经验数据声明，准备前无权限 | 真实 observation admission、全局权限 |
| FrozenPublicTraceSourceV1（私有完成态） | 同账户准备完成、完整 joint trace 的合法分割与条件化 | 物理 law 或新任务执行许可；仍 synthetic/DENY_ALL |

不以 digest 构造 LiveCapturedTraceV1；不从 progress 报告重建私有 counter；不把 source_id/private_next_state 混入公共 policy key。

## 2. 新字段：事件顺序必须在字节身份内

建议最小 wire/schema 版本 independent-public-trace-v1。以下为类型签名草案；StableId、Digest32、FixedQ32 均复用原类型。字段是否 public 最终以实现的只读 getter/私有构造器固定。

~~~rust
struct PublicInstantV1 { tick: u8, ordinal: u16 }

enum PublicServicePhaseV1 {
    RequestCommitted, PrepayPending, PrepaySettled,
    ServicePending, OutputRetained, Acknowledged,
}

enum PublicServiceObservationV1 {
    StillPending,
    Mark { kind: StableId, bytes: Vec<u8> },
    PaymentSettled { paid_fee: FixedQ32 },
    ServiceDone,
    OutputAcknowledged,
}

struct PublicServiceEventInputV1 {
    at: PublicInstantV1,
    phase: PublicServicePhaseV1,
    observation: PublicServiceObservationV1,
}

struct DeclaredTraceRowV1 {
    sample_id: StableId,
    original_evidence: Digest32,
    events: Vec<PublicServiceEventInputV1>,
    private_terminal_join: StableId,
    gross_assessment: FixedQ32,
}

struct DeclaredPublicTraceInputV1 {
    origin: CohortOriginInputV2,
    context: CohortContextInputV2,
    event_profile: Digest32,
    rows: Vec<DeclaredTraceRowV1>,
}
~~~

这只是有限输入形状。进入准备器前必须扫描长度并预收费；Vec/string 内容不是 size_of(struct) 免费覆盖的内联数据。identity 编码包含完整 public event bytes/phase/时点/paid_fee/累积 C，以及原公开起点和 held P。原私有 evidence 与 raw ns 单独保留，不能隐式增加可见信息。

公共事件时点只在数据声明中为 caller input。真正 live capture 不接受 caller 时间戳：由 owner 的原 monotonic clock 在实际发布/完成边界读得。每 tick ordinal 严格增加；跨 tick ordinal 的确定重置规则在 schema 冻结。相同 tick 内按真实先后处理，不能按 event type 排序后改写历史。分组比较完整 canonical 公共 bytes；digest 只作索引/身份绑定，不能替代实际字节一致性。

初版边界建议冻结为：每 committed source 最多64完整 trace，每条最多32公开事件，每个 mark 最多1024 B，所有 public mark bytes 合计最多65536 B；最多4096公共节点；绝对 deadline 仍<=11，单段运输 duration<=9。positive gap>9 仅可在确无信息/控制的中间点按原半群拆为有界段，拆点不新增 observation 或 sample。有限长度也限制原始 evidence/ID 和 audit 总载荷；具体 fixed maximum 在实现清单逐项列出。任何超限都拒绝且保留已收前缀。

这些是下一 source 的形状方案，不是已经通过的资源资格，不改变原全局200M或绝对 deadline/cancel，也不保证任意最大形状必成功。

## 3. 私有准备、条件化与估值对象

可先在 NDU crate 内加以下 owner，复用原 EpisodeCounter/WorkMeter：

~~~rust
pub struct EpisodePublicTraceV1 {
    // private: one EpisodeCounter, in_flight/first_error,
    // retained source, prefix nodes, numerical attempts, optional Cohort suffixes
}

impl EpisodePublicTraceV1 {
    pub fn new(account: &EpisodeWorkAccountV1)
        -> Result<Self, PublicTraceErrorV1>;
    pub fn prepare(&mut self, input: &DeclaredPublicTraceInputV1)
        -> Result<&FrozenPublicTraceSourceV1, PublicTraceErrorV1>;
    pub fn evaluate_committed(&mut self)
        -> Result<&PublicTraceValuationReceiptV1, PublicTraceErrorV1>;
    pub fn progress(&self) -> &PublicTraceProgressV1;
}
~~~

receipt/source/progress 内部完成标志、membership 和 account identity 不由 caller 填写。prepare 是一次性；evaluate 不接受外部 continuation value、detached graph summary、重写的 cumulative work 或任意 public-key→value 表。

准备器先收 bounded 输入与 canonical prefix，核原 sample/evidence 唯一、完整终态、origin/units/P/clock/动作/assessor；随后建立 private membership lists。每节点保存原 row indices，不复制成“新样本”。原 bank 任一 Unknown/不完整行使本次完整准备失败，不能剔除后用其余行冒原 law。分割全部成功才发布 completed；失败不让部分 source 获得估值资格。

fixed-policy 数值步骤：

1. 对每原始行以完整 final C 调用原 riccati_terminal_assessment_v1(gross,C)。保留 gross、C、net 和原 row identity。不要读 Produced.outcome 当 assessor。
2. 对同一完整公共 terminal leaf 汇总这些 net 区间。
3. 逆拓扑处理公开事件；private membership 保证各子组 disjoint/complete/nonzero，child 的 P/clock/C/phase 来自已验证源。
4. 在同一 WorkMeter 前收原 COHORT_NUMERIC_WORK_V2=8192，再调用 crate-private transport_counted_sums_v2(P, delta_tick, mass, lo_sum, hi_sum)。delta_tick=0 也走同一数值合同/费用，不把 identity 当免费工作。先保留真实 arithmetic 返回，再做 post checkpoint。
5. 若后缀严格满足现有 Cohort V2，构造同账户 EpisodeCohortV2；先保存其 handle，再 prepare/partition/evaluate。suffix 的 row map 保存原 source/index，不假称独立训练新样本；缺少完整 source membership 不能拼。
6. receipt 只声明已完成的 committed empirical value，synthetic=true、authority=DENY_ALL。后续可行策略优化需要另一个 complete controlled-kernel 接口；不混入这里。

## 4. Live partial-observation 的最小 owner 扩展

原 ControlledCapturePortV1 三个 blocking 回调没有公共事件通道。只改声明字符串不能使原 callback 历史完整。建议新 trait 和单一借用 I/O：

~~~rust
pub trait StagedControlledCapturePortV1 {
    fn prepay(
        &mut self,
        contract: &StagedCaptureContractV1,
        io: &mut StagedCaptureIoV1<'_>,
    ) -> Result<ControlledCapturePaymentV1, ControlledCapturePortErrorV1>;

    fn produce(
        &mut self,
        contract: &StagedCaptureContractV1,
        io: &mut StagedCaptureIoV1<'_>,
    ) -> Result<ControlledCaptureProducedV1, ControlledCapturePortErrorV1>;

    fn acknowledge(
        &mut self,
        contract: &StagedCaptureContractV1,
        output: &[u8],
        io: &mut StagedCaptureIoV1<'_>,
    ) -> Result<ControlledCaptureAckV1, ControlledCapturePortErrorV1>;
}
~~~

StagedCaptureIoV1 是原 private counter/output/public-event progress 的唯一可变借用，不给两个各自可归零的 meter。拟有 charge、append_output 和 publish_public_mark 三方法，均有长度域与读取前预收费；不提供 set_clock/set_cost/mark_complete 或公开构造器。公共 PaymentSettled/ServiceDone/ACK 由 owner 消费原回调结果生成，不让 host 通过普通 mark 冒充完成/费用事件。

publish_public_mark 必须接真实、已授权的 public delivery 边界。仅“把 mark 写进审计 Vec”并不证明 agent 当时可见。下一实现需要 host 的实际 delivery/ack 返回及 owner clock：

- 容量/结构工作在发布前收费和保留；只能发布本阶段允许的 mark。
- 将待发布内容和实际 delivery 返回先 move 保留，再检查结束 clock/account；若 delivery unknown，trace 不可完成。
- 始终保留发布前后原 ns；公共生效 tick/ordinal 依据冻结的 delivery 协议，不能事后挑时点。
- callback 不得通过其它未记录通道泄露进度；原隐藏 ns/provenance getter 不技术阻止恶意 host 泄露，所以这是必须明确验证的 host contract，不是库内 hash 保证。
- StillPending 只来自冻结观察日程或真实查询返回。不能从最终记录反向伪造 agent 实际曾观察到的 survival/poll。
- prepay 中 mark 不会更新 C。只有原 payment 返回与 journal.observe Measured 成功后，发布/保留唯一 PaymentSettled 事件；已付后错误仍保已付前缀。
- ACK 未确认不可把 Done当成功终态。正常/panic/取消都沿原 guard 保留实际返回、费用、output prefix；没有 replay。

这些 host delivery/partial observation 能力在已读 V1 中尚不存在。缺它就继续拒绝 OtherSignals，而不是给空 producer 或“已验证”wrapper。

## 5. 与实际 ledger 的调用位置

已读 EpisodePortfolioLedgerV1 持 inner:RiccatiPortfolioLedgerV1 与唯一 private counter；它已有 reserve_evaluation、record_evaluation_payment、evaluate、confirm_evaluation、record_service_payment、run_refinement/begin_output/record_outputs、confirm_service、record_unknown_effect。所有真实返回后的账户拒绝依原 rejected_receipt/inner保留。

最小后继在同一 owner 内扩 pending completion profile，不增另一 payment authority：

~~~rust
enum ServiceCompletionProfileV2 {
    PointV1,   // original exact point-clock behavior
    StagedV1,  // private validated staged state retained in the original pending
}
~~~

新 staged 开始/推进/完成方法应是原 owner 的显式方法，内部直接访问原 pending reservation、counter、journal 和 completion slot。不可公开构造“pending capability”再给 arbitrary digest；只有原真实 confirm_evaluation 或对应合法已承诺入口能转入该阶段。

| 实际边界 | 需要继承的原值 | staged 增量 |
|---|---|---|
| 共同决定前 | 真实 public history、origin clock、已付 C、剩余预算 | 若这个边界没观测，不能从后来的 request逆造 |
| Plan reserve/payment/evaluate/confirm | 原 intent、费用receipt、真实 clock、已选动作/完整目录 | Plan duration/公开事件也是同一前缀；费用只进同 journal |
| Execute/prepay | 原 service reservation、prepay intent、pending状态 | 有限 partial marks 与实际费用确认；不再 reserve同一Execute |
| produce/refine/output | 原 provider与F32/session/输出身份 | 持续同 counter，事件/输出先保留，新的公开信息写入同历史 |
| ACK/confirm_service | 原 output digest、ACK、knownpaid、实际结束clock | 只由完整 staged private state确认；Unknown继续原阻断 |
| next decision | 原状态/clock/C/P/continuation绑定 | 增广历史身份和条件来源，不能 raw setter换图或P |

当前 point APIs 的 clock/fee equality 不适合随机路径时，旧分支必须拒绝。只给它填平均 duration、末态 singleton receipt 或不同费用的模型 row 都不合法。新 staged receipt 的验证必须核同 pending/source/账户/事件链和最终原 ACK，不修改 PointV1 原接受条件。

这仍是两个明确的增量，不能用一个新 enum 冒称全局选择已经接通。第一增量只完成 committed capture→public trace→条件 value。第二增量要把它用作原 ledger 的动作选择，尚需私有 StagedSelectedServiceV1/complete staged menu table：由同账户完整菜单估值生成，保存原 pending/selection、合法 action、完整 source handle、真实 fee_upper 与后继公共点；无 public constructor。拟议 confirm_staged_evaluation 只能消费该私有结果和实际 Plan clock，再由原 journal reserve Execute。随机 actual fee 在此前冻结的上界内逐分支记录；不能再读原 point row.terminal_fee_q32 把它当随机费用上界或均值。现有 confirm_evaluation/record_payment/confirm_service 的 PointV1 分支原字保留。

graph侧先以 private trace evaluator 完成 committed值最窄闭合。若下一步要直接成为 graph action continuation，新增内部 TraceConditionedLawView<'a>，只从本已完成 source 的 membership 生成；graph数值可复用，但不可允许 caller传任意 childvalue。原 JointWorldModel fit/predict 与来源唯一性不修改。该 view 不伪称 JointWorldModel prediction、更不赋予实际服务权限。

## 6. 资源与拒绝合同

每次分配/复制/哈希/扫描/分割前先收费；成功 charge 即写 progress charged 镜像。numeric每调用8192沿原费率，terminal每调用256沿原 valuation费率；新增事件/trace/index/lookup费用需在实现前按具体循环和 retained capacity 给出完整表，不在本文宣称已合帽。provider任意CPU/encoderMAC/真实时间和货币收费仍是原独立实际前件。

新源只可使用原账户的 private scopes。账户取消/deadline/overflow/首拒绝吸收；read/callback前收费失败则不开始副作用。已准入回调实际返回后，即使另scope先失败也先保返回，随后拒绝新admission。Drop/unwind不得吞panic、删除已付、清首错或重开counter。

最小测试设计见 REGRESSION_DESIGN.md。本次没有实现上述方法，也没有把 source design 记为编译或实际通过。
