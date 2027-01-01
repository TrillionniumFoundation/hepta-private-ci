# Hepta Cell 系统：架构、研究进度与实际推进

日期：2026-12-31。主审基线：`8e5869608ec18e94b997001865ef5b191c901176`；62个上游提交的增量复核至`ec32807cbe5e5410f1e1dade0e5117c2612612c4`；早期功能发布头为`babf43ee70f29270bc89db8b8c0dc7796c5d0bf3`；后续实际推进与当前判断见第11、12、13、14节。本文是研究与交付记录，唯一全局开发计划仍为 [docs/DEVELOPMENT.md](../../docs/DEVELOPMENT.md)。[README.md](README.md)提供阅读索引，[VALIDATION.md](VALIDATION.md)统一列出实测、静审、未知与待执行的资格范围；不同固定版本的成绩不合并计算。

## 1. 三个核心问题

**可以建立以Cell为基本计算和演化单位的系统；现有仓库已有实质基础。真正RSI和全面优于现存Agent仍需独立未来任务证据。** 需要把状态、学习、结构变化和真实外部作用连成可复查的闭环。角色命名、多个模型进程、单次权重编辑或外部开发者不断改代码，都不能单独证明递归自我改进。

**干细胞宜采用共同的可分化计算协议，允许不同动力核。** 当前保留七个功能族、十一角色、十七合法family-role绑定；共享生命周期、类型、谱系、状态版本、学习接口、成本和恢复合同。固定基线已有Sparse、Temporal V1/V2；并发主线已新增sealed ProgramCell数值内核和原owner journal测试。HCSN连续/事件动力学仍需持久kernel接线；ProgramCell的端到端Agentd与真实effect闭环另行验证。

**现有四十模块的所有权框架适合继续演进。** 定向重构计算内核和跨owner连接，保留single writer、journal/witness、操作身份、撤销、故障对账和next-snapshot采用。没有证据支持先推翻整个框架。不要每个Cell单独启动daemon/MCP，也不要让一个总控制器同时拥有执行、记忆、评价和采用事实。

**Cell路线是既有规划的落实，不是另起全局计划。** 固定babf43ee的canonical DEVELOPMENT已规定backend-neutral DecisionCell、`(G,Theta,rho,S)`、CNS复用既有Nervous System、TaskFlow到Circuit、organ稳定port，以及activation/depth/learning时钟分离；连续typed representation用于避免有限标签瓶颈。原首候选Laya仍是可替换候选，目标并非永久依赖它。本轮建议保留这些ownership和接口，完善数值kernel及真实consumer；七族/十一角色也来自既有实现。原首个vertical slice是只读memory retrieval ranking、真实outcome和delayed correction，适合作首条完整改进闭环及固定基线对照。该切片闭合以后，仍须另证改进器自身变化的多代未来收益，才进入RSI资格。

## 2. 审计覆盖

| 对象 | 实际覆盖 | 解释边界 |
| --- | --- | --- |
| 固定全树 | 42,298 entries、36,447 blobs、5,851 trees、0 submodules；分树读取无缺页/截断，远端git ls-tree独立核对一致 | 文件身份完整，不表示每行都完成语义证明 |
| 文件体量 | 792,599,852逻辑blob字节；research 21,362文件，codex-rs 10,506文件 | 研究产物体量不等于成熟度 |
| 规范模块 | 40模块、46 root bindings，全部根存在，覆盖1,811文件 | 不能按目录存在率计算完成率 |
| 模块文档 | 四十份TECHNICAL.md的来源和实现入口连接到registry | 产品组合仍要检查源码及执行 |
| 分支 | 完整观察6,527 heads；research/前缀1,392，名称含hia的411，hia/前缀5 | 分支清点，不是全部分支逐行审阅；未修改无关分支 |
| 深度代码 | kernel/role、owner/journal/history/readback、Q61、split/genesis/fence、encoder、memory、router、Agentd plasticity/evidence | 本轮修复和架构判断的直接依据 |
| 并发主线 | 至ec32807的62个上游提交；包括ProgramCell内核与journal测试、posterior新种子评价协议、连续反馈理论及固定图异步证据复核 | 逐段路径/身份记录在SOURCE_REVIEW_INDEX；本轮功能发布另记至babf43ee，未用旧台账覆盖新源码 |

清单与映射见[INVENTORY_SUMMARY.json](INVENTORY_SUMMARY.json)、[MODULE_SURFACE.json](MODULE_SURFACE.json)。明确区分文档声明、实际源码、固定输入执行、真实宿主组合、未来任务收益。历史通过数属于原固定源码，不加总成当前树成绩。

Registry的production_implementation只有objective.compiler和cognitive.store标true；这是登记事实，不等于其余模块没有代码，也不宜换算成2/40完成率。

## 3. 系统远景与RSI验收

Cell→circuit→organ→Agent：Cell持有局部状态/参数/端口，circuit组织稀疏交互，organ保持稳定外部接口并选择内部计算路径，Agentd接到普通目标、执行、记忆和独立观测。控制面分配预算及选择已验证版本，热路径在本地处理。

这一方向可能在重复任务复用、选择性计算、长期状态、局部适应和可恢复结构演化上取得优势。比较应同时报告成功率、错误恢复、尾延迟、能量、内存、存储、通信和完整学习成本。不同任务上的Pareto改进比无限定的全面超越更可检验。

真正递归改进要求改进器自身有版本。父模型/改进器(θ,φ)在冻结可见数据D和预算C内产生后继(θ',φ')；同父代、同信息、同总预算下，比较后代在独立未来episode上的净效用。必须证明φ的改变有因果贡献，而非仅报告一次候选分数变化。反复查看同一H集后再挑候选，不能继续称独立未来验证。

经验自生成不保证经验被忠实使用：ICML2026的Self-Evolvers研究支持加入删除、替换、打乱经验的因果消融[R6]。NeurIPS2025的Self-Challenging Agents已结合可执行任务生成和训练，应纳入成熟对照[R7]。

## 4. 干细胞和分化数量

共同协议绑定身份/谱系、输入输出/状态schema、参数bundle/编辑掩码、时钟/delay、局部状态/eligibility、目标/评价profile、成本、checkpoint/journal、失效/撤销及迁移。状态更新x_next=F_k(x,input,θ,dt)不要求不同k有相同方程、可微或严格收缩。

| 状态语义 | 当前基础 | 进入正式stem的条件 |
| --- | --- | --- |
| 有界连续/事件态 | Sparse、Temporal V1/V2；HCSN first-passage/reset研究 | 数值单位、时钟、完整checkpoint、reset、信用、重放与HIA字节语义 |
| 精确离散控制态 | 新program_cell规则编译、受保护列编辑 | 完整转换等价、非法输入拒绝、参数代次、冷加载和真实owner组合 |
| 精确事实/可检索记忆 | CognitiveStore、MemoryRead、HMCELL3和retrieval | 内容/地址保持、版本、撤销、容量/干扰、读取完整性 |

HCSN不因仿生外观自动成为唯一stem。当前hcsn_pen_phase是24-cell、8点PenDigits只读模型，每次predict从零开始，未实现CellKernelV1；hcsn_shadow_readout是7-feature streaming ridge资格组件；continuous_time主要是interval planning。这些组件不能合称已持久化通用干细胞。

先保留7功能族/11角色/17绑定。总实例数由容量、干扰、收益和成本决定；同总参数/同激活计算/同通信存储预算下增加实例，证明净收益后再扩容。新子类须有现有端口无法表达的职责或不同状态/信用规律，且有对照收益。homeostasis、可塑性维护和资源调节先作为横切机制，不为命名额外建立全局owner。

## 5. 七族进度与下一步

十个主角色绑定具体族，Communication可附着七族。family、role、数值kernel、实例数、独立参数数和自然任务能力分别计数。

| 族 | 主角色 | 已有实现 | 下一步研究及HIA工作 |
| --- | --- | --- | --- |
| PERC | Representation | 共享encoder owner、一次driver特征共享、bounded projection | 冻结自然模态encoder，与专用编码/无共享同预算比较；投影、归一化、共享buffer |
| MEM | MemoryRead | 精确store/读取owner；HMCELL3两层整数hard-tanh/bit读出 | 冷加载、容量/干扰、删除/撤销、检索完整性；HIA整数读出，事实保持另证 |
| PRED | Predictor | Sparse、Temporal V1/V2、完整Q61恢复；HCSN预测研究 | 多步预测、校准、joint belief；EWMA/线性/MLP/GRU强对照；HIA事件步/trace/readout |
| CTRL | Value/Decision/Planner/Router | native路由、margin/uncertainty abstain、只执行选中child；NDU有限研究 | 有界规划、选择性深度/停止/重读、全成本NDU；HIA mask/argmax/预算/有限Bellman |
| ACT | ActionProposal | prepare/infer/decide/commit和typed receipt；外部effect owner | 普通请求到真实执行/终态对账；HIA封闭动作编码，原FinalUse/operation owner执行 |
| VERIFY | Evaluator | profile/receipt、角色分离、采用边界 | 独立完整候选评测、未来窗口、最差子组；HIA残差/包围/谓词 |
| LEARN | Plasticity | 三因子统计、组约束、QR编辑、泛型proposal；真实Agentd producer/owner | typed eligibility、payload、独立评价、cold next-use；HIA统计/保护更新/可逆patch |

