# 自然四模态实际后端 → 有界 NDU／MP1：去重后的接入审计

状态：READ_ONLY_SOURCE_AND_PUBLISHED_RECORDS。基线为 hepta-private-ci `6c0a7d80dd9dc7eb2bf63dc2f84fc27ba5525168`；新 MP1 有界入口另按不可变 blob `f697a4e3e2e20da2a0fdbcbeddfb7be85fb7c5af` 阅读。没有导入、AST、测试、候选／模型／原生执行、provider、部署或 Git ref 写入。本文不是对自己所写 MP1 源的独立 peer。

## 1. 结论与已有工作的去重

真实文字、图像、语音、视频的有限后端与共同持久执行 owner 已存在。最短复用点是 `FourRegistry` + 原 `NeuralAdapter`／`VideoAdapter` + `JointForward.execute`／`JointOwner`，不是重新写 decoder、预算库或 runner。但它们不能直接装入当前 `Mp1SessionV1`：后者强制另一套物理费用、两次 refine 上限和四输出 Emit 终态。P256→Q32 转换仅补数值端点，不会消除这个动作／owner 合同矛盾。[R,H,V,J,O,M,B]

原 ARCHITECTURE_AUDIT 第4、6、9节及 B06/B09/B10/B12 已说过“真实动作与 MP1 不等价”“研究 owner 未进入产品生命周期”；本文不重写这些总论。增量是下表的实际闭合证据、精确费用／次序差异、现成区间接口与最窄替换位置。[A0]

| 已有实际路径 | 直接读到的公开原件事实 | 本次不能扩大成的结论 |
| --- | --- | --- |
| four_modal_joint_v1 / Colab | `passed=true`；正常路径32轮、44个真实模型动作；四项 progress=(32,2,2,8)；78 owner operations；后提交 exit73，恢复 PID 2627 不同于旧 PID2608，raw/native 恢复调用均0，四 payload 和输出后缀逐位一致 | 它每轮可推进多个模态，原件明确不是 H36 的单动作 NDU，native=0 |
| four_modal_ndu_joint_v1 / ROG | 正常路径36槽，选择 text/image/speech，progress=(32,2,2,0)；实际(2532864 MAC,20 calls,171 events,19536 B)，76 owner operations；一次成功 native W=2313211；exit74 后新 PID 恢复且不读 raw、不重跑 native | `all_modalities_executed_claim=false`；video 未启动；原 `coverage_complete=false`／TAIL未覆盖仍保留 |
| four_modal_ndu_tail_calls4_v1 / ROG | 新4-call预算下选择 image/speech，实际(1238528,4,92,19520)；32次真实 WAIT；首 WAIT 提交后 exit75，新 PID 恢复31次 WAIT，新增模型/raw/native调用0；`coverage_complete=true`，45 owner operations | 只闭合这个另冻 profile 的 TAIL 恢复，不能改写上一行旧覆盖状态或证明四输出完成 |

上述分别来自 E1/E2/E3 的指定字段；本次没有重验所有 private tensors、每个资格断言或历史部署环境。三个公开目录的 SOURCE_BEFORE／SOURCE_AFTER 同 Git blob。E2 中已读的9项 frozen-import SHA和4项 controller SHA与本次所读原文相符；这只是来源字节关系，不是模型校准或执行认证。旧 completion 三请求 dispatcher 的“video unavailable／非共同提交”不是整个当前仓的剩余实现缺口。[E1,E2,E3,D]

## 2. 后端可原样复用的真实推进

| 模态 | 当前真实请求与推进 | 完成该模态的原四轴费用：MAC / neural calls / events / output bytes |
| --- | --- | --- |
| text | 64-byte 输入，initialize 后16次 readout，中间15次 advance；CPU float32 两层 b/ready、自己的 RNG 和最后生成 byte；共32动作 | 1294336 / 16 / 79 / 16 |
| image | 28×28 输入的一次编码 + 一次重建读出；共2动作，没有已实现 refine | 312832 / 2 / 28 / 3136 |
| speech | 4096采样及有效前缀长度，mask 后编码，最后有效状态一次重建；共2动作，没有已实现 refine | 925696 / 2 / 64 / 16384 |
| video | 4个32×32 RGB过去帧 initialize，4次 learned predict，中间3次仅自己的预测帧 advance；共8动作 | 2193408 / 8 / 448 / 49152 |

四模态完整总计为 (4726272,28,619,68688)，是 E1 正常路径的原 owner 初值和实际耗尽值；不是 MP1 的 351232 MAC profile。每个 readout／advance的细项已在 `four_contract.NEXT_COST` 和原 adapter.quote 中，无须重新测量或另造费用估计。[C,H,V,E1]

