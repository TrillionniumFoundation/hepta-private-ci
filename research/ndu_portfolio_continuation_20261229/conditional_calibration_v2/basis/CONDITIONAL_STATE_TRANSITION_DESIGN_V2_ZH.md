# B07有限内容表到动态条件策略：最小增量接口与未闭合条件
状态：SOURCE_ONLY设计增量V2。仅澄清已有有限树核心与待执行资格的能力状态，V1保留。冻结的B07 bridge 113件完全不改；没有导入候选、读像素/PT、运行模型/native/数值根/训练。本稿不是新的controller或transition校准结果。

## 1. 当前证据能给什么
B07 bridge协议固定30个capture、每项1/30、window0、frame3已知图像重建与frame4–7视频。若将来取得完整输出及postseal评分，它可给原15计划的450个配对内容return，含缺失区间、原实际在线选择和唯一native receipts。[P01–P04]
这足以定义一个指定有限索引I上的配对终端表，不足以单独定义动态控制问题。缺少的是：每个决策时刻真正可见的信息、同一状态各合法动作的后继、action-dependent资源/失败、费用与后继质量的联合law，以及这些law的覆盖/误差证据。450行不是450个独立样本，也不是450次owner执行。

当前自己的预测是过去像素和冻结权重的确定函数。若控制器从开始已拥有完整X，则σ(X,自己的预测)=σ(X)，它不是新取得的外部未来证据。若实用控制器只收到已付费的粗特征Z，后续计算的输出特征可以细化这个受限信息接口；必须显式记录计算代价与暴露时点，不能把计算后的特征称为独立传感器观察。真实外部新帧、用户反馈或行动影响环境的记录目前均不存在。

## 2. 一个终端表不确定动态信息结构
取两个等权索引、两个最终动作，配对终端表分别为(0,-1)和(-1,0)。在相同固定时钟的既有早期槽中，系统A允许观察索引信号，系统B只给常量信号。两个系统的完整终端矩阵相同；A可在后槽选择对应的0回报，B在没有信息的条件下任一纯动作的均值为-1/2且方差为1/4。因此β>0时，递增h逆不能把两者变成同一个控制值。缺少的正是信号何时/如何可见，而不是再计算一次总loss。
同样，边际费用或平均W不能代替费用与后继的联合law；causal_information_tree V2 §5给出了相同质量/费用边际但不同联合风险的例子。[P05] 原failed W和host CU仍为null，不能因有终端评分而补0。

## 3. 第一个可实现的动态子问题应足够窄
只考虑原两解码器、原像素任务、原资源轴与固定setup+8 generation槽。setup时一次固定image branch（absent/learned/copy）；后续只能按合法phase继续已有video前缀、WAIT或承诺停止剩余输出。不能在已走learned初始化后把此前费用抹掉并改称免费copy，也不加入新target、新权重编辑、新传感器或未声明encoder调用。
每次动作是整个joint batch；它的合法性由实际owner/frontiers/剩余四轴/管理quota/retained预算共同判断。stop之后若任务仍要求走完固定8槽，尾段WAIT与cleanup/close如何结算必须预先写入新clock contract，不得少过一层h或把未执行管理操作收费伪造成实际ledger。
这种动态子问题可以利用原canonical前缀的内容，但需新的动态controller Binding/动作合同和持久化contingent policy。原CopyCatalogSession只接受一次已存的完整计划，不能靠替换其value_json把它改成逐槽重选；原恢复/反回滚结果也不自动覆盖新控制器。

这里还有两种不同目标，必须二选一冻结：
1. 保持旧“仅末槽联合风险”的固定catalog目标，将整个可实现反馈规则视为setup时承诺的一个策略。不能未经证明用逐节点Φ贪心替代这个目标。
2. 建立causal_information_tree V2的nested-information目标：在真实条件后继law上逐节点备份。即使仍是8+1时钟，信息揭示与风险嵌套可能改变目标，必须是新task/risk_semantics身份，不能称旧实验同目标升级。[P05]
本设计的通用接口容纳二者，但任何执行模型必须选定一种；null/混用都不能进入评价器。

## 4. 最小四类记录与能力边界
具体字段见INTERFACE_SCHEMA_V2.json。它是待实现的数据合同，不是已运行validator。