源码断点见[CELL_RUNTIME_AUDIT.md](CELL_RUNTIME_AUDIT.md)，逐族对照、失败条件和拟议HIA接口见[CELL_FAMILY_EXPERIMENT_PLAN_ZH.md](CELL_FAMILY_EXPERIMENT_PLAN_ZH.md)，十二篇原始文献及适用范围见[neuroscience_notes.md](neuroscience_notes.md)。分化应改变可观察的信息、状态、可塑性或作用边界；重复同一共享参数的实例不自动增加可学习容量。

## 6. 最新结果对路线的影响

**完整Q61状态已实现。** V2修复了V1在长tau/小dt下的明显量化停滞，typed/role/mixed journal、split genesis、子代冷恢复、父fence都有源码与历史验证。它仍有有限量化死区，不能推出严格收缩或RSI。

**自然视频预测尚无普遍优势。** 已有D/V/H capture=21/7/6、四臂各400次AdamW更新的记录：HCSN的H均方误差0.009777538561优于copy-last的0.010498451035，MLP的0.009536693522更低且更快。64共享patch cells不等于七族Agentd闭环。保留该强对照和失败信息，下一步研究何种机制/分布真正产生收益。

**完整belief状态让固定TRAIN编辑可达。** 最新HCSN+q和EWMA+q都从90/128到114/128，全部354约束通过；F32加权L1成本0.4612720852、0.4686409411，预算4。旧24/25维不可达结论保留。两种核心都成功，说明信息表示值得优先投入，不能据此归为HCSN独有优势。没有新种子/留出检验；两次LP仍是优化求解。[原始报告](../../tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_REACHABILITY_RESULTS_ZH.md)。

**R4新数据的实际任务门均失败，保留两个拒绝结果。** 其他会话在固定旧源93a45fc完成唯一ROG评价，六个已知任务族、每族128个独立镜像pair，共768对/1536 episode。HCSN与EWMA在static_iid均提升8.59375个百分点，在static_long_shift分别提升22.65625和17.1875个百分点；但高切换率分别回退4.6875和3.125个百分点，超过冻结2个百分点上限。六族平均改善不能覆盖单族失败。两候选在六族均未超过unknown_bayes；EWMA仅在高切换率与其打平。机械核验和ideal-q数值稳定门通过；全部252034次核心调用实际完成，准备与运行84.920244秒。Colab/Kaggle尝试发生在执行前，实际云提交及分配均为0。任务采用=false。原始科学结果和本会话的独立评审见[原始R4报告](../../tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)、[研究含义](R4_RESULT_IMPLICATIONS_ZH.md)及[统一验证状态](VALIDATION.md)。

本会话发现的完整冷输入三方绑定缺口已在babf43ee修复并读回，六个构造身份边界用例通过。修补版的execute控制命令在CLI参数解析阶段exit 2，尚未调用provider；科学执行0，发现上述已有结果后停止再次执行。修补版资格不倒灌到旧源的实际运行。每族128对的12项主比较同时Hoeffding半径约31.06个百分点：有限门失败按原规则拒绝，不能据此声称总体显著劣化；同样不能以均值或描述性bootstrap宣告总体非劣。原模型为NumPy backend，结果不构成HIA native或Agentd资格。

原始93a45fc结果的遗漏冷输入绑定已另做纯读取补检：原ZIP字节、七份固定来源blob、二十份manifest依赖，以及完整(64,32)小端F64输入与两处摘要一致，共60项身份检查通过；模型、过滤、生成器和原verify调用均为0。该补检保留旧验证器来源，不把它改称babf43执行，详见[原始冷输入身份补检](posterior_r4_review/RAW_COLD_INPUT_IDENTITY_RECHECK_ZH.md)。

截至UTC 10:19:11，原plan租约已到期，plan_reservation_active=false；provider effects/receipts均空，collect返回REQUEST_NOT_EXECUTED。历史router行保留PLANNED，没有执行取消操作或手动改数据库，也没有需要释放的provider作业。见[本会话执行终态](posterior_r4_review/R4_ABORTED_DUPLICATE_EXECUTION.json)。

最后新增的保存记录分析把回退进一步定位到当前读出组合：HCSN高hazard 16个回退中14个由q贡献将仍正确的旧特征分数推过零，另外2个旧特征读出已翻错；EWMA12个回退均属于前者。旧TRAIN的b-alone另有16个符号冲突，不能靠单标量缩放修复；其中仅2个来自保护错误父预测，不能把其余14个也归为不合理保护。该分析是既有记录上的事后算术，0新模型/过滤/优化；不改变原拒绝结果。下一单位可研究固定parent读出、约束posterior residual方向的受限可达性，再用独立未来数据验证。详见[原事后分析](../../tools/hcsn/posterior_validation_20261230_r4/POSTHOC_RECORDS_ZH.md)和[本审计含义](R4_RESULT_IMPLICATIONS_ZH.md)。

**离散程序细胞已进入正式数值kernel。** 最初协议把有限规则编为G/b/U/O整数参数，给出受保护列编辑和不相交合并；随后主线c975cd0/7974fb0新增ProgramCellConfigV1、完整checkpoint、数值输入校验及实际owner journal/restart/pending恢复测试源码。又新增独立weight-only冷消费者，隔离规则编译器和任务oracle。它接收已知有限规则编成的数值权重，完整规则编译不等于未知语义学习。新代码纳入本轮最新crate集成验证，实际成绩见VALIDATION；原科学面板是否执行须读其独立终态，不能以测试源码替代。[内核](../../codex-rs/hepta-neuron/src/program_cell.rs)；[理论](../../tools/hcsn/program_cell_20261231/THEORY_ZH.md)。

**状态表示比更换神经元名称更直接影响可达性。** 新posterior决策说明应用标准Bayes恒等式：在声明模型正确且完整q精确时，同一历史的HCSN/EWMA额外特征不增加当前二元状态信息；读出相对Bayes决策的风险差为E[|b|·1{动作不同}]。因此TRAIN上编辑成功需要与同bank的未学习读出比较，独立留出收益及全部过滤成本仍必须实测。[决策说明](../../tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_DECISION_THEOREM_ZH.md)。

**持续反馈HCSN已有新条件证明，但还不是完整动力学实现。** 最新Green-resolvent工作对一维状态依赖漂移推导精确导数算子范数、收缩条件、级数尾界、固定坐标灵敏度和reset事件测度的Laplace组合。正文明确没有新数值运行；全区间通道误差、验证求积、有限时间current和多神经元随机耦合仍待解决。这支持一种具体HCSN kernel研究路线，尚不足以选它作为唯一stem。[证明](../../tools/hcsn/continuous_feedback_resolvent_20261230_r4/THEOREM_ZH.md)。

**并发上游已完成固定状态投影的真实Colab资格。** state_projection_r3在六组共享模型、12个初态/网格例、36个检查点上全部通过原门槛：粗格最大严格界0.008339318258066528<0.02，细格0.005239891348347053<0.01。科学阶段87.316726802秒，外包装98.530105185秒，原身份完成收集与释放。全部36点采用事前允许的总节点缺陷加真实参考表；便宜的保守分项界约0.08–0.8263，没有一个检查点单独过门。因而闭合的是固定参数、初态和网格面板，并非无参考oracle的一般廉价在线保障。瞬时J、参数梯度、持续反馈、任意初态和长期网络仍不在资格内。这是并发上游的真实成果，本轮读取固定证据，未重复派发。[原始结果与完整成本](../../tools/hcsn/state_projection_20261230_r3/RESULTS_ZH.md)。

**R5稀疏读出已在旧TRAIN保存数据上保持原决策。** HCSN读出压为6个非零分数项、纯F32系数24字节，EWMA为7项、28字节；原384条决策和354约束均保持。只读取旧TRAIN保存的h/q，0新数据、0核心、0过滤、0LP，不能写成新种子收益。它是同一字段的代数编译，仍需完整12假设bank和相应状态，原RMS度量成本未下降；没有速度实测或HIA native执行，也没有改变R4固定字段/面板。[R5保存数据结果](../../tools/hcsn/posterior_sparse_head_20261230_r5/README_ZH.md)。

**ideal HX 固定 BASE 的全域数值资格已实际完成。** 在原 ec32807 审计切点它仍为零执行冻结；后续 bfaa82c 发布一次 HeptaRuntime Colab CPU 结果，原资格 12/12、accepted，科学 37.542591072 秒，原回执记录收集与释放。本轮固定 22d8988 的独立审查先核两份 JSON 和六源摘要，再实际打开原 ZIP、FIELD、BUILD 与全部 ATTEMPTS：18 成员、17/17 manifest、15 个固定 Git 对象匹配；157 叶精确覆盖 [0,16]，313 尝试及 156 个失败粗片完整保留；313×8=2,504 项保存误差分解以 Fraction 核对一致。原 exact 最大界严格小于 2e−13。回执 approximate 展示低一个 binary64 ULP，数学比较始终采用 exact Fraction。这是固定参数和声明算术环境的数值资格；本轮附加审核独立核对字节、结构与保存包含条件下的精确代数，没有重跑科学或独立重证解析导数的区间包含。[摘要核验](HX_PUBLISHED_RESULT_RECHECK_ZH.md)、[原始产物审计](HX_RAW_ARTIFACT_RECHECK_ZH.md)、[逐叶记录](HX_RAW_LEAF_RECHECK.json)。

