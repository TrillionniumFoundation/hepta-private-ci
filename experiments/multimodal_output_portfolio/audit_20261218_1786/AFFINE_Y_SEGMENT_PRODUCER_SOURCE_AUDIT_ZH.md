# Affine-y 递归目标的真实 Segment producer：固定源码审计与下一接点

本文审查真实执行来源能否提供 $g(t,U,Z)=a_tU+c_t$、$g_z=0$ 所需的单段数据。这是新的源码审计，不是旧数学文档的字节恢复，也不是新采集、运行或拟合记录。

**结论：本次审阅的固定路径尚没有把四模态 selected path、真实时长/费用、原 Decision/Outcome 和 successor 绑定到一起的 producer。** natural16 已有真实媒体序列化与反馈；生产 native 路径已有实际发送、durable settlement 和原 Observer 签署 Outcome。两者之间仍缺真实接线，现有接口不能直接重标为完整 Segment。

## 1. 固定版本与已读范围

自然媒体与实验 feedback owner 固定于 a355b451d226d24c01d508362ee91f64a92d9437。生产 owner 对照固定于另一个已读版本 956a8b507ccd01921ff3516f84fb9bd109b0afe5；不宣称这些生产源码已经合入 a355，也不宣称相关配置当前在线启用。

自然源码定位索引 Git blob 为 cd66a4c5b6dd1227e069162494e5412acc9b82c3，原根审记录为 9320a58d4f5202edfa81f790659b440a2843fd46。N5/N6 是索引明确关联的原始控制 blob，不在 a355 当前树的同名路径。本文实际读取六个自然源码及十三个 owner/control 源码；完整 pins 在末节。

## 2. 真实生成能力与缺失的轨迹语义

| 源码与范围 | 已有能力 | 尚不能推出 |
| --- | --- | --- |
| N1 initial/policy/head/advance，75–100 行 | 四组输入到共享 state、五动作 policy、四个实际媒体 head、依 decoded feedback 更新状态 | 当前已部署的通用 encoder 或 owner 单路径执行 |
| N2 build_tree/emission，52–115 行 | emit→decode→feedback→advance；九个 actor 节点、76 次 emission、73 个终叶 | 73 条独立采样 episode，或各分支独立实测耗时 |
| N2 evaluate_tree/strict_batch，118–169 行 | 完整有限树质量、费用、精确计数与固定风险率输入 | 原零 continuation 终局行已经具有全局递归 continuation |
| N3 record_cost，233–238、427–429 行；N5 250、280–287 行 | 整个 worker/parent wall、CPU、RSS 与生命周期 | selected path 时长、逐 emission billed cost 或 exclusive working bytes |
| N4 57–86、141–152 行 | 实际 bounded text/PNG/WAV/AVI 与反馈 | 已签署的 Cell/Decision/episode successor |
| N4 184–193 行 | 预声明 depth fee、Q32 payoff 投影 | 该 fee 是硬件实测、账单或 production 总成本 |

完整树在同一进程依次计算相互替代的分支。把整进程 elapsed 除以叶数、按概率分摊或挂到每个叶子，都不能恢复真实路径时钟。精确概率计数可支持该有限树自己定义的科学目标；它与 prospective selected-path 观察是不同数据语义。

N4 模式顺序为 text,image,audio,video；P1 emission 确认契约为 text,audio,image,video。N1/N2 的动作是四个 modality refinement 加 STOP，P1 只有 Refine/Emit。后续绑定必须明确 action ID 和模式顺序，不能直接按数组位置连接。

P1 的 FeedbackGenerationSessionV1 保存进程内 snapshot/phase/remaining budget。choose（139–201 行）核 snapshot、两个 action 的值和固定 MAC 费用，预留 emit 费用并扣预算；confirm_refinement（204–225 行）确认匹配 session/version/depth/portfolio 的非零 latent digest；confirm_emission（229–254 行）确认四个非零输出 digest。这些约束并不证明内核执行、物理时刻或 actual usage。P2 会话进程没有新增 durable execution journal，也不触发模型执行，不能以进程仍存在替代冷恢复。

