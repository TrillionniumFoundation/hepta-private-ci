# NDU / encoder / HCSN / HIA：固定版本 blocker 映射更新

## 结论与审阅范围

当前 main 已有真实 HCSN 编码器主体的一阶反向训练、冻结选择后的 HAR 测试，以及实现原 SharedEncoderDriver 的 Rust EventStemDriver 消费桥。“全仓没有 encoder backward”或“具体 driver 只有 identity/fake”已经不是准确描述。可以复用这些实现，避免新造空接口。

仍需闭合的是：把该真实 encoder 的参数、前向 tape、反向与研究分支的固定 NDU 目标、graph terminal credit、同一私有账户、真实动作来源/公开历史、正式部署 owner 接成同一受审路径。现有 HCSN CE 训练不等于 CLIP encoder 更新；保存帧的 Rust 消费不等于 Rust body 执行；有限 HIA 标量资格也不等于完整浮点训练后端。

本轮由 /root/repository_audit_v3 只读执行：0 H、0 Rust 编译/测试、0 模型/科学参考入口、0 普通 refs 写入。只解析保存 JSON、比较源码与 Git 身份，没有重算模型结果。最终仅封存不可变 Git blob。本次选定全文阅读28件/368749 bytes；目录覆盖、源码审阅、保存结果核对、原实际执行分别报告。完整22197文件身份扫描绝不称逐行语义审计。

## 1. 精确版本关系

| 读域 | Commit | Tree |
|---|---|---|
| main，首次与末次读取一致 | dcf21de7635ae7f295f87748bee040bc49f62bd5 | 16c1932916813ff7e862020b65a6b4c37a8dace2 |
| 固定研究源域 | 7be9dec1ac33cd86ea544ad78f3370027585b53b | 4054d6856f815ddd694c76aa2bc45e1628d5d62e |
| 原 native 父 f796 | f7969f7b26c5d927761b0ef53bb3f32da122d9fc | 975505f86e1c056a4aa59b9ba92812a4ee29e440 |
| 共同祖先 a09 | a09f6a410113eea200c5d4651d1c61d8dc7e0fea | fd057bde6e18e0f4f7029708367744ac927b849a |

Git compare 为 diverged。f796→main 的 main ahead26/behind103；main→7be9 的研究 ahead142/behind26。前一 compare 达到300文件API上限，不能用其文件清单证明完整差异；本报告另外读取完整根树与相关子树。

a09→main 只有 .github、research、tools 三个根 entry 不同。main 的整个 codex-rs 树仍为783ff0acc9bbb8b7323cf9403fda3ee2b4754878，与a09完全相同。故 main 没有在共同基线之后另加生产 Rust NDU/encoder/HIA；这个树身份结论不否认基线中的既有实现。

tools 仅 hcsn 变化。旧/新完整递归目录为1407/1474 entries，均 truncated=false；逐文件得到61个变化：58新增、3修改、0删除。3修改是 sequential_preserved_edit 的 README、preserved.py、test_preserved.py。research 仅新增 hcsn_continuation_20261228 和 hcsn_rollover_review_20261228，其余原子树不变。新HCSN实现因此尚未自动进入固定研究分支。

研究7be9的codex-rs树为62cef526f9d3831d12511c4a0f68275d04087133。相对f796仅 hepta-ndu、hepta-neuron、v8-poc 子树改变，Bellman仍178eabb7c91f29794bef2131f515d2a60ceed714。实际final14 CAPTURE的全部14件 git_blob/mode/bytes已与7be9完整目录逐件核同。没有把后来仅文档/证据head自动替代固定源域。

本包包含完整树原件、直接根差异、61件清单及14件对照。未另审所有 .github 工作流或重新查询 required CI；正常本地资格不等于当前 GitHub required checks 成功。

## 2. 研究分支已经闭合什么

### 2.1 真实冻结特征到 native Head

前次本代理实际同行包为2937438f054152d53e8bce836f1e49286eef46af（628661 B / 73bbc7ecc703e1d78c744a6e920f39531dca7cf0116ea91c559df58b5523bfa8）；原实际 d6d6da7032a2863d3cb1456aefcc095860309f1c（1415246 B / 13d6a78c378715c7f6483d4963350d8d28c64d9a076f259a776dd92e12347edd）；final14 d8f6eec3eef257ef96ad896af9b5e272a5e72339（732580 B / 2a118078a213d1b16bd6a6543f255bfeed511efcd4509a5aca719fbad12fecc9）。本轮只核发表身份，不重放。