**新公开的数值 belief 恢复仍未通过原任务门。** 固定 22a62c0 的原逐条记录表明，base 与 h25 都在 markov_iid 回退 4.6875pp，h25 在 high_hazard 另回退 3.90625pp。二者合计正确数相同，均为 1,362/1,536；h25 相对 base 修复 8 条同时回退 8 条。新增独立数据为0，base 的有限面板决定与 unknown_bayes 完全相同。实际参数仅改12个F32 transition字。原 native 摘要的95次调用支持局部算术进度；本次完整gz、35份当前源和102份历史依赖的只读复核38项通过，不新增native资格或生产采用。[详细结果](STEM_RECOVERY_PUBLISHED_RECHECK_ZH.md)、[复核程序](stem_review/README.md)。

**持续发放的参数接口需要相位约束。** 有限时间Volterra与饱和尾的正积分进一步给出清晰三相：c>0最终停止发放，c=0无限均值而长期率为0，c<0具有有限均值频率。对整个严格负写入区间可包围实际频率；场近似、尾漂移写入、内区余项、时钟与时间离散分别验收。固定d4ab74e中新R8反演core已读源码，仍是零科学执行的待审实现；本轮公式复核没有产生新的求根或HIA结果。[公式和Cell接口](HCSN_FEEDBACK_INTERFACE_REVIEW_ZH.md)。

**真实学习producer已经存在。** AgentdLearningPlasticityProducerV1、runtime owner和NDU/eligibility adapter都有实际代码。具体adapter仍依赖SparseJournal/SparseCheckpoint；TemporalV2/HCSN信用映射、普通终态数据、后继采用/消费须接通。某局部IndependentModulatorV1 API缺公开构造，不能推广为全仓没有学习producer。

**部分旧台账已过期。** terminal receipt与legacy prose分类已有闭合shape检查和测试，不应继续照抄旧GOV-02未实现状态。hepta-compiled-use在固定基线仍无Cargo模块登记/生产caller，不能猜owner刷绿。新restart family Rust packet明确SOURCE_ONLY、实际调用0，源码发表不是执行。

## 7. 框架调整和神经科学依据

| 范围 | 保留的责任 | 补齐的连接 |
| --- | --- | --- |
| 类型/协议/authority/operations/evidence | 版本、撤销、single writer、去重、事实归属 | Cell参数/状态/迁移进入原协议 |
| Agentd/supervisor/fleet/inference | 生命周期、宿主、进程和恢复 | 真实Cell provider、ordinary task数据流 |
| objective/NDU/intelligence/control | 目标、合法候选、成本和预算 | typed belief/trace进入同一任务决策与信用 |
| cognitive/memory/knowledge/compact | 精确事实与可重建投影分开 | 神经记忆/store/retrieval/撤销桥接 |
| ledger/operator/eval/artifacts/plasticity | 数据、训练、评价、制品、采用归属 | eligibility→candidate bytes→独立评价→cold next-use |
| taskflow/browser/channel/UI | 外部作用和用户入口 | circuit演进仍保留operation和真实outcome归属 |

快速状态、延迟信用、慢参数、较慢结构更新应分离。局部调用使用不可变snapshot，采用发生于明确代次边界，在途调用保留旧版本。每个Cell无需同步查询中央控制器。精确MEM需要保持信息，强制全系统严格收缩会破坏这一要求；分别证明记忆不变量和有界记忆输入下的活动误差。

Nature2026树突研究显示教学信号可具有神经元相关的向量结构[R1]；12月23日的新工作在皮层L5观察到平台电位支持快速可塑性[R2]。可检验局部分支状态、延迟eligibility和分组调制；不把这些实验解释成大脑执行标准BP或已证明Hepta信用算法。

小脑样回路的结构化抑制/去抑制、多位置可塑性[R3]可转成PRED的机制消融。Nature2024的plasticity loss[R4]和ICML2025的functional churn研究[R8]提示同时测新任务可学习性与旧能力保持；只看遗忘不足。ICML2026 PLATE冻结几何子空间/可训练adapter[R5]适合作受保护WSP强基线，不自动保证零遗忘。

## 8. 本轮具体推进

### 独立只读观察器

第一阶段泛型化CellOwnerJournalReadbackV1<W,K=SparseConfig>，保留Sparse默认及原replay/shared lock/witness。TemporalV2低位、role-bound、Mixed variant完整恢复，真实文件测试覆盖pending、receipt、双reader排writer、失效witness及未确认/torn尾。

第二阶段新增显式TemporalV2 split-genesis只读重开：复用writer的纯读首帧codec，绑定原source/targets/identity和完整witness，再用同一typed replay恢复。普通CJ03 open继续拒绝genesis；不修复、不更新witness、不重复模型调用。第一、二阶段分别实测394/394、397/397，最终与cd0a上游及第三阶段合并后实测410/410、0 skipped；这些是递进版本的回归，不累加为独立总数。发布提交`a9b8126b09d74db2e1088917d577de129f082508`中的最终13文件已逐字节核对，等于410回归使用的源码。测试目标是精确三crate源码投影内的hepta-neuron，未声称全workspace或Agentd下游编译通过。见[发布读回](PUBLISHED_SOURCE_READBACK.json)与[VALIDATION.md](VALIDATION.md)。

这两个readback入口持有共享文件锁，适合writer退出后的独立冷观察；不能同时把它当作活跃writer的实时学习来源。在线credit必须经原owner查询指定Cell commit的witnessed history，Cell帧链锚点也不能冒充旧Sparse checkpoint锚点。第三阶段已实现原owner方法witnessed_sparse_eligibility_history，原样取出Sparse/role-Sparse/mixed-Sparse在该历史Cell checkpoint中的eligibility，保留typed source和独立帧锚点，明确拒绝Temporal和ProgramCell。`checkpoint_monotonic_micros`是原Cell tick输入时间，并非外部effect dispatch、commit或反馈可用时钟；若要归因到真实动作，仍需独立action-owner回执与对应关系。完整Agentd adapter与后继采用尚未因局部API接通。见[TYPED_LEARNING_BRIDGE_DESIGN.md](TYPED_LEARNING_BRIDGE_DESIGN.md)。

### 非收缩迁移与异步段

旧同步矩形迁移定理已经存在。本轮[理论](MORPHOLOGY_THEORY_ZH.md)允许迁移放大a≥1，并与完整延迟历史的异步收缩组合。每段S=R/(1−q)、L=B+D、c=q^floor(N/L)。矩形带符号T给出a=max_i Σ_j |T_ij|w_old,j/w_new,i，b=max_i δ_i/w_new,i。

下一段超额误差满足M_next≤[a*c*M+a*S+b−S_next]_+≤p*M+d，其中p=a*c、d=[a*S+b−S_next]_+。若p≤ρ<1、d及S统一有界，得到跨段误差界；固定物理单位还需统一权重界和坐标语义。

精确反例q=1/2、a=3：每步迁移p=3/2增长；每两步迁移p=3/4下降。因此每段内部收缩不保证任意频繁分裂/合并后稳定。完整history和在途消息必须在epoch/fence切面迁移、丢弃或保龄重绑定；当前状态不能替代历史窗，exact MEM的gain=1需要单独不变量。

Fraction检查器含120个带符号矩形矩阵的顶点枚举、消息/版本/reset负例及有限异步split/merge面板。独立补审跨S正部截断：旧exit=5/2，迁移后incoming=21/4；S_next=10时M_next=0，S_next=1时M_next=17/4、下一步25/8。有限记录验证不认证实际队列完整性或真实神经gain。

冻结V2单文件runner已在heptaruntime Colab实际执行15项检查，0失败、0错误、exit 0，原始产物完整收集且资源释放已确认。该资格只覆盖声明比较系统和有限输入记录，`agentd_qualified=false`；原V1在参数解析阶段失败、数学检查尚未开始的证据同时保留。见[公开回执](cloud_morphology/PUBLIC_RECEIPT.json)。

### HIA向上仿射算子

新增19-op Core：ceil(A*x/65536)+b。四字ABI中的商q由Core独立检查。A≤2^20，x/b≤2^32−1，q≤2^36−1，所有乘法之前先做界限guard，再以checked余数guard确定唯一商。最大输出73,014,444,015<2^37，先行q上界拒绝q+2^48的乘法wrap alias。

独立编写的u64执行解释器对17,112个原始/随机/错误商/alias/边界样例，与生成器内的Fraction规格核对0差异；执行语义独立，规格函数复用，不表述为两套独立规格。输出可能超过下一次输入的u32范围，所以无条件多步串联不成立，需另有不变量或宽域ABI。本算子不推导真实T的gain。

保留core admission、behavior equivalence、encoding check、independent lowering refinement四项原要求；不以样例测试替代未通过项。实际原生状态见[HIA_MIGRATION_ATTEMPT.json](HIA_MIGRATION_ATTEMPT.json)。此前已通过的固定gain CMOV标量资格和未过的完整V2 borrowed-buffer资格也分别保留原范围，不互相替代。

