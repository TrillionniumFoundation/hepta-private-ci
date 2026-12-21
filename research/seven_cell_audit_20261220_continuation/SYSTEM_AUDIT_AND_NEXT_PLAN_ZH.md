# Hepta 七细胞系统：审计、实证更新与 HIA 路线

日期：2026-12-20，America/New_York。本文承接当前研究分支，区分固定源码、实际执行、方法建议和待完成依赖。

## 1. 核心判断

**Hepta 有可行的 cell 系统工程路线：以 cell 作为状态、计算、局部学习及组合单位，沿现有执行主干构建持续适应的系统。当前证据尚未证明真正的递归自我改进，也未证明全面超过现有 agent。**

下一步应保留 owner、请求固定、journal、工件版本和共享执行基础，重构计算后端、状态与学习接口。七个谱系已有可执行组合，但成熟度差异很大；现有研究分支还包含 main 没有的真实 Rust learner 和持久训练／发布代码。

本轮已经完成原生 HIA backward、有界共享 drive 学习、真实 temporal-credit→head 更新及受控持久 attempt，并选择性接入多 cell runner。统一七 crate 功能门禁取得 774 项通过与另一次独立冷恢复 1 项通过。预先冻结的正则化实验取得局部改善，同时显示普通线性基线仍领先；后续学习方法和计算模板依据这些结果调整。

## 2. 审计覆盖与分支事实

| 对象 | 固定版本 | 本轮核对 |
|---|---|---|
| main 原审计树 | dd25ea192c1be82044066706d38d894f74865ee6 | 原始全树审计：12,636 个跟踪文件，239 份 Cargo manifest 全部解析 |
| main 增量截止 | 7e6060e2290d126527565933ba74a50836990ed0 | 仅 4 个测试/fixture 文件净变化；6 个 Sparse 核心、角色契约、4 个 population 及 14 个学习/发布入口均未变，见 [CURRENT_MAIN_READBACK_ZH.md](CURRENT_MAIN_READBACK_ZH.md) |
| 七细胞研究原审计树 | 83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a | 原始全树审计：15,142 个跟踪文件，236 份 Cargo manifest 全部解析 |
| HIA product | e20ab931d1ebe5c4facf218a1e08df998b90c58c | 原生模块及调用资格清单 |
| HIA rewrite | ec0748d4165d2accc613dcdc8bb95deb31195d60 | 相对上述 product ahead 111、behind 0，已包含其历史 |
| HIA compiler | ef784f65c50bcc3c72ffffbb715caadcf0f96b44 | 固定 B3 实际构建执行，编译器未修改 |

原审计时完整枚举 5,831 个远端 heads，对应 5,806 个不同 tip；完整读取并索引 dd25ea1 与 83250cb 两棵原始固定树的全部 blob。main 跟踪内容为 176,528,579 bytes，研究树为 366,117,222 bytes。语义精读集中在愿景、学习、七细胞、owner、状态/版本迁移、HIA 和实际实验调用链。

覆盖是**全树结构审计与关键链路深审**，没有声称逐行完成所有源码、全部分支或整个工作区测试。结构化摘要见 [COVERAGE_SUMMARY.json](audit_20261220/COVERAGE_SUMMARY.json)。完整本地内容清单在执行环境离线前已生成；原逐 blob SHA-256 归档尚不可访问。已从上述两个固定 Git 树恢复并同步 [完整结构索引](audit_20261220/structure_recovery/README_ZH.md)：两次 API 均 truncated=false，分别 12,636/15,142 个 blob。恢复件保留 path、mode、Git object SHA、size 和树归属，不能替代原逐文件内容 SHA-256 清单，也不构成一次新的全仓语义审计。

在原始固定比较 dd25ea1 与 83250cb 中，研究 ahead 502、behind 15,792，merge base 为 da959a4f229bf042310cef10e2827edfb453464a。GitHub compare 返回的 300 项文件是截断列表，不能用于声称完整文件差异。这些数值属于当时的固定比较，不是后续研究提交或 main 7e6060e 的重新计数。

不能把 5,831 个分支全部直接合到 main：main 有大量当前产品增量，研究也有独有实现。应按接口、调用链与测试依赖吸收有效增量。相同 tip 的额外引用只有 25 个；大量分支的核心问题是分叉与集成成本，而非这些引用本身占用很多磁盘。

## 3. cell 系统怎样成为比固定工作流更强的系统

cell 应有逻辑身份、参数/状态版本、明确输入输出、局部可塑性规则和资源预算。多个 cell 可以共享基础模型与批量执行 worker，同时持有不同适配器、私有状态和职责。其价值来自跨请求持续状态、较小的更新范围、可复用组织结构与可检验的信用分配。

必须逐层取得四类证据：

1. 功能组合：状态、版本和组织结构真实影响输出，并能恢复、重放。
2. 持续学习：局部更新在未来任务改善结果，同时控制旧任务退化和成本。
3. 结构适应：分化、拆分、合并、路由相对固定组织产生额外净收益。
4. 改进器改进：新学习／搜索程序提高后续未见任务的改进效率。

设参数为 θ、改进程序为 M。θ′=M(θ,D) 得到更好的参数，只支持参数学习。递归改进需要把 M′ 与 M 放在同一起点、数据权限及总成本下，比较未参与选择 M′ 的任务族上的后续学习收益。失败搜索、评价、编译、迁移与回滚成本都必须计入。 本轮由外部开发代理完成的源码修改、证明和实验，属于项目开发进展；Hepta 自身的 RSI 仍需记录系统实际提出并执行的改进及其跨代收益。

ICLR 2026 的 Darwin Gödel Machine 已研究冻结基础模型上的代码变体、搜索和基准反馈。因此“能够修改 agent 代码”不足以构成 Hepta 的独特优势。更值得追求的是**持久状态、局部权重更新、时间信用及组织可塑性共同产生的可迁移净收益**。[R1]

## 4. 干细胞选择与细胞数量

建议继续采用：**一个公共 cell 契约、两类计算模板、七个初始功能谱系、按任务增长的实例数量。**

把“干细胞”落实为可执行对象时，最小单元应包括输入端口、私有状态、可塑参数掩码、输出端口、局部信用状态和资源边界。一个拟议的统一表达是：

\[
s^{i}_{t+1}=K_{\kappa_i}\!\left(s^{i}_t,A_{\theta_i}E_{\phi}(o_t),\Delta t\right),
\qquad y^{i}_t=H_{\theta_i}(s^{i}_{t+1}),
\]
\[
\theta_i^{+}=U_i(\theta_i,e_i,\delta_i;M_i).
\]

这里 E 可由多个 cell 共享；K 可以是无状态映射、时间核或确定性程序；M 指定真正可改的参数，确定性 cell 可用空掩码。e 是局部 eligibility/信用状态，δ 来自同一系统目标下已绑定的反馈。此式是设计合同，不表示所有现有 kernel 已支持同一更新接口。

分化优先改变端口、时间尺度、私有 adapter/head、状态布局与学习规则，再根据任务证据选择 kernel。执行时把相同 kernel 的活跃实例批处理，避免一个逻辑 cell 对应一个独立大模型或操作系统进程。静息实例保留版本化状态；调度器按任务和预算激活部分实例。

