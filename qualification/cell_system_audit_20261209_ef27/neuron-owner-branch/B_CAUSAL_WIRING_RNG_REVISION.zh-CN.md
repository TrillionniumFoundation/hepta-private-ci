# B：原始 Decision—Neuron tick—Outcome 关联，与后置 Intuition producer

## 结论与范围

固定源码为 `ec8844c4a4e7ad89dd8b26ecf22407c174db07db`（tree `6d4c79bf5953025a6e18f3b24c4510a191880fd6`）。这份报告对 **Agentd 的 canonical staged Owned-Neuron 路径** 作源码论证；没有执行新的模型、Rust 测试或任务收益实验。

当前路径已有真实 Neuron owner 的 prepare / commit、独立 witness 和 canonical receipt 绑定，但本次 `CalibratedDecisionRequestV1` 在该 Neuron 计算前已经固定。正常非弃权输出的 `checkpoint_after` 进入 trace / envelope / dispatch 绑定；本次 `signals_q24` 没有进入候选 utility / assignment_probability 的后置生成。因而：

- **B1：同一次实际 invocation 的历史关联**可以独立实现：保留成功 commit 对应原始 input 与精确 anchor，读回原 Decision / Outcome，并经 A 的原 owner 历史读取核对。
- **B2：信号改变能导致选择分布改变的真实 producer 能力**仍需接线：在本次真实 Neuron prepare 后构造实际 Intuition 输入，再由现有独立签名、原 policy owner、原 ledger writer 验证。
- 将新 digest 加入 support 只会增加来源绑定，不能替代 B2 的数值消费，更不能证明方向信用、学习收益或 RSI。

结论不泛化到整个仓库的 Python 七类细胞、所有已安装 policy 参数、其他直接 readout 路径，也不排除 invocation provider 在更早时刻读取既有状态。这里限定的是：**这次 canonical Owned prepare 得到的新信号，是否进入这次已装载的 Intuition 输入。**

34 份原始源码共 588,973 bytes，逐文件 Git blob、SHA256、行数保存在 `B_CAUSAL_WIRING_ORIGINALS/EXTENDED_MANIFEST.json`，清单 SHA256：

`1b7cba38c2152d3873ba0799499d1dbc4619dcf5852acd05a5d0ab6f0bda685a`

最初 26 文件清单 `MANIFEST.json` 仍原样保留，SHA256 `59fa95ee993e99e08438d101a99dc3b64a5670cc73fd19b27d087bd72d7b3adc`。下文行号都对应固定 commit 原源，不是增量 A 的未合并修改。

## 1. 精确调用顺序

| 位置 | 已存在的实际行为 | 对本次神经输出的含义 |
|---|---|---|
| `intelligence_staged.rs` 33–47、181–205 | staged 输入已经包含完整 `intuition_request`；`intuition_request()` 返回该值的借用 | 输入在 canonical worker 前已经存在 |
| `state.rs` 704–725 | 捕获本次原结构化输入，然后 clone `inputs.intuition_request()`，把 semantic source 绑定到它 | 后面的签名认证使用这个原 clone |
| `state.rs` 727–746 | 先执行 `prepare_plan_for_run_start(...inputs)`，随后把原 clone 送到 `authenticate_canonical_intuition` | 没有接收 worker 生成的新 policy request |
| `intelligence_staged_ports.rs` 11–35 | 构建 ports 时保存 `intuition_request: Some(value.intuition_request)` | worker 内的 decision 输入也还是预装对象 |
| 同文件 38–108 | 用实际 NDU receipt 调 `build_neural_plan`；Owned 分支调用实际 owner prepare；只读取 preview 的两个 abstain 与 checkpoint_after；保留真正 preparation token | 神经计算是真实的，不能说是装饰性假调用；但这里没有把 signals 数值送进新 policy request |
| `canonical.rs` 660–798 | Objective → NDU → Neuron → Prompt → Intuition → Context → Evaluation；把 neural digest 进入最终 envelope | 真实阶段顺序与回执来源绑定成立 |
| `intelligence_product.rs` 499–546 | take 已存的 request，然后直接 `decide_calibrated_v2(request)`；从 receipt 选出 candidate 和 propensity | 决策由预装 request 决定 |
| `intuition_policy_serving.rs` 76–192、337–394 | 原 host 以预装 request 生成认证决策；在 commit 前后核对 canonical 的候选 ID、非零 propensity、唯一匹配 probability | parity 证明两条决策路径一致，不会把遗漏的 neural 数值补回 |
| `state.rs` 767–840、`intelligence_neuron_commit.rs` | policy commit 后，才通过原 Ready token 真正 commit Neuron；其后 Run / Context admission | prepared 模型计算与已承诺 journal publication 是不同阶段 |

