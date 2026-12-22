# Hepta Weight-Space Programming：实际检查点、权重编辑与全局价值研究

## 当前结论：V89

**直接编辑已产生明确的局部能力变化，但 fresh GPT E3 仍未通过完整质量门。Hepta Neuron 最新的七个显式安全过滤器都改善了已曝光开发世界的混合收益与尾风险；把这些动作实现为实际共享权重、并证明独立端到端收益，仍是核心缺口。** 本轮新增真实 Pocket4 保存目标的最小秩证明，完成零新增列约束诊断，并继续处理 HIA 真实执行中暴露的版本契约差异。

本版用户日历采用2026-12-20 America/New_York。设备回执与已有仓库中的12月21／22日时间原样保存，不把它们改成已在用户日历度过的时长。本研究持续推进推导、源码、实验和结果审查，没有建立每小时续研任务，也不以一个长时间计算作业代替研究；本版不声称已满足20小时持续运行或所有blocker闭合。

| 主线 | 已得到的实际结果 | 当前结论 |
|---|---|---|
| Pocket4 HeptaTrader | 最近只读快照114完成、2失败、0运行；9,988 B adapter不变；指定实数层响应目标最小秩4 | 原rank2不能精确满足该层目标，未证明其近似能力不足 |
| 新GPT编辑E3 | 已知MLP支持上，一个新程序、一个候选、一次真实验证 | 原模板3→102/114，Arrow4→2/114；综合门失败 |
| 同接受域Adam32 | 同父模型、支持、数据和评价；32步固定端点 | 原模板93/114，Arrow30/114；综合门通过 |
| Neuron保留F64、八槽增广 | 原一次LP无候选；新18,251行审计中3,517个零新增列无单行障碍 | 下一步固定组合对偶，尚无全族不可行证明 |
| 主分支1024世界确认 | 512 IID＋512 OOD、两规律、预冻结直接与Adam端点 | 平均收益优势未排除零，尾部损失点估计增加 |
| 全局NDU | 主分支12组任务约束图参考解完成；七过滤器混合均值及CVaR改善 | 控制容量、共享权重、费用及未见世界分别验证 |
| HIA执行 | V4 18项、V5 15项构建测试通过；V5已过Core身份，停在proof报告契约 | 原worker缺现代selection字段，版本适配推进中，尚未patch |

上一轮完整V88已发布于[516e6562](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/516e6562fe0a9d36b5eb071d26a165d1a7fc25a6)。

