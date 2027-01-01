# 固定主干 Rust NDU、neuron 与 ActiveOwner 接口语义审计 V1

## 1. 结论与范围

固定提交为 **06bd3a6b356f5027329b050ea0a1c2a24da4f2c6**，仓库 TrillionniumFoundation/hepta-private-ci。本轮全文阅读选定38文件，373,413 UTF-8字节、10,047行；27个人工组，最大484行。另全文读取根AGENTS.md，blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。完整路径、blob与读审范围见配套 READSET_AND_SCOPE_V1.json。这是有限接口审计，不是整仓语义审计。

**现有真实编码、投影、状态握手和有限控制组件可复用，但不能把现成 Rust generation/MP1 直接当成新 ActiveOwner 的完整 NDU 估值与执行闭环。** 最短接法是保留原持久 JointOwner/JointForward，将具有明确来源和费用合同的 Rust 特征组件放进 ActiveOwner 已付费的 provider 调用；完整估值仍由同目标、同信息、同费用、完整 continuation law 的提供者产生。CellHead logits/value/uncertainty 不是 P256 Q 区间。

ActiveOwner比较对象是独立455件源码包 c8444cc05bfe2654095eb9a081baee5b3a22f332，generation 2108228fdb08aa205366173445059923fad977644d3664b0364211d0537b304b，独立review 39bc62ad6afe443bea5a936c698b990138bf6b6d；不假定该候选已在本固定main安装或执行。搜索观察到后续默认分支3592f31160b76e54cc8d7ef9636b06363aa2a346，仅用于路径发现，不把06bd基线称为当前全仓。

0 AST/import/模型/候选/参考/fixture/测试/H/provider/owner变更/Git ref写入。历史自然实验报告的数字本轮未重新收取或验收。源码存在、导出、readiness或旧报告不能替代新实际调用证据。

## 2. 已有真实接点

| 接点 | 已有代码行为 | 复用范围 |
| --- | --- | --- |
| MultimodalF32BindingV1 → MultimodalStemProjectionV1 | 完整tensor id/rank-1 shape/F32字长/模型与generation校验，F32→Q24和完整affine投影 | 严格数值输入；不包含tokenizer或原始音视频decoder。缺失模态零填充同时保留mask，不能当已知概率或已完成输出。[S10][S13] |
| encode_multimodal_for_cells_v1 → SharedEncoderOwnerV1 | 对声明encoder调用一个真实driver，校验返回request/input/feature，多个Cell共享Arc | learned兼容性、当前owner准入、物理费用、失败留存由具体driver/caller建立。[S12][S18] |
| CellHeadV1::evaluate | 有限Q24 affine action logits/value/非负uncertainty，严格encoder/generation/cell绑定 | 不是完整动作Q区间或自然置信界；最大action width16不表示真实动作目录已接。[S19] |
| Population::evaluate | 实际构造SharedEncoderOwner并调用CellHead | 该CLI的driver明确是IdentityEncoder，原样返回输入；Cell名字不增加HCSN/记忆语义。[S26] |
| EventStemDriver | 独立expected frame/context校验；完整hidden行经原PinnedQ24Projection/cache/SharedEncoderOwner | 原生桥已经存在，应复用。它是split-body/head消费者，不在Rust运行body；配套echo/negate CellHead的value0/uncertainty1是明确数值夹具。[S27][S28][S29] |
| F32PortfolioSessionV1 | 真正Encoder返回分四块latent，选择经过原MP1 joint wire/evaluator，确认已产生的四份字节输出 | 真连接但固定MP1 profile；没有自动证明joint law、decoder或ActiveOwner收费语义。[S30] |
| finite generation/completion/execution | 有限模型求解、begin扣声明units、pending/观察后继/停止事件 | 可复用有限状态和握手设计，不是原Python持久owner或完整物理策略证据。[S03][S04][S15] |
| information_action | 共同KEEP、条件信息价值、reserve→observe、unknown/overrun保留 | 同单位/同目标的条件经济比较；单utility轴Q32，不是implicit moment-NDU或原owner持久扣费。[S07] |

