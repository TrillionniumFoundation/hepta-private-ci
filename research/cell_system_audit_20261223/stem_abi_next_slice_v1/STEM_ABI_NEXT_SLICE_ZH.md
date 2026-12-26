# 七功能谱系的共同 stem ABI：当前接口与下一最小切片

## 结论与审阅范围

建议继续复用现有执行壳、owner 和受检查的产品消费者，逐项补足实际数据与参数消费；目前没有证据支持全仓重写，也不宜先新增一个只有枚举和转发方法的“通用 Cell 引擎”。共同 stem 应统一身份、因果输入、时间、预算、提交和恢复合同；计算体继续保留各自状态 codec、数值域及原生 ABI。

本次是源码级窄设计，0 新模型、0 native、0 Rust 测试。基础调用链固定在 79744739890e7f8c48455d95602b6e18e09a2fe1；新 CJ05 的五处核心/重放源及全部 19 个最终源身份另按已发布 47067a56e3dfdb2196e694e8fbbd7bf5037cd43c / tree 28b7518eb3ec831c2b2d9cb7ae911b86afe28d76 核对。刚完成的 CLI 构建与三个 AppServer 门只资格了 797，不是 470 的重新构建。研究依据固定在 326cb0b 与后续 9a7f4e9239f2ce97dad7e5dea95b2956facc068e；R1 参数读者是已静审并合成到 470、正在分层验证的 V2 候选，本文不将中间门通过记为整片闭合。每项来源见 SOURCE_PINS_V1.json。

canonical SPEC 已明确“四计算家族、七功能谱系”，且 11 值 CellRoleV1 的数值标签需要保留。七谱系、角色、计算核、逻辑实例和进程不是同一计数。[C01；S01]

## 1. 已有可复用的执行合同

| 边界 | 已存在的真实机制 | 本次仍需保留的限制 |
| --- | --- | --- |
| 模块实现/端口 | RuntimeModuleAbiV1 与 ActiveRuntimeModuleV1；RuntimeTasks::spawn_bound_optional_service 在工厂启动前比较完整选中 ABI | DTO 比较不签发选择证据；模块 generation、Cell generation、writer epoch 分别使用。该任务宿主管理不替代持久 owner 恢复。[S21–S22] |
| Sparse 实例 | CellPopulationRunV1 固定完整定义表；CellDefinitionV1 明确 runtime/native、候选、大小与成本上限 | 表内可有多个实例，但 RunV1::open 固定 CJ03，当前 Agentd/Sequence stage 又要求一个槽；真实 Reader 尚不能直接成为原 CJ04 混合 owner 的 producer。[S02–S04、S07–S08、S23–S24] |
| 一次执行 | 原 scope/op、源 frontier、完整输入、NDU 前驱、不可延长的截止；durable admission 后一次 dispatch，pending 走原 readback | 调用超时不回滚已提交状态；不知道原调用结果时不能换 HOLD、换 op 或重新分派。[S02–S04、S06、S13] |
| 持久 MEM | CJ04 中的实际 first/latest 两寄存器、独立定义/请求/receipt/原生结果材料；原结果可冷提交 | 宽一、同步 validity、固定 HOLD/WRITE/RESET 语义；不是通用向量库或任意检索记忆。AgentdMemReadbackStageV1 本身不持有 native 端口。[S05、S10–S12] |
| 两状态因果读集 | CellSparseMemReadSetQueryV1 指定同一全局 anchor 下的一份 Sparse 和一份 MEM；借用原 owner 完成前后 currentness 检查 | 是已分别生产状态的一次固定读取，不是两个生产事务同时提交；任意旁观 partition append 也会使当前查询失效。128 KiB 是逻辑字段量，非 RSS 上限。[S09、S14–S16] |
| 真正产品消费 | collect_neural_signal 将实际完成后的 request/policy 写入下游；decide_intuition 消费这个新值；实际选中项和 context 再进入原独立 evaluation | 新评分必须有匹配 Generator/Observer 等证据；不能复用旧签名，不能用语义 receipt 代替原 trust/currentness 检查。[S06–S08、S17–S20] |
| 代际状态迁移 | CJ05 固定 parent + 两个 dormant child，父无 pending 时在一个 frame/witness 下 retire + 安装双 seed；retired 在正常 lookup 前拒绝 | 新 profile 为 Sparse-only，不升级 CJ03/CJ04，也不选 artifact、安装 Agentd body、开启 CNS 路由或授权 Final-use。它不是异构 split/merge 已闭合。[J01–J03] |