| 模板 | 组成 | 主要适用部分 | 选择依据 |
|---|---|---|---|
| A：共享表征 | 可替换 encoder／基础模型 + organ adapter + cell adapter/head | PERC、语义 MEM、部分 PRED/CTRL/VERIFY | 信息保留、真实输入质量、负迁移和局部更新成本 |
| B：私有时间状态 | 明确时间合同的状态核 + 读出 + 优化器状态 | 时间 MEM、PRED、CTRL、局部信用 | 不规则采样、延迟反馈、遗忘、稳定性及实际资源 |

B 的候选应包括简单线性时间模型、GRU、对角或 2×2 状态空间核。是否采用更复杂树突或脉冲机制，应由同预算实验决定。确定性验证、动作适配和记账可以使用同一 cell 契约，不要求每个功能都由神经网络学习。

现有文档中的 Laya 是初始候选；MLX 共享特征路径是实现证据。它们均不能代替 Hepta 任务上的模型选择。应固定当前能实际运行的 encoder，比较共享/独立小模型、线性 head/低秩 adapter、冻结/局部更新，再根据质量—成本曲线选择。

必须先检验表示瓶颈：若 E(x₁)=E(x₂) 而任务要求不同输出，后面的 head 仅凭该相同表示无法区分二者，增加 cell 数量也不会自动恢复已经丢失的信息。

七谱系与内核种类、实例数量、生物分类应分别登记。小鼠视觉皮层发育研究显示类型继续分化；2026 年鼠脑回路研究把类型与形态、投射组织相联系。这支持动态专化方向，不能推出 AI 必须恰好七种类型。[R2][R3]

当前 population.py 的 7–128 个实例、必须覆盖七谱系、默认 2 个且至多 3 个 plastic cell，是固定实验 profile。后续应新增版本化、按能力描述的 profile，保留旧 profile 的复现性。增加一种谱系需要职责上的独立性；增加一个实例只涉及容量和组织选择。

### 与 main 既有 11 个 CellRoleV1 的拟议映射

| 七谱系 | 既有角色 |
|---|---|
| PERC | Representation |
| MEM | MemoryRead |
| PRED | Predictor |
| CTRL | Value、Decision、Planner、Router |
| VERIFY | Evaluator |
| ACT | ActionProposal |
| LEARN | Plasticity |
| 跨谱系公共能力 | Communication |

这是七谱系与既有角色的兼容映射建议，尚不是运行路径迁移完成的声明。

新增 [CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md](CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md) 明确了分化的数学合同：凸权重复制可保持当前输出，SGD和标准Adam的后续轨迹还需要各自的学习率或历史矩/epsilon变换，正则也要按目标分配。低秩adapter不能把两个因子及全部优化器历史都置零后期待纯梯度自行启动。[独立代数复核](audit_20261220/differentiation_algebra_review/REVIEW_ZH.md)已通过明确前提下的推导。这些是初始化和迁移条件，实际组织分化与任务收益仍需执行验证。

分化由任务、时间尺度、输入输出及可塑参数共同决定：共享表征模板可形成多种语义专长；同一时间核可形成快响应、慢记忆和预测实例。共享基础权重与 worker，私有 adapter/状态，资源大致按共享基础加各实例增量增长。HCSN、reset/first-passage 及脉冲机制可作为模板 B 的研究候选，当前证据还不足以把某种固定动力学确认为全部 cell 的唯一基础。

## 5. 七谱系的真实进度与下一步

各谱系的下一实施切片、对照设计、HIA边界和六阶段完成判据详见 [SEVEN_LINEAGE_HIA_PLAN_ZH.md](SEVEN_LINEAGE_HIA_PLAN_ZH.md)。该计划保持正式实验和真实产品接线的结果边界。

| 谱系 | 当前证据 | 下一项 HIA／框架工作 | 任务验收 |
|---|---|---|---|
| PERC | closure 中主要是 identity/shared feature；产品另有共享 encoder 接口 | 固定预处理、时间戳、缺失模态；原生投影/adapter；共享权重一次驻留 | 真实多模态输入；共享/独立 encoder、表示瓶颈、质量、内存和延迟 |
| MEM | Python affine 学习；研究 Rust 有 ridge/readout、训练和发布结构；HIA Q12 前向资格 | 带来源的 episodic 检索、读出、replay、慢巩固；统一量化和版本关系 | 跨会话修订、冲突知识、旧任务保持、错误回忆及检索/更新成本 |
| PRED | GRU 真实训练；2×2 HIA 时间 forward；本轮新增 native backward | 引入简单线性时间候选；有界梯度累加与更新；状态/优化器共同恢复 | 线性、隐藏状态、非线性和不规则时间族；预测、校准及资源曲线 |
| CTRL | closure 仍为 numeric/dot 控制；Rust 有 policy、owner、预算接口 | 固定 NDU 目标下的 value、路由与策略；计入计算和动作代价 | 多步真实回报；规划误差、延迟、成本；简单策略和固定 agent 对照 |
| VERIFY | RuleVerifier、字段/动作条件及独立 owner 验证 | 数值误差与校准小核；学习式风险和确定性规则分别输出 | 误接受/误拒绝、分布变化、外部可判真结果；评价独立于当前候选 |
| ACT | closure 的 external_effects=0；产品工具执行主干另已存在 | 一种可回读真实流程；动作 owner、幂等和中断恢复 | 可核对的环境状态变化，成功/失败/未知结果回读及成本 |
| LEARN | Python 主要学习 MEM/PRED；已有真实 ridge/readout learner；新增 scalar-credit 适配器 | 接纳数据→信用→有界更新→候选→评价→下一 run 消费，复用现有 owner | 新改进器在以后未见任务的额外收益；完整搜索成本；多代比较 |

代码定位：[七谱系与限制](../../scripts/hepta_cells/population.py)、[实际组合](../../scripts/hepta_cells/joint_continual_support.py)、[closure](../../scripts/hepta_cells/population_closure.py)、[真实 head learner](../../codex-rs/hepta-neuron/src/cell_head_update.rs)、[真实 readout learner](../../codex-rs/hepta-neuron/src/cell_readout_learner.rs)。这些链接指向研究分支，不能据此推定 main 有相同内容。

## 6. 架构重构应落在接口与执行语义

现有 CellScopeV1 已包含 agent/cell/run/principal 身份；prepare→推理→决策→提交、owner snapshot、journal、恢复和版本固定已有主干。共享 worker、既有数据 owner、Codex App Server 的会话与工具执行可以继续使用。

限制主要出现在具体计算和状态绑定：CellDefinitionV1.native 仍使用 SparseConfig，CellOwnerSnapshotV1.checkpoint 仍为 Option<SparseCheckpoint>。进一步定向核查表明，prepare、encoder 状态视图、decide 的 sparse_tick、校准、proposal、完整 owner snapshot CAS、journal 解码/重算以及 witnessed 导出都含具体 Sparse 类型。六个核心文件在固定 main 与研究分支逐 blob 相同；换一个定义标签不足以支持另一种可恢复私有状态。