源码原文关键位置：

```rust
// state.rs:719,729,739-745
let intuition_request = inputs.intuition_request().clone();
let outcome = runner
    .prepare_plan_for_run_start(record, request, inputs)
    .await?;
let authenticated_intuition =
    authenticate_canonical_intuition(
        self, intuition_product, intuition_request,
        episode_id, run_snapshot_digest, &outcome, policy_now,
    )?;
```

以上摘录省略了原错误映射；完整原文在 source snapshot 中，不能把这段摘录当作可编译补丁。

```rust
// intelligence_staged_ports.rs:91-104
let preview = prepared.preview();
let decision = if preview.tick.abstain || preview.signal.abstain {
    CanonicalPortDecisionV1::Abstained
} else {
    CanonicalPortDecisionV1::Continue
};
let receipt = Self::receipt(
    input, "neuron.runtime", preview.tick.checkpoint_after, decision,
)?;
self.neural_owner_preparation = Some(prepared);
```

```mermaid
flowchart TD
    I["预装 request 和产品证据"] --> P["原输入捕获与 clone"]
    P --> N["实际 NDU 与 Owned Neuron prepare"]
    N -->|正常 Continue| D["decide_calibrated_v2"]
    I -->|同一个预装 request| D
    N -->|preview abstain| X["UnexpectedDecision"]
    D --> E["完整 canonical envelope"]
    N -. checkpoint digest .-> E
    E --> A["原 policy 签名认证与 parity"]
    A --> C["实际 Neuron commit"]
    C -->|非 abstain| R["Run 和 Context admission"]
    C -->|提交后 abstain| Q["CommittedAbstention"]
```

这里省略了 Prompt / Context / Evaluation 的内部细节；这些阶段和全部当前性检查仍然存在。虚线只表示 digest 数据参与 envelope，不能解释成 signals 数值参与 policy scoring。

## 2. 哪些 Neuron output 实际影响什么

必须区分三个分支。

### 2.1 Prepare preview 弃权：准备失败

Owned 分支把 `preview.tick.abstain || preview.signal.abstain` 转为 Neuron stage 的 `CanonicalPortDecisionV1::Abstained`。但 `canonical.rs::run_stage` 只允许 Intuition stage 返回 Selected / Abstained / SlowPath；其他阶段必须 Continue。因此这个 Neuron preview 弃权被拒为 **UnexpectedDecision**，canonical preparation 返回错误。

它不是正常的 `CanonicalRunOutcomeV1::Abstained` 终态。后者由 Intuition 的决定在 `decide_boundary` 后产生。不得把两个分支混写。

### 2.2 Commit 后弃权：已落盘而后续 admission 被拒

`runtime_prepared.rs::commit_prepared` 将实际 journal 工作时间累加到已有模型/内核时长，若越过原资源限制，则设置 output 的 tick / signal abstain；随后仍按原生命周期完成 witness。Agentd 的 `commit_prepared_neuron` 先保存真实 committed output，再以 `CommittedAbstention` 返回错误。

此时某些 durable 事实已经发生，不能声称没有 commit；当前代码保留 Neuron 回执，外层保留已承诺的 policy 回执。该分支会阻止正常后续 Run / Context admission。没有为了通过验证而放宽资源限值的建议。

### 2.3 正常非弃权：来源绑定改变，当前 request 数值不变

`checkpoint_after` 进入 neural receipt、trace、完整 envelope，继而参与 dispatch proposal / context compilation receipt 绑定。因此正常输出确实影响可审计的请求身份和后续一致性验证。

但在已核的 canonical ports 路径中：

- `signal.signals_q24` 没有被读取来产生新的候选 utility 或 assignment_probability；
- `tick.confidence_ppm`、`tick.ood_ppm` 等没有被直接接成该 request 的候选校准/OOD字段；
- 不同数值可能通过原校准 / 资源判据导致 abstain；这属于上述 gate 分支，不能一概说没有作用；
- prepared signal 中的模型来源与实际 input 仍在原 runtime 内校验，输出不是任意 JSON 可冒充的 commit capability。