两个Cargo默认features均为空；hia-native是显式路径。native源码确有原ABI完整返回校验，但不等于本次实际调用成功。[S01][S08][S11][S14]

## 3. 效用、数值和动作域的实质区别

### 3.1 finite generation 不等于本次 moment-NDU

GenerationUtilityV1只有ExpectedValue和固定risk_aversion的Entropic。值是F64点；emission utility在[-1,1]；probability严格正，行和以1e-12容差检查后按观测和归一。最多256状态、32 horizon、8 refinements/state、16 outcomes/action、4096 budget units，并有table/work门。completion改变的是“当前尚不能emit但全部分支可完成”的可行性，没有更换风险算子或添加向外误差。[S03][S04]

Active ActionBound为整数P256：-9·2^256≤lower≤upper≤0，bit_length≤260；完整目录同序，选择最大lower，gap=max upper−selected lower。[A1] 不能将Rust浮点点值包装为两个相等整数端点，声称已得严格界。

这也不是只差数值类型：共同费用0，A确定为-17/32，B等概率取{-1,0}，β=1/2、M=1。ExpectedValue选择B；moment CE(B)=-√5/4，CE(A)=-17/32，因5>289/64，moment CE选择A。相同严格增的h逆保持这次序差异。这个反例只做代数，没有运行求值；未证等价的entropic目标也不能沿用原objective digest。

### 3.2 MP1已有真实joint evaluator，但其profile必须保留

MP1固定budget_macs=351232、init_macs=3584、max_refinements=2、decoder_macs=[6656,69632,53248,200704]、refine_macs各8704。五行是EMIT和四REFINE，F64比较用1e-12近似并列规则。EMIT不是Active全体STOP→cleanup→close→交付，也不是H36的TAIL。[S31]

JOINT_CHOOSE_V1实际调用FrozenJointEntropicTargetV1、fit_joint_transition_model_controlled_v1和evaluate_joint_action_table_controlled_v1。上限32 samples、16 continuations、4KiB wire，每个eligible action必须有样本。函数内部创建WorkControlV1::new(2000,133)，并明确结构工作不含allocation/hash/clone。它没有同一Python Work累计/绝对deadline入口；controlled名称不能消除此差异。[S32][S33]

F32PortfolioLayout把caller给出的encoder MAC上界与投影参数数合计限制在3584；该声明不是实测。refine时可真实调用整个encoder，再仅提交被选latent块；各模态可能来自不同encoder调用。因此来源、其他块语义和全forward费用都必须保留，不能认为只算一个块。[S30]

### 3.3 原源码已经明确“握手不等于完整策略证据”

generation_execution_evidence保持八个缺口：冻结policy/target、dispatcher目录、可见观察认证、完整反事实joint count law、实际MAC/path budget、decoder bundle、root moment/数值证据、durable executor receipt。Sealed后仍非空；F64 words不附数值界。这段源码应直接复用，不能在新文档中删去。[S16]

generation_rollout只把完成rollout TSV的task utility/risk/modeled units/measured seconds送入已有policy evaluator，没有动态求解。其uncertainty传输字段为0，不证明总体无不确定性；一条发生路径不能当该策略的期望lower，离线观察成本也不能忽略在新的在线选择目标之外。[S17]

## 4. HCSN真实版本分界