main 的 cell_role.rs 已有 CellCapabilityProfileV1 和 CellDefinitionV2 描述／身份合同，真实 CellPopulationRunV1 也已串起 enter→infer→decide→commit 与恢复；这些文件和模块在本次固定研究起点中尚不存在。本轮已选择性接入 main 原字节的四个 runner 文件，并在保留 A4 导出的 lib 中注册。[runner 集成证据](cell_population_integration/README_ZH.md)记录原仓 Rust 1.96、原 just/nextest 和三 crate 缩减环境中的9项定向测试，以及包含这9项的456通过、2跳过包回归。原配置不适配缩减成员的失败前缀和显式投影均保留。此阶段没有接入 cell_role.rs/V2 实际 kernel 分派，尚不等于第二私有内核或完整 learner→采用→新run生产链；后续统一组合门禁已完成 774 项通过及单独冷恢复 1 项通过，结果按独立执行记录，不与本阶段 9 项或 456 项累加为独立样本；第二 kernel 分派和完整采用链仍未由该组合测试完成。

完整来源与依赖见 [KERNEL_STATE_WIRING_AUDIT_ZH.md](KERNEL_STATE_WIRING_AUDIT_ZH.md)。现成 PopulationSparseV2 的同宽范围是验证第二种 owned state 的较小切片；若要求实际连续时间 HIA，则应接已资格的二维 backward-Euler，同时实现 Q24 状态与时钟原子保存、原生调用 readback、Q24/Q12 转换及精确时间网格。两者验收目标不同，前者通过不能替后者销项。需要补充的执行合同如下：

| 对象 | 必须明确的内容 | 迁移方式 |
|---|---|---|
| Kernel descriptor | ABI、目标、数值精度、输入输出、状态布局、资源界 | 原 SparseConfig 成为 V1 backend；新内核按版本接纳 |
| State envelope | kernel/schema、shape、clock/boot、量化、状态与优化器版本 | 显式转换及失败行为；旧请求绑定旧版本 |
| Role profile | 功能、能力、可塑参数、端口 | 复用 CellCapabilityProfileV1，补实际消费者；与内核、实例及权限分别登记 |
| Learning profile | 目标、数据可用时点、局部信用、参数 mask、优化器和成本 | 复用 learner/training owner，新增规则 profile |
| Circuit profile | 有类型的端口、有限反馈、路由、终止和实例预算 | 复用已有 TaskFlow/Neural Circuit 消费者 |
| Topology migration | split/merge 的状态、优化器、在途请求及外部端口 | 在边界生成新组织版本，并验证恢复与旧请求 |

HIA product/rewrite 清单分别约 83/111 个模块，其中 78/106 被标为 current_opt_in_production，另 5 个保留为 oracle。此标签表明可选择的产品调用路径，不能视作默认部署或实际运行证据。

本轮 live HIA 描述接口能返回 manifest，但一个执行路径因配置的 Python 不存在而失败。因此新增原生数值资格使用固定 B3 直接构建，未把 manifest 可读写成整个服务可用。最终 HIA 化还需每个产品消费者的真实调用、状态恢复和同语义比较；源码扩展名本身不足以支持完成度判断。

持久训练审计发现底层 Store<P,W>/Profile 已共享帧、锁、同步写入及恢复；原限制在上层 Raw/Strict profile 的 dense head、one-hot supervision、ridge 求解和 retention 完成语义。本轮 A4b 已新增独立版本的 typed temporal profile，复用原存储并保留旧 validator/wire，完成受控来源接纳、一次原 A2 attempt 与冷恢复；生产数据权限、独立评价和采用仍需继续接线。原耦合分析见 [A4_DURABLE_COUPLING_ZH.md](A4_DURABLE_COUPLING_ZH.md)，已实现范围见下述 Stage1–3。

[来源到采用的实际调用映射](SOURCE_TO_ADOPTION_GAPS_ZH.md)核对的是固定研究提交 98035e9f82585b6232e99837406a3ee26dc5c69a：该提交中的 Agentd 已有 strict 完成记录发布、独立 selection、授权 cold-start 和真实 head 评分消费者。它们不应写成当前 main 的同名能力；main 7e6060e 另有既有 tabular/shared-terminal 训练、发布和只读预测链，详见 [main 截止回读](CURRENT_MAIN_READBACK_ZH.md)。A4b 尚缺的是 temporal completion 与研究分支既有 strict source 类型及消费合同的接线。HEPTACH1 与 native CellHeadArtifactV1 必须分别保留 payload digest 和共同 semantic head；现有 held-out helper 绑定 ridge fit，不能用伪造 fit 接入 temporal 候选。Agentd policy 消费者与 population runner 仍是两条类型链，下一最小切片是原完成记录到 native head 的明确交接及独立评价输入绑定。

## 7. 最新研究对七谱系的具体启发

1. **局部向量信用。** Nature 2026 的树突教学信号实验支持研究与细胞任务作用相关的局部教学向量。[R4] Hepta 应让全局 NDU 目标通过已绑定的轨迹和局部 eligibility 作用到参数组；这不等于每个 cell 收到同一标量后独立优化就自然一致。本轮新增适配器只覆盖单个坐标，向量、多步和真实任务仍需实现。 时间信用算术正确还不能保证信用估计正确；需要分别验证 eligibility 与反馈向量是否对应真实任务中的参数贡献。
2. **慢稳定化与快学习。** iTDS 以较慢的内生输出信号调制可塑性，在作者的多种任务上改善稳定性。[R5] 下一研究应比较普通 L2、replay、固定慢过程及同等稀疏度的随机稀疏对照；不能把本轮 L2 结果直接称为复现 iTDS，也不能在看完确认结果后把新机制加入旧协议。
3. **快速 episodic 记忆与慢语义巩固。** 2026 年关于海马—新皮层的压缩 RAG 计算模型提出压缩经历、检索和 replay 巩固的组合。[R6] MEM 应分别测具体事件的可追溯恢复、模式概括和错误重构；只有检索接口或向量库不足以证明长期记忆优势。
4. **可执行的树突与状态结构。** 2026 年树突计算与基础模型研究讨论结构及并行实现的联系。[R7] 对 Hepta 更直接的是比较线性/对角/2×2/低秩核的任务收益、常驻状态和 GPU/CPU 成本；复杂形态应有实测收益后再扩大。
5. **持续可塑性。** 深度持续学习中的可塑性丧失研究表明，继续运行优化器不能自动保证继续学会新任务。[R8] LEARN 需要记录梯度/特征有效性、饱和、更新效果和长期退化；保留 no-update 与旧版本不能替代学习能力检验。

上述是工程假设和研究设计依据，原论文没有替 Hepta 验证 RSI 或硬件收益。

## 8. 冻结正式实验 V2：改善与剩余差距

本轮原样执行预先发布协议：141 份冻结源码、8 个 seed、3 个相关参数、24 个 case；训练、fit seal、校准 seal、确认依次完成。每个 seed 内平均 3 个相关参数和 2 个输入 family，统计单位为 **8 个 seed**。确认结果没有用于修改步数、超参或重选候选。