历史V87及全部早期结果保留于[固定6e17f2f版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e17f2f1196207b942a70eac6adeda693497acac/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。本版重组当前结论，避免继续叠加过时的“尚未执行”段落；历史失败、源码与工件没有被删除。

## 一、Pocket4：先确认当前训练到底在做什么

本轮通过正常HeptaRuntime分别读取control、evaluation两个完整文件，并对当前adapter做完整file_info。当前控制状态仍为`HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，队列114完成、2失败、0运行、0准入。可用内存12,821,000,192 B已经超过8 GiB门槛；新的暂停原因是`HOST_FULL_MEMORY_PSI_PRESSURE`，full-memory PSI avg10=0.22、avg60=0.25。文件未建立具体工作负载与压力的因果关系，不能据进程排名认定其他任务是原因。[本轮实际复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/pocket4_readonly_v88/READONLY_FINDINGS_ZH.md)

adapter大小9,988 B，完整SHA256为`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与历史冻结对象一致。当前候选的controller登记仍为NO_FORWARD_TRIAL、future_observations=0；该旧字段不覆盖主分支另行封存的WATCH226 evaluation-only cohort。本轮没有重新读WATCH226逐行原件，因此也没有将其计入新的训练／选模数据。[主分支当前性范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_pocket4_currentness_20261222_0b80/CURRENTNESS_RESULT_ZH.md)

114个完成job不是114次累计优化：每job从配置父模型起步并重置optimizer，epoch间才连续。price最多32个唯一样本、4个epoch、64步；辅助ACT为独立ACT-only AdamW，最多20对／40行／80步，不更新encoder或price。重复epoch不会增加独立样本数。自动交易、canonical agentd owner和promotion均为false。两状态文件与adapter分别读取，不构成跨文件原子快照。

本轮Pocket4检查是只读，没有加载模型、前向、启动训练、写参数、改服务或broker行为。实验在冻结副本与明确资源合同下进行，避免把生产训练队列当作无界探索环境。

### 真实参数语义与最小容量

当前六张量共2,379个F32因子参数：scorer.1为2×768／4×2，scorer.3为1×768／1×1，act_head.2为1×64／2×1。最后两个输出明确为ACT／ESCALATE，不能当成Call／Put或买卖权限。scorer经softmax产生的概率、差值和熵会进入ACT头；detach只切断梯度，不切断前向依赖。解析Neuron的147／49／196参数实验不能代替这份Laya adapter的语义映射。[固定源码与atlas](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/CHECKPOINT_SEMANTICS_AND_REPAIR_SCOPE_ZH.md)

新诊断在计算前固定第一条ACT和第一条PRICE的各两个marker，8个长度768的精确整数点积得到目标4×4子式非零。结合既有504列满秩结果，指定“恢复父ACT层响应、保留当前PRICE层响应”的最小实数适配秩恰为4；任意rank≤3即使同时修改A、B也无法精确满足。保守平方误差下界仅约1.036×10^-16，不能据此声称实用近似差距很大。一次执行wall约0.0171秒，0模型、梯度和候选。rank4对rank2增加1,544参数，比较必须计入容量差。[原结果及证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/RESULT_REPORT_ZH.md)

## 二、最新研究：可复用的是可检验方法，而非无条件替代训练

本轮继续搜索并读取原论文、作者项目与固定源码。原始WSP作者将它定义为“把权重当作程序读写”的研究概念，并未给出一个对所有模型优于训练的通用优化算法；本项目要求的无梯度路径还需单独约束候选生成、选择与验证成本。[原始作者说明](https://rikiyat.github.io/blog/weight-space-programming/)

| 来源 | 对本项目的实质用途 | 本项目已完成的层次 |
|---|---|---|
| [WeightCode](https://arxiv.org/abs/2611.25476) | 让程序依据当前权重重算修改，区分可迁移程序与固定补丁 | 固定作者源码与既有机制实验；本轮另做新GPT E3 |
| [WeightBench](https://arxiv.org/abs/2611.18553)、[CoreWSP](https://arxiv.org/abs/2612.01168) | 将读取、修改、能力提升与预算分别验收 | 固定来源与方法审查，未宣称跑完整榜单 |
| [WISP](https://arxiv.org/abs/2612.29333v1) | 结构化控制器与开发交互预算 | 原文／项目核对；作者代码仍未交付时不声称机器人复现 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947v1) | 故障定位、读出修补、保护条件和微调对照 | 八源码、三原始记录绑定，629会话记录重新统计 |
| [WSP Toolkit](https://arxiv.org/abs/2612.22773v1) | 候选几何、静态取证、支持约束、参数预检 | 主分支实际官方小夹具、九CLI／九MCP和120行机制消融 |
| [WSP vs GRPO](https://arxiv.org/abs/2612.25872v1) | 区分格式／停止修复与内容能力 | 主分支公开边际与原实现审计，未重跑真实训练 |
| [OpenWSP](https://arxiv.org/abs/2611.36676v1) | 区分纯权重观察、一次闭式编辑、反馈搜索，使用功能等价置换 | 本轮原文与项目阅读，未执行其152任务 |
| [Tool Use and Reasoning](https://arxiv.org/abs/2612.27474v1) | 工具与推理预算作为实验因素 | 原文核对，不以单任务成功推断普遍能力 |

Diagnosis的原记录包含629会话、147个accepted，146个accepted只改输出层；133个作者heldout标签为true，另有220个缺失标签，不能擅自补false。首次记录审计误要求该列全为布尔而失败，原错误保存；v2只修复缺失字段处理，没有新模型评价或候选选择。作者固定提交早于预印本日期，这一版本差异保留。[完整记录重算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/diagnosis_primary_v88/PRIMARY_SOURCE_AND_RECORD_REANALYSIS_ZH.md)

OpenWSP将手工设计、一次基于激活的编辑与反馈搜索分开，其小样本变体提示搜索贡献不能隐去。它还用功能保持的置换降低公开checkpoint匹配捷径。对Hepta的推论是：已知第14层第4234单元上的成功，应记作“已知支持编辑”；若要声称自主定位，还需要隐藏位置、无权重基线、功能等价置换以及未曝光任务上的定位实验。这里尚未提供这项新定位结果。

Toolkit的保护门可以被反向、损害目标的补丁通过，说明几何可行性不能代替能力改善。GRPO研究则要求将输出格式与内容分开。在本项目中，对应的错误归因是把局部解析算子正确、读出MSE变小或全状态动作一致率变高，直接叫作根分布NDU提升。[主分支研究整合与来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/main_a464/INTEGRATION_FINDINGS_ZH.md)

新增原文核对继续区分方法：WISP在rollout之间由VLM写小控制器，其开发成本未包含全部最终评价；Theta的refinement使用梯度，权重重构不自动保能力；ALTER的闭式编辑接在梯度LoRA之后，整条方法不能称无训练。当前未新运行这些作者模型；WISP代码仍标Coming soon。[新增主要来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/literature/NEW_PRIMARY_DEVELOPMENTS_ZH.md)

此前ALTER、AgentMimic等来源和各自复现范围继续见[V87原始来源表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e17f2f1196207b942a70eac6adeda693497acac/qualification/wsp_research_continuation_20261220_v87_6016/LATEST_CONTROL_PRIMARY_SOURCES_ZH.md)。所有尚为预印本、摘要级阅读、作者计划或待公开代码的项目保持其原状态，未转写为已同行评议或本项目已复现。

## 三、新GPT直接编辑与传统训练：实际完整对照

两臂使用同一Qwen2.5-0.5B固定revision `060db6499f32faf8b98477b0a26969ef7d8b9987`、494,032,768个F32参数。编辑支持均为第14层MLP第4234单元的gate行、up行、down列，每片896字，共2688坐标。训练支持16例与评价114例的国家不重叠，但114例已多次曝光，四种格式是同一批例子的问法变体，不是四个独立测试集。

E3是本轮新GPT提出的一个81节点程序：对18×896观测矩阵作正则闭式拟合，裁剪、缩放并RN32存储。程序产生唯一候选，执行一次DAG，评价后未修补。两次前置交付失败保留。该过程没有反向传播，但仍使用任务数据进行拟合；不能写作零数据或零优化。Adam对照使用同一支持和16例，固定32步、学习率0.01，不从中间端点择优。

两个实际端点都满足总平方范数≤4、逐坐标变化≤1/4。E3实际L2约1.2310，Adam约1.9995；相同接受域不等于相同实际范数或等算力。原完整参数目录与父生成记录已经配对核对。[直接候选原始证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/B_fresh_gpt/B_Fresh_GPT_Actual_Validation_ZH.md)

| 格式，每项114例 | 父作者分 | E3作者分 | Adam32作者分 | E3严格首行 | Adam严格首行 | E3严格全文 | Adam严格全文 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原模板 | 3 | 102 | 93 | 100 | 93 | 0 | 0 |
| Q&A | 1 | 67 | 66 | 26 | 36 | 12 | 2 |
| Arrow | 4 | 2 | 30 | 0 | 6 | 0 | 0 |
| Word/answer | 1 | 90 | 61 | 90 | 61 | 0 | 0 |

作者规则允许答案别名后接空格／逗号继续输出；严格首行和全文要求对应文本完全等于答案。Q&A的排序随评分定义变化，不能只呈现较有利规则。Arrow中E3失去父模型原有2例，未新增正确例，所以预先固定的跨格式不退化门失败；其他格式提高不能抵销它。Adam六项综合门通过。

24窗PPL分别为父17.3425579071、E3 17.3999156952、Adam17.3815135956，增幅约0.3307%与0.2246%，都通过1.02倍门。E3的16行／41目标token监督损失从2.96618降至0.63303，但这种中间量改善没有消除Arrow退化。[完整对照与全部配对计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/comparison_recovery_v2/DIRECT_VS_TRAINING_ACTUAL_ZH.md)

![完整三套评分比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/comparison_recovery_v2/comparison_scores.png)

### 成本必须覆盖观察、编辑、验证与失败

| 实际范围 | wall秒 | own CPU秒 |
|---|---:|---:|
| A：前置观察worker | 95.4110 | 64.1372 |
| 唯一E3 DAG | 0.02018 | 0.02257 |
| B：直接候选完整验证 | 143.0760 | 98.7561 |
| C：Adam32完整训练与验证 | 144.8257 | 104.5171 |
| C内部32步训练与投影 | 7.5802 | 5.3766 |

A+B已知worker wall合计238.4870秒，另有GPT编辑、两次交付失败、DAG、控制与传输成本；C为144.8257秒。20毫秒程序求值与7.58秒训练阶段不覆盖同样工作，本轮没有端到端加速证据。B执行338次forward、0 backward，C为372次forward、32次backward；两者完整验证都远不止一次模型调用。全部下载、哈希、token、mask、GPU峰值及范围保存在成本报告中，不以预算上界冒充实际发生量。

E3的18个观测约束对896维方向最多秩18，至少留下878维零空间；正则与裁剪给出选定解，不赋予全局最优性或全部语义电路可识别性。平均背景保护也不等于逐点保护。[局部可观测性推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/E3_OBSERVABILITY_AND_SURROGATE_SCOPE_ZH.md)

新E3的gate/up/down八子集已冻结：每片只取父字或原候选字，不再拟合、新GPT或挑最好，全部八臂报告四格式、PPL、恢复和交互。有限资格12/12通过；正式Colab返回AUTH_KEYRING_LOCKED，Kaggle评估三个配置候选均HTTP_ERROR，均未形成plan。D8当前完成0臂，正在独立准备RTX4060私有环境与精确版本缓存，保留T4设备差异。[正式资源结果与源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/E3_eight_subsets/public_readiness/ACTUAL_READINESS_AND_SAVED_B_COUNTS_ZH.md)

另一次只读原B的后验描述已完成：至少一种格式作者分正确106/114，四格式同时正确1/114，严格首行四格式同时正确0/114。全部1,026条保存生成纳入，7,767项检查通过，0新模型调用。这项after-only交集未替换原门，不能代替八组因果干预。

## 四、Hepta Neuron：定位端到端收益缺口

上一轮核对主分支a464d36b及其58提交、500变更路径，逐字绑定14件重点结果。1,024世界确认已经完成，旧版“仍在准备”不再适用。预冻结直接端点相对E6均值点增量为0.001909／0.001964，两规律主比较区间仍跨0；相对E6 pooled损失CVaR增加0.002837／0.002958，41／42个根发生退化。最坏世界根动作相同，后续一个Continuation分岔却造成约0.55收益损失。[更新审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/main_a464/INTEGRATION_FINDINGS_ZH.md)

最新固定主分支2ffcf440比a464新增32提交、292路径，本轮完整绑定11件重点原文与结果。七个旧方向经预冻结联合门过滤后，177开发根均无期望支付负回归，混合均值和损失CVaR均严格改善；direct_q147均值增量约0.01707、CVaR变化约−0.00692。它们是显式动作表与父回退控制器，没有修复共享权重，也未证明加入生产费用后的NDU或未见世界收益。另一路把旧方向缩到约3.168×10^-11，真实producer153,968次缓存头调用发现全部动作不变。[最新完整整合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/main_2ff/INTEGRATION_FINDINGS_ZH.md)

这解释了为什么解析算子正确并不充分：局部算子值要经过表示、动作解码、路径访问、终端支付和尾部聚合。原状态集合上平均误差小，不能保证候选实际访问的关键分岔正确。

| 模块 | 当前可检验的缺口 | 修复必须满足的条件 |
|---|---|---|
| 状态表示 | 旧语义增广特征在既有状态别名内不产生新分辨力；低维读出可能不可分 | 明确哪个观测／历史量区分反例，检查新特征的条件分辨力与实际数值 |
| First-Passage / Reset | 转移与访问次数改变会放大局部误差；只看父访问不足 | 重新验证候选诱导转移、吸收／横截条件、费用与截断余量 |
| Call / Put | 终端决策与Continuation三动作不是同一读出语义 | 保存真实动作映射和两通道支付，检查符号、排序及停止条件 |
| Belief | 冻结终端排序造成可量化的不可消除缺口 | 分别测终端排序、概率校准、两规律收益及外部一致性 |
| Continuation Q | 逐状态oracle不必能由共享147参数实现；少量后续分岔可主导根损失 | 可实现性先检、真实argmax再验、根占用和完整PMF共同评价 |
| NDU价值控制 | 均值改善可能损害pooled尾部；某些价格本就偏好立即STOP | 固定全局η、费用只计一次，显式声明完成要求和计算价格 |

### 保持F64父权重的八槽尝试已经实际运行

原147个Q参数没有一个可由F32精确表示，因此本族保持原R3/F64，新增八个F32槽。单次实际计算检查旧99行正对偶的必要界，然后执行唯一一次HiGHS-ds。必要界没有排除h=1，但求解器返回status=2、x=null，没有生成候选，B_seed=null。按冻结规则未派发后续Actor／DP评价；没有为了拿到成功点更改容差、重复求解或扩大预算。

实际核心CPU4.3075秒、wall4.7518秒，包含915,173个固定Q精确乘积和2,682,897个原系数字扫描。32件原输出10,314,424 B及441帧已在原主机完成原字闭合，原归档身份单独保留；本地文件和远端归档不混称同一存储副本。两次正常Colab CPU评估遇到认证锁，Kaggle正常评估未就绪后，使用HeptaRuntime配置主机上的有界CPU执行，未伪称Colab产物。

求解器infeasible是本次数值结果，**没有证明整个F32编辑族严格不可行**。后续保存行审计已实际完成：286页18,251行中3,517行新增列全零，全部无原单行障碍，九类障碍计数均0；其余14,734行非零。CPU约0.3053秒、wall约0.3180秒，0新点积、模型、求解器和候选。这排除了单个零新增列直接矛盾的解释，不能证明全部非零行联合可行。下一步只用保存行作一次固定对偶组合，以精确盒支持函数分别检查原约束与stored guard。[零列原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/neuron_fkeep_zero_C_v90/RESULT_REPORT_ZH.md)、[对偶推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/math/BOX_SUPPORT_COMBINATION_DIAGNOSIS_ZH.md)。原数值失败、源码及原归档身份仍保留在V88交付。

### Belief与Continuation贡献应按上界分解

主分支177世界实验固定Belief终端排序，放宽Continuation至任意逐状态控制。总C−E6均值缺口为0.116499／0.122485；固定终端排序导致的必留缺口为0.006861／0.007630，占5.89%／6.23%；其余约0.109638／0.114855仍是Continuation放宽空间。只改Q不能消除全部缺口，但多数缺口也不能全推给Belief。该分解是策略空间上界，未证明147维头能实现它。[固定Belief结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_frozen_belief_ceiling_20261222_a467/RESULT.zh.md)

全局hinge门在76,984状态上排除2280个仅均值安全、但尾部不安全的动作，仍保留30,012个非父动作。这给出了下一步可实现性问题的目标动作集；它本身不是一组已找到的权重。[原动作门结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_global_hinge_action_gate_20261221_0b80/actual_development177/REPORT_ZH.md)

## 五、用解析结构给编辑规划建立正确的价值目标

### 联合表示／Reset修改不能只用父策略占用评价

在共同有限状态空间、适当吸收条件下，令父价值V满足V=r+PV，候选初始分布μ′、核P′、即时奖励r′，候选访问量d′=μ′(I−P′)⁻¹，则

\[
J′-J=(\mu′-\mu)V+d′(r′+P′V-V).
\]

它显式包含初始表示变化、候选访问和转移变化。若只用父d或删去(P′−P)V，Reset频率、状态路由和后续动作造成的影响会漏算。候选可能选择父策略未选过的动作，因此需要相应反事实价值定义，不能用缺失值当零。

无限状态时，“几乎必然停止且平均停止时间有限”仍不够。我们保留了一个严格反例：父在状态n立即支付2ⁿ；候选一半进入n+1、一半零支付退出。候选平均步数有限、局部残差为零，但跨核末项不消失，直接套用上述无限和恒等式会出错。足够条件包括横截项μ′P′^T|V|→0与绝对可积性；带权界|V|≤Cw、E[|真实单步支付Y′| |x]≤Mw、P′w≤βw、β<1、μ′w有限可保证它们。仅约束条件均值|r′|不能保证随机支付绝对可积，修订稿另给出正负2ⁿ终止支付的反例。[完整推导与独审修正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/JOINT_STATE_RESET_NDU_DERIVATION_ZH.md)

截断预算也要由余项决定。两个精确几何Reset例子的最小合格T为40与1449，T−1均不合格；该差异来自持续概率，不是随意选择实验时长。[原始有理数资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/RESET_TRUNCATION_AND_VERIFICATION_BUDGET_ZH.md)

### pooled CVaR只使用一个全局阈值

净兑现支付R已经包含任务费用，调用价格c另计。对损失−R，定义

\[
F_\eta(\pi)=\mathbb E_\pi\left[R-\frac{\kappa}{1-\alpha}(-R-\eta)_+\right]-\kappa\eta-c\mathbb E_\pi C,
\qquad J(\pi)=\sup_\eta F_\eta(\pi).
\]

多个世界必须使用相同η再池化。固定父近优η时，可以用候选的F_η变化给J变化下界，但必须扣除父η误差以及近似／截断误差。逐世界分别优化CVaR后平均，得到的是另一目标。

305世界STOP包络已否定“提高κ即可挽救现有候选”。两世界精确oracle也显示若干冻结价格下立即STOP最优。因此，若业务要求完成任务，应事先声明完成率ρ与调用预算B，不能在看到候选失败后改变目标。

### 新结果：完成约束、全局η与影子价格的正确顺序

有限DAG上把时间和累计费用增广入状态，以x(z,a)表示动作访问量、y(t)表示终点概率；流守恒、完成率Σq_ty(t)≥ρ、调用预算Σk(z,a)x(z,a)≤B构成紧多面体。固定η后的F_η线性，故可枚举全部可达终点损失结点，每个结点解一个LP。共享权重和不可观察世界身份还会进一步限制可行域，策略LP只给相应上界。

正确对偶顺序是`max_η min_λ,ν`。新增精确反例显示，若先找统一预算对偶价格再最大化η，可能把真实最优1/2高估成1。另一个例子要求半数任务完成后，最优半STOP半SAFE得到J=−1/16，原无约束STOP仍为0；满足新完成要求不能被包装为提高了原目标。

一次冻结的纯Fraction资格覆盖324组合，216可行、108预算不可行，672个顶点hinge等式与253个网格点全部通过；0模型、0梯度、0外部求解器，CPU约0.298秒。这验证有限数学实例，没有改变真实模型的负结果。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/COVERAGE_CONSTRAINED_POOLED_NDU_ZH.md)、[实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/COVERAGE_QUALIFICATION_RESULT_ZH.md)

主分支12个任务约束设置已在两个固定开发世界完成，最大有理上下界差4.484×10^-17。它同时约束收益、完成率及调用；高风险系数下完成任务而非STOP，低系数的某些最优混合仍使CVaR高于父。生产风险上限必须单独声明，共享权重可实现性尚未建立。[实际图参考解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/main_2ff/INTEGRATION_FINDINGS_ZH.md)

对过滤器压缩为权重，本轮进一步推导候选访问加权下界：父收益优势减候选运行费用残差，再减κ/尾质量乘共同阈值hinge残差。它计量近似承载误差，不以全状态动作准确率代替根价值。Reset、表示或法则改变须重新绑定核与值函数。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/math/SAFE_POLICY_TO_WEIGHT_OBJECTIVE_ZH.md)

## 六、HeptaRuntime原生子系统：复用已有页核，闭合来源与质量链

REA在本项目中指Reverse Engineer Anything式的证据驱动逆向工作流：检查工件、提出可证伪假说、定位支持、执行干预、验证与恢复。它不是凭参数名字就能解释全部电路的保证。合适的WSP接口需要保留完整checkpoint身份、算子与tensor映射、实际观察、可实现性约束、参数原字、质量规则和原任务来源。

```mermaid
flowchart TD
  A[固定检查点与状态] --> B[算子和参数映射]
  B --> C[约束规划与可实现性]
  C --> D[隔离候选与完整写集]
  D --> E[实际模型及全局价值验证]
  E --> F{冻结质量门}
  F -->|通过| G[整体版本发布]
  F -->|失败| H[保留父版本及逆工件]
```

上图是目标闭环，各层当前状态必须分别看待。现有HIA scalar/page核已经能做原字、finite和页快照检查；Python整对象owner已有写集预留、候选隔离、完整head CAS与逆向机制。新Rust支线则接合完整safetensors容器与同一controller保留的正常HIA执行来源。[a467复用审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/HIA_reuse/REUSE_REVIEW_ZH.md)

| 层次 | 已有实质能力 | 仍需闭合 |
|---|---|---|
| 原字与页核 | 固定F32 scalar、v9页核，精确旧字／finite／全页检查 | 对应正式worker ABI与具体执行来源 |
| 整写集owner | raw F32对象的整体reservation、候选与head CAS、完整逆恢复 | safetensors全容器、未编辑tensor及完整checkpoint身份 |
| Rust来源接合 | V4 18项与V5 15项独立构建测试通过；canonical Core已实际通过 | 明确旧worker与新proof契约，完成正常生命周期 |
| 科学质量 | 已有冻结E3／Adam、Neuron原结果、解析预算与两规律价值工具 | 相同实际写回候选的模型及NDU验收 |
| 自动采用／恢复 | 不可变产物及逆工件已有分层资格 | live指针、未知状态和生产质量的完整联合资格 |

### 已发生的真实接合失败及修复方向

V4真实构建产物为123,485,424 B，18项测试通过，build wall464.068秒。随后原一字生命周期在CANDIDATE检查处以exit2停止：发生namespace1、artifact4、context1、candidate1，尚未verify、emit、evaluate或native patch，模型调用为0。旧来源与配置保持不变，失败没有重派。

实际worker canonical Core为2338 B，SHA `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`；历史导出文件为2339 B，SHA `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`。两者JSON相同，字节差恰为末尾LF。错误是把导出文件摘要当作执行Core身份。后继修订需显式绑定正确对象并拒绝错误身份，保留两个原对象；不能通过通用strip或接受任意双摘要绕过来源合同。

后继V5只修正canonical身份并完成构建，15/15针对性测试通过，build wall474.554秒。真实一字生命周期越过Core身份，在第一次hia_verify返回时被provider拒绝，wall34.8099秒、exit2；0emit、evaluate、patch和模型。原worker exit0、Core admission proved，完整4,481 B报告已取回。固定旧producer从不发native_selection_sha256，而新provider要求包括明确absence在内的精确摘要。后续准备以来源、完整profile和版本闭集限定旧协议适配；不删除现代校验、不填默认值、不改已装producer。[V5构建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/HIA_build_v5/README_ZH.md)、[V5实际失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/HIA_failures/v5/FAILURE_REPORT_ZH.md)

### HIA原生化的准确边界

a467的页核与原字核为HIA；全对象owner仍有Python宿主，Rust支线提供容器和来源事务。`scalar_batch`在原实现中明确是prototype host extension，不能假装现成注册MCP。不同安装catalog、worker和backend之间不能复制旧lease或owner记录。

最终整体参数发布应一次绑定完整父文件、header、tensor偏移、唯一有序写集、页输入输出和目标全文件；全部页及非编辑区通过后才允许整体版本改变。实际quality validator必须读取同一候选的推理／PMF证据。当前storage-factor范数、effective BA预算、行为质量三个状态分别保留，任何一个未知都不能由Agent填写true来代替验证。

已实现的正常逆工件或Python finally恢复，不等于断电、kill、并发服务下的原子生产回滚。当前研究产物不自动改变Pocket4生产权重或交易控制。

## 七、当前剩余blocker与正在推进的闭合路径

| Blocker | 已有证据／为何仍开着 | 当前具体推进 |
|---|---|---|
| E3跨格式质量 | Arrow退化；后验四格式共同正确仅1/114 | 八子集冻结不变；云评估失败保留，独立准备4060运行 |
| Neuron八槽可实现性 | 数值infeasible；3,517零列行均无单行障碍 | 组合对偶提案，区分原合同、子空间与guard |
| 真实根策略质量 | 1024确认均值优势未排除0，存在大幅路径退化 | 保留最坏分岔，联合可实现性、候选占用与完整尾部；下一候选不能重用该集合充当盲测 |
| 状态／Belief与Q耦合 | 冻结Belief仍留约6%上界缺口，Q共享表达有额外限制 | 利用动作门、终端排序与别名反例确定最小必要结构增量 |
| NDU目标与完成要求 | 完成约束推导及12组实际参考解完成；七过滤器有收益 | 权重承载、独立法则和真实费用仍待验证 |
| 正常HIA来源接合 | canonical Core已修复；V5实际停于旧proof报告缺字段 | 显式版本兼容、真实报告贯穿验证与新生命周期 |
| 完整容器与整写集 | raw F32多页owner可复用，完整safetensors与正式authority未联合完成 | 复用页核与状态机，接完整容器envelope和真实来源 |
| 云资源可用性 | D8正式Colab认证锁、Kaggle HTTP_ERROR，0plan | 正常operator主机私有4060环境；无GPU独占lease |
| 生产能力收益 | 现有字节／数学／公开模型资格不能代替Pocket前瞻表现 | 在完整候选、数值与来源门后，使用明确独立质量合同评价 |

这里的“闭合”以实际可核验结果为准：合格候选、严格范围内的不可行证明、已定位并修复的实现缺陷，或者明确的外部资源阻塞。没有把“写了计划”“提交了长作业”“跑通小夹具”算成全部目标完成。

## 八、交付与复核入口

本次[V89增量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016)包含真实保存响应最小秩结果、语义atlas、零列诊断、原B后验跨格式描述、D8未执行状态及固定源、最新主分支11件原件、两项新推导、新论文主要来源、V4/V5真实失败、V5构建及最终数学独审。它没有新增成功模型或生产采用声明。

主要原件集中在[V88交付目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016)：新GPT B的32件科学原输出与审计、直接对照的全部评分和成本、固定作者记录重算、Pocket4本轮公共摘要、联合Reset与完成约束推导、有限精确结果、主分支来源索引、HIA V3/V4最小构建复现包及失败沿革。C82完整原归档继续引用既有Git版本，不重复制造另一份“原始实验”；比较所需9件原输入另有精确字节投影。

临时环境重建造成的丢失已显式区分：B原科学工件由同一原ZIP逐字恢复；新离线审计标为v2；根比较恢复旧两项已观测耗时字段后匹配原完整SHA，新的重算计时另存；新生成SVG保留新身份。没有重新运行模型来冒充旧记录恢复，也没有删去失败或负结果。

公开SCAN更强训练对照已完成3,000次更新、40个checkpoint；官方开发选择仍选回父模型，既有257坐标WSP重放保留组合修复。原WSP测试输入曝光、发现成本和监督差异均保留，不能以公开实例替代fresh GPT或Pocket4实测。[强训练与限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/main_2ff/INTEGRATION_FINDINGS_ZH.md)

本研究当前支持的工程方向是：用解析结构和精确可实现性预检减少无效训练，让GPT生成可审查的局部编辑程序，并以真实行为、候选路径和全局价值来裁决。进一步的普遍能力提升、自主定位全部电路、最优共享权重及端到端成本优势，仍需要后续实际结果支持。
