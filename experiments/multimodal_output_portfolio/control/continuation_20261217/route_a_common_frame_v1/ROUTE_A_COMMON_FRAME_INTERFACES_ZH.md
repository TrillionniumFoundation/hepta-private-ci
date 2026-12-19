# Route A：共同数值状态到真实 Cell head 的最小接口

状态：接口设计稿；只读固定源码、手工推导和文本身份核验。未写产品候选、AST、编译、测试、训练、模型调用、H 或 ref。
基线为 research 7ff9f589df37f749516012f453e64ed727470555；共同 profile 正文为 0d4f2045212a49917e93d2b99a413f212f383826。
本稿补实际代码接点，不替换冻结 typed16 四臂、初始化、预算或 codec。后续实现须作为新的 source 评审。

## 1. 下一增量应具体做什么

先将真实 owner checkpoint 与已有 F32-word Cell 输入组成同一个有界 Q24 frame，并让实际 CellHead 的数值核消费它。
这补两个确定断点：现 BoundEncoder 忽略请求中的 checkpoint；现 CellHead::evaluate 只接受 SharedFeatureBatchV1。
第一增量应接原 enter_cell_step 准备路径和真实 journal fixture；不另建由自由摘要制造“已准入输入”的框架。
它闭合的是局部共同状态/数值核；真实 producer、同请求 scalar 返回/持久化、四媒体 decoder 与 NDU 消费还要具体接入。

## 2. 已有代码的可复用边界

| 原源 | 可复用 | 不能自动继承 |
|---|---|---|
| [S/F] 四个768→4 projector | 原words、ties-even、i128完整累加后向零除法、missing4 | 旧tanh16/present的输出及权重等价 |
| [C] F32WordCellProfileV1::bind | 时钟limbs、完整ordered mask、optional bytes、canonical observation | decoder字节语义，或checkpoint数值已经进feature |
| [O/T/B] prepare/enter | owner snapshot、frontier、definition、sequence、semantic/operation绑定 | caller自由snapshot的准入，或hash等于数值状态 |
| [I] inference control | admission、实时queue/deadline、同请求readback、原错误保全 | prepared budget永久有效，或Err等于零工作 |
| [SP] sparse_tick/decide_cell | 原递归状态、校准、allowed单选/abstain、owner CAS | 研究flow44→32→16或counts/16策略law |
| [H] CellHeadV1 | Q24 affine action/value/uncertainty核与范围门 | CellDecision已带scalar，或uncertainty已具覆盖率 |
| [SH/E/G] 旧shared数值桥 | 真head/evidence/Group转换、Q24→Q32和execution+queue | 任意CellDecision可改装成NeuronRuntimeOutput |
| [R/TR/CO] 研究源 | 明确冻结的writer/decoder规则和实际bytes反馈原则 | 原16列head可消费新状态，或生产worker已经实现媒体端口 |

这是已读接口的边界，不是全仓不存在其他实现的结论。

## 3. 共同 frame：原布局原值，加真实稀疏状态

记 Q=2^24；K为完整有序candidate数，C_d,C_c,C_p为三个冻结字节上限。原[C]宽度为
\[
 D=20+9+K+\sum_{j\in\{d,c,p\}}(2+\lceil C_j/3\rceil).
\]
保留原D项：stem16/missing4；观察时刻、deadline、remaining_micros各3个24-bit大端limbs；K个allowed位；三个presence/长度/原字limbs。
limb以原整数作为Q24 raw word，不能另乘Q；这种编码也不等于把90微秒当连续实数90。
None、Some(empty)、Some([0])继续不同；未知不能冒充Missing。三optional字段目前只存字节，没有decoder语义。
四媒体后续profile必须另冻结完成位、逻辑refine预算、decoder状态/prefix编码；名称或摘要不代替这些实际值。