| 新任务均值 | 未正则 Jacobi | 未正则 sequential | 正则 Jacobi | 正则 sequential | ordinary26 |
|---|---:|---:|---:|---:|---:|
| Raw NLL | 2.523811 | 2.533251 | 0.661130 | 0.661133 | **0.604275** |
| Calibrated NLL | 0.695029 | 0.695011 | 0.646860 | 0.646864 | **0.599521** |
| Calibrated accuracy | 52.7344% | 52.9622% | 60.3190% | 60.3190% | **65.7552%** |

预声明主指标是新任务 calibrated NLL 的正则化主效应：**−0.04815807586338146，8/8 seed 为负**。更新顺序主效应只有 −0.00000709487。主要改善不能归因于 sequential。两个正则神经臂的该指标仍在全部 8 个 seed 上落后 ordinary26，均值差约 +0.04734。

主指标包含各臂自己的校准，衡量整条管线。Raw NLL 也改善，说明不只有 alpha 的作用；每个未正则臂有 1/24 个 alpha=0 的 uniform 回退，不能把它计作新增判别能力。旧任务 calibrated NLL 两个正则臂约 0.625134，ordinary26 约 0.570825，旧任务也仍有差距。

### 普通模型为什么是有针对性的强对照

对公开任务 t，真实条件 logit 为：

\[
g_t(x)=1.2\left(a_t^\top x_0+
\frac1{\sqrt5}\sum_{j=1}^{5}(-1)^{j-1}b_t^\top x_j\right).
\]

ordinary26 对 task 0/1 各使用一个 13 维块 [1,x₀,…,x₅]。将每块系数设为 [0,1.2a_t,(1.2/√5)b_t,−(1.2/√5)b_t,…]，即精确表示 teacher 的真实 logit。rho 和 family 改变输入分布，不改变这一表示关系。

这是模型类表示能力的证明，不表示保存的 L2 拟合解已经达到 Bayes 风险，也不表示随机标签可零误差预测。当前任务应保留为线性校准族；下一轮需增加真正需要隐藏状态、非线性与时间处理的固定任务，同时保留线性族。简单模型、GRU 和 HIA 状态核应有相同数据权限及可比较的调参、计算预算。

### 事后组件诊断

完整正式结果冻结后，另外分解已有预测并保留原 full-model alpha，没有重拟合、重新校准或产生新观测：

| 正则 Jacobi，新任务 | Full | MEM only | PRED residual |
|---|---:|---:|---:|
| Raw NLL | 0.661130 | **0.649375** | 0.695743 |
| 原 full alpha 下的 NLL | 0.646860 | **0.639493** | 0.694816 |

MEM only 使用联合训练后的 MEM；它不是独立训练基线。PRED residual 是保存的 full margin 减去重算 MEM，包含浮点减法误差。这些确认面板已经被查看，因此该结果是探索性组件删除诊断，不能作为新预注册确认或部署采用依据。

它提示当前 PRED 的学习或合成方式值得优先修正。增加更多相同 cell 实例未必消除这一问题。诊断的 147,456 次评分来自原有 6,144 个观测反复评分；MEM matmul 成本为 540,672 MAC。panel RMS 的平均与汇总所有 margin 后的 RMS 也应区分。

### 成本、独立核验与原始交付

正式训练共 5,790,411,072 dense MAC、3,293,184 梯度行访问；唯一训练/校准/确认标签为 2,112 / 3,072 / 6,144。神经与普通模型共享输入和梯度行预算，MAC 不相等；校准、确认和 alpha 搜索另计。

在环境离线前，独立审阅已从保存 checkpoint 另写前向，重算全部 1,536 个评分键、168 个 alpha、seed 对比及成本。评分最大偏差 8.88e−16，checkpoint 前向最大偏差 3.55e−15。原组件诊断的逐键/hash 独立回读曾被环境离线中断。现另以新写脚本在已交付 ROG 固定复现数据上重建完整事后诊断；它不恢复原历史脚本/字节，不增加独立样本。完整7项payload、原始分量数组、逐面板与逐seed值见 [组件诊断复算包](learning_regularization_evidence/component_reproduction/README_ZH.md)，ZIP为817,044 bytes、SHA-256 af4173fe4c712bd8d89c96d1c4aab50960bcba981ded3578954e6678b5eadd48；[独立回读已通过](audit_20261220/component_reproduction_independent_review/REVIEW_ZH.md)：全部2,304评分键、384 seed组、1,152分量向量、原alpha和1,165输入匹配。独立标量softplus/logistic与fsum复算的NLL最大差约8.89e−16；配对均值的末位归约差保留，不覆盖作者值。

执行环境为本地 CPU、NumPy 2.3.5，HIA native 调用为 0。本轮没有把它写成 Colab/Kaggle 或原生 HIA 训练。完成收据摘要及原始 pin 见 [FORMAL_V2_EXECUTION_SUMMARY.json](audit_20261220/FORMAL_V2_EXECUTION_SUMMARY.json)。原完整 ZIP 已在本地创建并校验，为 9,529,874 bytes、1,159 个文件；本地环境离线发生在同步前，原 ZIP 当前尚未上传，摘要不能替代全部原始数组。ROG 固定协议完整复现与干净目录重建现已交付，详见以下补充；原历史字节仍未恢复。


### 完整复现与干净目录重建补充

[完整复现包](learning_regularization_evidence/formal_v2_reproduction/README.md)保持原 141 份源文件、协议、seed、超参和候选。ZIP 9,637,897 bytes，1,197 个 payload 加内嵌 manifest，逐成员核验通过。[独立读回审阅](audit_20261220/formal_v2_rog_independent_review/REVIEW_ZH.md)重算24 case、1,536评分键、168 alpha、8 seed 对比及成本，关键结果与原保留值重现一致。同 seed 重运行不增加统计样本量，新旧完整数组不宣称字节相同。

复现额外 wall 10.543695989 s、子进程 user/system CPU 19.407080/0.360525 s。另已通过 [REPLAY_FRESH.py](learning_regularization_evidence/formal_v2_reproduction/REPLAY_FRESH.py) 从 ZIP 中的冻结源码在干净目录完成 initialize 至 confirm；入口验收额外 wall 26.368143697 s、子进程 CPU 18.943214/0.383824 s。两次追加执行的训练成本各为原协议的5,790,411,072 dense MAC，分别记账，均不算新独立确认。详见 [FRESH_REPLAY_ZH.md](learning_regularization_evidence/formal_v2_reproduction/FRESH_REPLAY_ZH.md)。

## 9. 本轮实际补上的执行链

### HIA 原生时间 VJP

新增 [hia_temporal_learning_native](hia_temporal_learning_native/README.md)。固定 B3 编译真实 HIA Core 源码并链接执行，计算已有二维 backward-Euler 平滑模型在量化保存状态处的局部反向传播：