物理执行壳也已存在：AgentdCellStageExecutionV1 是 worker 内私有构造、单次使用、线程绑定的 token，持原 runtime 和 deadline；其 drive 等待原 owner 返回，迟到再拒绝及时成功。无需另造一个没有现有调用者的执行许可接口。[S13]

## 2. 七谱系到现有角色：责任映射与实际缺口

| 功能谱系 | 复用角色 | 当前可以指到的输入→输出路径 | 阻断实际跨谱系闭环的最小缺项 |
| --- | --- | --- | --- |
| PERC | Representation | 已准入的 Sequence source → 真正 Reader forward → scalar-axis drive → Sparse owner → committed representation | 当前上游 X 的真实性/编码成本与原 admitted source 绑定，不能声称执行了一个新共享原始感知编码器。R1 才在补真实 CAS 三组件到 head decoder 的持续读入；base/adapter 被验证不等于已由本片运行其前向。[S08；D01] |
| MEM | MemoryRead | 完整 MEM 原生返回 → retained result → CJ04 commit → witnessed first/latest → Agentd scorer | 读语义角色不表示 MEM 无写状态；写入由原 owner 命令控制。H12→MEM 顺序例子已真实闭环，但默认产品仍缺控制器生产者与实际 scorer/证据配置。[S05、S10–S12；R02] |
| PRED | Predictor | Sparse 机制已消费 prediction_q24；目前 CellSequenceReadoutV1 明确输出零 prediction | 需要真正预测目标、参数、时序/缺失输入语义及非零预测 head，且真实 forward 的两个通道进入同一受检查 receipt。不能把 drive 复制到 prediction 就声称预测细胞成立。[S03、S08] |
| CTRL | Value / Decision / Planner / Router | 实际 policy 决策已消费提交后状态；另有有界 H0/H12 原生规划与顺序 MEM 示例 | 需要从真实可见历史产生合格 belief/model 的适配器，并持久绑定该 plan 到同一个 MEM 原请求。H12 两 tag、dyadic、h≤2 的输出不等于通用世界模型，也不能直接替全任务 utility/风险签发证据。[S17–S20；R02、C01] |
| VERIFY | Evaluator | 完整转移校验、owner/currentness、独立选中项 evaluation 均有真正拒绝路径 | “VERIFY 神经输出”不能自己升格为独立评估或授权。新数值诊断只能成为待核数据；需要沿已有 evidence owner 验证原输入、选中项、profile、有效期和来源。[S06、S12、S16、S20] |
| ACT | ActionProposal | 候选 policy → 实际选中项 → context/evaluation → 既有宿主准入链 | 需要作用于具体工具/执行宿主的类型化 intent 与真实 outcome 回归。普通 Cell 输出、成功 HIA status 和 memory write 都不是外部效果许可。[S17–S20] |
| LEARN | Plasticity | 已有有界 eligibility/有限编辑研究；最新 R1 LEARN 设计明确 actual Reader→candidate→独立 selection→next-use | 仍需真实参数读取/冻结版本、独立下一代发布与首次消费。全局 NDU 标量不能确定各参数方向；量化 trace 不是整数程序的普通精确梯度。A1 人工资格与 A2–A4 真实学习必须分开。[R03；D01；C01] |

Communication 是以上谱系的类型化横向函数，不必另设第八个大模型。任何共享编码、共享参数发布、路由与 scheduler 依赖均进入实际因果读集；把网络画成局部边不能消除实际的全局输入。[R01、C01]

固定 Rust 树中的实际搜索还有一项关键边界：CellDefinitionV2、CellCapabilityProfileV1、CellStepReceiptV1 仍只在 hepta-types 的描述/度量/分裂合同体系中出现，没有接入上述 Agentd/Neuron 运行构造器。相应 provider/scorer 的 in-tree 具体实现只找到 fixture；嵌入宿主可以提供真实实现，但仓库内不能据此宣称默认 daemon 已配置。原生实现、可配置消费者、默认部署须分开登记。搜索原文与范围保留在 DISCOVERY_READS_V1.json。[S01、S07、S18]