隐藏目标边界由实际调用形成：`FourRegistry.raw_input` 只返回冻结64-byte prompt、原图、原PCM或4个过去视频帧；video 私有白名单不含未来帧。`execute_admitted` 在非 initialize 动作拒绝 raw，文本／视频只反馈自己的已生成输出。image/speech 是输入重建任务，不应改称自然开放式图像／语音生成。四份输入的 `independent_requests=true`、`shared_semantic_context=false` 明示保留；它们不是一个共同语义样本。`INPUT_DIGESTS`、manifest、checkpoint和selected step均硬钉，所以这些现成实例也不自动接受任意新提示／媒体。[R,H,V,MS,VS]

## 3. 当前 MP1 的具体硬矛盾

| 接口项 | 真实后端合同 | 当前 MP1／新有界入口 |
| --- | --- | --- |
| 预算 | 四轴资源 + maximum_operations + retained bytes；完整前述4726272 MAC | `SessionV1::new` 必须 budget351232、init3584，其他值直接 InvalidProfile |
| 动作和次数 | 各模态合法 next initialize/readout/advance；终止 stop；NDU另有 WAIT/TAIL；44完整模型动作 | 固定 Emit 和四个 Refine；max_refinements=2；每个 Refine8704 MAC |
| Emit物理费用 | text readout0 MAC；image58368；speech270336；video每帧229376，并须保留实际生成次序 | 固定 decoder [6656,69632,53248,200704]，总Emit330240；真实费用放入表会 CostMismatch |
| 终态 | H36一次只做一个模型动作，不能做完44动作；原NDU允许部分未完成并收终端损失 | Emit要求4个非零output digest；没有部分输出、WAIT或 NEW-stop 槽 |
| 顺序／tie | 原坐标 T,I,S,V；每状态合法services保持这个顺序，TAIL最后，最大下端并列取先 | MP1固定 Emit,T,Audio,I,V；必须具名speech→Audio，并显式交换image/speech；TAIL绝不是Emit |
| 当前状态 | 持久 run/process、epoch/revision、state_digest、pending、余额/操作/存储，以及实际 tensor/RNG/outbox | MP1快照为session/version、MAC、refine counts、4 latent digests和phase；这两个源码未接 JointOwner事务／恢复 |

因此“将 initialize/advance 都叫 Refine”“把整个正常运行叫一次 Emit”“让真实成本写成8704／330240”都会改变实际语义或账本。非零 NEW payload hash也不证明模型已完成 MP1所声明的初始化。不能靠新建一个 MP1余额镜像与原 JointOwner各自扣款来实现同一 owner。[M,B,J,O]

## 4. 已有区间和值选择，不必重做

`qualified_tail_codec.decode` 已读取每个 STATE 的 ACTION上下端、TAIL上下端、最优值和所选策略值；明确重算合法 alternatives 的最大下端选择、最优下端和最大上端，核 whole-policy root gap及native work。故本支路不是缺“每动作区间／max-lower selector”的空白实现。[Q]

这些是 `HEPTA_PROGRESS_TAIL_NDU_V1`、原M4／binary64 profile、1e10 ticks/CU、声明 completion+holding 目标下的区间。其四请求商状态声明“固定请求、无新信息、执行成功条件下”，方差为0；它们不能被改名为新联合语义score、P256原Interval、真实校准 law 或任意未来 replan 的值。旧 decimal→binary64 codec不能直接充当新的P256名义类型构造器。新Q32入口的有限目录单步gap也不是整条策略 regret。[C,P,Q,E2,B]

## 5. 最窄可行接法与接线顺序

若下一目标是让新NDU估值控制这些自然后端，优先在原 `FourModalNduJoint.step`／`controller_state.choose` 的估值选择边界做一个明确新版本，继续使用原 `JointForward` 与 `JointOwner`作为唯一真实资源与持久状态 owner。复用原 stores、adapters、typed payload codec、joint admission、completion/outbox、fenced restore和原有限监督入口，不复制这些实现。[C2,C3,J,O]

该边界必须保留真实具名候选 `{每个模态当前合法next action, WAIT/TAIL}`、原动作次序、终端规则和同一费用时点；不能直接实例化现 MP1五槽类型来冒充该目录。现 `audit_control` 会从保存的完整native plan逐条重放并核 action/fee，故仅在 `step` 中替换一行 choice 不够：最小增量还包括持久的估值来源／动作区间与同一合法catalog重核，以及对该新选择版本的 history核验。不得放宽旧 plan checks或覆盖旧已资格结果。[C2,C3,Q]