### 正部截断与稳态半径切换

独立新增26-op算术Core，六字u64 ABI为`(A,H,z,b,S,side)`，计算`max(0,ceil(A*H/65536)+b-S)`。`z`是调用者给出的floor商，由Core的乘积和余数guard验证；`side`提供两数次序见证，checked减法验证次序后执行正部截断。只使用19-op核心已有的六类算子，没有借本地解释器扩大原生验证profile。

契约为`A≤2^20`、`H,b,S≤2^40−1`、`z≤2^44−1`、`side∈{0,1}`。最大合法输出为`17*(2^40−1)=18691697672175<2^45`，可能超过下一次输入的40位范围，因此串联前仍须检查域或证明不变量，不能截断高位。两次调用先包围段内衰减，再应用迁移与新半径：令`χ=C/65536`、`α=A/65536`，量化后的`p=αχ`、`d=[α*S_old+b-S_next]_+`，有`M_next≤p*M+d+η`。纯整数向上舍入额外量满足`η=α*ε_phase+ε_migration<α+1≤17`；系数量化本身的保守差额不包含在这个η里。若S向上量化，必须把它明确设为新的参考半径并保持`S≥R/(1−q)`，不能仍声称在包围相对原最小实数半径的超额误差。

这里H、M、b、S、η以共同整数单位u计，物理舍入预算为uη<17u。若R保留物理单位，半径条件是uS≥R/(1−q)；只有R也已除以u时才写S≥R/(1−q)。η不是无量纲收缩系数。

独立Fraction规格与本地u64解释器核对21087个不同输入，0差异；另有1024个两次调用组合、四类删guard/错误舍入变异反例及512个冻结workload输入。生成器、研究证明与输入已发布并读回；这些都不是native执行、全输入等价证明或真实T/gain/队列接线。原19-op的x230身份在UTC10:19:13最终只读观察中仍为UNKNOWN，26-op尚无native admission/execution，四项原生claim和Agentd实际宿主边界仍需单独通过。详见[半径算术证明](HIA_RADIUS_SWITCH_THEORY_ZH.md)、[独立检查](HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json)及[发布读回](PUBLISHED_HIA_RADIUS_READBACK.json)。

## 9. 依赖和关闭标准

| 优先 | 工作 | 关闭标准 |
| --- | --- | --- |
| 已闭合局部项 | typed/分裂readback及Sparse历史eligibility提取 | 410回归与最终13文件发布读回已闭合；全workspace、Agentd消费者及external action映射不在该资格内 |
| P0 | ordinary changed-adoption | 先落实原规划的read-only memory retrieval rank切片：原Decision→真实outcome/delayed correction→独立credit→typed signal→candidate bytes→独立评价→原owner采用→不同任务冷加载 |
| P0 | HCSN/离散kernel持久合同 | 状态/参数/时钟/eligibility/错误/迁移版本齐全，真实owner冷恢复 |
| P0 | 完整HIA核 | 精确Core/对象/ELF、独立refinement、冻结输入真实执行，不删claim |
| P1 | 七族自然任务能力 | 同信息/计算/存储强基线，保留失败与最差子组，分离D/V/H |
| P1 | 分化/合并真实切换 | 完整history/消息、父fence、子代route和恢复，数学界对应真实数据 |
| P1 | 递归改进器贡献 | 同父代同预算、多代未来任务；删除/打乱/替换的因果对照 |
| P1 | 性能经济性 | 搜索、学习、评价、排队、冷启、持久化、回滚、通信完整计费；原16路/4秒门不变 |

已有REG96约9.318秒均值，八批未过原16路/4秒门。局部算子优化不能改写端到端成绩。采用成功、数值正确、任务收益和成本分别闭合。

本轮没有创建按小时续研任务，不以运行时长推导研究结论。完成项、失败尝试、未知执行和资源释放以固定证据记录为准；总目标仍按上述真实依赖继续验收。

## 10. 原始研究

- [R1] Vectorized instructive signals in cortical dendrites. Nature 2026. https://www.nature.com/articles/s41586-026-10190-7
- [R2] Yaeger et al. Dendritic plateau potentials drive rapid plasticity and learning in the neocortex. Nature, 23 Dec 2026. https://www.nature.com/articles/s41586-026-11327-4
- [R3] Connectome analysis of a cerebellum-like circuit for sensory prediction. Nature 2026. https://www.nature.com/articles/s41586-026-10690-6
- [R4] Dohare et al. Loss of plasticity in deep continual learning. Nature 2024. https://www.nature.com/articles/s41586-024-07711-7
- [R5] Cosentino. PLATE: Plasticity-Tunable Efficient Adapters for Geometry-Aware Continual Learning. ICML 2026. https://proceedings.mlr.press/v306/cosentino26a.html
- [R6] Zhao et al. Large Language Model Agents Are Not Always Faithful Self-Evolvers. ICML 2026. https://proceedings.mlr.press/v306/zhao26aw.html
- [R7] Zhou et al. Self-Challenging Language Model Agents. NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/a5a305fac88fb4ae40969cfec5eef48d-Abstract-Conference.html
- [R8] Tang et al. Mitigating Plasticity Loss in Continual Reinforcement Learning by Reducing Churn. ICML 2025. https://proceedings.mlr.press/v267/tang25g.html

这些原始研究提供机制假说和对照设计，Hepta能力结论仍需项目自身证据。

## Agentd历史来源接线的进一步定位

[PHASE4_AGENTD_OWNER_BINDING_ZH.md](PHASE4_AGENTD_OWNER_BINDING_ZH.md)与[25源索引](PHASE4_SOURCE_INDEX.json)把下一次实现缩到三条真实依赖：原Cell commit与Decision/action的耐久关系；同一个LedgerWriter的owner-native V2 admission；实际Artifact/CURRENT重新核验后接CellSparseHistory resolver。整个journal的当前shared head不能代替原动作commit frame。这里是构造链审计，尚无新Phase4生产实现。

## 11. 后续实际推进与当前研究判断

本节接续上述早期审计，固定本轮公开研究进展至d9510860b5238cfa7aab6b9f272104bfba8c4d4d，并读取并发主线18a7c41fbc8c458d65207d6d99a5349baed80a10的V6增量；源候选另以各PR固定head为准。早期固定版本的SOURCE_ONLY、失败和UNKNOWN记录保留，其后实际执行由独立回执补充。

### 11.1 已新增的能力与结果

| 工作 | 后续已完成的具体范围 | 当前边界 |
| --- | --- | --- |
| 任意先验停止 | 64位精确构造140头，6581检查；同目标7先验独立比较57检查 | 已知静态IID二元观察律，未证明一般真实任务校准 |
| 精确条件重基 | 16原头、121原行、2357检查；精确核Q/V/成功率/期望步数和可达边 | 数学当前行不认证原owner当前性；任务身份变化不继承权限 |
| 有限剩余观察数 | 首次实际CPU执行6328检查、53头、536行；全部536重基保留剩余h；原三步值413/512不变 | 观察次数、尝试次数、金钱、时钟不能混用；原源码尚无新HIA资格 |
| 原Temporal状态/信号 | Q61投影交换条件与原prediction必要性；冻结V8 BigInt参考5组、14检查 | V8不是Rust/HIA；Q24标量聚合不等于父策略或任务等价 |
| Objective真实输入 | [PR8916](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8916)把原AuthBus/RunStart完整输入交给provider并核返回值 | 4测试已写；原blocking-ci排队，未编译或合并 |
| typed Reader与split | [PR8918](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8918)绑定global head、ordered projection、原genesis和真实scalar backend | 2portable+6Linux测试已写；静审完成，原CI排队 |
| 完整current cut | [PR8919](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8919)复用原journal，配对全部当前receipt/checkpoint，先合原量再除一次 | 6portable测试已写；R0缺Ordering已修，R1未编译，当前切面不等同轮次/权限 |

有限额度20件交付已在d6c847e完整回读：19UTF-8文件与原文相等，原ZIP 1049963字节逐字节相等。536原状态不能与检查数混计独立任务样本。完整证明、计数、失败拒绝、原始结果和资源口径见[有限额度资格](../hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_RESULTS_ZH.md)及[VALIDATION](VALIDATION.md)第27–31节。

原R8/R9/R10后来已取得实际字段执行，不能继续按早期d4ab74e的0执行状态描述整个路线。R8完整原件、R9/R10保存字段及原Regime/CTMC归档已另行核验；这类核验没有重复原求解或原生运行。原三crate410回归、后续完整workspace Stage1的722/723及单项修复通过、已恢复终态的Stage2，各有不同源码/平台/范围，不合并成全树全绿。

### 11.2 统一stem应当统一什么

目前最有价值的统一对象是可替换计算合同：原始输入与端口、完整持久状态、参数代次、时钟、输出含义、历史与来源、真实费用，以及受控学习/迁移。至少保留连续/事件态、有限精确控制态、精确事实/检索态三种状态语义；它们不是已经全部实现为相同CellKernel的三种现成产品。

重新读取当前ProgramCell实际源码确认其有界离散合同：state_width≤32、event_width≤16、rule_count≤128、output_width≤32，输入事件严格one-hot，按第一匹配规则更新状态。没有规则匹配时保留状态并给零输出。它能提供有限精确规则计算，不能仅靠这组矩阵证明观测前的真实额度预留、外部effect或通用语言能力。[固定ProgramCell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/program_cell.rs)

