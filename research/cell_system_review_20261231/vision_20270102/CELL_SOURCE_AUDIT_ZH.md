# Cell 体系当前源码审计与优先开发出口

日期：2027-01-02。冻结提交：19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0；根树：6fa365ad529bb96df4069c032a6810180d16c5b2。

**恢复说明：** 临时执行目录重置后，本报告依据重新取得并验证的31份原源码/报告及保留审阅记录重新整理，不是此前报告的逐字恢复。原报告SHA256为3af053c99432c34943b016da6b6b033ff6734e59f271d25354cd7500fc93566d；原清单SHA256为cfb31d0ceeae47fee6eafad46a814cbd9578c82701c3612a21dde42a54303c8f。本版报告与清单均使用新字节身份，不借用旧摘要。源码基线没有改变，历史实验没有重跑。

## 1. 覆盖与证据层级

本轮完整主树元数据清点记录为68,073个路径条目、58,436个blob文件，以及含根在内按路径核验的9,638个目录树身份。目录条目含7,897个不同subtree SHA，另计根树；路径核验数不能写成不同对象数。分支列表的6,112个名字来自非原子分页读取，并未逐分支审阅历史源码。这些统计不等于58,436个文件均已逐行语义审计或全部历史实验重跑；全树证据的保管范围以主报告为准。

本子审计的31份原文已全部重新读取：最初21份、补充当前功能族/内核源码6份、既有统计研究4份，共410,862字节。逐份计算Git blob与固定提交响应一致，并另存SHA256；[CELL_SOURCE_MANIFEST.json](CELL_SOURCE_MANIFEST.json)给出所有路径、固定链接、字节数和分组。语义审阅聚焦定义、状态与端口合同、进展声明和接线关系；取得完整文本不等于对每行作形式证明。恢复此次清单没有重跑原研究或编译任务。

## 2. 当前源码对旧概括的修正

**七个功能族、十一角色、十七合法绑定。** Perception、Memory、Prediction、Control、Action、Verification、Learning分别表达职责。Value、Decision、Planner、Router均属于Control；Representation、MemoryRead、Predictor、ActionProposal、Evaluator、Plasticity分别属于其余六族。Communication可附于七族，但保留具体family，不能作为重放时的通配符。角色和绑定数量不等于七个已训练完成的基础模型。[角色源码](../../../codex-rs/hepta-neuron/src/cell_role.rs)

**Mixed当前是六标签。** CellMixedKernelV1及对应checkpoint包括Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram。较早源码报告中的五核表属于旧基线。Temporal与TemporalV2是数值版本，不因此增加功能族。[分派源码](../../../codex-rs/hepta-neuron/src/cell_mixed.rs)

**Gaussian是独立异步owner路径。** 普通同步step明确返回IncompatibleBundle，同时存在worker binding、Gaussian request与完整checkpoint构造。checkpoint绑定全部2,178个posterior words、1,712个model bytes、时钟及谱系；两个小读出端口不能替代完整状态。不能因Gaussian未加入Mixed枚举而断言没有实现。[kernel](../../../codex-rs/hepta-neuron/src/cell_gaussian_kernel.rs)、[checkpoint](../../../codex-rs/hepta-neuron/src/cell_gaussian_checkpoint.rs)

**Pair/Program已保留组合状态。** PhasePairProgramCheckpointV1在同一提交frontier保存16个联合概率字及程序bit；forecast单独传播，持久化的是观测后的posterior。后续分化/迁移需保留联合与程序状态，不能只交换两个边缘分布或显示用读出。[组合内核](../../../codex-rs/hepta-neuron/src/phase_pair_program.rs)

## 3. 七族目前的实际实现与纵向缺口