在候选、完整 request、随机 stream / counter / draw 和其他上下文固定，且两次都通过相同非弃权 gate 的条件下，本次选择函数可表示为 `Decision = D(Q)`。当前 ports 没有 `Q = P(neural_signal)` 这条数据边。这个条件命题不声称整个系统与历史神经状态独立，也不声称所有模块都不能学习。

## 3. B1：同 run 历史关联的最小工程增量

### 3.1 已确认的原 input 丢失点

`neuron_canonical_ready.rs::ReadyNeuronCommitV1::commit` 在消费真正 preparation 前 clone 原 `NeuronTickInputV1`。遇到 `WitnessAfterCommit` 时，该 input 连同 anchor 和原 owner 进入 `AgentdPendingNeuronTickV1`。成功分支直接返回 output；该 input 没有成为成功路径上的关联值。

`PreparedAgentdIntelligenceRunV1` 保存 `committed_neuron: Option<NeuronRuntimeOutputV1>`。该 public output DTO 有 tick ID 与 checkpoint digest，但它不是原 input、完整 JournalAnchor 或可重建 owner 的授权。不得用外部重新拼造的 output 替代真实 preparation 的来源。

### 3.2 建议候选形状

另一个工作树中的 B1 可以先增加私有构造的 `CommittedCanonicalNeuronInputV1`：

- 原 enrolled owner handle；
- 原始完整 input；
- 由成功 commit 对应的 input.logical_sequence 与实际 output.checkpoint_after 形成的精确 anchor；
- 该 owner 的真实 V2 runtime binding digest；
- 原 snapshot / envelope 绑定；
- 原 output 只作测量与审计信息。

该对象只在原 Ready commit 消费真正 preparation 且原 journal+witness 已成功后构造。不能公开 `from_parts` / Deserialize；不能在释放 owner 锁后读取“此刻 current anchor”来代替本次提交的 anchor，因为其他合法 tick 可能已经推进了 current。

初始 B1 可只保留和读取这次提交的 source，保持现有 public output getter兼容。原 A 的 `read_neuron_input_eligibility` 继续在原 owner 下执行有界重放，并重新核当前 authority。这个补丁只闭合成功路径的来源保留，不先宣称完整 Decision / Outcome join 已闭合。

### 3.3 不能省略的关联与恢复边界

后续实际 Decision / Outcome join 应核对原 ledger 中完整 typed request、原签名和 AppendReceipt，以及原 canonical run / envelope / candidate / propensity。仅比较 run_id 或 episode_id 不够。

特别需要防止 **旧 Decision 的精确 replay 被绑定到新 tick**：同一 policy request 的历史 append 可能仍有效，但该次新 Neuron preparation 并不是旧 Decision 首次产生时的来源。首次形成关联应要求新 append 或已有原关联的精确历史恢复；不能用当前签名或晚写的 relation 证明过去的先后顺序。

当前 `predecision_input.rs` 已明确声明：其原始输入捕获是本次 invocation 前的事实；既有旧 Decision 可能更早存在，expected record ID 只是 join key。不要把这个 capture 升格为首次决策因果证明。

仓库已经有更强的 typed 协议可使用：`append_input_reservation_v1` 仅在新 append+witness 分支返回不可 clone / 反序列化的 `FreshAcknowledgedInputReservationV1`；`append_reserved_decision_v3` 把原 reservation ancestor 绑定到新签名的 Decision。若 B2 要主张首次输入→决策的持久顺序，应接这些原 API，而不是添加时间戳推断顺序。

Outcome 侧应沿用真实 `NativeTerminalCaptureAcknowledgementV1` 或实际 selected-program observation，核原 Observer outcome 与 relation signature、原 ledger historical outcome、terminality / correction / revocation。历史读回不会恢复当前训练授权。没有可识别实际 Outcome、超出 A 的 retained segment / lag / replay budget、或原当前性失效时，应保留 HOLD，不能回退到 latest eligibility。

### 3.4 B1 的证据边界

B1 证明的是“此原始输入、此实际 commit、此 Decision / Outcome 的可验证关联”。它本身不证明该状态对选择有影响，不证明 eligibility 是 policy score gradient，也不授予 CreditAllocator、NDU 更新或参数应用权限。

## 4. B2：真正后置 Intuition producer 的最小接口

### 4.1 所消费的数据必须是数值