**ConditionalState。** 包含不可变task/model/observer/cost版本；从setup起的完整可观测事件历史；当前槽、image mode、video prefix、待交付输出；实际4成员Binding、epoch/revision/state digest、pending、余量和retained状态。所有decision入口要求本地状态与owner一致且没有不明pending。private state只引用真实持久snapshot，不把摘要当可恢复Tensor。
学习器只获得明确白名单的policy_observation：已授权过去特征、已提交自己的输出/其已计费特征、资源和已发生状态。owner身份用于绑定，不授予按当前capture_id索引私有future标签的能力。完整raw或ID可唯一标识有限索引时，事后全census条件law会退化为查表；这是有限oracle，不是自然总体P(future|X)已识别。
当前NumericalTrace记录输入/state/output的摘要，而非完整数值state；不能把摘要当已训练encoder的充分统计量。需要新的状态特征时，要冻结extractor、真实输入能力、其费用和是否要额外读/恢复Tensor。[P03]

**ActionProposal。** 只含state/contingent-policy/law版本、固定有序候选中的ordinal、整个batch成员动作及逐轴quote、费用结算时点。native/critic只返回DENY_ALL建议；真实owner再次核全成员frontier、phase、资源和pending，再预扣并准入。不能把有概率支持或高value当执行权限。

**TransitionEvidence。** 一条是一个capture的一次真实因果步骤，而非一帧“独立样本”。在动作前先落state/action/quote；原件记录admit、调用开始、观测得到、complete/fail、输出commit和计费结算顺序。后继包含当前新可见信息、全部actual frontiers与余额、真实输出身份、实际meter/native receipts。outcome区分completed、charged_failed、rejected_before_admission、execution_unknown；后两者不是相同费用分支。
随机费用必须与同一次后继/失败配对，不能分别shuffle。native W、elapsed、host CU、reservation、已执行物理量、已提交逻辑产出各自有字段。未返回的W保留null；只有独立有据的上下界才可建立费用区间。

**TerminalLabel。** 独立scorer拥有future，输入必须是已经封存的完整episode集合。它输出每capture/实际或明确counterfactual策略的配对目标、缺失区间和评分版本，只进入离线dataset builder。它不能回写仍在运行的state、动作或policy表。公开输出hash/shape不等于模型可读取future。

## 5. 从这些记录到概率核，还差哪些条件
对一个完全定义的有限D，如果对每个I、每个合法history/action都已知后继映射、信息暴露与费用，则可用固定w对一致索引集合D_h归一化：
P(h'|h,a)=Σ_{i∈D_h} w_i 1{T(i,h,a)=h'} / Σ_{i∈D_h} w_i。
这是有限总体的条件law，不需要IID抽样。前提是完整反事实映射和可行性确实已知；30条被选轨迹和450个终端loss本身不满足这一前提。若h含唯一索引，精确law只是在该有限表内查值，不能用于声称自然未来已知。
若同一个i的运行仍有外部随机性（例如host抖动、服务故障或随机observer），仅用capture索引并不能定义T；必须另行给出与i配对的随机机制及其条件law，或明确扩展有限索引。每capture单次成功费用不能冒充该capture所有反事实执行的确定费用/失败概率。

当前可以安排的第一步是postseal结构提取：原online最多30×8=240个generation步骤和30个setup；canonical最多240个步骤另存3成员profile，copy_witness另存2成员profile。相同capture的不同路径/帧不能相加成独立n，三个owner profile不能直接混为一个受控转移核。canonical输出可能支持同一确定性模型的未选内容prefix，但不自动支持未选动作的same-owner存储、失败或W分布。[P02]
若要训练/验证经验conditional law，至少还要冻结：
- 状态/特征分区及合法动作条件，何时能合并history；精确受控lumpability或近似误差不能由7种cell名称或均值流推出。
- 每个(action,state)的覆盖方案；缺失动作保持unknown。行为策略选出来的轨迹不能不加条件当作所有干预动作的样本。
- 以capture为基本相关单元的切分/抽样假设、固定模型/observer世代、样本依赖与失败报告规则。相邻帧、17个重叠窗或重放同一输入不产生独立capture。
- 概率与质量/费用的联合原子，非负且精确归一；没有合法共同核集合时，不能对各概率端点随意独立取界。
- 外推目标到底是旧21-cell proxy、新30有限总体、还是另一个自然总体。只有前两者当前有明确有限数据来源；自然总体和完整X误差仍null。