建议新 recurrent 后缀：
1. checkpoint presence，0或Q；
2. temporal、activation、activity、threshold、eligibility，依此次序各n项；
3. checkpoint sequence:u64的3limbs，monotonic_micros:u64的3limbs，projection_count:u32的2limbs。
\[
 D_A=D+5n+9\le512,\quad 5\le n\le256.
\]
None规范为整个后缀全零；Some令presence=Q，其他字段取真实checkpoint，数值全零也不混同None。
固定大端24-bit分组，u64高limb最多16bit、u32高limb最多8bit；不经float、不截断、不hash代值。
例C=[3,4,5],K=3：D=43；n=5则D_A=77。同D最多n=92；n=93拒绝。现256宽Sparse并非都能放进此profile。
新profile收紧可行域；原512 cap和旧profile不改。

[S/F]范围门覆盖前20项；[SP]从合法初值经真实tick得temporal/activation在±8Q内、activity∈[0,Q]、threshold∈[-8Q,8Q]、eligibility的L1≤4Q。
新视图仍检查五向量长度、范围、原checkpoint与所选n；只读getter本身不是验收。
body/projection_count另有replay-context约束；projection_count不在原calculate_digest中，新frame须显式绑定它，不能只比较旧digest。
原words仍保在原结果/observation身份中。Q24可合并±0等不同word，故本后缀精确不意味着原F32全域可逆。

## 4. 必须新增的最小接口

以下签名是待实现设计，不是已编译代码。

### 4.1 借用真实 checkpoint

在sparse.rs原impl增加：
    SparseCheckpoint::numeric_view_v1(&self)
        -> Result<SparseNumericViewV1<'_>, SparseError>

返回五个&[i64]、sequence、monotonic_micros、projection_count及原checkpoint/body/config身份；不增加公开checkpoint构造或写入入口。
原eligibility_q24()/thresholds_q24()/sequence()/monotonic_micros()已存在；新增主要补其余向量和一致视图，不复制Sparse内核。
原prepare_from_snapshot先validate_sparse_frontier，再把该owner持有对象传入encoder；caller bytes不得替换它。
新视图校验向量和digest，projection_count/body仍沿真实replay与owner上下文核，不凭hash推导缺失字段。

### 4.2 包装原F32输入的新 profile

建议新增route_a_frame_v1.rs：
- RouteAFrameProfileV1私有持有原F32WordCellProfileV1、n、后缀版本、typed-state schema及精确宽度。
- 构造核D_A≤512，新profile/encoder/state-schema domains绑定完整原profile与新增布局，不能复用f7ce身份。
- RouteAInputV1私有持有原bind结果；encoder核scope/frontier/完整observation和新encoder identity。
- encode(&CellEncodingRequestV1)复用原base整数，追加请求中的实际checkpoint；consumed_bytes仍是原observation.len，truncated_bytes=0。
- owner状态不冒充额外observation bytes；编码/分配仍是实际工作。现model_latency不覆盖prepare前编码，若目标计此费须另实测并保原件，不能自动补零。
- 新enter方法调用原enter_cell_step；不能调用仍要求旧digest/width的F32WordCellInputV1::execute。首次执行前也必须明确核profile.n==definition.native.width==definition.runtime.state_width；checkpoint=None不豁免。
- 原semantic request不纳当前revision/checkpoint，原operation digest纳实际checkpoint；保此分工，防重试因状态推进变成新执行。

### 4.3 从同次 prepare 建立 head 输入

新BoundCellHeadFrameV1仅crate内从真实PreparedCellStepV1构造，对外只读；不公开接受自由admission struct的替代构造器。
保留exact features、operation input_digest、request_id、definition/profile/generation、checkpoint、scalar-head角色与原words/state身份。
恢复沿原recover_cell_inference，用owner返回的pending.snapshot及原input重建Prepared，全等核原model request/deadline后才取frame；不能以最新checkpoint重解释旧请求。
恢复frame只验证原scalar返回的绑定，不重新执行head；原bundle缺失时仍unknown，不能补算后冒称原执行结果。
要求值相同，不要求Arc同指针；自由feature hash不能替代完整feature值。