同理，HCSN的first-passage/reset、belief和连续场适合具体动态子问题；任意先验、终端效用和观察预算的成功说明控制表达力在增加，不说明一个机制已经替代全部感知、事实记忆、语义建模和学习。七族/十一角色/十七绑定继续保留，实例数和可训练自由度由真实任务收益及成本决定。

### 11.3 当前最关键的科学断点

[PRED联合校准审查](PRED_CALIBRATION_GAP_REVIEW_ZH.md)发现原模型已经区分下一观察预测与当前隐态判断。原概率模型中两种读出相差可靠性/持续性与隐态的联合项；观察NLL改善不单独推出终端分类改善。完整panel缺逐步joint，不能从末端结果直接确诊退化机制。下一项应保存原联合态和两种目标评分，以已知律oracle作诊断，再用另一次冻结候选和独立未来任务作采用判断。

继续保留原Markov/high-hazard门失败、Dense64与renewal后续失败、自然视频上MLP强基线、REG96未过原16路/4秒门。有限数学任务的Bellman最优值已经被精确求解时，更换符号或改写FBSDE不会提高同任务、同信息、同预算下的最优值；需要改进的是任务模型/表示、校准、原生成本或真实行动连接。

[NDU V5审查](NDU_V5_GAP_SOURCE_REVIEW_ZH.md)要求保留内层误差U0−L；同期TV24精确CDF和two-moment/TV104有限测试已有自己的实际结果，但自然校准、耦合全局极值与净真实收益仍未由它们证明。并发主线[V6增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18a7c41fbc8c458d65207d6d99a5349baed80a10/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)进一步记录固定联合律有号DAG源码、只读首步续行family接口与既有FourModal/JointOwner真实执行证据；DAG与新family仍是SOURCE_ONLY，旧四模态实际运行不能被重标为新目标的自然收益。普通Cell选择路径不能因为研究目录有NDU求解器就被描述成已经采用该全局目标。

V6的仿射CTMC资源时钟推论允许把连续反馈Hamiltonian归约到完整顶点目录；固定整槽动作的exp(dQ)不保持这项仿射性，不能据此删掉内部资源动作。对cell circuit，是否可以只选一个活跃子核，取决于真实生成元、持有时间、切换成本和共同噪声；最终输出组合的二次协方差模型另行处理。本段读取的是固定推论及原审计记录，没有重新执行其原科学任务。

### 11.4 HIA与原owner之间的开发边界

[停止场profile核对](HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)表明64位载荷加载会重求解，32位和有限效用加载会重建轨道并核Bellman行；这些成本必须在部署账中。三种wire/source/runtime不互通，源派生也不继承资格。

新增native工作应复用已经发表的真实HIA源、ABI和输入域，逐项比较新头的Q、停止优先规则、观察mask、状态和拒绝。旧Integer Bellman或Stopping的原生调用不是新有限额度头的通过记录。数学head只能计算在其模型下的未来动作价值；可用观察额度、pending未知效果、真实支出、绝对截止与撤销由原owner提供，rebase不重置它们。

[预算与时钟源码审查](FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md)已确认原AuthBusAuthorityHost具有available+reserved+consumed守恒、精确重试、派发围栏、Indeterminate保留占额和认证结算，Bao已有真实组合；框架并非没有预算owner。当前缺的是真实观察来源/decoder、原terminal到有效符号的接受关系，以及它在原操作owner中的持久化消费。收费失败也能Completed，不能用已结算次数当成功观察数；ProgramCell no-match仍生成checkpoint，不能承担观察前拒绝。原quota单位、成功观察h、尝试A、费用C和绝对D分开绑定，跨时钟域需原宿主锚点。V6另有JointOwner事务链，其事实保持原scope，不与AuthBus任意互认。

框架的改动中心仍是这几处真实连接，而非推倒四十模块。保留single writer、原journal/witness和独立评价；热路径执行数值核，慢路径验证候选、更新参数代次和迁移结构。首条完整学习闭环仍按原DEVELOPMENT推进memory retrieval ranking到真实outcome/delayed correction，再到独立评价、原owner采用和后继冷消费。

### 11.5 RSI的验收对象

本轮外部研发者写代码、局部权重编辑成功、更多cell实例或结构迁移正确，都不足以直接记为系统已递归自我改进。需要版本化的不仅是被改模型theta，还包括提出修改的过程phi；在相同父代、信息和总成本下，比较改进后的phi在后续未暴露任务上的贡献，同时保留旧能力和失败回退。

ICML2026 Self-Evolvers的因果经验干预支持检验经验是否真正被使用；PLATE提供固定几何子空间、可训练低秩部分的强对照；2026树突向量教学及平台可塑性研究支持可检验的分组credit和事件触发更新。它们给出机制和对照，不替代Hepta自身的多代未来任务证据。当前可以继续推进cell-based架构，不能把已完成的局部合同写成全面超越现存Agent或全部blocker闭合。


## 12. C1 原 owner 接通后的实际进度

共享 retrieval writer 与同一 Ledger 的历史只读接口已经通过一组 23 项限定测试，原签名链、SQLite、同 Arc writer、source drift、witness 失败及之后继续写入的历史读取都有实际用例。五份受测格式化源码已同步 PR 8921。两项普通 CLI 通过新构建 worker 与真实 Agentd 消费已注册 head，原 outer 1 是收集器错误，后续只读恢复不增加执行数。[本轮详细结果](C1_CONTINUATION_ACTUAL_R1_ZH.md) 保留源码、组合 overlay 和失败范围。

这支持沿现有框架定向改造：统一干细胞协议及生命周期，容纳连续/事件态、精确离散控制态、精确记忆三类状态语义；暂保留七个功能族，以消融收益决定进一步分化。新增细胞数和仿生名称本身不是能力证据。

下一条连接是 typed retrieval commit/ACK 穿过 core、wrapper、State、socket，再把原 assignment、实际送达 context、physical request、RunStart/Decision 和独立 Outcome 显式关联。typed carrier R1 的14项新增用例仍待干净组合执行；借用式 NativeTerminalRead 已取得另一原唯一执行的限定资格：infer-core 122 PASS（7新增）、两个同源 Codex capture 集成 2 PASS，最终五源与受测字节相同。该成绩属于固定9e加阶段组合，不继承前述23/2项，也不代表当前主线整合已通过。[TerminalRead原结果](terminal_read_qualification/RESULTS_ZH.md)保留原ignored1及完整执行范围。历史读取保留未确认 ACK 和实际失败状态；它不补造原输入、不恢复预算，也不赋予当前权限。

h/a 有限尝试参考另已完成 1800 posterior、1800 joint-history 与 54 个小状态完整枚举；它解决已知观察律的有限决策计算。新的 HIA 主机环境要先冻结真实 compiler/loader/source/预算，再取得原生运行结果。系统递归自我改进仍需可版本化改进器、多代未来任务、完整成本下的强基线、因果消融和实际采用；由外部开发者持续提交代码不能代替这些实验。


## 13. 完整数值帧、当前组合缺口与下一步分化

### 13.1 本轮新增的实际结果

HIA bulk 正常 case 已在原 10M 门下完成，实际参考步数为 6,663,754；随后另一个冻结资格把完整 15 节点输出接到原 owner。新资格有 2 次编译发射、6 个 CoreVM case、6 次 admission native 调用及 1 次 owned 调用，outer 0。原 106136 字节输出与完整 artifact 身份保留，272 项只读检查确认质量、尺度、Q、动作、终态和孩子索引；三步头的 V=413/512，动作 observe。completed=1、pending 为空、lease 释放。这闭合了特定数值核到原运行时 owner 的一段连接，真实输入 decoder、当前 observation 接受、生产权重采用和 Agent 未来收益仍须分别接通。[完整结果](finite_native_bridge/FULL_FRAME_R1_RESULT_ZH.md)

这条实现仍包含 Python admission/bridge/保管层及既有 host/runtime。HIA 数值核实跑不能改称整个 framework 已经 HIA 原生。0.269662071 秒是 owned host 调用加解码与保管，不能用作纯指令延迟或完整 Agent 加速比；与旧/new ELF 的比较也未由两个相同新 ELF 的角色执行建立。

PRED 的新冻结诊断现已有完整原数组，而不再只有启动记录。两家族各 64 个独立 seed 及其镜像、每流 64 观察；镜像不增大独立样本数。相较 rho=0，rho=1/128 的全时点准确率只增加 0.09765625 与 0.0732421875 个百分点；末端两族各多对 3/64。事后已知律 oracle 给出的分类条件超额约从 2.05 降至 1.85 个百分点、从 4.99 降至 4.88 个百分点。平均末端改善尚不能抵消旧任务门或证明自然任务的收益。[原始结果](pred_fresh_diagnostic_r1/RESULTS_ZH.md)及[事后分析独审](pred_fresh_diagnostic_r1/SAVED_CONDITIONAL_RISK_INDEPENDENT_REVIEW_ZH.md)