\[
A=(1+\Delta\lambda)I-\Delta\omega J,\quad B=A^{-1},\quad
\beta=B^\top\alpha,
\]
\[
g_\lambda=-\Delta\beta^\top z,\quad
g_\omega=\Delta\beta^\top Jz,\quad g_v=\Delta\beta.
\]

最终验收为 402 次 backward 调用（363 成功、39 拒绝），1,431 行六输出与独立有理数 oracle 位精确一致；64 次真实 forward 形成两条各 32 步轨迹。48 组独立 dense-solve 差分、全部局部误差界和轨迹递归界均通过。

独立审阅发现 wrapper 返回类型比契约宽；已由 c_uint64 修为 c_uint32，并重新完成同一固定验收，保留修正前证据。最终以 evidence_v2 为准。该切片是连续平滑模型的导数近似，不是整数舍入映射的精确导数；不包含完整 optimizer、在线 eligibility 或真实任务收益。

### 原生共享drive学习闭环已经实际执行

[hia_temporal_drive_learning_native](hia_temporal_drive_learning_native/README_ZH.md)在执行前固定lambda=1、omega=1/2、四步时间、target=(1/8,-1/16)、eta=1/2和32次更新。新增HIA terminal loss/adjoint与有界shared-gradient sum/update，连接既有forward/VJP；宿主只调度和传递真实输出bytes，整数/Fraction oracle不回填数值。

全部325次科学调用（132 forward、33 loss/adjoint、128 VJP、32 update）及34次控制实际完成。两个Q12 drive从[0,0]到[534,-538]，实际损失从5/512到2069729/35184372088832，约5.8825e−8。18轮参数变化且实际严格下降，15轮还满足预先保守误差界对实际下降的保证；后14轮量化平台完整保留，未修改协议。

真实量化loss与连续shadow loss分开记录；范围检查、两阶段VJP舍入、共享累加和参数量化都进入误差预算。15项非法输入与2项域外候选保持全部buffer无写。四模块构建wall0.243667956s；验证进程wall0.028486367s，359入口累计0.000395490s含ctypes，均为本次成本记录，不是速度比较。

完整ZIP为2,867,485 bytes，363个payload加内嵌manifest，SHA-256 f154324dd7dc690ee22d1230efa6a8d10afb2f53756f14a1a218caf68e5be1c3。保留实际编译器、四模块、全部before/after及32轮精确轨迹。执行前已修正JSON经JavaScript Number往返造成的精度错误，原被拒设计留存；执行使用字符串有理数与向上舍入显示。该结果关闭固定有界线性组件的原生学习路径，真实任务泛化、全部kernel参数学习和durable adoption仍另行验收。 [独立只读复核](audit_20261220/shared_drive_native_independent_review/REVIEW_ZH.md)已核对359次调用/718事件、325次科学调用的真实bytes链、全部32轮精确Fraction记录，以及363份ZIP payload；未新增native调用。

### scalar 时间信用到真实产品 head

新增 ScalarCreditUpdatePortV1：一个 action-weight 坐标、1–64 对训练观察，通过原产品 temporal-credit 算术生成 Q24 增量，再经真实 CellHeadV1 构造可重载候选。测试中的信用增量 1/4 将权重 1 改为 1.25，真实 head 输出由 1 改为 1.125；冻结的 value、uncertainty、abstain 和源 payload 保持不变。

两套真实依赖均通过 17/17：

- A1 固定 9b849ab60cb26677831b3fcac409317093e9585e 的 174 个产品输入；它们与原审计 main dd25 的同域三 crate 逐 blob 相同。
- 当前研究 83250 的精确 233 个产品输入；无产品源码改写，Cargo manifests 不变。

外层测试使用公开 CellPartitionOwnerV1，真实执行 admit→propose_cell_update→候选冷解码→head 前向；源 snapshot 不变。真实 frontier 改变后，旧请求在信用计算前返回 StaleSource。保留初次编译失败、后续通过记录和格式化前后 pins。实际测试在 ROG 独立目录运行。

这两套 A2 阶段测试支持相应 CPU 三库与适配器的兼容性。后续 A3 已补充已接纳 bundle 与真实 head/payload 的关联，A4b Stage3 已补充受控来源下的 durable attempt 与冷恢复，最终组合资格另行记录。独立评价、选择、采用及下一 run 消费仍未由这些适配器完成；真实用户权限与生产来源接线也仍开放。上述 Rust 适配器测试的 HIA native 调用为 0。

### 已接纳 head 来源到 scalar-credit 的产品接线

新增独立 [rust_cell_source_admission](rust_cell_source_admission/README_ZH.md)。真实工件owner发布、文件回读、bundle接纳及CURRENT复核后，适配器在同一回读边界严格解码实际head，再构建A2端口。payload、semantic head、bundle owner head、registry receipt及调用者声明的cell frontier分别记录。四份产品crate的285个固定输入和原A2八源码不变，新A3定向测试3/3通过；受控实例权重1→1.25，真实head输出1→1.125，源bundle/registry不变。保留依赖缓存不足、正常locked fetch、测试及最终格式化前后证据。

A3 的关闭范围是 head 来源关联；shared-base/encoder 的真实语义及实际 CellPartition frontier 证明仍开放。A3 当时直接调用 port.propose，不能与 A2 外层 owner 测试拼成整条部署入口已通过；工件 service 重开回读也不等于 attempt 持久化或下一 run 采用。后续 A4b Stage3 已用受控管理员接纳其实际创建的 rows/payload，并验证 typed attempt 与冷恢复，但不代表真实用户 Memory/轨迹授权，也不把调用者声明的 cell frontier 变成产品 owner 证明。

### 持久训练接口改造与旧格式兼容

[A4a 已接入研究分支的产品 crate](rust_raw_profile_learner_port/README_ZH.md)：现有 raw action-only profile 内部使用62行私有 learner port，五项方法委托真实 ridge learner。公开API、permit具体类型、授权consumer-entry、validators及原wire保持一致。产品共237行diff，最长受影响文件419行。

原版本实际训练并导出8份admission/completion/artifact/journal/witness文件；新版本直接冷读同一字节，两个显式资格probe各1/1通过。新委托路径的17项原有生命周期gates全部通过，另列的2 ignored即上述两个已显式执行probe，不重复计数。三轮source drift为空；最后scoped just fmt，保留实测和最终源码 pins；该 A4a 阶段在最后格式化后未追加测试，后续统一组合门禁单列记录。冷读本身不创建learner或permit，不能与live gates混称同一次执行。

[独立复核](audit_20261220/a4a_raw_profile_independent_review/REVIEW_ZH.md)通过：233份产品来源、两版246/247源条目、31文件交付与8份旧记录一致，19个关键profile文件字节不变。该改动复用现有存储并保留raw格式，不支持A2 temporal-credit durable attempt；typed temporal profile 及受控来源、权限观测和完成语义已由后续 A4b 独立阶段接通；该结果不回写为 A4a 自身支持 temporal-credit。受控FixtureAuthority也不代表真实用户训练权限。

### typed持久训练的共用数据入口