为CellHeadV1新增evaluate_bound_cell(&BoundCellHeadFrameV1)：
- 抽出原evaluate已有的checked i128 affine核；旧SharedFeatureBatch入口/旧action digest保持原义。
- 新入口核cell/generation/共同encoder/D_A/scalar-head参数，再计算同一raw Q24 vector。
- 返回新bound-result域，绑定完整frame与head；不能套旧batch action digest。
- old head可4096列，本路线限512；old action_width≤16而Cell candidates≤256，复用此action head时另要求K≤16。
- drive-head与scalar-head是两个角色，在实际dispatch前由冻结bundle固定预期scalar-head身份与用途；不能只在返回中附caller选择的摘要，不能把runtime.head_digest的drive角色混用，也不构造encoder与head摘要循环。
- 此阶段原decide_cell不消费新增head.action_logits；改变actor需新的实际consumer。训练value/uncertainty不冒称训练了全部policy/decoder参数。

现SharedFeatureBatch字段私有，只由SharedEncoderOwner::encode_for_cells的实际driver返回建立。
其input_digest是特征数组域，而Cell model_request.input_digest是完整operation域；两者不能互换。
不能用不执行真实约定工作的假driver创造batch，更不能声称它建立producer认证或新增一次大模型forward。

### 4.4 训练评价与实际导出

训练评价先调用与生产相同的Rust纯数值入口；Python若需接入，只传原整数/words的有界序列化，不另造近似核后称已经共同。
首个可学习参数集合限四projector的12,304个Q24参数，以及明确CellHead参数；SparseConfig若训练须独立列出，不能默认它就是已训练flow。
K个action row加value/uncertainty两row，head参数数为(K+2)(D_A+1)，逐i64和现canonical parameter digest绑定。
若导出i64 big-endian参数体：projector98,432 B；本例K=3,D_A=77的head有390参数/3,120 B；合101,552 B，不含metadata。
连续影子权重可提proposal，但真实接受评价已导出整数与拒绝路径；整数/argmax/byte边界不能继承全域光滑梯度。
导出须含原words profile、参数原件、舍入规则、完整布局、ordered menus、目标/费用单位和范围失败；这些实际身份目前未产生，不填假值。
CellHead的value限±8，需绑定reward/value scale和换回原NDU规则；uncertainty≥0是数值域，不等于误差上界。

## 5. 真正 producer/返回/owner 消费还差一个明确接口

Prepared frame仅解决同输入。现NeuronFeatureReceiptV1返回drive/prediction/runtime/cost/status；CellDecisionReceiptV1没有scalar value/uncertainty。
现bind_cell_evidence_v1要求NeuronRuntimeOutputV1，不能从CellDecision拼一个似乎相同的runtime对象。
旧CellEvidence→Group桥真实存在；本新链不得用drive/confidence代value/uncertainty，也不得把其公开容器当来源授权。

下一小接口应为同请求的版本化bundle，实际调用顺序明确为：
1. 真实已准入producer返回原words和可读回来源；F32/stem结果只做数值转换，不伪造此来源。
2. 原owner enter/prepare选择checkpoint，构造共同frame和完整model request；实际实时admission仍发生在dispatch前。
3. 实际control adapter在这个请求内执行drive/scalar两角色，返回原feature receipt与新bound-head result；scalar数值必须真由该frame计算。
4. 原owner记录的pending/readback/最终消费扩展保留二者的完整来源与结果；原队列写失败/后pending异常继续保原返回与错误。
5. 新Group适配消费该bundle的真实scalar和原成本；原Q24→Q32、execution+queue规则可复用，但新证据域/源tuple需显式定义。