原闭合路径为：固定CLIP ViT-B/32真实保存特征，text/image各512维、packed2049；8train+8validation pairs，每split仅4独立image groups；固定quarter-Brier终值、单合法action、一个Riccati tick；仅TaskOutput、eta1/32、实际f32重载后验证。源码见[run](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/task_capture_run.rs)、[report](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/task_capture_report.rs)、[updater](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-neuron/src/task_head_update.rs)。

原字节复核10249初值均+0，4032变化全部TaskOutput，6149冻结不变；同账户实际174683467/200M，quote195842955。验证candidate lower=-570340925 > baseline upper=-570346604，保守gain5679/2^32；class errors仍4/8。四group平均quarter-Brier微降不构成大样本泛化。EligibleShadowCandidate不是正式采用授权。encoder更新0，无多action物理law/收益试验。

固定law/clock/C/P、theta只作用于leaf时，
J(theta)=Phi_E(-mean L(theta))，
grad J=Phi'_E(-mean L)*(-mean grad L)，共同标量严格正。
精确理想候选排序亦同Brier。这次可验证输入/seed/account/update/reload/validation功能接合，不能区分NDU与直接Brier方向优势。区间seed、midpoint、逐坐标限制和实际f32程序不自动继承robust descent；parameter midpoint proposal与terminal loss唯一Q32舍入是不同门。7be9已修正旧“gradient interval必须映射唯一rounded word”文案。

### 2.2 有限图和来源边界

当前[graph](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/riccati_graph.rs)内部计算continuation，要求完整declared legal catalog；公共信息/pending/eligibility/P/clock/C分别绑定。state_id不证明充分状态；逐节点矩形策略的保证不自动适用于参数共享actor。

[validator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/riccati_graph_validate.rs)要求V1同action所有child clock=parent+共同duration，Cchild=Cparent+共同fee。一段service无中间披露；随机完成/survival/reset/信息时点必须用合适显式状态或版本化cohort表达，不能先按私有duration分别flow。既有EpisodeWorkAccount、graph/affine/Head credit和首错前缀可以复用；结构work不是实际支付C或物理时间。

本轮全文核[joint model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)：全局evidence/sample唯一、exact(state,action,next_state,outcome)、完整count/source保留；16,384 samples/1,024 atoms，精确质量是count/M。公开Q32 probability只是近似。predict与BorrowedJointPredictionV2.into_owned_prediction均synthetic=true、DENY_ALL。TrustedShapeOwnedV2从私有Estimate先取可信shape、按真实owned clone计费，没有免复制或接受detached公共prediction。原source没有duration/reset/innovation字段；不能跨age重命名同evidence再fit。

本轮全文核[cohort source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/cohort_event_source_v2.rs)：独立保留duration、public mark/next-state/paid fee和private audit join，FrozenSource无公共构造/Clone/receipt导入。当前profile是committed action/held context/Done-StillPending；Unknown、RightCensored、Hidden/Missing metadata拒绝，OtherSignals不自动支持。仍明确synthetic/DENY_ALL。已有V2随机Done fee估值不能被误说为全无随机费用能力，但public声明/hash不等于真实观测认证。


## 3. main 新增的真实 encoder backward / HAR

### 3.1 具体可复用实现

[models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/event_encoder_task_20261228/models.py)为hcsn_full建立9输入、width64、2层LinearWorkStem，mean/std/last池化192维，6类readout。只有frozen-head/ridge臂冻结body。[fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/event_encoder_task_20261228/fit.py)的非cached分支实际model(x)→cross_entropy→loss.backward()→clip_grad_norm_→AdamW.step，记录body/readout backward与optimizer尝试/完成。DCT规则是初始化，不能称已经注入一般知识。