| 功能族 | 当前可指认的实现 | 尚需检验或接线 |
| --- | --- | --- |
| Perception / Representation | shared_encoder的encode_for_cells真实调用一次driver，核验输出后以不可变Arc向准入cell共享同一特征。 | 实际多模态覆盖、缺失模态、漂移适应；在同参数与计算预算下比较共享/独立编码。现有结构不自动提供开放语义。 |
| Memory / MemoryRead | memory_model解析HMCELL3并执行有界整数hard-tanh readout，存在原生feature分支；没有forecasting head，temporal prediction为零，confidence归校准owner。 | 原始事实、情节检索与参数记忆之间的实际来源绑定；撤销、干扰、长期保持和新查询收益。零预测字段不是预测能力。 |
| Prediction / Predictor | 六标签分派、独立Gaussian路径、Pair完整joint/Program checkpoint、Gaussian完整模型和因果forecast请求。 | prior编辑后同历史迁移、长期容量边界、下一新轨迹校准和实际控制收益；保留同信息Bayes强基线及相同保持/费用合同。 |
| Control / Value、Decision、Planner、Router | cell_circuit_route执行native head，再按不确定性、margin、候选顺序选择或弃权；evaluate_selected复核policy、request、input、feature、roster、encoder、generation。 | host先持久化路由再执行、全图累计预算、同预算选择性计算和规划收益；数值路由不包含最终effect权限。 |
| Action / ActionProposal | cell已有prepare、retry-aware enter、decide、commit；重放返回确切原receipt且不重跑模型/核/写入；proposal authority为DENY_ALL，commit交给原owner。 | 把原proposal、真实执行、独立后置条件和迟到反馈连成同一任务链；ACT R3之后的B3、typed caller、FinalUse与实际effect分别验收。 |
| Verification / Evaluator | cell_role_gates已有状态变换、角色迁移和metric绑定；合同本身不安装artifact、不改route、不批准promotion。已有独立结果读回与资格检查。 | 把真实未来任务outcome、候选冻结、统计单位、持续查看错误预算和保持约束接入原评价链；四资本部件只补数值环节。 |
| Learning / Plasticity | 三因子eligibility×独立modulator×learning rate、分组投影、单组与全局L1约束；cell_update生成不可变候选并核owner frontier、generation、mask和预算；Agentd已有非测试producer；iteration定义七阶段。 | 每种kernel的参数型信用、实际payload变化、独立选择、原owner采用及下一不同任务使用，之后才是改进器自身跨代收益。Sparse eligibility不能替代其他核的充分状态或参数导数。 |