所需返回形状至少包含：原feature receipt原字/身份、head参数角色、完整frame绑定、value/uncertainty、同一request/attempt、实际成本与terminal/unknown状态。
head计算时间/分配在真实控制工作中测量，不能在receipt外免费补算。producer先运行的共享费用须单独固定计费/分摊，不能每个head重复计或漏计。
观察时钟固定在feature中；control自己的native-dispatch时钟/lease仍须实查，commit采样也不保证后续ACK/effect时仍有效。未知成本继续null；失败不补零、不授重派。
仅有私有frame getter和公开head输出，不给提交或effect权。实际worker与owner consumer未接上时，不宣布链完成。
原SharedEncoderOwner若作真实producer，也要保真实driver调用和其原input/feature身份；不能把包装现成Q24的伪forward计入encoder运行。

## 6. flow、policy、bytes 的必要选择

若先复用生产控制，新训练rollout必须使用原SparseConfig/sparse_tick/calibration/decide_cell的确定性allowed单选与abstain。
这是新策略类，不是研究的五动作counts/16、两次refine或44→32→16 flow。
若必须保留研究随机law，需另加版本化actor sampler/committer、状态所有权和随机位约定，保16格/STOP/费用/bytes反馈。
不能训练counts/16，却让原decide_cell输出probability_ppm=1,000,000的一点质量，宣称同分布。
Abstain、STOP、required-completion、未知/失败支付须各自定义；现candidate kind不证明四媒体全部完成。

研究head输出维度16,448/3,072/16,000/12,288；现CellRepresentation每通道1..256、feature端口≤512，无法承载这些媒体输出。
需单独的有界生成返回：完整payload bytes、实际decode结果、从bytes取得的反馈、decoder状态前后、原成本/失败前缀。
[CO]可作为新writer/decoder实现的明确规格；源码存在不等于生产worker已调用。
每payload cap32,768 B；WAV32,044 B大于每个当前state字段1536 B。不可把整payload偷截成prefix或只用hash冒充可见内容。
完整媒体可独立保留；状态字段只装事前冻结的有限表示，影响价值的信息压缩另按原fibre/TV/全局残差义务计。
逻辑剩余生成步与deadline−观察时刻的微秒数是两个变量；后者编码不自动实现前者。
后续架构可复用旧codec算法，但参数形状/共同初值/菜单/随机性/费用需新冻结，旧四臂保持原件。

## 7. 一个有力的真实语义测试设计

测试名建议：
    route_a_head_consumes_owned_state_and_replays_without_redispatch

复用[FT/TS]真实CellOwnerJournalV1<FileAnchorWitnessStore>创建/重开和确定性control fixture。
这是人工合法输入/数值head接口回归，不是自然模型或训练效果实验。
固定n=5,K=3,caps=[3,4,5]，D=43,D_A=77。text首word=F32的1.0，其余0；其他三slot Missing；各projector首坐标权重Q。
模板观察10/deadline100/remaining90；mask=[true,false,true]；decoder=Some([1,2,3])、context=None、prefix=Some(empty)。
原base必须逐值保留：x0=Q；missing x16..19=(0,Q,Q,Q)；remaining末limb x28=90；mask x29..31=(Q,0,Q)；prefix presence x39=Q。
checkpoint=None时新增34项全部0。构造实际CellHeadV1，action_width=3，五row除以下value row与uncertainty bias外全0：
    w0=Q, w17=-Q, w28=Q, w30=Q, w39=Q/2, w44=Q; bias_value=0.
uncertainty bias=Q/4。x44是后缀presence后的第一个temporal数值；所有输出均在范围内。

第一次真实prepare的frame、control收到的完整feature vector、参数导出回读评价用的vector必须逐整数相同。
手工期望scalar raw value=Q/2+90；它不同于drive[0]=Q，不能以drive/confidence代替。
首次control fixture的drive[0]=Q；原sparse_tick从None提交temporal[0]=Q。
第二个新operation观察20/deadline110/remaining仍90，prior来自重开owner；head期望raw value=3Q/2+90。
两次之差精确Q，直接检出checkpoint只进hash没进head的错接，无须运行新oracle。