新的 host-enrolled producer 应从这次真实 `PreparedCanonicalNeuronV1` 获取只读视图。它至少实际消费 `signal.signals_q24`，以及定义好的原输入/模型身份和 NDU 上下文，再产出候选 utility / assignment probabilities。若实现使用 logits，logits 属于受版本控制的 scorer 输出，再按现有 contract 转为有界 FixedQ32 / ProbabilityQ32；当前 CalibratedDecisionRequest 没有 raw-logits 字段。

不能只复制 checkpoint digest 到 support，不能从调用者填写的任意 vector 构造这一视图。完整候选集合、合法性/veto、原 policy profile、feature schema、选中 model artifact 和 RNG owner/stream/counter 承诺在所选协议规定的时点冻结；producer 不能事后增删候选或重抽随机数。Frozen frame 默认只暴露 RNG 承诺，不暴露实际 draw，避免 scorer 按抽样结果反向设计概率。实际分布与输入先固定，原 RNG/assignment owner 再按原协议取得一次 draw；paired intervention 只在 harness 一侧控制同 draw，不能把 draw 交给 scorer。

可审阅的接口草案（尚未实现、尚未编译）：

```rust
pub trait AgentdPostNeuronIntuitionProducerV1: Send {
    fn prepare(
        &mut self,
        source: &AgentdPreparedNeuronFeatureViewV1,
        frozen: &AgentdFrozenIntuitionFrameV1,
    ) -> Result<AgentdUnadmittedIntuitionInputV1, CanonicalPortFailureV1>;
}
```

三个新值都应在宿主内部有明确构造职责。Feature view 借用真正 preparation；frozen frame 绑定原候选/策略/随机源承诺；unadmitted result 是实际 request、数值输出承诺和 source binding，尚无执行、学习或签名权。

现有 `ScoringCommitmentV2` 已提供 model artifact、feature snapshot/schema、scorer contract、candidate identity、scored outputs、policy generation 的承诺面。应把真实数值消费绑定进去，并由原 evidence provider 独立验证。新 producer 不持有或伪造原 Generator / qualification / runtime evidence 的签名权。

### 4.2 只加一个 callback 还不够

旧 `AgentdIntuitionProductInvocationV1` 在 ingress 已包含针对原 request 的评分/分配承诺及 decision evidence。后置生成的新 request 必须重新走原签名流程；不能把旧 signature 的 payload 偷换成新 request。签名来源仍是既有受登记 owner，而不是新 producer 自证。

更重要的是，当前 input capture 在整个 canonical runner 之前；若在完整 worker 已选完 action 后才捕获新 request，会成为选择后的记录，失去所需的先后语义。仅改成“worker 返回最终 request，state 再 capture”不合格。

建议局部引入一次封闭的 prefix / continuation：

1. 原 worker 执行 Objective、NDU、Owned-Neuron prepare、必要的 Prompt 准备，保留原一用 preparation。此阶段不 commit Neuron、不执行动作、不写学习事实。
2. 后置 producer 根据真实 signal 生成完整 policy request。返回不可 clone 的 continuation 和原 request source。宿主退出计算 worker，在现有原 input / reservation owner 下持久化准确输入并完成原独立证据准备。
3. continuation 只接受这份已绑定输入的完成值；重新检查 snapshot、owner generation、完整请求、候选集和原 deadline，继续 Intuition、Context、Evaluation。不得重新执行 Neuron 模型或重置总等待预算。
4. 原 policy host 认证与持久化，原 Neuron owner commit，然后原 Run / Context / FinalUse 路径。

这让宿主的持久化动作留在 owner 边界，避免把原本只读的 builder callback 变成写 ledger / dispatch 的旁路。既有 Prepared / Staged V1 可保留为明确兼容 profile；需要后置信号的 profile 必须选择新接口，不能无声回退。

### 4.3 原签名职责保持不变

| 职责 | 原 owner 的任务 | 新 producer 的任务 |
|---|---|---|
| Neuron | 实际模型 adapter、输入/模型绑定、私有 preparation、后续 journal/witness commit | 借用真实 prepared signal，无 commit 权 |
| 候选与 policy | 完整集合、合法性、冻结 profile 与真实 artifact | 只计算声明过的候选数值 |
| Scoring/runtime evidence | 验证真实输入、实际 scorer contract 与输出承诺 | 提供可验证的数值及来源，不自授签名 |
| RNG / assignment | 分布和输入固定后，原 owner 按原协议取得一次 draw，并验证 stream/counter/分配承诺 | 只看 RNG 承诺，默认看不到实际 draw；不重抽或按 draw 反选分布 |
| Input reservation / ledger | 原 writer 新 append、独立 witness、原历史恢复 | 无 append surface |
| Observer / CreditAllocator | 真实 outcome；独立授权的信用分配 | 不把 terminal 完成自动解释为正收益 |
| FinalUse / adoption | 保持既有最终使用与选用权限 | 始终不产生这些权限 |