## 3. 共同 stem ABI 应当绑定什么

首先把“共同控制合同”与“完全相同的机器函数签名”分开。现有 Sparse Rust typed 输入、MEM 的 u32 返回与 68/88/68 寄存器 ABI、H12 的 432/96/0 三借用及完整 u64 status，都必须按各自版本消费；不能用一个 scalar 适配器或截断返回字宽把它们等同起来。已完成公开 slot 消费也不意味着共享默认 scalar 安装支持这些 profile。[S05；R02]

共同部分可按下列字段直接对接原对象，不需要现在增加另一个同义 DTO：

1. **实例与版本。** 原 scope、Cell id/generation、exec definition digest、state codec/kernel ABI、完整实际参数身份。选中 module 的实现/端口身份由现有 runtime ABI 比较；Cell 私有状态与共享参数版本分别记载。
2. **因果输入。** 原 source frontier、读入对象及完整版本、候选集合、objective/NDU 前驱、实际可见时间。生产 operation 与后来 read-use 是不同身份，已提交操作不能重新包装到新 snapshot/template。
3. **预算与时钟。** 一个原始预算起点与不可刷新 deadline；时钟 epoch、平台推进语义和计量单位明确。observer/encoder、plan、native、IPC、排队、journal、失败/unknown 都有单独成本字段。
4. **类型化结果。** 合法数值、完整 status/extent、完整状态转移、前后 checkpoint、实际成本、advisory disposition。语义 CellStepReceiptV1 是可公开构造的数据，不能作为“确已执行”的可信 token；继续由原 owner 的 opaque completion 创建可消费结果。
5. **提交与恢复。** admission、一次 dispatch、原结果持久化、owner 验证/commit/witness、原操作 readback；跨 owner 没有全局原子性，宏步骤需要独立完成状态。
6. **生命周期。** 参数采用、body 采用、实例 split 与模块替换各有自己的 owner/generation。CJ05 的历史 migration receipt 不证明孩子仍是 current，也不包含相应参数/body 已采用。

如果未来实际需要把 CellDefinitionV2 带入运行，最小增量是**在一个已有具体 provider 构造点**把选中 artifact 的语义定义与实际 Sparse/MEM 定义、真实参数 reader、完整 module ABI 和消费者 schema 做一致性绑定，再在原请求/完成的版本化 envelope 中保留这项身份。不得只校验 digest 非零或增加一个永远没人调用的 validate 方法。旧 V1 digest、CJ03/CJ04 编码及旧构造器保持原义；新的强保证使用显式新版本，不能事后宣称旧 journal 已保存该语义。

## 4. 建议的最小实施顺序和准确修改位置

### 第一片：先完成在途 R1，不重复造参数 owner

沿 hepta-learning-artifacts/cell_parameter_closure.rs、hepta-agentd/cell_parameter_reader.rs、worker-host/sequence_parameter_reader_v1.rs 与 agentd_sequence_cell_v1.rs 的候选路径闭合：原 CAS bytes → 原 decoder → 实际 Reader → 原 Cell admission/commit → downstream policy。R1 的 Ready 校验必须先于 attempt.take/admission，pending/exact replay 仍先原 readback，提交后 currentness 再挡在 scorer 前。CURRENT/期限失败后的 material 永久失效，不以重新读 latest 续命。[D01]

这一片做完仍只有实际参数消费，不等于已训练共享 encoder、不等于 fork，也不自动改变 version_vector.len()==1。与已发布 CJ05 的组合应单独固定 470 基线并验证，不能借用 797 CLI 的结果。

### 第二片优先：让真实 Reader 在原 CJ04 混合 owner 中生产

这是本次确认的具体接口断点。CellPopulationRunV1::open 只调用 CJ03 普通 open；其 journal 字段私有。cell_population_staged.rs 把 prepared/pending token 绑定到这份 RunV1 和 Sparse-only versions；AgentdSequenceCellOwnersV1、AgentdCellStepBindingV1 以及当前 Sequence dispatch/recover 也具体持有 RunV1。相比之下，Sparse/MEM readset 必须来自同一原 CJ04 owner。不能把两份独立 journal 的结果拼成一个 shared anchor，也不能只删除 len()==1 检查。[S04、S06、S23–S24]

