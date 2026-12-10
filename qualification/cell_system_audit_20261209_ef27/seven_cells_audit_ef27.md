# Hepta 七类细胞：源码、实际结果与集成审计

日期：2026-12-09；审计者：seven_cells / ef27。此报告供当前全仓审计与实际修复使用。

## 结论与重要版本纠正

七类细胞已有真实执行、数值学习、状态持久化、冷恢复和有限跨代使用。当前证据支持继续建设 cell 为逻辑单位的系统，尚未证明七职责组合的跨任务净收益或改进器自身持续变强。角色、计算模板、模型、共享参数组、进程和运行实例不能混为一种“细胞数”。

**3ade4c445f1994baae54ef4988320e32a5e3a98a 是已经包含 #8195/#8202 的正确 Python 集成基底。** 本轮最终静态对比发现，其全部 `scripts` 与 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 相同，architecture workflow 已强制 21 项数值/owner 测试。此前口头报告把 8c/999 的依赖缺失扩展到了 3ade，这是错误归纳，现明确纠正。3ade 缺的是历史九份 `test_hepta_cells_*.py` 与旧 qualification 入口，而不是已恢复的 PRED-1 依赖和新数值修复。当前工作会以 3ade 为底只恢复仍有效的 population 合同覆盖，不重复实现旧修复。

`8c728bf784c878dd2e7fea5cd66fe2508d843331` 与 `9994424c0ce73c07d70d6733930e86e60acbf222` 则仍不能被当作所有研究代码的统一可执行集成版本：两者 Git tree 中没有 `scripts/hepta_pred1`，而 temporal/CfC 源码仍导入它。报告中的成果有独立分支，不表示已经合入该报告树。

本报告的阅读范围见相邻 `seven_cells_read_manifest_ef27.json`。路径清点、字节核验、静态检查、人工阅读、读取既有实验记录和新执行是不同类别。本审计没有重新运行模型、训练或资格实验；任何历史通过/失败数均属于相应原始版本，不是本轮新测试结果。

## 固定版本

| 对象 | Commit | 用途 |
|---|---|---|
| main | 494689d10dde0883f9140b9ed6c42f1c97833fac | 正式框架与 owner 基础 |
| 已有 Python/CI 集成 | 3ade4c445f1994baae54ef4988320e32a5e3a98a | 本轮最小组合基底 |
| 043f 23:47 研究汇总 | 8c728bf784c878dd2e7fea5cd66fe2508d843331 | 七职责、近期结果、架构边界 |
| ca1a checkpoint 9 | 9994424c0ce73c07d70d6733930e86e60acbf222 | 另一条独立研究线的最新状态 |
| 历史 Rust 七职责 | f83e9323d9f402efa9590b73b4ab402b9fb5af77 | CellFunctionalRoleV1 |
| 历史 population 合同测试 | 05d8104df8d5b22d99eac12e418eee88eed13cfd | 原始实际 owner 与 policy 测试 |
| 已有依赖修复 #8195 | bd2442cc15755eb5c79178181706693a638e3a9d | PRED-1 依赖与非空 gate |
| 已有数值修复 #8202 | 60f4d38498221be8083edd5e7ab19b8c7fcc8de8 | PRED-1 / CfC / semantic 数值稳定性 |
| HMM 原始结果 | 2de5abe52c903570681df61b72bcbcb27eeef5c3 | RESULT.json 与执行说明 |
| country 原始结果 | 93eafde10d565820a913e6ed2dec1a9cd093aa86 | scored/summary.json 与调用检查 |
| 正则程序 #8267 | cc05d8c556ac20edf270aa1c7f09c889cb9feef2 | Python 程序机制与9例结果 |

不同版本、不同入口、不同任务线的测试数不能相加成同一系统完成率。早期云403、早期 DecisionExpired 等失败后来已有后续执行，不能当作最新状态；后续成功也不抹去原始失败。

## 七类及实现层次