P3 NduAuthenticatedOwnerV1 受真实 FinalUse 与 projection store 约束，可 append/select/revoke projection；它不是媒体执行器。追加 Segment digest 本身不能产生时长、transition 或费用的真实来源。

## 3. 生产路径中最接近的真实 producer

### 3.1 发送与终端观察边界

P5 native_app_server.rs 在 635–658 行建立 wall/monotonic deadline，之后仍有授权与当前性检查。真正调用位于 838–860 行：原 verified_use.enter 成功后调用 send_authorized_turn_start。因此 deadline 减 timeout 不是实际发送开始时间。

P5 observe（1082–1108 行）接收原 client observed event，并按原 binding 识别 terminal。这里适合前瞻采集宿主观察时间；发送至终端观察区间不等于远端 accelerator compute duration。当前函数没有把该区间的两个 monotonic 样本持久写入输出。

P6 run_intelligence/run_bound 先登记 durable reservation/dispatch，未知开始只 reconcile，原 settle_native 成功后才公布相应观察。后续 Segment 应沿此边界接入，保留未知执行不可重派与原取消语义。

### 3.2 已有字段不含 Segment 时钟

P4 NativeDispatch（115–163 行）保存 exact payload/request/source admission、原 FinalUse 证据与 deadline；NativeRunOutput（65–86 行）保存关联 terminal、物理与边界状态、输出和 Option<observed_output_tokens>。它们没有独立持久的开始、结束、clock domain 或 elapsed。

P4 原注释明确这些是 native client 观测，不是 provider billing assertion。缺失 token 不得补零；token 数也不能未经单位转换及原政策绑定就当作货币费用、MAC 或时长。

P12 ExecutionAttemptV1 虽有 created/updated/deadline 及 dispatch/terminal 转换，但 updated 被后续转换覆盖，时间来自调用方。单个当前快照没有保存两个实际物理时钟样本，不能据此反推发送至终端区间。

### 3.3 原签署与恢复链可复用

P8 capture_observation（285–361 行）核 exact durable record/output equality、原 terminal correlation 与 ObservedReady owner，保留物理 Completed/Failed/Interrupted 及边界状态。它能形成有原来源的终端观察，但 schema 没有 Segment 时钟或 successor。

P10 require_original_decision（166–187 行）核原 acknowledged Decision 和当前 active binding，并要求 Decision.episode_id == observation.run_id。prepare/commit_native_terminal_capture 沿实际 Memory Replay、原 run owner、原 Observer Outcome 与 relation evidence 进入 Ledger，不接受新增 caller 自填摘要作为授权。

P9 capture_prepared（328–429 行）先在同一个 durable inference owner 中保存 Observer 请求，再保存原 signed response。已知 Ledger commit 保留原 ACK/recovery；超时或未知回复保留 pending/signed intent，精确查询历史，不重派物理模型或重造成功响应。这是下一接线应复用的恢复基础。

P7 NativeTurnObservationOwnerV1 的另一路请求/媒体捕获只公布 fresh successful call；失败、取消和 reconcile 不创建 pending。不能仅收集它并当作无条件 Segment 样本。P8/P9 的终端捕获条件与状态更宽，两条路径不应混称。 它们也不是无条件全终局采集：P8 在 cancellation 已置位时可直接 Refused；P9 在 prepare 或 capture_prepared 的取消、期限和来源检查失败时可 NoAttempt 或保留 pending，配置也可能缺失。不能仅凭接口存在就声称 failure/cancel 终局标签无选择性地完整收集。

## 4. 最小可实施的下一源码块

首先形成**一个真实 selected action 的单终局 Segment**，在原 producer 处前瞻记录；不从历史 deadline 或 Outcome.seen_at 推断 duration。

