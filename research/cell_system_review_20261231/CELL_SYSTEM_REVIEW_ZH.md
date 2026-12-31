# Hepta Cell 系统：架构、研究进度与实际推进

日期：2026-12-31。主审基线：`8e5869608ec18e94b997001865ef5b191c901176`；62个上游提交的增量复核至`ec32807cbe5e5410f1e1dade0e5117c2612612c4`；本轮功能发布头为`babf43ee70f29270bc89db8b8c0dc7796c5d0bf3`。本文是研究与交付记录，唯一全局开发计划仍为 [docs/DEVELOPMENT.md](../../docs/DEVELOPMENT.md)。[README.md](README.md)提供阅读索引，[VALIDATION.md](VALIDATION.md)统一列出实测、静审、未知与待执行的资格范围；不同固定版本的成绩不合并计算。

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