当前源见[shared_encoder](../../../codex-rs/hepta-neuron/src/shared_encoder.rs)、[memory_model](../../../codex-rs/hepta-neuron/src/memory_model.rs)、[cell_circuit_route](../../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[cell](../../../codex-rs/hepta-neuron/src/cell.rs)、[role gates](../../../codex-rs/hepta-types/src/cell_role_gates.rs)、[plasticity](../../../codex-rs/hepta-neuron/src/plasticity.rs)、[candidate update](../../../codex-rs/hepta-neuron/src/cell_update.rs)、[Agentd producer](../../../codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)、[learning iteration](../../../codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)。全部固定身份在清单中。

## 4. 有限成功及其不能替代的证据

| 已有原结果 | 已完成的有限范围 | 继续需要的证据 |
| --- | --- | --- |
| Current120的B1/B2/B3，192模块＋2平台组件；4项Cell回归＋1项真实Codex进程续接测试 | 冻结源码编译、自举、恢复及指定集成路径。 | 其余host/编排的HIA迁移与普通任务接线。 |
| Gaussian forecast 46次native；概率保持10,009次；含费净收益保持4,095次 | 各自冻结数值域、ABI、拒绝分支及保存件。 | 同模型、同预测、同费用、同owner的实际组合。 |
| ACT R3共8,633次调用，8,591成功 | 固定hosted-direct数值、ABI与原终态，其余为指定拒绝案例。 | 正式工具链、typed caller、业务owner/effect。 |
| F2研究链采用、冷读、重试、回滚；原72,000概率标量差为0 | 完整产物绑定和固定研究消费者链。 | 原生生产采用、新独立任务及全成本收益；不能把复用旧面板当新独立样本。 |
| Hazard prior 402次native；D5选择器138次native | 一维参数与指定短历史域。 | 原历史状态迁移、独立保持、实际新版本消费。 |
| HCSN forest V5本地及pocket4同面板2,110项断言 | 有限森林整数预算求值及指定算术边界。 | 连续多Cell、一般部分观察、自然任务和设备全成本。 |

这些数字来自固定提交的[当前状态入口](../CURRENT_CELL_SYSTEM_STATUS_ZH.md)及[HCSN当前审计](../../hcsn/CURRENT_AUDIT_20270102_ZH.md)，不在本报告中相加为训练样本或新实验。其重要负结果同样保留：同信息Bayes后验基线强于某些受保护候选；终端投影的新面板有回退；固定rank-8四方向OOF组合没有正收益。它们约束状态表示、评价合同和候选可达域，增加细胞名称不能解决。

NDU已经有[时间一致u64 TV半径的八项实际Rust测试](../../ndu_portfolio_continuation_20261229/time_uniform_confidence_actual_v1/README.md)。新增有界成对效用四资本方法保留该前作，不将时间一致推断写作首次提出，也不把统计部件通过写作RSI完成。

## 5. 继续现有七族计划的优先交付

保留[CELL_FAMILY_EXPERIMENT_PLAN_ZH.md](../CELL_FAMILY_EXPERIMENT_PLAN_ZH.md)的机制与消融方案；以下补充实际依赖顺序和验收出口，不另建平行总框架。

| 优先级与工作 | 复用接线点 | 最小交付与结束条件 |
| --- | --- | --- |
| P0：一个真实任务的行动—学习—后继使用 | 原Cell prepare/commit、独立outcome、Agentd producer、七阶段iteration、bundle owner | 选一个任务入口和一种已资格核；保管原outcome、参数地址/字节变化、选择、采用、下一不同任务冷加载及已付失败/重试费用；实际执行成功和NoUpdate两条路径。 |
| P0：评价状态与错误预算持久化 | fixed-n、NDU时间一致界、四资本纯数值接口、原metric/selection owner | 同一记录绑定候选、任务块、方法、阈值、round/K和累计成本；恢复不重复计数，失败不重置轮次；越界只是独立选择输入。 |
| P1：typed credit和完整状态迁移 | kernel-specific checkpoint、编辑mask、真实时钟credit、正在推进的Gaussian owner | 从原动作时刻状态生成正确维度信用；非平凡编辑改变真实参数，保留同历史、时钟和谱系；沿现有Gaussian/ACT并行工作继续，不重写重复实现。 |
| P1：共享表征与真实记忆 | shared_encoder、HMCELL3、事实/来源与检索接口 | 相同参数、状态字节、写入次数与成本下消融共享编码、情节/参数记忆、replay；测新查询收益及旧事实保留。 |
| P1：预测—控制—动作同任务组合 | joint belief、Gaussian forecast、native route、费用ACT、原行动owner | 绑定同模型、同预测、同费用和原根目标；对照同信息Bayes及强直接策略，测实际净收益与拒绝路径。 |
| P2：有成本的分化、合并与再生 | typed ports、population/split/migration、组织预算 | 新子型提供重复可测互补收益，覆盖路由、迁移、通信、休眠与失败成本；低使用率本身不足以删除。 |
| P2：改进器的跨代增益 | 原候选、评价、NextUse与错误预算 | 旧/新起始模型×旧/新改进器四格对照；相同数据权限和搜索预算，后继在独立未来任务比较，纳入所有失败候选和评价成本。 |

基本干细胞宜为共享协议加可替换内核：kernel、parameter bundle、typed state、ports、editable mask、eligibility definition、cost model、owner/lineage。保留七功能族和十一角色，只有充分状态、时标、稳定负迁移或全成本净收益支持时才扩展子型。

真实RSI需要连续证据：真实结果→可归因信用→内容变化→独立评价→原owner采用→下一不同任务消费→全成本净效用改善→改进器自身学习效率提升。外部助手修改代码和单个算子的数值成功，不是系统自主完成该链的证据。