## 6. 对接causal_information_tree V2的数值门
对条件已知的c∈[0,R]，沿V2用g(Φ_p(child)-c)。随机费用另需已冻settlement_map与同一次后继的联合law；不能自动平均后塞进该式，也不能为一次费用偷偷新增一个风险/时间层。
所有terminal/child/action/输出界与[-M,0]取交并拒绝空交；概率是同一个合法law。policy lower必须对应一个可执行完整反馈，optimal upper覆盖同一真实合法动作集，gap=upper−selected_lower。若近似网络先projection，残差必须针对投影后的序列重新验证。[P05]
现P256 V2的旧census risk入口只承接[-1,0]终端内容矩，不能直接把它用于[-4,0]动态child值。已有独立 causal_information_tree_solver_source_v1 核心：它直接处理完整[-4,0] child区间，使用原P256算术，并返回可取得策略的lower和同树最优upper；原freeze为1cd986cd…，已有完整源码peer PASS。[P09–P13]
该现有核心明确限制 horizon≤4、节点≤127、总动作≤64、每节点动作≤4、每动作后继≤8；一次solve的源上界为64个action backup/inverse、128个risk-point和1024个概率项。这些是已存在的受限核心及工作计数边界，不是本设计8+1部署预算或完整CPU上界。其36案资格源码（18正/18拒）已完成封存，当前仍未实际执行，不能把SOURCE_ONLY或peer PASS写成数值资格通过。[P14–P15]
本设计仍待闭合的是：覆盖8 generation+setup时钟且保持同一风险语义的树/控制器方案、实际四成员owner适配与恢复、真实条件费用law、状态/动作覆盖，以及该具体方案的新工作/资源预算。不得把现有horizon4静默放宽或当作8+1已完成；也不能称完整[-4,0]的一般child核心不存在。费用/核误差与数值roundoff分开；数据不足时可输出有条件估计或UNKNOWN，不能以source/hash身份取代误差证明。

## 7. 训练目标与版本化最小路线
第一版应先冻结decoder和observer，只研究一个明确有限状态/动作模型中的contingent policy或critic；这仍需新的真实controller资格。一次付费setup生成并持久化整张反馈表，后续按观测lookup，可避免把每槽重求解偷偷算成零费；本8+1真实owner方案的tree planner调用与W界未定，所以当前不能填运行预算或称已实现。
训练联合θ时，要明确优化同一递归目标Vhat(theta,policy)，而不是对mini-batch NDU取平均。即使law/分区固定，完整梯度也须包含条件已知费用对θ的导数；trainable概率、分区改变、离散action选择与tie还需各自处理。旧标量链式/独立任务混合训练资格不自动证明这个动态目标的梯度、校准或质量提升。
每次权重、observer、风险/费用或task更新后，都要新model/task generation，重新生成受影响的实际原子/bank/moments/输出或给严格兼容证明；不能只改SHA。旧请求继续绑定旧权重/state/policy，不能在恢复时重plan或跨世代替换。
若用新30的future来训练/挑策略，它们对该后继策略已经是development数据；当前旧policy的前瞻评价身份不受改变，但不能再把同30当新策略独立确认集。另行切分也不自动给自然IID。现有素材可以支持诚实的有限经验优化/后验对照，不能凭改名补出独立校准数据。

## 8. 下一实现边界与调用预算
本增量只冻结字段和上述限制，实际调用预算为0。后续可先写stdlib episode→history/kernel输入转换器，仅读已授权postseal原件；仍须源门后由Runtime执行，不能把结构转换当概率校准。
然后只在明确的state/action coverage和已定risk_semantics下写新controller/contingent policy adapter，逐项处理pending预扣、所有成员恢复、失败吸收/剩余时钟与cleanup。模型/observer/native预算须由其实际动作图推导后另冻；不能借本B07“600NN/90native上限”追加新策略或训练。
B07 113件、旧15计划actual负结果、旧full-value/W未知和现有future访问边界均保持。ROOT/General若指出B07源阻断，先版本化修复该候选，本增量不旁路任何运行门。

## 来源键
P01=B07 bridge SOURCE_FREEZE_V1；P02=PREFIX_REUSE_PROOF_V1；P03=kernel_trace.py；P04=PROTOCOL_V1；P05=causal_information_tree V2 paper；P09–P13=现有受限tree核心、协议及其peer；P14–P15=已封存但未执行的36案资格。所有路径、bytes、SHA与补充当前collector/scorer源码列SOURCE_PINS_V2.json。写稿只读源/metadata，未执行上述0以外任何科学工作。