### 4.4 最小验证不能只看 digest

预先固定两个合法的真实 owner preparation，保持候选集合、policy artifact、非神经输入相同，并仅在 harness 侧控制同一个 RNG draw（scorer 不可见），选择能跨越冻结 readout 决策边界的 signal 对。实际走 producer→原 Intuition→原证据验证，断言：

- per-candidate utility 或 assignment_probability 的实际值变化；
- 预期处完整 propensity vector 变化；
- 预声明 crossing case 的 selected candidate 变化；
- 全程仍只有原模型 prepare 计数，没有因 resume 重跑；
- 换错 owner / stale preparation / 错 feature schema / 原签名不覆盖新 request 时，在任何新 Decision append 前拒绝。

这种 paired intervention 可以证明数值接线真实存在。它仍不是任务收益；真实改善需独立 held-out 任务、已冻结 evaluator、相同成本预算和负向/无效干预对照。仅 support/envelope hash 变化的实现必须在上述接线测试中失败。

## 5. 同一 live LedgerWriter 的 Plasticity 适配

`IntuitionPolicyLearningSink` 已用 Mutex 独占实际 `LedgerWriter`，并提供同步 `with_writer` / 非等待 `try_with_writer`。真实 selected-program Outcome 通过它 append。另一方面，`PlasticityRuntimeBootstrapV1/OwnerV1` 目前持有另一份 `DurableLedger`，parameter/topology host 接受 `&DurableLedger` 读取当前 head。

不能重开原 live 文件、克隆已持锁描述符或把外部 head digest 当权威。最小 adapter 应让新的 Plasticity composition 持有与 policy/Outcome 同一个 `Arc<IntuitionPolicyLearningSink>`，在原 writer 的同步借用内得到实际 snapshot/current witness，完成 admission 和 proposal 相关当前性比较。实现内部可用私有 ledger-source enum 保留旧兼容 constructor；不要公开可以任意回传 digest 的宽松 trait。

若抽取共享 admission 逻辑，裸 `LedgerSnapshot` 只可作为私有函数参数；公共产品入口仍要实际 owner。获取锁采用现有 try-with 语义，避免跨 await 持有 writer，也不能持 Neuron 锁后无限等待 ledger。明确冻结锁顺序及 source-currentness复核。

这个 adapter 只把真实最新 ledger 接到现有 gate，仍不会自动生成 CreditBatch、改变 NDU 调制器、学习规则或应用参数。现有 `LedgerWriter::append_credit_batch` 对独立 CreditAllocator evidence 和守恒约束的验证继续保留。原历史 outcome 被撤销或修正后，historical receipt 仍可读，不意味着当前训练合格。

## 6. 实施拆分与开放项

| 增量 | 可独立审查的交付 | 该增量不能声称 |
|---|---|---|
| A（已冻结，原生未执行） | 原 owner retained segment 的原 input eligibility 读取 | Decision/Outcome join、方向信用、RSI |
| B1a | 成功 commit 保留原 input + 精确 anchor + 原 owner；一个独立工作树 | 完整 persistent action association |
| B1b | 原新 Decision 与原 Outcome 的 typed join；历史重放不重新绑定，冷恢复严格原来源 | 信号影响选择 |
| B2a | 封闭 prefix/continuation + 后置实际数值 producer + 原输入捕获/证据责任 | 未经实测的学习收益 |
| B2b | 真实 runner paired intervention 改变分布/选择，拒绝 digest-only假接线 | 泛化、连续学习或 RSI |
| B3 | 同一 live LedgerWriter source adapter | 自动 CreditAllocator / NDU / parameter application |
| 后续研究 | 原 terminal Outcome→独立信用→合适的 eligibility/update estimator→受控 proposal→held-out收益 | 仅因工程路径已连通而推定完全超越现有 agent |

这些是有依赖的工程与科学问题，不能合并成一个“所有 blocker 已闭合”标记。当前 B 只有源码证据和接口设计；没有新产品行为执行或获益结论。