具体桥为 cell_sequence_bridge_v1.rs 的 dispatch_prepared_cell（66 行）与 recover_cell_step（158 行），二者的 run 参数均为 &mut CellPopulationRunV1。CJ04 原 journal 实际已经实现 Sparse 的 CellStateOwnerV1；缺项是可复用的受检查执行入口，不是另一份状态 owner。[S25–S27；J04]

建议先抽取现有 staged 检查为复用的内部函数，再新增明确的 shared-owner execution profile：它借用原 CellOwnerJournalV1、验证完整异构 catalog/header 和所选 Sparse 定义，不接受调用者 checkpoint。旧 RunV1 路径继续走原版本；新 prepared/pending 绑定完整 CJ04 表身份和 writer/snapshot，不能只保留过滤后的 Sparse version vector；并显式维持同一 agent/run/principal 的运行合同，因为原 heterogeneous opener 只要求 scope 唯一，没有替普通 RunV1 验证这个群组关系。原时钟 epoch 仍来自宿主保留材料，不得宣称 CJ04 header 已持久保存一个并不存在的 clock-epoch 字段。prepare、admit、dispatch boundary queue sample、record、commit、exact replay/recover 必须一起接入，不能只改新鲜成功路径。

具体修改位置应限于 neuron 的 cell_population_staged.rs 及一个新 shared-owner helper、worker-host 的原 CellSequence bridge/host 显式新入口，以及一个实际调用它的 typed composition stage。实际 PERC producer 与 MEM producer 顺序使用同一个 owner，再冻结最终 Sparse/MEM 当前读集并交既有 ordinary consumer；生产过程中不提前签出旧单槽 policy。当前 V3 在调用前固定 read-use digest，现有 read-only stage 不允许内部生产后替换 anchor。首片可由已有真实 host 先生产、再构造固定 read-use 并转交原 stage；若要求在同一次 neural stage 内生产与消费，需要显式新增两阶段合同，不能直接复用旧 V3 身份语义。[S28–S30]借用结束后才转移 owner，保持唯一锁和独立 witness。Agentd 不反向依赖 worker-host；具体实现仍放 worker-host 或更高的宿主组合层。

最小验收先验证实际 Reader 数值经预声明的合法映射影响实际 MEM 写入，最终两状态读集改变实际下游选择；更改真实输入、同一 op 冷恢复、未知 dispatch、旁观 append 和过期消费都须沿原路径验证。生产适配器不读取 expected action、标签或 fixture signer。资格中的固定微任务只能证明这条因果连接，不能登记任务收益。CJ05 则继续单独保留 Sparse-only profile；本片不顺便宣称异构 split 已实现。具体源级步骤、两阶段边界和未执行验收条件另见 CJ04_SEQUENCE_SLICE_ZH.md。

### 后续差异化增量：给 PRED 一个真正有消费者的预测输出

在现有 worker-host 的 CellSequenceReaderV1/CellSequenceReadoutV1 旁新增明确版本的预测 readout；对应实际 parameter artifact/decoder 也独立版本化。保持旧 scalar-axis-zero-prediction V1 原义。优先用固定小形状、真实有限时域目标、冻结编码器和两个可追溯 head；完整 drive 与 prediction 进入既有 NeuronFeatureObservedV2/CellRepresentationV1，然后由原 Sparse tick 真正消费。

验收不是看预测字段非零：同一输入和固定 drive，改变合格预测 head 的实际 bytes，应改变真实 prediction 通道，并在声明参数下因果改变后续 owner 状态/选择；旧操作 exact replay 必须保持原输出。失配参数、过期 source、预测维度/范围错误在计算或 commit 前按原边界拒绝。它仍不证明预测质量，需要另行冻结任务与预算。建议新文件位于 worker-host 的 readout/artifact 模块；禁止给 Agentd 新增反向 worker-host 普通依赖。

### 之后的 CTRL 连接：把“完成合同”接到已有 owner