固定 completion／无新信息场景可继续复用现成完整动作区间和已付费 setup；若换成依赖当前完整状态的新P256语义值，新的求值工作／失败、调用次序和operation quota须显式纳入同一合同。新入口 WorkControl 的5行结构访问、转换器独立累计work、native W、dense MAC、wall time是不同账；不能拿结构次数证明新估值免费或沿用旧W。净utility若已含费用，选择入口不得再次扣同一utility费用；真实四轴预算仍由原owner扣减。[C,P,B]

实际顺序现成：observe/reconcile → 从完整合法目录选择 → 仅initialize载入并验证绑定raw → quote／validate → `admit_batch`不可退还预留 →实际 forward →校验 quote==observed、payload和emission → `complete_batch`共同写controller+模型+outbox →返回已提交输出。raw加载与校验发生在admit之前，不能声称所有host读取都已经收费；它们不等于神经forward，dense MAC明确排除I/O、scan、非线性、sampling、serialization和DB。[C2,J,C]

如果目标必须是原 `ResearchNduPortfolioV1`／`Mp1SessionV1` 本身接这些后端，前置改动是另版本的真实profile／动作生命周期及其与同一个 durable owner的提交与恢复映射；这不是增加一个 ack调用就能完成的Python↔Rust adapter。当前模块没有这种事务组合。审计不推荐为了调用新接口而新建平行执行器。[M,B,J,O]

## 6. 状态、ack和剩余真实义务

真实bounds须绑定当前完整 owner状态：run、全部5个Binding／frontier、epoch/revision、pending批、预算/operation/storage、model/input/source/profile/objective、当步合法目录和费用。tree_digest不包含管理epoch；恢复会整体增加epoch。Rust Digest32和Python摘要都用SHA256，但tree framing、MP1 bundle domain和字符串字节不是同一消息；只能明确解析原32字节并声明所用framing，不能重hash十六进制文本后声称同一状态。[R,S,O,DT,M]

`ResearchNduPortfolioV1` 六digest及 source/state_id仍是声明；其confirm_*只接受caller报告，未查询真实JointOwner。未来接合应把原 committed batch/tickets、实际前后frontiers、quote/observed和outbox身份关联到ack；需处理DB已提交但Rust ack尚未写入的窗口，不能创建新session重新初始化预算。已证明的指定 postcommit tensor恢复不自动覆盖这个新跨owner窗口。原pending/failed拒绝恢复、失败不退预算和commit_unconfirmed不自动重跑必须继续保留。[B,J,O]

此外，公开原件中 local outbox ack/replay并非外部传输／用户交付 exactly-once；所有相应external_delivery标志保持false。E2/E3均保留3次native启动=2成功+1真实失败，失败completed W与successful utility为null，不能把未知工作改写为0。真正共同条件律、未来漂移覆盖、actor可观测充分状态、同一目标下完整action family及真实语义收益仍须证据；本审计不再新建一套泛化资格文档来替代它们。[E1,E2,E3,A0]

## 精确引用

C=2a81319695a53f1fccffd69c459e0a35b0b17ed3；C2=01d44c82ea27bc3d9bedaf21d589cd3b7262963a；C3=3cdbecc1f16661df8cefcdd87ed1a408967e22d9；P=2e9f2d58eddecf851c54a7541d30ccb637edfb6c；Q=014316e3d630d88489998c501fc1c4df3294bdbd。
R=9a0a37ad226ed153bc03d7cb0ae30e12bb890e8e；H=5db4303f4a4475ebd7cb170c9026f4e59738c055；V=1061053d8680f427fac93242075737624f3283a5；MS=dceafae45a8136cd715796bcfe855c5c3490e163；VS=4c3497d0e64579aae90a6cf1af87bbff3073c490。
J=93227e72aece62a0e3883d71bf9c361b71cd80d0；O=e6dc8832cf47b1f58c2be869885d9b3fad0cedd3；S=6f92f23ebd0751f2c0ee0b13d3697b15c1897beb；DT=c85e530f710878c4e0bcaaf58b3e0908a19e5b06；M=d4f5089bbaa9592a4b952df86fe2c278543bac74；B=f697a4e3e2e20da2a0fdbcbeddfb7be85fb7c5af。
D=7ef178b5f8510c85880ae1ab3c4efaa001e19077；A0=6d4ad9fcb6dae662a52650a6c4d0cd65a77b8df0；E1=d3eb992686ffcf551e7977dbf0712d63e13e3015；E2=cbafd411c3de7c419626384dbc4456ff31c80bef；E3=c78d3cb6ed72c5ef848b1f55fadb67142bb37636。

全部引用的字节数、SHA256、读取范围和固定路径见同包 READ_SCOPE_AND_EVIDENCE_V1.json。正文只提交去重后的接入增量；没有新增候选源码、执行协议或runner。