[stem.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/linear_work_scan_20261228/stem.py)复用真实HCSNStem/Block；[scan.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/linear_work_scan_20261228/scan.py)实现_RenewalAdjoint，保存系数/状态并把一阶反向返回db/g/rb/da/ra及初态，由实际矩阵图继续传播。它是reverse-mode BP，不是BP-free；@once_differentiable不授予高阶梯度。系数可依输入/learned matrices，不能依同层前一状态。树扫描浮点结合顺序不同，不声称bitwise sequential等价。

| main固定源码 | bytes | SHA256 |
|---|---:|---|
| tools/hcsn/linear_work_scan_20261228/stem.py | 1968 | 85d35a2f23c0d4ea72e10fa9e60d5f0227a71656a4654153b07fb35dd0581ff3 |
| 同目录scan.py | 4689 | 322f81cda5dacd595b13de14c6253fcb03bdc5156d2959c5a74efea543e3afcb |
| tools/hcsn/event_encoder_task_20261228/models.py | 6019 | a2dac81d8cb60938ff4a4f42854d28617dfcbba3fb03c6aba3b51f96400785a3 |
| 同目录fit.py | 4319 | 14561827650a979ca9c87e7874e2455389dec7e3eeb356907a065aa613a32b53 |

### 3.2 保存实际及其范围

全文读取[SUITE.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_rollover_review_20261228/har/SUITE.public.json)、[TEST.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_rollover_review_20261228/har/TEST.json)和[HAR_SAVED_REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_rollover_review_20261228/har/HAR_SAVED_REVIEW.json)。24阶段是qualification+21fits+freeze+test，原记录均complete/rc0；21 arm/seed唯一、全部完成。原保存审阅458checks通过，本次只核原字段和身份，没有重新计算logits。已读7件核心source/protocol SHA同时等于上述三份实际来源记录。

任务是UCI HAR 9×128传感器窗口/6类；train/validation/test为5646/1706/2947 windows、16/5/9subjects。该数据此前已在仓库出现，不是新盲测。源流程先冻结selection后开test可复用；已经查看过的test不能再冒充下一候选的untouched final test。

| 臂 | 原test平均accuracy | 原完整fit median秒 |
|---|---:|---:|
| HCSN full | 87.648456% | 112.960031 |
| GRU | 87.761565% | 39.610950 |
| Transformer | 86.539984% | 36.857190 |
| LIF | 84.311729% | 54.588510 |
| HCSN ridge | 84.390906% | 6.630902 |
| HCSN frozen head | 73.509784% | 8.685874 |
| Raw ridge | 75.364778% | 2.469670 |

原结果见[HAR_RESULT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md)及上述完整JSON。HCSNfull本例高于ridge约3.26个百分点，略低于GRU，完整fit慢于GRU/Transformer。不能称NDU胜BP、全模态或time-to-target优势；3seeds不是未知任务分布置信区间，确定性ridge重复不算3个独立feature realization。

实际设备AMD Radeon890M、Torch2.13.0+rocm7.14.0、Python3.14.4；cuda兼容API不表示NVIDIA。此HAR模型、CE目标、工具链、预算与CLIP冻结2049特征及Rust私有200M账户不同，资格不得互相转记。

## 4. main 新增 EventStemDriver→实际 Rust 消费者桥

[Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/editing_continuation_20261228/native_bridge/rust/Cargo.toml)是独立workspace capsule，经path dependencies调用原infer-core/neuron/types；没有改变main生产codex-rs树。

[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs)确实实现SharedEncoderDriver；[wire.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/editing_continuation_20261228/native_bridge/rust/wire.rs)核完整frame/projection pin、checkpoint/source/profile/session/generation/cursor/state/shape、原u32 f32位型和有限域；[consumer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs)实际调SharedEncoderOwnerV1.encode_for_cells、PinnedQ24ProjectionV1、CellHeads。输入digest保留因果输入和版本上下文，frame pin另绑定output/after-state。

| 目录tools/hcsn/editing_continuation_20261228/native_bridge/rust/ | bytes | SHA256 |
|---|---:|---|
| Cargo.toml | 490 | d060ea76f4c01cbcdb95fd170746027bb2bf9ae41613bdc963bf019578a5d798 |
| lib.rs | 8240 | b0ade5263e79ec2ac0b171a16bd7d6c5bb311dd82211db6932a4d34e92ad233e |
| wire.rs | 5506 | 3be00976432c0ee576d293a2252ba6a5f7e5035a0b00cc0ff6f9953fb698f728 |
| consumer.rs | 7466 | 74f953b470dbaa4d278cd063aef3f2edb22f257865ba5bd533af25b1e9d4d9e5 |