现有 mem_horizon_loop example 是真实顺序证据，可以作为实现参照；不要把它改称默认 Agent。下一接口必须保存 controller 读集、实际 H12 request/result 身份、选择规则、原 MEM snapshot/action/op，以及 plan-confirmed、mem-admitted、result-retained、committed/unknown 的区别。调用实际 MEM 前，固定选择及原请求；下一次规划只读实际 receipt。所有未知结果沿原 operation 保留，不能重规划出第二个动作。

该生产者位于宿主/controller 组合边界，复用 CellMemAdmittedV1 与原 result sealing/readback。不要把写 MEM 的 native 端口塞进 score_committed；组合 scorer 继续消费已提交的固定 Sparse/MEM 读集。新增跨域完成记录须声明持久格式和恢复；不能仅在内存里返回一个 plan token 后宣称掉电一致性。首先保留 Q=2、L=2048、h=2/1/0、无舍入映射等已证明范围，非法 belief/unsupported observation 明确拒绝，不扩成通用规划器。[R02]

### 实际应用出口：provider/scorer 与后续七类组织

只选一个有明确 source owner、候选定义、scoring/profile、独立 evidence owner 的真实任务，编写该应用的具体 AgentdIntelligenceInvocationProviderV1。它通过现有 canonical_cell_stage_v3 返回真实阶段，通过 selected_evaluation 为实际 candidate/context 获取原资格材料；默认入口仍在证据齐备后才配置。无真实 issuer/profile 时保持明确未配置，不以 fixture signer 代替部署。

现有 RuntimeTasks::spawn_bound_optional_service 已能比较选中 ABI 后启动具体工厂，应直接复用；不另建 stem daemon、第二份模块注册表或未经选择的动态装载器。成功标准是该应用的真正入口触发 source/参数/owner，再由相同真实结果驱动选择及 outcome，不是多包一层 trait。只有此链存在，才有意义比较一个计算体、七静态谱系、连续 profile 与可 split 组织；实例数作为独立变量，不预设恰好七个。[S18、S22、C01]

## 5. 成本与失败必须沿链路留存

Sparse receipt 已有 model latency、queue、resident/transient、checkpoint 和 input bytes；MEM receipt 有 native_calls 与 dispatch_wall_nanos；固定读集另有 logical_material_bytes。它们目前不能直接相加成同一种“成本”，更不能把缺字段默认为零。[S02、S05、S09]

新适配只需补真实阶段缺项并清楚标注计量域：共享参数一次驻留与私有状态逐实例分别统计，运行期借用/clone 与 logical bytes 分开；原调用 attempt/confirmed/unknown 分列；纯缓存命中不算新 native；跨域等待和保留 pending 的预算不能消失。H12 的内部损失与投影调用费用、一次任务的全链成本、独立未来任务质量是三个不同量。既有正向 WRITE→HOLD→RESET 的 5/2/4 次 MEM 决策调用不包括每个独立 owner 的两次 setup，也不包括 H12/slot/IPC。[R02]

保留三个可能否定路线的结果：真实 PRED 在共同数据/预算下不改善选择；闭环状态/通信/验证成本超过其收益；学习器自动产生的候选在独立下一代任务上不优于同预算固定改进器。源级 ABI 闭合只能排除接线错误，不能预先排除这些科学失败。共同 stem 是下一步可执行组织基础，当前仍不是“七类都已自主工作”或 RSI 的证据。

## 来源定位

所有 [Sxx]/[Jxx]/[C01]/[Rxx]/[Dxx] 对应 SOURCE_PINS_V1.json 的精确仓库、路径、ref、字节数、SHA256 和 Git blob 身份；完整已读文本封存在 INPUT_SNAPSHOTS_V1.json。主源码固定 [7974473](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/79744739890e7f8c48455d95602b6e18e09a2fe1)，CJ05 差异固定 [47067a5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47067a56e3dfdb2196e694e8fbbd7bf5037cd43c)，没有把后者当成 CLI 同头资格。查询仅覆盖所注明物化源码；不是全仓逐行审计或未物化文件不存在的证明。本文方案均未实现或资格，已有结果仅按相应原件与版本引用。