固定参数二元模型的观察矩研究另实际完成一次 29581 项整数/Fraction 检查。它给出 R_k=(2p−1)^2(1−2h)^k 的可辨识域、重叠窗口协方差和颜色组置信设计；p=1/2 或 h=1/2 等退化边界不能靠增加同类矩反演。共享参数和跨轨迹混合反例明确了适用范围。[数学结果](pred_moment_identifiability/RESULT_ZH.md)不增加实际 PRED 样本，不是新的采用门。

### 13.2 分化的重点是状态和学习机制

七功能族继续保留。需要增加的是可验证的状态表达和跨模块事实连接，而不是先增加生物学名称。

| 功能族 | 现有基础及本轮可确认进度 | 下一项研究与 HIA 开发对象 |
| --- | --- | --- |
| PERC | 具名 encoder 与结构化表示接口已有；当前 HCSN 数值输入不等于自然语言或多模态语义充分状态 | 同任务 encoder/压缩/控制损失消融；固定输入身份、精度和工作量后再下沉数值核 |
| MEM | 原 writer 与历史读取有各自实际限定测试；新的 typed reply receipt 和新鲜窗口连接仍为源阶段 | 让原持久 ACK、已送达 context 与真实 RunStart/Outcome 相连；精确事实和概率记忆保留不同语义 |
| PRED | 完整联合态诊断和精确矩研究已有；固定离散参数 bank 不含本次生成真值 | 研究只依赖观察的联合参数/隐态后验，比较同信息与总成本；计数核、积分精度、校准与采用分别验证 |
| CTRL | 有限 h/a 决策参考与完整 HIA 帧实跑；NDU 有固定模型的求解和各组有限测试 | 把实际尝试、费用、绝对期限和未知效果留在原 owner；按明确目标接入真实后继 |
| ACT | 原执行/状态机存在，TerminalRead 有固定组合的实测；新的 native retrieval 连接待组合验证 | 原权限、Memory/FinalUse、一次派发与当前上下文共同绑定；冷恢复只保留事实，不凭历史票据新发请求 |
| VERIFY | 数值拒绝、完整原件、恢复审查和多代采用数学已有局部结果 | 同信息强基线、独立未来任务、全部成本与失败保留；评价数据和目标不能由被评价候选自行改写 |
| LEARN | 有限读出编辑、eligibility 和局部 plasticity 已有实现；系统级改进器收益未建立 | 版本化提出/定位/编辑过程，验证其对后续任务学习效率的因果贡献，并保留回退与旧能力 |

下一种 PRED 表示的静态候选以 N_t(z,f,c) 保留当前隐态 z、累计翻转 f 和累计正确发射 c 的联合路径计数，再以独立截断 Beta 先验的积分得到后验质量。第一观察不施加状态翻转；不能把真参数从模拟器注入候选。对至多 64 次观察，每个计数至多 2^63；8320 个 u64 槽的一份缓冲区为 66560 字节。总和在第 64 步可到 2^64，需要更宽累计或分符号求和；Beta 积分的有理数大小另论。这里记录的是推导和实现设计，新增候选执行、HIA 编译及能力结果均为 0。Core v9 的 u64 LE 内存 opcode 与既有 v8 数值资格分别绑定，不能直接继承上述 R1。

如果该候选在相同信息下减少模型失配，仍要支付比旧 24 质量状态更大的内存和计算成本。固定参数模型的闭合也不证明任意非平稳环境。重置、遗忘、参数漂移与有限窗口分别需要自己的生成假设及对照；不能用一条漂亮后验公式省略这些问题。

### 13.3 干净组合测试暴露的是真实输入缺口

Rust clean39 R3 的同源 Codex 构建成功，库测试编译因缺少根目录 MODULES.json 失败；实际测试数 0。原 10802 路径已按声明清单恢复，失败表明清单遗漏了一个外部 include 输入。现有全文件身份记录、局部 crate 通过和完整依赖闭包是三个不同的验收对象。[R3 原终态](canonical_rust_materialization/CLEAN39_R3_PUBLIC_TERMINAL.json)

后续 57 源组合将 C1、N1、N2a、N2b.1 的 typed 连接放在同一冻结基底上，分别构建同源 Codex 与 hepta-infer-worker，再执行五个完整库、两项 capture 和 54 项必选新增用例。该新组合尚未执行。原 writer、NativeTerminalRead、旧 Stage2 的通过和失败均按其原版本保留，不能拼成当前主线全绿。

N2b.1 源码把成功的 retrieval reply append/fsync 与不可克隆、不可反序列化的同 writer receipt 绑定，并保留原新鲜窗口和父取消关系。重复只读核验可以成立，但不能凭它获得新的派发权。下一层仍需原 journal 中一次完整 prepare/dispatch 提交与一次消费证明，且必须通过原 RunStart、Memory、FinalUse 和当前 deadline。这个方向保持现有 ownership，不增加一个拥有所有事实的全局控制器。N2b.1 的六项新增用例已写，Rust 执行仍为 0。

### 13.4 并发 NDU 增量如何改变当前判断

固定 99041e08440d9952b81fee198cb62eea6642189c 的 [NDU V10 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)已不再把所有 DAG 连接描述成 source-only。其发布记录包含八套共 72 项普通测试的各自原执行。完整 H36 图新增的原 8 项低层测试通过，132 份源前后相同、142 成员完整归档已保留；与此前固定策略族的原 7 项分别记账。本轮核对的是该说明、原接受记录及具体结果 README，没有重复原套件或把它们合并为本会话新实测。

完整图实现给出已声明成功条件模型内的值包围和具体下界政策，但真实 owner 的全部约束、完整 2478 节点 public entry 实际运行、自然校准和新目标收益仍未由这组低层测试建立。它继续支持沿原 JointOwner/FourRegistry 接通完整控制问题，而非另造一套全局 owner。第11节的 V6 SOURCE_ONLY 描述是当时固定版本的历史状态，后续实际成绩以 V10 的具名来源为准。

### 13.5 距离原目标还缺什么

现阶段能确认的进展是：共同 Cell 协议、部分持久状态和恢复、若干精确控制子问题、HIA 数值核与原 owner 的连接，以及逐步完善的 typed retrieval 接线。仍需完成一条完整的普通任务链：原 assignment → 实际送达 context → 真实 request/RunStart/Decision → 独立 Outcome/延迟修正 → 有来源的学习 credit → 候选 artifact → 原 owner 采用 → 后继冷消费及回退。

在此之后，真正 RSI 的实验对象是改进器本身的版本变化，而不只是被改模型参数。在固定父代、可见信息、计算和外部作用总预算下，需要新任务、多代对照、经验删除/打乱/替换等因果消融，证明新改进器更有效地产生后续改进。生物学机制为状态、时间尺度和学习规则提供候选，跨任务优势和成本则由 Hepta 的实际结果决定。当前没有依据宣称全面超越现存 Agent、全部 blocker 闭合或一次工具会话已经持续自主研究超过 40 小时。


## 14. 从固定 bank 诊断推进到联合后验与新的 HIA 内核

### 14.1 PRED 的下一步已有具体源码

此前两族诊断的全时点收益不足，仍需解释表示与校准差距。本轮新增连续先验参考，保留隐符号、翻转计数、发射匹配计数的完整联合；分量内使用截断 Beta 条件矩，跨分量保留参数–状态及参数–参数相关。初次观察没有潜在翻转，预测在观察前计分，符号后验在观察后计分。源码与独立短路径有理数 oracle 均已固定并审读，实际数学执行门另列，不以源码存在计算完成率。

新 HIA 计数核把先验无关的有序路径计数作为独立数值对象，使用真实 Core v9 u64 buffer 指令。它与 F64 联合质量参考承担不同角色：前者的整数守恒和边界可精确核查，后者完成给定连续先验下的预测与后验。两者都不能凭借合法数组自行取得真实观察或宿主状态的写入权限。

### 14.2 有限参数节点不必等于先验支持错设

新增有限求积推导说明：在这个固定参数、多项式似然、64步范围内，有限节点可以对明确的一组积分精确，即便真参数不等于任何节点。40×40 Legendre 是统一充分规则；若对先验测度直接构造 Gaussian，33×33 即覆盖一步预测与所列参数交叉矩。因此不能仅以“bank没有真参数”解释所有误差；旧任意bank也不会因此自动得到求积资格。

这给出可检验的三条表示路线：整数计数及后续积分、连续计数联合质量、经明确精度核查的节点联合质量。比较必须同模型、同观察过滤、同先验、同终止规则，并记录构造、执行、校验和保管成本。候选代码静审、有限数学命题、浮点数值门及真实任务收益分别结论。

### 14.3 架构与七族分工保持一致

这些新路线属于PRED内部kernel替换。MEM保管原状态和有序观察；VERIFY核完整数值结果、观察时点及独立任务指标；CTRL在原预算内选择动作；LEARN生成候选并申请原owner的后继采用。无需为了新增一个积分表示而增加Cell family，也不能让PRED顺便接管记忆、执行或采用。

工程线上，缺失的外部构建输入已进入新10803基底；57份typed retrieval源已完成真实格式门及完整差异核对。五库与两项capture的正式门尚需其原执行结果。另行推进的N2b.2继续处理原native journal派发与生命周期限界；真正的物理consumer、原deadline、Decision与episode映射、独立Outcome和下一版本采用仍是完整改进闭环的必要连接。