本次4件源码与原EXECUTION前后pin均exact；[stdout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_continuation_20261228/editing/native_bridge/native_qualification/stdout.json)的SHA等于[EXECUTION](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_continuation_20261228/editing/native_bridge/native_qualification/EXECUTION.json)，45checks/16rows保存记录通过。16rows各有once encode/project、同allocation、DENY_ALL及revoked/stale/wrong-generation拒绝。8fresh-tiny rows来自先前实际CPU body producer，8saved0.1B是旧证据重放；native资格本身new_body_executions=0。最大f32误差分别1.1920928955078125e-7/4.172325134277344e-7，只是有限资格。

因此可以复用full-pin decoder/projection/cache/fencing接口；不能说此Rust consumer执行HCSN主体或backward。它无NDU EpisodeCounter接线、普通产品路由和真实任务head；echo/negate、辅助value/uncertainty fixture不构成效用或law。旧agentd HCSNPenPhase与当前两状态renewal stem也不能仅凭同名合并身份。

main还增加有限编辑会话/下一generation迁移与保存状态续算研究，见[CURRENT_CAPABILITY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_continuation_20261228/editing/CURRENT_CAPABILITY_ZH.md)和[bridge integration audit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/research/hcsn_continuation_20261228/editing/native_bridge/INTEGRATION_AUDIT_ZH.md)。固定body/保护键/单会话范围可以复用；不推出任意旧任务保持、分布式owner或主体语义容量。物化大参数数不等于获得相应知识量。


## 5. HIA当前分层能力

完整Root只读发现855c6e317a5c3d06fbe75185523450c710891eb5（50966 B / 3632c1d5e4ebba3410e296f3cd1dd7d2823405aa8972082457e4ada8701126b3）含3原工具响应，0target/compile/adopt。catalog为e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9；manifest为e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53。

canonical_core_to_machine_refinement仍unsupported，whole_native_delivery_qualified=false。有独立exact retained object/ELF的受限unsigned scalar单函数/小型acyclic calls校验，保留caller/loader/solver假设，不升级为通用lowering正确性。frontend/parser/renderer及compiler worker仍hosted Python；x230 native_helpers=true，selfhost compiler/delivery/execution=false。配置读取不是worker或installed identity probe。

main的runtime/HIA_NUMERIC_CAPABILITY_REVIEW.json与当前catalog/manifest一致：54个integer/bool等声明opcode，没有完整f32/f64算术/矩阵/exp/log/sqrt emitter声明。历史真实F64 payload字节事务、head196 commit/rollback、Q24/Q56 scalar kernels是实际有限能力，不能说“HIA完全没有F64”。独立Rust CPU F32 Linear API也不是HIA emitter。

已保存Q24 renewal6426状态对/12852返回可按原范围复用；本轮只读报告。runtime回报fresh Q56五义务由Root接纳9dd94066b73eb1fbb300366a910fe8f835143b39，本轮未重读proof全包，故该条是消息级证据，不替代官方manifest。完整浮点Head/body VJP编译、训练pipeline、自举宿主仍开放。

## 6. 更新后的blocker表