[A4b Stage1数据facade](rust_temporal_credit_durable/stage1_data_facade/README_ZH.md)已在研究分支的 hepta-neuron crate 新增 CellTrainingDataProfileV1/CellTrainingDataJournalV1，复用原两帧Store、锁、witness、fsync及恢复。新profile固定独立文件域，绑定profile/schema/cap/owner，帧上限1MiB、owner bytes上限64KiB；只提供数据操作，受信profile的纯度是实现合同，Rust trait本身不证明任意第三方代码纯度。

新facade三项功能测试、原历史字节冷读一项、原raw生命周期17项通过；原writer没有重跑，2 ignored不重复计数。保留初次测试类型推断编译错误及修正前源码。新数据测试的临时二进制按原Temp生命周期删除，证据为真实断言及完整日志；旧raw八份文件仍可回读。原Store/raw/strict代码未改，未新增产品Cargo依赖，Stage1的temporal-credit调用为0。

原lib.rs为577行，本次仅增加两导出至579行，未满足执行前计划的字面全文件500行句子；新业务模块164行、测试179行。原AGENTS是500行目标及约800行的大模块拆分指导，根代理保留该实际偏差和最小改动，详见 [CONTRACT_QUALIFICATIONS_ZH.md](rust_temporal_credit_durable/CONTRACT_QUALIFICATIONS_ZH.md)。Stage1 本身不覆盖 typed temporal 材料、真实 A2 attempt 或冷恢复整链；这些范围已由后续 Stage2–3 的独立实现和资格补充。 [独立Stage1复核](audit_20261220/a4b_data_facade_independent_review/REVIEW_ZH.md)已通过其功能及来源绑定范围：303份基线、306份实测输入、32文件交付和8份旧fixture一致，369份审阅文件未变；同样保留全部上述限制。

### typed材料及无执行的输入身份检查

[A4b Stage2a](rust_temporal_credit_durable/stage2a_material/README_ZH.md)新增完整历史材料：从真实A3 CURRENT入口取得源head、各自来源身份、request、单坐标与全部rows，冷读采用相同A2纯输入检查及canonical往返。A2新增inspect_inputs/borrowed_inputs，原propose实现逐字不变。

材料3项与原A2/A1/outer 17项定向测试均首轮通过，使用313项固定输入的隔离缩减workspace；公开justfile是cargo test --offline --locked的包装入口，不是完整monorepo/nextest资格。Stage2a没有typed completion或live permit。原不确定封存任务未被记为成功，另从匹配实测manifest的源建立独立sealed目录并完成fmt；该 Stage2a 阶段最终格式化后未重测。完整26文件证据、失败/unknown口径及锁文件均已保存。 [独立Stage2a复核](audit_20261220/a4b_material_independent_review/REVIEW_ZH.md)核对全部313输入、26文件及301份未改来源，643份审阅文件保持不变；确认原身份块与完整propose尾段逐字一致，保留隔离 workspace、格式化及该阶段仅覆盖材料、不覆盖 durable attempt 的范围。

### 原temporal completion的冷数据编码

[A4b Stage2b-1](rust_temporal_credit_durable/stage2b_completion/README_ZH.md)保存原attempt、完整typed信用收据/错误、原u128纳秒和可选HEPTACH1候选。冷路径只做canonical解析、原材料身份及字段关系检查，不调用credit或candidate constructor。Candidate、NoUpdate、FutureFeedback、ParameterRange四条实际A2路径通过；独立审阅补入DeadlineExceeded必须确实超过原预算的关系后，同四项再次通过，原记录全部保留。

这两轮各4/4不是8个独立科学样本。该阶段从A3冻结材料后直接调用A2，尚未再次CURRENT复核或接入authority/journal；不能把进程内codec往返算成持久attempt恢复。完整33文件证据保留两组317输入、原结果和最终格式化差异。 [独立Stage2b-1复核](audit_20261220/a4b_completion_independent_review/REVIEW_ZH.md)已核对317项每轮输入、33项交付、312项未改旧来源及666份审阅文件；两条实际错误分别是credit FutureFeedback和head ParameterRange。文字勘误单独留档，未重跑或新增测量。

### 受控 temporal attempt 的真实持久链

[A4b Stage3](rust_temporal_credit_durable/stage3_durable/README_ZH.md)已接通真实工件发布/回读与A3材料冻结、受控source/model用途审核、原Store接纳、一次live permit、再次A3核验、原A2 attempt和completion持久化。冷open和recover不发放新许可；前置拒绝尚无attempt时保存Unknown与原错误，完成ACK不确定时保留并恢复原attempt。

live阶段6项覆盖9个实际案例，总计4次原credit；另外独立进程cold probe读取同9组原journal/witness，未创建learner或authority，404个输入文件前后逐字一致。这个零新增credit是限定probe路径结论，并非额外全局插桩。precheck-current实际停在A3的ManifestTimeWindow检查，不能扩称已执行signed CURRENT/cache过期分支。

全部404原文件、18快照、实际材料/完成记录/候选及45文件交付均已保留。[独立Stage3复核](audit_20261220/a4b_durable_independent_review/REVIEW_ZH.md)核对1,117份读取文件、316项未改旧来源和1,405行增量；没有功能阻断。此前隔离环境为Rust1.100和自定义just→cargo test，全部10个改动文件最终经格式化而未在该阶段重测，final manifest明确记录此事实。后续已在原仓 Rust 1.96、原锁依赖版本及有来源 pin 的缩减组合工作区完成新的统一资格：774 项通过，另一次独立冷恢复 1 项通过。该执行不把早期 Rust 1.100、隔离锁或自定义 just 阶段改记成原仓环境通过，也不是全 monorepo 测试。

受控管理员审核其自己创建的rows/payload和原用途，不能视作真实用户Memory/轨迹权限。跨owner原子采用、生产数据接线、独立评价和下一run采用仍为后续完成判据；本阶段取得的是可恢复学习事实，未新增学习收益或RSI证据。

### 原仓工具链下的统一组合资格与最终格式化

[完整组合交付](combined_rust_qualification/tested/README_ZH.md)保存 473 个冻结源码/配置 payload、两条原 just/nextest 命令、完整日志、各自 JUnit 和 404 个实际保留文件。实际 Rust/Cargo 为 1.96.0，just 为 1.58.0，nextest 为 0.9.154；缩减为七 crate，显式投影了对缺失成员不适用的九条 nextest override，原配置与失败前缀均保留。50 个解析包的原版本、来源和校验身份完成核对，四项共享 feature 差异另行记录；这不是原完整 workspace 或整份原锁的字节等同声明。

常规门禁 **774 passed、6 skipped**，命令墙钟 **63.103344106 秒**；随后独立进程的指定 cold probe **1 passed、13 filtered/skipped**，墙钟 **0.240479450 秒**。整个 driver 为 **64.017531061 秒、exit 0**。常规结束、cold 前后及封包回读的 404 个文件身份完全一致；两份 JUnit 分别含 774 与 1 个实际执行项且无 failure/error。两轮跳过数不相加；这些是功能测试项，不是独立学习样本。