| 源码 | 实际域 | 接入限制 |
| --- | --- | --- |
| IntegratedHX model.py | 固定BASE HX，width8，F64 byte embedding→opposed renewal→positive theta memory；33 hidden列，256 logits；可显式携带state | 不含Active动作/owner/完整条件输出law参数。state=None确实重置，不能在连接时偷偷换历史语义。[S34][S35] |
| probability_revision | 已实现amplitude_edit、simplex projection、正smoothing和probability ridge；fit.py实际调用 | 正确逆link已经有源，不应重造或报告完全缺失。CE logits与centered-target field需不同head-kind；原IntegratedHX.forward只返回logits，不自动认证caller的概率解释。[S37][S38] |
| hcsn_shadow_readout | 固定7features/F64 flow，接受LegacyStepInitialActiveRisk，拒另一physical-risk convention | 不是33feature HX/theta checkpoint的通用loader，仍为shadow/DENY_ALL。[S21] |
| hcsn_pen_phase | HCSNPD01、24cells、8×2 PenDigits、F32、10logits、逐次重置 | 与自然byte或四模态profile不同。[S23] |
| hcsn_qvi | HCSNQ001、8cells、active/age有限体积Euler、真实FIFO age/reset、新边界坐标回注，5输入与10logits | 存在实质状态算法；θ影响boundary不等于已接Active generation action和完整joint output law。F64质量诊断不是P256全域证书。[S22] |
| lattice/three-step stopping | 固定二元law、belief/state/观察计数、费用区域、canonical artifact和exact ratios | 可复用clocked state/目标绑定；不是自然HCSN学得的通用停止policy，advance不认证观察发生。[S24][S25] |
| native event bridge | steps×32输入F32字、完整hidden和ACT、checkpoint/source/profile/session/事件区间/前后状态 | 可消费同一已声明frame，不能伪造ACT标记接HX33/256，也不能把保存frame说成本轮运行body。[S27][S28] |