同一叶检验真实生命周期：
- 完成后drop/reopen，原operation重放返回原receipt，head/control次数与journal字节不增加。
- 同operation但prefix变Some([0])，OperationConflict且无新head/control。
- 新operation准备未过期，但实际dispatch时已过deadline，原实时门拒绝；不能以feature中remaining90为准继续。
- 控制已发生而后持久化失败，原返回/已发生事实必须仍可见；缺scalar结果不准把cost置0。
前两次head计算放在测试的实际control调用内，核frame/request全绑定；不在未dispatch时预先算好冒充执行。
最后一项复用现双错fixture机制，不要求在本叶伪造自然producer、完整NDU或四媒体发布。

## 8. 接下来具体改哪些文件、验收什么

最小源候选可按以下切分：
1. sparse.rs只增借用数值视图，旧tick/checkpoint/wire不变。
2. 新route_a_frame_v1.rs：有界profile、实际checkpoint encoder、由新鲜或原恢复路径全等核后的Prepared构造私有head frame。
3. cell_head.rs：提取旧数值核、新bound入口；保旧batch入口逐值/逐digest回归。
4. 新真实journal测试：上节完整语义叶，保旧F32/Cell/Sparse必要叶。
生产non-test一次增量目标≤500行；如超出，按真实依赖拆分，不复制另一套owner或推理框架。
返回bundle/owner落盘/Group适配是随后实际消费者增量；第一个数值入口不能冒称替代它。
具体工程门由ROOT另冻；本稿文本/身份检查不算编译或测试通过。

验收首先是exact profile/参数/同输入/实际数值路径。共同整数核逐值回放可使本局部表示差为0，但不把其他误差设0。
[CP]的量化界仅在同域/范围门下适用；真实producer、critic导数/残差、输出与费用、STOP/时间边界、状态压缩和策略类差仍需独立填入。
完整Sparse数值提升状态覆盖，也不证明原媒体隐藏状态、共同innovation或未来成本已充分；这些向量不是一般风险信念状态。
当前bank、实际head权重、controller/decoder端到端结果均未由本任务产生；不修改ROOT已冻结科学版本或权限。

## 9. 固定来源

[S] multimodal_stem.rs 624e4fcbd86d3d0b6604015db547d0a416b3afa9。
[F] f32_word_stem.rs d17d1b8b9fd56cafa92a47bb0c7244530103f4ed。
[C] f32_word_cell.rs f7ce561a45552df8f075f8ecb0a55ed13b734f96。
[T] cell_types.rs 0debddfe0de6c80a7112ef95c605fca9be869d5d。
[O] cell.rs 2ed26e46ec0628a227982d1a57d6879074138361。
[B] cell_binding.rs 669e52b01affd89b954d8ed099f8b097cf8ea488。
[I] cell_inference.rs a4dc3d0947cd6ea1101ce6cf2d37df3d28d64f8a；inference_control.rs 4a18bed8ebb8299de2e23001f89924a14a6ecf03。
[SP] sparse.rs 1eec6d5e67f94876f723ca91bf37b13986aa5f5a。
[H] cell_head.rs 43e2259fd71a000c953cad69b85f024e506de1e3。
[SH] shared_encoder.rs 29d818857df1f4f72353a828664d04797efdc62c。
[E] cell_evidence.rs de7c0f047710bf11de08c7b8a83d2b700667d682。
[G] intelligence/neuron_observation.rs 219b550851dbcdd239498a89af268b749d00471d。
[FT] f32_word_cell_tests.rs d9f46f38dccd78bffe7b373dfddd95df846bba09。
[TS] cell_test_support.rs c80938fd9c5d3cef972cb1d44ed56b8da99b3926。
[R] research model91620b4daa31f7d36a7846b03a01f93424516f66；[TR] tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16；[CO] codec7f2c83f45169bc53bdc63029402d00bc070f9ceb。
[CP] 共同profile0d4f2045212a49917e93d2b99a413f212f383826。配套SOURCE_REVIEW.json记完整/局部复读范围与原字身份。