| 接缝 | 已闭合范围 | 仍需完成 | 可复用 |
|---|---|---|---|
| 有限NDU图 | declared catalog、内部continuation、counted law、区间/同账户 | 真实law和公共充分状态；固定图不等于自然环境 | graph/count/validate/account |
| Native Head | CLIP保存特征→固定seed→TaskOutput更新→reload→validation gain | encoder更新0；4groups；单动作同Brier方向 | final14实际源码/assessor |
| Encoder backward | main HCSN真实一阶主体BP及HAR实际 | 同NDU目标/seed/参数tape/预算；CLIP本体BP未做 | models/fit/scan |
| Encoder→Rust | EventStemDriver调实际owner/projection/cell | 保存hidden消费，不含body/backward/产品route/同account | full-pin frame/generation |
| 多动作NDU | synthetic求解、strict menu、既有owner fences | generation/evidence/stop质量/费用/duration/披露/law admission | account/cohort/receipt |
| Done/partial history | V2同源age membership与随机Done fee估值 | live完整prepay/partial sink、共同next instant实测/trace接纳 | cohort及未执行prefix-trie |
| 正式部署 | 原owner授权/generation/lease/revocation | 新encoder/NDU接FinalUse/retention/controller权力 | 原owner，不以DENY_ALL当grant |
| HIA全后端 | 定点/字节事务/受限标量native证明 | 通用lowering、浮点body/training、自举宿主 | 保留小核原资格 |
| 同预算优势 | 实际成本、不利baseline、失败记录 | work非GPU/IO费用；无全任务NDU胜BP证据 | 独立对照和heldout |

“未闭合”指本读域/证据的接合缺口，不声称全仓不存在同名类型。原generic owner真实授权链已存在，不同分支/profile/数据资格不能自由相乘。

## 7. 并行候选不提升资格

runtime最近原消息的32-source链仅PREPARE接受：f3f77faf56c7e32bcab8fbc696670e17f10c382c（1140273 B / c757e2e3fa3d0f448238762029676276c2abff12e0a9e46cd9333004a536cee5）；CALLER唯一job desktop/1a2bfd4991d-49c7-1095a，消息时无结果，TEST/FIX/FMT/CAPTURE=0。这里只保消息时点，后续由原dispatcher/H更新；final14不转记32通过。

ep的公开历史证明1644872290762e3d4b67c9626ce42eed473b65fb已发布；5核心27843c02117f7c08e78bd16078b7342f4dd9d431仍SOURCE_ONLY，tests/资源合同收口中。同trace私有membership避免跨age改evidence重fit，无live sink，同prefix next instant不共同即拒绝；仍synthetic/DENY_ALL，533bf仅post-payment committed-service。

本代理exact参考同行06b453c3400d119251d0773e68e623d17307bb47保持entry0。Root唯一执行b4eaf84 V2，actual a1f037ffbeeeb7c8d81171590c8883f3e38df28a报29checks/7预定拒绝全符。有限有理例不是live history/owner资格；本报告未消费任何参考入口。

## 8. 最短可复用增量

先选main已有HCSN参数/前向tape/adjoint，冻结新的明确profile，不复制body。HAR9×128→192/6类与CLIP2049/2类不兼容。将固定terminal assessor和同一次forward对应graph的真实leaf credit绑定，在桥内部生成logit/readout seed并接真实autograd，冻结参数revision、sample/group/split、graph/clock/C/P和tape；不接受任意外来cotangent后宣称global NDU。单动作固定law仍应诚实报告与直接loss梯度的共同正标量关系。

原私有账户还需覆盖Python前向/tape/backward/copy/序列化的预费与首错。HAR walltime不等于Rust结构work，不能未经界定宣称200M/10s已闭合或静默升帽。EventStem pin/状态/generation验证可复用，但body执行与漏失费用是新接线。重载、validation与最终holdout分开；已读HAR test及已用于接纳CLIP validation不能再叫新final holdout。采用必须经原owner/grant/retention。

真正可区分多动作NDU的后续先补真实事件source和filtration：质量、fee、duration、partial signals、stop进入原owner完整序列，共同观察时点和law admission先对上有限evaluator；末端joint law不可代整段过程，hidden row不可拆成可控节点，hash不可代观察证明。此处仅设计建议，不授权新运行。

## 9. 交付界限

本包保留25份Git API完整原工具返回、已存请求、28件选定全文与Git/mode/size/SHA清单、直接根差异/完整61文件变化、final14发表join、HAR来源与原实际结构join、桥4源/45checks/16rows/stdout接合、HIA3原工具及peer状态。15项显式身份/结构一致性检查全过；它们不是新科学实验，也不代替全仓语义审计。原“Action completed.”文本与完整structuredContent都保留。

main末读仍dcf21de；Root随后585599/3a7b6abc等head通知不更改本报告固定7be9读域。发布/合并须处理明确分支差异和资格原父，不能以文件存在或目录覆盖宣布全部产品/科学目标完成。