历史 `f83e9323:codex-rs/hepta-neuron/src/cell_roles.rs:13–22` 枚举依次为 PerceptionEncoding、MemoryAssociation、PredictionSimulation、DecisionCoordination、ActionGeneration、VerificationMetacognition、LearningDevelopment。文件明确：角色不等于 capability type、模型、进程或 NDU 主体，不授予接受、发布、状态写入或效应权限。CellCapabilityContractV1 绑定输入、输出、状态与行为摘要，摘要本身不证明行为。

`8c728bf:scripts/hepta_cells/population.py:13` 的标签为 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。第70–86行路由如下：

| 模板 | 可分配角色 | 准入内核 | 可训练范围 |
|---|---|---|---|
| shared_semantic | PERC / MEM / VERIFY | shared_head | frozen / heads |
| stateful_temporal | PRED / CTRL / ACT | gru / diag_ssm | frozen / kernel_and_heads |
| deterministic | 全部角色 | retrieval / rule_verifier / numerical / tool_wrapper | frozen |

第151–180行允许7–128个实例、必须覆盖七标签、默认两个可塑逻辑 Cell、显式上限0–3。这是单个 pilot 的采用配置，不限制同时推进多少研究，更不支持“两项每小时”的工作安排。CfC 已真实实现并可由 TemporalKernel 实例化，但未准入这一 population registry；HCSN 同样未准入。EVAL 是独立评价权威，不是第八个可训练职责。

`population_owner.py:78–121` 验证实际类和 bundle；`:178–234` 处理 current epoch、successor、冻结 update/eval 规则和未消费观察。`lifecycle.py:687–688` 的 adopt 会重置状态；`:713–741` 的 qualification 是可信宿主 callback。已有 run 保留其原版本，新 run 使用当前版本，stale run 不能继续 adopt。这是明确合同，不是旧 run 仍可执行的 bug。没有一般跨参数 state/optimizer migration 或 Python 自动原生 daemon 激活承诺。

## 七类源码与结果矩阵

源码位置以8c728bf为准，实验另列版本。