数学工作的作用是缩小需要凭经验搜索的空间，同时把可计算条件写成实际接口。它没有改变第1节对RSI的判断：整体方向可行，当前仍需普通任务完整闭环和改进器多代因果收益，而不是以局部公式、节点数量或新代码行数宣布全面超越。

具体源码、原格式终态和各项资格见[验证记录第64—65节](VALIDATION.md)、[连续先验理论](pred_continuous_prior/THEORY_ZH.md)、[计数核证明](pred_count_kernel/COUNT_KERNEL_PROOF_ZH.md)及[先验Gaussian附加命题](pred_continuous_prior/PRIOR_GAUSSIAN_BOUND_ZH.md)。


## 15. 数学参考开始取得执行证据，生产闭环继续按原owner推进

连续先验参考的第一个小规模资格现已实际通过：三个先验、完整短前缀与独立有理隐路径oracle共73,686次比较，最大误差约2.98e-16；原执行和全部逐案结果已保存。这把PRED的一项源阶段候选推进到明确的短流数值资格。64步浮点完整轨迹、四千余先验组合和自然任务优势仍须各自检验，不能按局部通过推算系统完成率。

另一个独立BigInt参考以游程组合数直接生成长计数帧，包含真实63→64转移与超过2^53的计数。它给HIA整数实现提供了不同算法来源的期望输出：公式、字节和新内核实跑成为可逐项比较的对象，而非递推与自身互证。有限求积的两份理论也已由另一审查者逐式核对，节点构造及浮点运行仍待实际结果。

MEM→ACT连接方面，N2b.2原journal准备核心先处理新生命周期代码的分配前限界，再保留原native状态机、当前writer及一次proof。它并不赋予历史receipt新的执行权；physical send消费者、原deadline/currentness与独立Outcome继续是核心工作。57源原组合门中两同源binary构建成功，但lib --no-run发现新fixture误用摘要Display接口，实际测试仍0；最小修复与新门分版本推进。N2b.2后继研究源另行保管，不将不同版本成绩拼成生产通过。

对干细胞与重构选择，这些结果支持原有结论：统一生命期/版本/成本/权限协议，保留不同状态和学习语义的kernel；PRED的三条表示路线可在同一族内竞争，不需要新增一套Cell分类或全局owner。真正RSI必须在任务完整闭环之后，证明改进器版本对未来多代改进具有可归因、计入成本的收益。

参见[验证记录第66—68节](VALIDATION.md)、[连续参考实际结果](pred_continuous_prior/math_qualification_r0/RESULTS_ZH.md)及[独立长流参考](pred_count_kernel/COMBINATORIAL_ORACLE_PROOF_ZH.md)。


## 16. 64 步数值资格与工程集成的当前进展

连续先验PRED已通过真实Colab长流资格：5先验、20条固定常量/交替流、64步，140检查点、280状态、452,440比较，完整保存状态另经只读复核。直接互补候选把该面板最大非零joint相对误差从约6.22e-15降到2.55e-15，两版最大绝对误差相同。这改善同一数学模型的数值实现；任务预测能力仍需同信息、同总成本的独立实验。

条件误差推导保留共同归一化因子，并补齐独审指出的摘要额外乘法下溢余量。它为Gaussian节点表示和HIA实现提供明确比较对象，尚未决定哪一种表示在任务上更优。整数count核取得原compile-only通过：Core admission与两次机器码发射成功，ELF38,720B；VM/native数值资格仍待自身实际输出。

工程连接方面，修复一个摘要Display误用后，57源五库门实跑797项，779通过、18失败；54必现例全部出现，其中14失败。定位已落到配置/运行阶段、V2输入解析和旧路径fixture。保持生产约束的最小修订继续推进，capture与physical consumer未由本门覆盖。

这些结果继续支持共同干细胞协议、多种kernel语义和七个功能族。差异应落在状态表示、学习规则与成本上，由原owner生命期及采用协议组合。决定性工作仍是任务完整消费闭环，以及改进器对未来多代改进的可归因收益。

[验证第69—72节](VALIDATION.md)、[长流原报告](pred_continuous_prior/long_pattern_r0/EXECUTION_RESULT_R0_ZH.md)、[HIA编译](pred_count_kernel/COUNT_BUILD_ONLY_RESULT_R1_ZH.md)、[五库实际结果](canonical_rust_materialization/NATIVE_N2B57_GATE_R1_RESULT.json)。


## 17. HIA 计数实现已从编译推进到固定面板数值执行

原count数值资格现已通过：8个正例和16个拒绝例，48个CoreVM案例、48次native调用，两批均消费固定Core/ELF。正例包含真实63→64转移及超过2^53的整数；独立BigInt参考给出期望完整缓冲摘要。最大1,280,618步保持原10M预算，原失败与编译阶段记录仍保留。完整保存测量又经root只读复核，实际返回帧全文与真实宿主消费仍在下一层。

这一进展关闭的是明确数值内核在固定输入上的执行问题。先验积分、可见观察来源、owner状态、下一版本采用及任务净收益各有不同输入与完成条件；计数核不能替它们产生证据。PRED可在整数计数、连续联合质量与Gaussian节点表示之间比较，保持同一观察过滤与任务预算，不靠新增family获得名义能力。

新主线[phase-type stem架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/research/hcsn/20270101_phase_type_stem/ARCHITECTURE_ZH.md)也支持同一方向：连续时钟与有限隐相位承载时间belief，facts/program保留明确离散语义，typed role与原owner承载分化和采用。root已读该架构全文；该目录的其他实际成绩须按各自原记录另审，不合并为本轮新增成绩。四相模型属于PRED内部专化，无需为它另增一个Cell功能族。

因此，优先推进共同生命期合同下的数值核和真实消费接线；架构保留多种状态与更新语义。系统目标仍由完整任务闭环和改进器多代未来收益检验，不能以局部数值通过宣布RSI或全面超越。

[验证第73节](VALIDATION.md)、[HIA数值原报告](pred_count_kernel/COUNT_NUMERIC_RESULT_R0_ZH.md)、[root原件复核](pred_count_kernel/COUNT_NUMERIC_ROOT_RAW_REVIEW_R0.json)。


## 18. PRED 的连续先验节点表示已取得构造资格

Gaussian R0原Colab实验完成10条规则的根隔离、正权重、正交关系和408个矩审计，并返回全部原产物。root又从保存的F64字面值独立重算408个矩，最大绝对误差约5.49e-17。该结果把节点表示从形式设想推进到可重复读取、可验证的实际数据；下一步可在相同先验与观察下实现2178质量槽的双参数隐状态滤波器。

架构选择仍由状态语义和任务成本决定。连续未知参数的计数积分与有限节点表示可以共享PRED接口；已知参数的有限隐相位和真实物理年龄则保留自己的时间生成元。把三者都称作HCSN不能消除它们在信息、状态和误差条件上的差异。33阶规则只对规定次数的多项式积分提供精确实数层依据，F64递推和长流后验需要额外分析。

接下来的具体工作是正路径相对投影界、保存精确参考上的同条件滤波比较，以及通过后再接入HIA数值核和原owner消费。先验证节点减少是否在实际长度带来成本收益，再决定分化实现；无需因一种新的数值表示增加Cell功能族。当前构造资格没有闭合真实观察、任务净收益或改进器多代RSI收益。

[Gaussian原执行报告](pred_continuous_prior/gaussian_rule_r0/EXECUTION_RESULT_R0_ZH.md)、[root保存原件复核](pred_continuous_prior/gaussian_rule_r0/ROOT_SAVED_REVIEW_R0.json)、[验证第74节](VALIDATION.md)。


## 19. HIA 计数核已取得原 owner 完整输出帧资格

在固定24案例上，原代码owner已实际完成acquire、24次调用、release与关闭，取得72份完整原返回缓冲。8正例66,560个整数槽全部符合独立参考，16拒绝例保持原三缓冲。另由只读collector把完整原SQLite中的nonce/request/result与issued artifact字节相连，完成68,431项核对。这里已经超出单纯输出摘要检查，覆盖了实际HIA缓冲返回及代码lease寿命。

架构上的下一层依然是业务状态消费：这一个HIA代码owner不能替代PRED或Agentd当前owner，也不产生真实观察来源、任务credit或下一版本采用。原T64数值来自固定T63参考输入；串行模型轨迹和任务能力必须按各自原观察建立。现有框架的owner/journal/artifact结构能够承载这一数值接线，值得保留并把细胞kernel、宿主观察与采用接口明确分开。

对于分化数量，这仍是PRED族内一种整数实现取得资格，不是新增一种功能族。后续与连续计数和Gaussian节点的取舍，要把同先验、同观察的正确性和完整成本放在同一比较中，再由业务owner采用合格版本。

[验证第75节](VALIDATION.md)、[完整原结果说明](pred_count_kernel/COUNT_FRAME_RESULT_R0_ZH.md)、[独立原件复核](pred_count_kernel/COUNT_FRAME_READONLY_RESULT_R0.json)。


## 20. 浮点后继的最小架构改动已经明确