原HX报告已明确 centered smoothed hard-label log回归再softmax的population偏差，以及已使用测试池/固定窗口范围。既有link修复、可导输入路径或更好的proper score，都不能单独证明P(a,s'|history)自然校准，亦不能把风险最优actor report当proper-score predictor。[S36] 本轮未重新验证该报告的实验数字。

## 5. 最短共享state/action/objective接口

真实挂点是Active planning.py的provider.evaluate(raw, same_work, partial, checkpoint)：位于第二笔原wait admission回调内。第一笔wait已提交固定planning tariff；provider返回后核同一Work/计数不回退，Journal预留内保存原request/bounds/evidence，第二笔complete后核实际frontier才返回。[A2] 因而最短连接不需要第二owner，也不需要替换choose。

| 必须保留的Active字段 | Rust现成材料 | 尚需的真实接缝 |
| --- | --- | --- |
| Target完整12 identities：task/objective/terminal/state_encoding/information/continuation_family/law/calibration/provider_source/parameters/weights/price_source | encoder/checkpoint/source/profile/target/dataset等部分digest | 完整同目标映射；hash相等只证声明一致，不证明自然校准。[A1] |
| 原canonical request与request_digest | request_id/input_digest/generation/encoder_digest、Event Context | 原字与缩减feature身份同时保存，不用后者替代原request。[A2] |
| pending_ticket、owner_pending、expected committed epoch/revision、actual complete后frontier | Rust local snapshot/session/version/latent | 原JointOwner唯一扣费和事务；Rust仅提供值/观察，不另扣MAC或伪造当前owner。 |
| 全部合法宏和完整continuation、预付wait/失败/cleanup/close/delivery费用 | Emit/Refine或MP1五行 | 目录、顺序、时间与收益重新版本绑定；五行数量相等不构成等价。 |
| 同点P256 lower/upper、原完整evidence≤65536B | Q24 scalar、F64 estimates、raw words | 原同目标求值和严格外包围；编码转换本身不是数值证明。 |
| Work.units/calls/attempted_units、绝对deadline、library counters、partial/checkpoint | driver attempts与request-local WorkControl | 所有Rust计算及转换纳入同一上层reserve/末检查；不能new/reset Work。 |
| Domain覆盖真实post-wait及action initiation | generation/lease/expiry、神经dt/观察计数 | 物理墙钟变化下law/价值适用域；不能拿token dt或QVI DT抵消provider耗时。 |
| KINDS=(text,image,speech,video) | F32 canonical=(text,image,audio,video)，MP1 owner=(text,audio,image,video) | 显式排列及speech/audio真实tensor/decoder语义；禁止只按位置重命名。[S30] |

### 建议最小增量

1. **版本化feature handoff**：复用已有严格F32/投影/SharedEncoderOwner，绑定原owner已提交成员state、完整输入布局、checkpoint、normalizer和head-kind；不同frame/profile明确新版拒绝门。没有该producer来源时拒绝，不能用IdentityEncoder或历史ACT夹具充当新真实HCSN。
2. **完整valuation provider**：接受未经删减的Active raw request、同Work、partial、checkpoint；调用已有同目标P256算术并产全部合法宏的界。缺真实complete law/可见历史/费用或数值覆盖时返回具体缺项。不得把已读Expected/Entropic/MP1路径悄换成原moment目标，也不把CellHead scalar升级成区间。
3. **保留原commit**：BoundFamily只做同目录条件选择，执行回原JointForward。原prepay/dispatch/STOP/cleanup/close/outbox和失败前缀不变。Rust观察视图不授予dispatch，不重置余额或epoch。

这三项是有限接口建议，本轮未写替代solver、runner、provider或新测试。边界一已有实际数值消费者可复用；边界二的真实内容/law生产义务尚未由所读源闭合，不能靠再加字段或一个prepared布尔标记关闭。

## 6. 条件效用界与不能升级的结论

若同一真实post-paid state、同目标、完整受限目录的所有Q_a共同落在[L_a,U_a]，选择最大lower的a_hat满足 max Q_a−Q_a_hat≤max U_a−L_a_hat。Active的完整费用已经在Q里，不再重复扣tariff。[A1]

这是等待后的条件family界。要覆盖等待前初始问题，须将planning transition的真实成功/失败、时间和全部费用通过同一backup复合，并同时比较正式immediate_stop。未来重规划不自动继承被冻结continuation的lower；要执行原continuation，或另外证明可见历史上的替换保证。共同事件、P真实性、费用和provider适用域仍是前提。[A3]

固定graph/policy与未知自适应控制不是同一域；F64 positive-probability tables、mask零填充、caller digests、观察后单轨迹均不能补全这些前提。旧finite cap不能扩成H36的2478状态/36层而声称仍在原256/32域，旧MP1两refine也不能承接Active36轮。

## 7. 接入前的实质缺口

- I1：选定并绑定一个真实HCSN/decoder/head/frame，不混Legacy7、PD01、QVI、HX33/256。
- I2：取得同目标完整action-conditional joint law和可见continuation；预测logits不是物理P。
- I3：取得原moment-NDU的P256 outward值与完整费用，不用Expected/Entropic近似替代且沿用旧identity。
- I4：保留Active原受限目录与immediate STOP；不能将MP1 EMIT或H36 TAIL改名。
- I5：同一累计Work/绝对clock/partial原件；逻辑工作、四轴、固定utility tariff和实际耗时分开。
- I6：原durable owner真实pending→complete/fail、当前frontier、outbox保留，不增加镜像扣费者。
- I7：保留predictor properness与actor risk目标区别；已有link修复不等于自然控制校准完成。

没有发现必须修改这38个冻结文件的孤立源码缺陷；以上是不能宣称“直接集成完成”的具体边界。对未审全仓不作不存在证明。最小后续验证只需覆盖真正新增接口的wrong-profile/head/axis拒绝、原request/frontier绑定、完整目录含STOP、same Work不重置、driver已尝试后的失败保留和同目标P256对齐，不重复旧训练或既有大套资格。

## 8. 审阅与恢复记录

本轮先按固定Git对象读源和独立SHA256元数据，全部38文件全文完成后functions缓存被运行时重置；手工阅读记录与已冻结Git原件未丢失。随后只按同一blob恢复元数据，不再调用源码。一次猜测probability_revision/link.py得到404，已用固定目录的实际probability.py纠正；一次fetch文本被metadata代码误当API JSON解析失败，无科学执行。搜索最多30项仅定位，未用缺少搜索结果证明全仓不存在。

原始全文与逐文件身份均引用Git对象；该审计不生成全仓新副本、不修改source/ref，不把后来的3592f311增量算入06bd固定范围。Active V4最终独审原件保持。

## 来源

[A1]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/64cb31b7bb8dbfd2a753bcac76d53a5939275330 "Active V4 contract.py"
[A2]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/6857da328dd4befbce7cf261d7d4c67c81e6218f "Active V4 planning.py"
[A3]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/b50845d084d874c8b63fae25f18fc51e4335f045 "Conditional active-owner utility note"

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/Cargo.toml "codex-rs/hepta-ndu/Cargo.toml; blob 1505da9e0c55612627997a47585de7e13a05ffec; 44 lines"
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/lib.rs "codex-rs/hepta-ndu/src/lib.rs; blob f91f50c8ad9b0548fe649f7bbbffd06fa407186e; 284 lines"
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/generation_control.rs "codex-rs/hepta-ndu/src/generation_control.rs; blob 1d6a769fc426065b2b838de4aa944efea7309adf; 300 lines"
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/generation_completion.rs "codex-rs/hepta-ndu/src/generation_completion.rs; blob 1046258e8c2beb9de15554bda516b65133033b02; 229 lines"
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/feedback_generation.rs "codex-rs/hepta-ndu/src/feedback_generation.rs; blob b1527e55fef8593e69503872be3f1fa254d51819; 319 lines"
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/feedback_generation_protocol.rs "codex-rs/hepta-ndu/src/feedback_generation_protocol.rs; blob 74bfcb1bb6d57400f3b8d15b1a24669f5ed69b49; 226 lines"
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/information_action.rs "codex-rs/hepta-ndu/src/information_action.rs; blob a2fff133e3a1ef65b6a353a8700a6e0f3a90c553; 484 lines"
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/Cargo.toml "codex-rs/hepta-neuron/Cargo.toml; blob 014469bec9216b0a9441137b56eb10e5c0e6daa7; 53 lines"
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/lib.rs "codex-rs/hepta-neuron/src/lib.rs; blob d01f444e88c328b3cbfba439dcf6e8dc194d4735; 515 lines"
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/multimodal_f32_input.rs "codex-rs/hepta-neuron/src/multimodal_f32_input.rs; blob 39120632b94243e9f3ab900c29b1f9fc2d3dbeca; 385 lines"
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/multimodal_f32_input_native.rs "codex-rs/hepta-neuron/src/multimodal_f32_input_native.rs; blob 174ee1ab9a5779c980e5160b9988120549772421; 91 lines"
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/multimodal_shared_encoder.rs "codex-rs/hepta-neuron/src/multimodal_shared_encoder.rs; blob fc3bed59b6947dd0f5271090e471dc32b7d594e7; 105 lines"
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/multimodal_stem.rs "codex-rs/hepta-neuron/src/multimodal_stem.rs; blob 6278e36bf76430a19a3a91a9097afdcc3a4ce9a2; 654 lines"
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/multimodal_stem_native.rs "codex-rs/hepta-neuron/src/multimodal_stem_native.rs; blob cd320955516be15fbd22ca69e191aeac4c7346f8; 85 lines"
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/generation_execution.rs "codex-rs/hepta-ndu/src/generation_execution.rs; blob 957de9634f35ff71f2e972c4b9477b24fa74fe4d; 331 lines"
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/generation_execution_evidence.rs "codex-rs/hepta-ndu/src/generation_execution_evidence.rs; blob 930fede60066127dd6326726323a81dcadde0a5b; 244 lines"
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/generation_rollout.rs "codex-rs/hepta-ndu/src/generation_rollout.rs; blob abf18e6da5af97fe5960c1a73e278a465f2dcd9d; 335 lines"
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/shared_encoder.rs "codex-rs/hepta-neuron/src/shared_encoder.rs; blob de693d7e60bbee25ce132f63c6c93d643e65f5a7; 361 lines"
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/cell_head.rs "codex-rs/hepta-neuron/src/cell_head.rs; blob 43e2259fd71a000c953cad69b85f024e506de1e3; 362 lines"
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/f32_q24_input.rs "codex-rs/hepta-neuron/src/f32_q24_input.rs; blob 9c7592eda0d4db24703ce66de240238bd818089a; 80 lines"
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs "codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs; blob 389e84e44733deb36caf15af18ac4ae9c0c46554; 381 lines"
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/hcsn_qvi.rs "codex-rs/hepta-neuron/src/hcsn_qvi.rs; blob 2494aed61430e9b3b712dd669d8b1e8de253cc67; 541 lines"
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs "codex-rs/hepta-neuron/src/hcsn_pen_phase.rs; blob 74946f3a54486a8d9f191001baa418d0e1bd1ea7; 219 lines"
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/hcsn_lattice_stopping.rs "codex-rs/hepta-neuron/src/hcsn_lattice_stopping.rs; blob b88afd335c0bbcb4a893c276b2a67dfe3ae7b4b5; 305 lines"
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/hcsn_three_step_stopping.rs "codex-rs/hepta-neuron/src/hcsn_three_step_stopping.rs; blob 04b0913e731943760aa4b316470943e3422bbb0b; 382 lines"
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs "codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs; blob f8ccc8057eb200f8be88d5607e53005ccb2312cd; 183 lines"
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs "tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs; blob 5e5301d6530713bafe41e44387b647f5426dd0ab; 214 lines"
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/editing_continuation_20261228/native_bridge/rust/wire.rs "tools/hcsn/editing_continuation_20261228/native_bridge/rust/wire.rs; blob 70f5ef218539171689ae503d54c173e52c1ee259; 175 lines"
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs "tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs; blob 28e5ff46bda06141b5e889ff496ee769787f6e24; 199 lines"
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/modality_portfolio_f32.rs "codex-rs/hepta-ndu/src/modality_portfolio_f32.rs; blob ca99ddbcb2f82cb0ad369ed946f747a2e3e92d50; 359 lines"
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/modality_portfolio.rs "codex-rs/hepta-ndu/src/modality_portfolio.rs; blob 77ca11e896ac535f2948a6bee5b2a07d3601f1d5; 427 lines"
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs "codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs; blob 1fd6e1bd012eef1b2d95913a97a76cdc2aa79d8d; 234 lines"
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs "codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs; blob f331c23fc0684cb283995355b51fa4f51fb98386; 247 lines"
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/integrated_operator_20261229_r2/model.py "tools/hcsn/integrated_operator_20261229_r2/model.py; blob 91637a2891732695fad9aef0a2187a16f4976c4f; 200 lines"
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/integrated_operator_20261229_r2/PROTOCOL.json "tools/hcsn/integrated_operator_20261229_r2/PROTOCOL.json; blob 60669fa43427fd69c84de45f95a8597e68261a56; 92 lines"
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md "research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md; blob 9ee069c8ee8a1bf1fe65a72fe8d8b594c03c6486; 175 lines"
[S37]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/integrated_operator_20261229_r2/probability_revision/probability.py "tools/hcsn/integrated_operator_20261229_r2/probability_revision/probability.py; blob 35fd50b4ea84abd823878392de9dfef0bccf502b; 103 lines"
[S38]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/tools/hcsn/integrated_operator_20261229_r2/probability_revision/fit.py "tools/hcsn/integrated_operator_20261229_r2/probability_revision/fit.py; blob 7979abfb654acf1c5738e3f9363ac44783d038ac; 124 lines"