| 字段组 | 真实来源和冻结语义 |
| --- | --- |
| 身份 | 原 request/generation/dispatch payload/FinalUse/Decision/episode/terminal correlation；沿原 owner 验证，不新造 grant |
| 时钟 | producer clock-domain/epoch，明确 start/end 边界，checked nonnegative elapsed、单位、分辨率；跨 epoch 或缺样本保持 unknown |
| 状态动作 | 原 action ID 与 input/encoder/model/feature profile；natural16 须先有选中路径执行入口并显式做媒体顺序映射 |
| 成本 | 原可观测 usage、单位与 missing 状态；运行效用率 $c$ 与 billed cost 分开；转换与已支付成本口径由冻结 profile 明定 |
| 驱动 | $a\le0$、$c$ 或其可验证分段规则、单位/horizon/界；它们定义目标，不由 receipt 自行决定 |
| 终局 | 原当前有效且单位一致的 signed Outcome $\xi$；失败、取消、未知与 correction 规则预先明确，不只挑成功或高质量样本 |

同一段采用常数 $a,c$ 时，在明定时钟上
\[
D=e^{a\Delta},\qquad
B=\begin{cases}c\Delta,&a=0,\\ c\,\operatorname{expm1}(a\Delta)/a,&a\ne0.\end{cases}
\]
单终局 target 为 $B+D\xi$。该转换不补齐缺失的 $\Delta$、费用或签署来源；Q32/Q24 投影仍需单列域与量化误差。尚无费用转换时，可明确采用 $c=0$ 的折扣终局子域，但不能宣称已计入全部成本。

若时钟从发送开始，之前 queue/admission 消耗不在这个 $\Delta$ 内。目标若从 Decision 开始计价，须另有不重复、不漏计的前置段或已支付状态。credential expiry 的 wall clock 不能与 monotonic 微秒轴直接相减。

单终局块不自动成为自然四模态 producer。当前 native 入口发送文本 TurnStart 请求；natural16 四媒体内核位于另一条有限树路径，仍缺具体 worker/control 绑定。

## 5. 多步仍缺的真实关系

多步须绑定 predecessor segment、同 episode 的 successor Decision/observation、对应状态/feature、continuation 的完整 critic/policy/profile 身份及 terminal/nonterminal 状态。相同时间戳、相同字符串 episode 或相同 latent digest 不能替代此关系。

P13 的现有 K freezer 在 92–109 行要求每个 Decision 的 episode 唯一，在 116–150 行关联唯一当前 terminal Outcome，并拒绝 nonterminal/censored target。该接口服务终局样本，不能悄悄扩成同 episode 多步 transition，或在旧签署 payload 下附加未签入的 successor。bootstrap 的 $B+D\bar U$ 还须绑定 continuation 来源、剩余 horizon 域及误差；$\bar U\in[-8,8]$ 不保证 target 仍在该域。

没有 Brownian $Z$ 标签是 $g_z=0$ 子域的简化；它没有消除状态、时钟、目标 profile、下一步身份和来源撤回问题。本文不把它称为一般 NDU 的完整训练法。

## 6. 验证状态与实施后的必要回归

本次仅读核源码。没有新增模型 forward、拟合、采样、provider 调用、Rust 编译或 clock producer。没有把 observer ACK 当成当前使用许可，没有更改旧 pending/取消/usage/恢复语义，也没有把数值描述当成部署资格。

下一实现应以真实 owner/文件/原签署 fixture 验证：缺失或跨 epoch 时钟拒绝；unknown 不重派；晚到失败/取消保留物理观察；source/Outcome 更正撤回关闭目标；post-commit failure 保留原 ACK。这些是未来实现后的验收，不是本次已经通过的测试。

## 7. 实际读取的完整源码 pins

N1–N4 的 path 是 a355 已定位的一个真实同 blob 路径；不把重复路径算成额外审计。N5/N6 只有明确关联的 blob。P1–P3 属于 a355；P4–P13 属于 L1 956a8b507ccd01921ff3516f84fb9bd109b0afe5。每个 SHA256 由实际读回文本重新计算；没有从摘要重建这些源码。