测试期间所有 473 个输入保持原字节。[最终 fix/fmt 交付](combined_rust_qualification/finalization/README_ZH.md)单独保留：原 scoped fix 首次因本地 synthetic Git 排除配置退出 101，修正本地 Git 范围后 FIX2 退出 0、源码零改动，日志仍有 4 条 Clippy warning。原 just fmt 退出 0，对 42 个活跃 Rust 文件中的 29 个进行了格式整理，其余受清单管理源码与 14 个原 formatter 上下文文件保持不变。没有在最终 fix/fmt 后追加测试。 [独立格式差异复核](audit_20261220/combined_format_independent_review/REVIEW_ZH.md)已确认 29 项仅为 use/pub use 拆分与排序，import 绑定相等，区段外源码字节相等；它是只读差异核验，不增加格式化后的测试执行。

因此，774+1 绑定完整的 **combined_sources.zip 实测输入**；最终发布源码另有完整 manifest 与格式差异，不能声称与实测源码逐字相同或最终 fmt 后重新通过。该组合资格关闭同源、同工具链和依赖下的七 crate 功能兼容性，不替代第二 kernel 分派、生产权限、独立评价、模型采用或未来任务收益。

### 强线性基线已完成的原生数值资格

现有 HIA product 的 memory_cell_q12_dot 可以设 n=26、h=1，表达 ordinary26 的线性 margin，无须经过 memory clip 或重新实现 dot。本轮采用固定输入范围 R=16、由已封存 beta 决定的权重尺度 W 和原校准 alpha，实际执行全部 6,144 行。域外输入明确 HOLD，不能静默裁剪 Gaussian 特征。

令 Q=4096，使用最近舍入：φ̂=(R/Q)round(Qφ/R)、β̂=(W/Q)round(Qβ/W)，并要求 R,W>0、‖φ‖∞≤R、‖β‖∞≤W，且没有裁剪或饱和。全零 beta 可固定 W=1，避免零尺度。原核直接保留整数点积，理想反量化为 m̂=(RW/Q²)(u64_out−2^40)，没有额外输出量化。真实 caller 的浮点缩放误差需另计，或用二进制尺度及范围证明缩放精确。逐行保守误差界为：

\[
\epsilon\le \frac{R}{2Q}\|\beta\|_1+
\frac{W}{2Q}\|\phi\|_1+
\frac{26RW}{4Q^2}.
\]

保留原 alpha 时，校准 margin 误差不超过 alpha·epsilon；二分类 NLL 对 margin 为 1-Lipschitz，因此逐行 NLL 差也被该量控制。原始 margin 满足 |m|>epsilon 时保证 raw 分类符号不变；原 alpha>0 时继承该保证，alpha=0 时按 uniform 的 tie 规则处理。

[原生资格已通过](ordinary26_hia_native/README_ZH.md)，固定 B3 在 ROG 重建后与原字节指纹一致。输入使用明确标注的固定协议复现封存数组：6,144 次科学 dot 与 4 次 ABI 控制均实际执行；整数结果和精确 Fraction 界全部通过，输入域外为零，分类翻转为零。保守界无法事先保证符号的46行也逐行保留，不能把它们写成先验保证。

新任务 calibrated NLL 为0.599525595774，相对保存浮点值增加约5.09e−6；最大实际 margin 量化误差0.00369420136，最大解析界0.01489442901。资格 wall1.982119698s，原生调用总计0.012124763s包含ctypes边界，不作为速度基准。[独立复核](audit_20261220/ordinary26_native_independent_review/REVIEW_ZH.md)只读重算全部trace、原数组和精确误差界；评分64 ULP余量是声明的数值验收容差，不是任意libm的严格舍入定理。此次结果支持强基线的原生表达和有限数值一致性，未增加独立样本或学习胜出证据，完整cell生命周期仍待接线。

## 10. 数值正确性怎样连接到学习改进

若固定训练目标 F 的梯度为 L-Lipschitz，g=∇F(θ)、实际梯度为 g+e，0<η≤1/L，且没有投影、裁剪或其他优化器变换，则：

\[
F(\theta-\eta(g+e))
\le F(\theta)-\frac{\eta}{2}\|g\|^2+
\frac{\eta}{2}\|e\|^2.
\]

这是把光滑性上界中的二次项用 η‖g+e‖²/2 控制后展开得到的。若 ‖g‖>‖e‖，可得到该训练目标的严格下降条件。

因此，HIA 的局部 VJP 误差界是构建有界学习器的有用输入，但还必须控制跨步 adjoint 误差、共享参数累加、外部梯度量化、参数更新以及状态依赖 drive 的额外链式项。现有带裁剪 Adam、投影更新和未来数据泛化不能直接套用上述结论。局部数值通过、训练下降、未来任务收益和 RSI 是不同的验收对象。

关于多cell同时更新的交叉影响、共享参数所有权及有界误差下的协调条件，见 [CELL_CREDIT_AND_COMPOSITION_ZH.md](CELL_CREDIT_AND_COMPOSITION_ZH.md)。文中给出严格凸三参数反例：各cell单独的精确坐标更新都改善目标，而同时采用使目标增加到原来的9/4。这是解析反例，不是新增任务实验；局部正确不能代替全局信用与联合采用条件。 [独立数学复核](CELL_CREDIT_AND_COMPOSITION_REVIEW_ZH.md)已核对反例和两条下降条件，并修正总误差界的选择表述、线段上的光滑前提及跨block陈旧梯度常数。

固定时间核下共享drive的推导见 [DRIVE_LEARNING_BOUND_ZH.md](hia_temporal_learning_native/DRIVE_LEARNING_BOUND_ZH.md)。既有forward驱动为Q12、VJP先舍入β再舍入δβ，推导计入两次梯度舍入和参数舍入。相应32轮实际闭环与完整证据已交付于 [README_ZH.md](hia_temporal_drive_learning_native/README_ZH.md)；其任务与参数域保持上述有限范围。

## 11. 下一阶段按依赖推进

| 优先级 | 工作 | 完成判据 |
|---|---|---|
| 已完成 | 完整固定协议复现及干净目录重建交付 | 全部源码/模型/预测/输入及独立审阅可回读；原历史字节仍未恢复 |
| 已完成（受控功能） | A3→typed temporal持久接纳→一次原A2→冷恢复 | 9案例、4原credit、独立cold与404原文件；真实用户权限另行接线 |
| 已完成（组合功能） | 原仓工具链/锁版本下的研究增量与 population 组合资格 | 774 项通过与独立冷恢复 1 项；FIX2 零源码改动；最后 fmt 成功，29 文件格式差异单独保留、未重测 |
| P0 | A5a：temporal 完成记录到 native head 交接及独立评价输入绑定 | 保留 HEPTACH1/native 双 payload digest 和同一 semantic head；严格读取原 Completed，不重建许可，不冒充 ridge fit |
| P0 | 真实数据/轨迹权限、独立评价、发布与下一 run 采用 | 接入固定研究分支已有 strict 消费者及真实授权；精确候选经新 run 的实际 inference/control 执行，核对收益和完整成本 |
| 已完成（数值） | 强普通线性基线的 HIA 数值资格 | 6,144行实际native、逐行精确误差及符号、完整trace/build；产品owner接入另行验收 |
| 已完成（有限组件） | HIA共享drive的有界累加和Q12学习更新 | 固定32轮、325科学native调用、完整误差递推、18实际下降及14平台 |
| P1 | PRED 的完整参数学习、优化器及时间状态版本 | 更多参数/真实任务，重启一致，未来任务损失和旧任务保持 |
| P1 | 扩展任务族并识别 PRED 负贡献原因 | 保留线性对照，新增隐藏状态/非线性/不规则时间；容量、损失、正则、replay 分因素比较 |
| P1 | Kernel/State 封装与既有 capability/DefinitionV2 合同接线 | 两种以上内核沿同一 owner 执行，旧请求/状态迁移语义清晰，避免复制 executor |
| P1 | 七类真实能力逐项形成 | 每类有可观察任务结果，而非只有角色名或字段检查 |
| P2 | 组织分化、split/merge、路由 | 相同预算下优于固定组织，并有状态/优化器及在途请求迁移证据 |
| P2 | 元改进研究 | 相同起点与完整预算，多代改进器在未参与选择的任务族上提高后续学习效率 |