Gaussian PRED已补条件舍入推导及固定二叉归约的逐操作界。两次各自冻结的精确算术检查完成；后者以γ12覆盖T≤64，下一观察概率条件相对界<7.42e-14。该界负责字面节点模型到浮点算术，连续先验投影、实际平台执行与业务收益保持各自证据层。

现有Hepta并非完全没有F64：两个明确的native研究profile已有标量加乘、GEMM完整图及机器字节检查。通用Core仍为整数，原服务尚无新profile选择。最小路线是复用这些叶子和完整图机制，补除法、固定归约、完整帧及原owner接线；不必为了一个PRED数值专化先重构整个语言和框架。

确定归约改变的是PRED内数值实现，不是新的细胞功能族。有限33阶节点表示的64步合同也不能靠重置状态延长。跨时域需要真实历史重放、可证明充分状态或明示近似迁移，并计入生命周期成本。共同干细胞协议仍应承载多种kernel、版本和真实观察；仅数值稳定性不能推出RSI或新任务收益。

[验证第76节](VALIDATION.md)、[实际算术与设计说明](pred_continuous_prior/gaussian_node_r0/NUMERICAL_PROFILE_PROGRESS_R0_ZH.md)、[F64实现审查](pred_continuous_prior/gaussian_node_r0/HIA_F64_EXISTING_PROFILE_REVIEW_R0_ZH.md)。


## 21. 分化继续依据状态语义，资格入口先落实可执行失败

固定Gamma/Beta研究审阅进一步支持共同干细胞协议、多种动力核的路线。已知速率四相belief、未知速率Gamma的(n,phase,t)联合状态，以及未知离散参数的Beta计数后验，在充分状态、尾界和时间语义上不同。七个功能族、十一角色、十七合法绑定可继续承载这些专化；不应仅因数学表示不同增加功能族，也不应为了统一名词而丢掉后验状态。

已修复一个实际的研究入口问题：原科学脚本可能在门失败时仍以0退出。新增隔离CLI已用13个真实子进程覆盖正常报告、失败门与畸形/漂移输入，返回状态全部符合冻结合同。原科学结果仍保留其原资格，新入口的默认正向路径需要自己的兼容重放。这使后续自动开发能够依赖明确的失败信号，避免把进程完成错误地计为能力通过。

Gaussian HIA候选也出现了可定位、可证明的源码边界问题：正常输入的精确商可以在subnormal域，而RNE结果仍为最小normal。R1已在一个除法函数中补齐该分支，并给出独立有理反例和更新的静态预算；官方解析/编译/数值执行尚待原结果。当前滤波图只提供本步观察前预测，T64后预测仍须独立只读算子。接口、时间点和输出身份应由编译与owner合同明确表达。

因此下一阶段保持现有owner、journal、lease、原截止时间和版本采用框架，依次完成固定HIA图的编译/数值/完整帧门及业务消费。数学证明、过程退出合同和任务收益分别提供必要证据；只有在真实任务与完整成本下，多代改进器持续改善未来能力，才能进一步判断RSI目标。外部开发者此次修改源码不等于Hepta自身已完成递归改进。

[验证第77—79节](VALIDATION.md)、[Gamma研究审阅](gamma_phase_review_3592/GAMMA_BETA_SCOPE_REVIEW_ZH.md)、[CLI实际结果](gamma_phase_cli_v2/RESULTS_R0_ZH.md)、[HIA R1源码](pred_continuous_prior/hia_pairwise_r1/README.md)。


## 22. 分化研究的下一层验证已产生明确结果

Gamma严格入口已实际兼容原科学面板：一次驱动调用沿原六轨迹运行，208记录、12数组和完整科学结果与原件一致，九门全部通过。这闭合自动开发依赖的正向执行合同；采用决策仍须看新任务和完整成本，不能把同一面板的入口兼容误当成学习收益。

Gaussian HIA候选的官方assembly则实际拒绝无输出store的文本语法，后续验证和发射均未进入。该缺口已经定位到生成器的空输出赋值表示，适合最小局部修订；现有owner、journal和HIA整图机制无需因此重构。数学后验界、源文本可解析性、生成码数值、状态帧保管和业务消费仍是不同层次的必要条件。

原云投影任务的当前runtime已不可在原账户分配中找到，但原科学终态继续UNKNOWN。保持原作业与未派发后继的身份分离，并为后继重新核当前资源，使研究能够继续而不复制未知原执行。共同干细胞协议、多种动力核与七功能族的架构结论保持；系统级RSI需要独立任务结果、归因、版本采用和未来多代净收益。

[验证第80—82节](VALIDATION.md)、[Gamma实际报告](gamma_phase_cli_v2/default_entry_r1/DEFAULT_ENTRY_RESULT_R1_ZH.md)、[HIA实际拒绝](pred_continuous_prior/hia_pairwise_r1/COMPILER_ONLY_FAILURE_R1.json)。


## 23. 共同干细胞协议的具体组合依据

Mixed候选以带类型和类型组织Program、PhaseBelief及原三核，保留各自充分状态与转移规律。条件保持引理及独审支持固定配置、同一完整输入下的组合；跨分区、原journal/deadline、外部操作和版本采用仍需各自合同。6个新增真实文件用例的首次Rust资格继续推进。

HIA Gaussian R2已通过正式解析、验证、发射和链接，原Core/ELF另经root复核；下一层是数值执行、完整帧和真实消费。原三项CLI失败修补及两capture也已实际通过。这些结果支持保留现有owner/journal与HIA整图框架，逐项扩展。

七功能族、十一角色与kernel表示保持分层。系统RSI仍需改进器产生新版本，经独立任务评价、原owner采用与回滚，在未来多代取得含探索/部署成本的可归因净收益；外部开发修补尚不构成自主递归改进证明。[验证第83—85节](VALIDATION.md)。


## 24. 五核混合日志取得实际资格，分化仍按状态语义划分

当前neuron的Mixed R6实际516测试通过、1忽略，并完成最终Clippy/fmt，全部已测源字节保持。本提交将Program和PhaseBelief纳入活动mixed dispatch。新文件日志用例证明固定测试内，独立typed owner与混合owner得到相同完整checkpoint和回执；冷重开保持原时钟、后验、离散程序状态及原deadline，类型/配置替换在写日志前被拒绝。

这具体支持“共同干细胞协议＋多种充分状态内核”的路线。干细胞应统一身份、端口、生命周期、owner、状态schema、资源与学习/采用接口；专化内核保留事实记忆、离散程序、时间痕迹、已知速率相位belief和未知参数联合后验各自语义。五核不是五个功能族，也不把七个族扩成五加七类。PERC/MEM/PRED/CTRL/ACT/VERIF/LEARN与十一角色的分层仍成立。

本轮实际失败还揭示一个研究方法问题：首次零时间观察可以精确落在Q24，不能为了“连续状态”标签要求每一步必然非Q24。修复基于固定似然和先验的精确推导，并保留之后的完整状态、恢复和拒绝测试。数值特性必须从具体动力学推出。

状态流codec的450项实际检查及固定面板容量证明解决了后验记录过大的一个工程障碍。接下来的连续滤波科学门、HIA原产物数值/完整帧、原业务owner采用和任务收益仍分别收集原结果；长期RSI还要求改进器提高后代改进效率，在未见任务上计入探索、计算、失败和部署成本后持续增加效用。外部开发者完成这些代码修补本身不是该证据。

[验证第86—87节](VALIDATION.md)、[Mixed实际报告](mixed_kernel_r1/README.md)。


## 25. 连续后验数值基础闭合，继续连接真实任务与递归改进

HIA固定原Core/ELF的36VM/20native/75buffer与Gaussian科学面板的1524对照/48拒绝已各自取得原成功终态和全原件。root独立复算、完整解码与源码身份核对通过，原失败与UNKNOWN仍按原身份保留。这关闭了明确的有限数值/存储缺口，不把不同实验的调用、模型或owner资格混合。

当前适合继续采用共同干细胞协议、多种充分状态内核和七个功能族的分层。整体框架保留原owner、typed journal、预算和恢复；下一关键实现是实际任务outcome→credit→typed参数信号→真实候选payload→独立评价→原采用→不同任务冷使用。原producer/长期owner已存在，上游自迭代coordinator仍未完整产品组合。

新的[完整综合审计](CURRENT_CELL_SYSTEM_STATUS_ZH.md)列出七族当前证据、HIA开发顺序、真实native历史、新seed失败族诊断、84文件构建和最新研究的可检验映射。[条件收益命题](RSI_GAIN_AND_LINEAGE_CRITERION_ZH.md)同时把改进器自身作为评价对象，显式计全部失败搜索/评价/部署成本，并补上选择后部署条件均值桥。数学命题不保证总能找到更好版本；实证与自主谱系仍需实际运行。


### 第25节后续：实际 native 历史已完成

原R2 ELF的独立历史门已完成seed与64次实际更新，再以实际T64帧调用耗尽拒绝。主审保存件复核2,139项通过，完整263 buffer和64条相邻实际状态关系均可追溯。它排除了以独立oracle状态逐次输入冒充连续运行的问题；一个固定合成序列仍不构成业务owner或RSI。下一步以完整typed checkpoint、正确ABI/链接profile和真实本地执行/恢复成本接原owner，保留原journal与外部操作身份。[验证第91节](VALIDATION.md)。