| ID | 原源码路径 | Git blob | SHA256 |
| --- | --- | --- | --- |
| N1 | experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py | `91620b4daa31f7d36a7846b03a01f93424516f66` | `54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c` |
| N2 | experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_tree.py | `15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16` | `ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179` |
| N3 | experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_worker.py | `f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb` | `f599aed6e3ebc1e331f2180c7048fcbe8b158128d8a650548b641b8187349a1f` |
| N4 | experiments/multimodal_output_portfolio/control/continuation_20261217/natural_encoder_bank_assembly_v2/neural_media_codecs.py | `7f2c83f45169bc53bdc63029402d00bc070f9ceb` | `434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f` |
| N5 | control/run_training_parent.py（仅关联 blob） | `9e9066e6f9e1d5ccf28ac99880c1c72754becfc4` | `3b0eda69cd66abfb2aadad8a111b6219efda2e056c0039f6dd561399d0f3a85a` |
| N6 | control/admit_training_inputs.py（仅关联 blob） | `2ed1741f50ab7f60fd596972f9ec65c1b4657186` | `4ecc1028be1f29e9426be97b1f406ff9151ff9d4013cebf9b596469fa95cce74` |
| P1 | codex-rs/hepta-ndu/src/feedback_generation.rs | `bcd8beeacbada65810c9d2addbf37dcac64e1449` | `520f53dcbf8abf015602f0eaeb2835b5a300787b815716e33ba340e8c4fa5e47` |
| P2 | codex-rs/hepta-ndu/src/feedback_generation_protocol.rs | `1be2be0b3df960012025d8f7871afa2631d977c9` | `40ef09bcc845c94b5be0112d8af0fbdbf1049aa7392603c9cc6c521f94b025b0` |
| P3 | codex-rs/hepta-ndu/src/owner.rs | `1796ecb3ab677f69d9e1cfaa2917b290fd24a7aa` | `9cf51bf615f920702b9b64cbca13cded199b8f75c0af85de9dec0f14c3c1749b` |
| P4 | codex-rs/hepta-infer-core/src/native_control.rs | `de71aa4a4b75b46cff0f95a9adfd69dd6704bab6` | `eba55c1ef36ccfa0d8c283033df8b7c763fec817e501af653819820d3c8d6e58` |
| P5 | codex-rs/hepta-infer-worker-host/src/native_app_server.rs | `9879a974af05c094450fe4fe3c02335035fd23b1` | `219cf3c44c0787383509233057f479be66bc848bdb6ecaf1a68c7ac74319b795` |
| P6 | codex-rs/hepta-infer-worker-host/src/native_run_control.rs | `3fa347b310b5f00655d8ae0f0d83679763de0732` | `b16305ee9662776e9126f0070e25554a10c6ecd36911bc6188137d570b7482e0` |
| P7 | codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs | `a09659a2811107415306935ea6bb054d839289a2` | `1b2d0da1cf1177a9bc84354df0d036956ea06cf68b40157e033aa636d494b276` |
| P8 | codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs | `01f5f2095c414e8f56b011d017ba0af92b96394b` | `1a742055dbbc56e3818c1a2cf68cfe4a0e897b6b837e08dfc75959e28181a89a` |
| P9 | codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs | `53336447ef0547710f0dcde66e888f95e2b49f1e` | `e4a74934c3e346ed380273f4594f11651f9e718b3a075e98f133eb8df078af23` |
| P10 | codex-rs/hepta-agentd/src/native_terminal_capture.rs | `ddb47127755547b6f964e838f5a37ce503bf690a` | `98a40cc3fbbaca0826c8fa8445796e44aeb8eab386a877f35521b5601f2a7779` |
| P11 | codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs | `1ba49ba3a0a7cf900d2cd43cdfd460a2e131b3e4` | `e87743fe8484342beb620c694b3f77b98470f38d9b30b9c822fba87202a1a806` |
| P12 | codex-rs/hepta-control-plane/src/execution_attempt.rs | `1412ed76b1fb7ea8378cbffcc278ea1254c757a2` | `f7fcc3cbac3d4a8d2a33fde4f68a01339b15c25ceec63f42bc16362d8c67d9d0` |
| P13 | codex-rs/hepta-agentd/src/cell_terminal_cohort.rs | `fb6df7d37c6d9b715cc183a1a37052d44be97e46` | `5b0f3a3c544d6ea13390ac332888b5e5dc86da90244fef1840fb9680a24d41db` |