| 职责 | 执行 / 状态 / 学习 / 通信实物 | 已有实际证据 | 明确边界与下一判据 |
|---|---|---|---|
| PERC | semantic.py:73–114 冻结 feature backend，:338–495 共享pool/批次；semantic_component.py:113–169 owner-bound step；Rust shared_encoder.rs:223 分发特征，cell_semantic_source.rs:96–180 保留完整FP32/producer/checkpoint/cost，cell_semantic_process.rs:155,283 模型子进程与终态恢复 | 真实Qwen前向、完整1024D源激活、六视图共享研究；ca1a 126个确认文件 learned99/126，等信息ordinary103/126 | 小head不是生成模型；需作者/对象/未来模块隔离、同encoder强基线、少数类与校准不退化、完整成本 |
| MEM | deterministic.py:46–91 精确检索；semantic私有头实际SGD；memory_model.rs:77–182 HMCELL3解析及Q12整数网络，:214 model port；Memory/CurrentCut/source revocation保管来源 | 缓存改进、参数记忆冷恢复、回执保留研究；64→6隐藏单元具有整数全域等价证明及48个新文件后继执行 | memory_model.rs:7–9明确没有forecasting head；重建/记住不是未来预测。剪枝整组CPU只省约0.61%，资格费用未回本。需真实读频、失效、撤回、A→B→A与任务价值 |
| PRED | temporal.py:146–207 episode/cursor/weights-bound state，:224–331 BPTT/Adam隔离candidate，:333–404 参数/Adam/state checkpoint；temporal_component.py:54–103 observe/predict；CfC独立BPTT | 2de5原始RESULT核实256真实Adam步、4训练集、8终点checkpoint与标量复核；HCSN冷恢复/Git历史研究 | anchored HMM只学固定diag特征的3输出系数，不是内核学习；相对EWMA平均差0.00031836 nats，3胜1负、错误率全0.3125；需未见干预与控制效用 |
| CTRL | calibrated_cell_activation.rs:30 固定14D两候选数字适配；cell.rs:171–299 sparse tick/合法选择/资源超限abstain/receipt；普通policy owner保有资格 | learned read/wait或left/right真实变化；country普通区间控制确认18/24→24/24，只追加12次必要查询 | 14D imitation不是完整语义决策；cell_learning_runtime.rs:25 teacher是既有policy选择，不是外部outcome。需终局成功/失败/超时/取消及scheduler/planner/bandit基线 |
| ACT | deterministic.py:216–315 host capability/invoke/readback；lifecycle.py:243–424 意图预留、pending、防重复执行、提交；时序模板可承载技能状态；native consumer/handoff真实工作进程 | 已有两worker交接、冷加载/撤回/重复派送控制；ca1a c4c4实收65B+FD、138枚举节点、88函数求值 | c4c4仅授权read，stage是提案不是已执行效应。需完整decoder/tool链、部分效应、取消、重启与实际单次副作用；同工具ordinary对照 |
| VERIFY | deterministic.py:94–161规则verifier；语义风险head；独立compiler/test/Git/storage回读 | 043f恢复108轨迹1966操作，确认324模型前向；风险/读价变化可诱发可选检查；ca1a强ordinary repair/direct compile对照 | 四终端已有mandatory checker，不能把零错接受全归selector；需selection-conditional校准、错拒/错接受与有价信息净收益 |
| LEARN | semantic_component.py:171–220真candidate且不自行adopt；improvement_program.py:66,154拟合/mutation；population_owner.py:178–234 successor/证据消费；Rust cell_learning_training.rs:91真实daemon观察进入原learner，cell_learning_cold_start.rs:124,178显式冷用 | 真实parent/child/grandchild、cold adoption、正则/剪枝；ca1a自应用(0,0,0)→(0,1,0)→(0,2,0)，封存479后继提交确认 | ToolCell登记不实现LEARN workflow。ca1a60时间块29胜31负p=.650558；043f强迫3代劣于直接执行，独立早停选0步。需共同M0、未见族、编辑器互换、强普通搜索与全费用 |

### 关键原件核验细节

HMM `2de5abe5:qualification/cell_hmm_anchored_residual_20261209/RESULT.json`：PRED相对公共anchor平均NLL改善0.004963453313916177，ordinary为0.00464509770758062；三组PRED优于ordinary，一组较差；各臂分类误差均.3125。四训练集属同一合成族。科学过程wall5.750810257秒、CPU1.039259964秒。256个实际Adam更新由标量读取器核对；这不是新增本轮执行。公共末位系数在一组过度自信，固定该系数的理论最低NLL仍为.782589，因此当前差距不能直接归因时序容量。

Country `93eafde1:qualification/country_evidence_transport_20261209/scored/summary.json`：24确认项，ordinary unresolved读取12次追加信息后24/24，初答18/24；raw/value/always初答15、终答15，2纠正2变坏，24次追加读取。`causal_pair_check.json`记录288批；共享prompt首位置argmax相同只是数值sanity check，不证明完整logit相等。

正则 `cc05d8c5:qualification/numerical_cell_ridge_20261209/FINAL_TESTS.json` 是Python3.12 unittest、9例、4.001秒。它修改scripts/hepta_cells中的原始Python程序，不应被写成进入Rust daemon的生产岭回归链。新增目标为 ||Xw-y||²/n+λ||w||²，正则绑定进程序身份且可继承；不同奇异方向的抑制不等于统一缩放无正则解。新受试者上的实际净收益仍待独立研究。

ca1a `9994424:qualification-results/continuation-20261209-v9/CHECKPOINT-9.zh-CN.md`：HCSN真实369提交切分221/73/75，确认Brier.274835，预选ordinary历史.291957，但ordinary crate先验.253932，预定块检验未过；独立软件反馈496确认项，adaptive与ordinary等价实现概率/动作完全相同，adaptive发现62，冻结63；剪枝64→6、4290→404参数，48任务整组CPU25.891675→25.732813，资格累计CPU下限116.411023018，尚未回本。有限改进器未来479提交确认，预定60时间块29胜31负p=.650558。另一路native6任务trained6/6、frozen3/6、ordinaryargmax6/6。正式50d CORE1239执行为1233pass/3fail/3timeout；不可与另一版本4070项测试混算。