首个系统级比较应保持相同基础模型与任务信息，逐层比较固定 agent、固定 cell 组织、局部学习、可学习路由、改进器更新。至少包括代码修改与真实测试、跨会话知识修订、可回读工具流程，之后增加多模态。每增加一层单独计算收益和成本，避免把更多模型调用误归因为架构优势。

## 12. 仓库整理与交付状态

主线应保持当前产品行为，按契约和调用依赖吸收研究有效增量；HIA rewrite 已包含上述 product 历史，按具体差异推进即可。分支删除前核对可达性、补丁等价、有效独有源码和最终验收，不能仅因名称老旧或路径重复就删除。重复 fixtures、oracle、失败证据与迁移材料有不同用途。

本轮已通过授权GitHub接口把源码、推导、实验、原生构建和独立审阅分批写入原研究分支 research/seven-cell-numerics-20261213-3f9c。每次更新ref核对预期父提交，没有修改 main；main 期间由其他工作推进至上述增量截止。主要交付入口如下：

| 内容 | 入口 |
|---|---|
| main 最新固定增量 | [CURRENT_MAIN_READBACK_ZH.md](CURRENT_MAIN_READBACK_ZH.md) |
| 固定两树完整结构 | [README_ZH.md](audit_20261220/structure_recovery/README_ZH.md) |
| 正式实验、完整数组与干净目录重建 | [README.md](learning_regularization_evidence/formal_v2_reproduction/README.md) |
| 全部事后组件诊断 | [README_ZH.md](learning_regularization_evidence/component_reproduction/README_ZH.md) |
| HIA时间反向与原生共享drive学习 | [README_ZH.md](hia_temporal_drive_learning_native/README_ZH.md) |
| ordinary26原生强基线 | [README_ZH.md](ordinary26_hia_native/README_ZH.md) |
| A2候选与A3实际来源 | [A2_README_ZH.md](rust_cell_head_candidate/A2_README_ZH.md)、[README_ZH.md](rust_cell_source_admission/README_ZH.md) |
| A4a原raw兼容 | [README_ZH.md](rust_raw_profile_learner_port/README_ZH.md) |
| A4b共用数据与typed材料 | [README_ZH.md](rust_temporal_credit_durable/stage1_data_facade/README_ZH.md)、[README_ZH.md](rust_temporal_credit_durable/stage2a_material/README_ZH.md) |
| A4b原completion与独立复核 | [README_ZH.md](rust_temporal_credit_durable/stage2b_completion/README_ZH.md)、[REVIEW_ZH.md](audit_20261220/a4b_completion_independent_review/REVIEW_ZH.md) |
| 受控temporal持久链与冷读 | [README_ZH.md](rust_temporal_credit_durable/stage3_durable/README_ZH.md)、[REVIEW_ZH.md](audit_20261220/a4b_durable_independent_review/REVIEW_ZH.md) |
| 真实多cell runner集成 | [README_ZH.md](cell_population_integration/README_ZH.md) |
| 七 crate 原工具链组合与最终格式化 | [README_ZH.md](combined_rust_qualification/tested/README_ZH.md)、[README_ZH.md](combined_rust_qualification/finalization/README_ZH.md) |
| 实际来源、工件及采用消费者 | [SOURCE_TO_ADOPTION_GAPS_ZH.md](SOURCE_TO_ADOPTION_GAPS_ZH.md) |
| 实际kernel/state接线 | [KERNEL_STATE_WIRING_AUDIT_ZH.md](KERNEL_STATE_WIRING_AUDIT_ZH.md) |
| 分化与联合更新推导 | [CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md](CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md)、[CELL_CREDIT_AND_COMPOSITION_ZH.md](CELL_CREDIT_AND_COMPOSITION_ZH.md) |

各阶段的完整来源、执行与未闭合范围由相应入口及独立审阅记录。原执行环境离线前的历史实验ZIP和逐blob内容清单没有恢复；新结构索引、同协议完整重运行和组件诊断复算不能冒称找回原字节。运行发生于原本地CPU及后续ROG CPU，没有把结果记作Colab/Kaggle执行。

本报告记录实际完成的工作，未声称持续运行已达 20 小时，也未把全体科学或产品 blocker 写成已闭合。已完成的数学与数值切片继续保存，剩余工作以上表的可检验结果为准。

## 参考文献与定位

- [R1] Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents. ICLR 2026. https://openreview.net/pdf?id=pUpzQZTvGY
- [R2] Continuous cell-type diversification in mouse visual cortex development. Nature, 2025-11-05. https://www.nature.com/articles/s41586-025-09644-1
- [R3] The neuronal circuit architecture of mouse brains. Nature, 2026-12-16. https://www.nature.com/articles/s41586-026-11381-y
- [R4] Vectorized instructive signals in cortical dendrites. Nature, 2026-02-25. https://www.nature.com/articles/s41586-026-10190-7
- [R5] Intrinsic stabilization of synaptic plasticity improves learning and robustness in artificial neural networks. Nature Communications, 2026-03-19. https://www.nature.com/articles/s41467-026-70920-3
- [R6] Hippocampo-neocortical interaction as compressive retrieval-augmented generation. Nature Communications, 2026-06-25. https://www.nature.com/articles/s41467-026-74357-6
- [R7] Dendritic computation bridges neuroscience and foundation models. Nature Communications, 2026-10-15. https://www.nature.com/articles/s41467-026-77929-8
- [R8] Loss of plasticity in deep continual learning. Nature, 2024-08-21. https://www.nature.com/articles/s41586-024-07711-7

工程建议与上述数学推导由本次审计提出；论文中的实验不构成 Hepta 的性能或部署证据。原有开发权威与相关实现见 docs/DEVELOPMENT.md、docs/learning/NEURAL_BIOMIMICRY_SPEC.md、docs/readiness/SELF_ITERATION_EXECUTION.md、codex-rs/hepta-neuron/src/cell_types.rs。