## 五个优先 blocker 与闭合证据

1. **统一可执行集成与契约覆盖。** 3ade已保留#8195/#8202且gate21；8c/999报告树不可视作全部成果集成。恢复05d中仍适用于当前接口的真实population tests，增加显式非空测试入口和来源清单，不重复修旧依赖，也不为旧测试改变产品行为。
2. **七职责联合任务净收益。** 在同一入口、同信息/工具/样本/预算的未来独立任务上比较完整系统与强ordinary实现；已执行、已冷恢复及多代采用不替代这个判断。
3. **跨角色状态、信用与后继消费。** 参数改变后的recurrent/eligibility/optimizer/cache迁移需明确replay、detach、readout-only rebind；split/merge要绑定消息与状态归属。现有migration reference不等于完整器官的学习继承。
4. **改进器自身的迁移增益。** 祖先/后代从共同M0、同历史/预算改进新的任务族，互换执行顺序，计入所有候选失败/确认/研究费用，ordinary搜索和零步为必需对照。
5. **分化与共享的因果价值。** 七职责不是自然最优数；六视图203划分只回答给定表示与价格下的参数分组问题，且partial sharing更强。增加类型需重复负迁移、时间尺度或状态/权限边界证据，同预算retention及净费用通过。

## 逐类下一步可执行判据

| 研究线 | 下一次最有信息量的实验 |
|---|---|
| PERC | 作者/对象隔离新数据，固定encoder/可见信息；共享、私有、ordinary partial sharing与正则读出；冻结少数类/校准门 |
| MEM | 真实查询频率/失效/重开成本；literal、检索、摘要、参数记忆等信息对照；A→B→A和来源撤回 |
| PRED | 新干预与迟延结果；完整概率和实际动作价值双指标；EWMA/滤波强基线；先隔离公共anchor校准误差 |
| CTRL | 端点可判与必须买信息两类病例，读取价格进入typed controller；同预算搜索/planner/bandit |
| ACT | 工具真实结果影响下一状态；双请求单效应、取消迟到结果、重启与撤回；以实际结果计成功 |
| VERIFY | 固定mandatory checker，随机化可选检查；估计额外检查收益减成本，错拒与错接受并报 |
| LEARN | 同M0/任务初态，祖先后代编辑器互换，独立任务族；零步/随机/网格等基线与全代价 |

保留运行身份、typed ports、唯一效应owner、日志、回放、撤回及独立FinalUse骨干。优先重构装载、可观测状态/数据流、版本迁移和运行装配，没有证据支持重写全部基础设施。

## cell-split 四文件独立静态 review

审查路径：`/workspace/scratch/ef27b88c9cac/hepta-cell-split-fix`。未修改，未运行测试。

未发现该diff新引入的功能回归。plan_digest含完整plan字段与child顺序，handoff另外绑定；reopen和CAS均核对；JOURNALv2与SNAPSHOTv1分离正确；checked_add拒绝MAX→MAX，保留MAX-1→MAX。新增测试覆盖计划/候选/transform/顺序/handoff变更拒绝、原字节保留、v1拒绝、原计划冷迁移/回滚和最终代际。

兼容影响：旧v1持久journal明确不能透明续跑，需要独立恢复及新generation；新增公开error enum可能影响外部exhaustive match，仓内所见调用有兜底。

邻近原有局限不扩大本修复范围：临时文件sync_all后rename没有父目录fsync，因此不宣称断电持久性；CAS仍只比current.head而未比保留witness，合法同实现writer会变head，但对外部同head/不同其余envelope字段替换没有新增完整快照一致性承诺。这两点继续列为独立风险。
