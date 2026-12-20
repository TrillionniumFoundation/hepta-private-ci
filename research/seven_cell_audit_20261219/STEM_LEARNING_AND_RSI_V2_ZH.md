# Hepta：基本细胞、七类分化和递归改进的下一阶段

日期：2026-12-19（America/New_York）。本文接续七类细胞审计，结合已执行的持续学习实验、原生 HIA 数值验证和本轮主线持久化接口。源码及实验身份分别记录；研究分支通过不表示普通 Agentd 已部署对应行为。

## 1. 三个核心判断

**以 cell 为基本单位构建可持续学习的系统是可实施的。真正的递归自我改进，需要额外证明“产生改进的方法”本身在新任务上变得更好。** 目前已有参数候选、版本固定、评价、原子采纳和恢复的可执行切片，但只有少数可塑组件和有限合成任务。现有证据尚未支持全面超越现存 agent 范式。

基本干细胞应定义成共同的计算与生命周期契约，并为其保留两类可训练数值模板：共享表示上的私有 head，以及持有明确状态和优化器状态的时序 kernel。检索、规则、效果执行等组件也服从这个契约，但无需为了“像生物”而变成可训练神经网络。当前七类可以继续作为组织责任，不应预先成为不可改变的生物学常数。

架构需要有针对性的重构：将实际产品输入、完整推理回执、共同 population 版本、独立评价和下一次使用接起来。现有请求 owner、资源预留、授权验证及持久化边界应继续使用。本轮主线已增加原生 population consumer、`CellPopulationRunV1` 和完整 feature journal；仍需把它们与普通启动中真实可用的模型提供者连接。[S1–S3]

## 2. 干细胞的具体选择

建议把一个可恢复 cell 表示为

\[
C_i=(F_i,U_i,h_i,w_i,o_i,M_i,\sigma_i),
\]

其中，\(F_i\) 是前向状态转换；\(U_i\) 是允许的局部更新规则；\(h_i\) 是短时状态；\(w_i\) 是慢参数；\(o_i\) 是优化器状态；\(M_i\) 是可选的离散记忆；\(\sigma_i\) 固定输入输出、数值范围、反馈语义和版本约定。这个表示是工程设计，不声称等同于一种生物细胞。

| 共同基础 | 第一阶段实现选择 | 分化时允许变化 | 应保持一致的内容 |
|---|---|---|---|
| 表示与私有 head | 固定 provider 的 features，加小型关联、排序或分类 head | 输出目标、head 维度、局部损失、更新时间尺度 | provider/schema/weights 身份、输入来源和输出范围 |
| 时序 kernel | 当前可复现 GRU 作参照；再与简单窗口和有界状态空间模型比较 | 状态维度、时间常数、动作输入、局部更新规则 | 完整状态、优化器、重置边界及冷恢复 |
| 确定性服务 | 检索、规则验证、资源计量、工具效果记录 | 具体算法或工具实现 | 请求身份、实际成本、结果读回和效果去重 |

这保留“一个公共契约、两类可训练模板、七类初始职责”的结构。现有 `multimodal_stem` 的有界投影与缺失模态处理不等于一个已经具备语言、视觉、声音理解能力的预训练 encoder；真实 encoder 必须单独选择、绑定并评价。共享 feature buffer 也只证明共享了相同数值，不证明共享表示已经足够好。

分化至少应在下列某一项形成可测差异：状态或记忆结构、时间尺度、局部误差信号、允许连接、训练数据来源、更新规则、资源约束。如果两个所谓类型只有名称不同而执行同一算子、同一更新和同一路由，就不应把数量增加算作能力进展。

## 3. 为什么暂时保留七类，但不预设七类最优

七类 lineage 是 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。主线的 11 个 `CellRoleV1`、七个 HNMF population 和运行分区属于其他分类轴；它们不能按名称直接合并为同一套“七种细胞”。[S4]

增加类型的合理条件是：在相同基础模型、数据机会、有效参数和总预算下，分化确实减少冲突，改善新任务适应或旧任务保持，而且收益超过新增路由、状态、评价和恢复成本。合并类型也应接受相同对照。初期只开放 MEM/PRED 两个更新点，是为了识别贡献和控制组合数量，并不是“两点天然稳定”的定理。

当 \(k\) 个组件各有一个冻结候选时，全部旧/新组合有 \(2^k\) 个。候选数增加会增加评价工作及统计选择负担；因此不应先同时开放七个可塑性点，再期待一个全局标量解决全部归因问题。应先证明第三个点解决了现有两个点不能处理的明确任务，再扩大共同更新范围。

## 4. 七类的实测能力和下一步开发

下表把已执行事实与建议区分。原始七类数值 fixture 的任务很小；持续学习 v1/v2 已扩大任务流，但仍为合成机制实验。原生 HIA 切片只覆盖冻结 MEM 数值算子，不能外推为七类均已 HIA 原生学习。[S4–S7]

| 类别 | 当前有证据的能力 | 下一项研究与开发 | 必须获得的闭合证据 |
|---|---|---|---|
| PERC | 数值 fixture 的固定 identity head；主线有有界表示投影和共享 features 契约 | 接一个真实冻结 encoder；记录模态、缺失值、时间标记、量化和 provider 身份；逐项替换投影算子 | 相同任务和底座下的真实感知收益；输入与表示漂移可定位；重启后使用同一 provider |
| MEM | 私有线性 head 的真实更新；原生 Q12 冻结算子、结果保存及冷读回已有验证 | 事件绑定、干扰下检索、上下文隔离；比较固定检索、head 更新、局部重放 | 旧查询保持与新事件检索共同改善；新请求使用已采纳权重；完整存储和服务成本 |
| PRED | GRU/Adam 的真实训练、时序状态、全模型保存；v2 保留完整训练/门控数组 | 扩展动作条件预测、延迟和多步预测；对照固定历史窗口与状态空间模型；再推进 HIA 时序算子 | 多步误差、校准、下游控制收益及完整状态恢复同时通过 |
| CTRL | 当前回路以固定 dot 合并 MEM/PRED margin | 固定任务效用与成本约束后，学习预算内动作或更新选择；保留简单策略对照 | 同信息与预算下的任务收益，包含延迟反馈、错误归因和无贡献组件误更新 |
| VERIFY | 规则、身份和数值回执检查；新鲜独立评价的有限样本界已推导并做离散核算 | 将确定性契约检查与结果预测分开；评价数据、候选和损失范围先冻结；单独研究校准 | 同时报告误接受和过度拒绝；独立确认确实满足统计假设；评价成本被计入 |
| ACT | 本地 action ledger、operation 记录与多种原生故障恢复切片 | 接普通授权工具调用；先完成执行/读回/结算，再研究可学习技能 | 同一请求的故障恢复不重复外部效果；新请求使用正确版本；实际任务完成率 |
| LEARN | 固定 workflow、有限候选与训练回执；两点联合和顺序更新已经比较 | 同起始 checkpoint、同数据和总预算下比较候选生成器与更新规则；再评价学习规则的变化 | 新改进器在新任务族上持续优于旧改进器和匹配的普通搜索，并计入失败候选及全部评价 |

先接全实际推理与恢复链，再让一个可塑组件进入普通请求；随后逐个扩大真实反馈和可塑性点。规则验证和请求授权继续由确定性边界负责。学习组件可以提出候选，不能自行将提议当成执行许可。

## 5. 本轮实验对联合可塑性的约束

冻结 v1 确认包含 8 个独立 seed、每 seed 3 个相关性条件，合计 24 案例。任务流为 A、B、C、A，反馈延迟 2 个 batch；顺序与联合方法有相同候选训练和门控预算。每个 seed 先聚合内部相关性、阶段和确认分布，再做 seed 平均。[S5]

| 方法 | 平均确认 NLL；越低越好 |
|---|---:|
| Frozen | 1.2831824933 |
| 强顺序更新 | 0.7613222063 |
| 全取或全拒的联合更新 | 0.7780546430 |

主比较“联合减顺序”为 **+0.01673243665**；8 个 seed 中 5 个为正。这个结果支持继续研究协同选择，却不支持宣布联合更新已经胜出。不能删除不利 seed，也不能在同一确认数据上调阈值后将其重新称为确认。

v2 四组完整确认现已完成：冻结、强顺序、全取或全拒联合、完整四组合枚举。确认平均 NLL 分别为 **1.2334823022、0.7922823868、0.7999298231、0.7863096233**；主比较 joint minus enumeration 为 **+0.013620199774550298**，8 个新 seed 中 6 个为正。枚举与联合都可使用原子 group 采纳；顺序按门控结果采用 0、1 或 2 次有序单点采纳。因此应分别评价“选择了哪个组合”和“如何发布选定组合”，不能把事务一致性当成联合策略胜出的证据。[S6]

v2 保存了 warmup、old、train、gate 数组、在线无标签输入、反馈释放时钟、完整模型/Adam 状态和被消耗观测。两份 Colab 分片已正式 COLLECTED、release confirmed；prepare 合计恢复 1,848 个 sealed pair 与 24 个 prewarmup pair。全部 24 案例形成共同 seal 后，confirm 子进程再次恢复 1,848 个 sealed pair 才生成确认数据；独立新进程 verifier 再覆盖 sealed/prewarmup 并重算 1,440 个 gate panel，状态 VERIFIED。原失败、未知状态和回收记录全部保留；没有改写不利 seed。该证据仍不等于逐 optimizer step 重训、独立标签保管或全部物理成本证明。[S6]

## 6. 三项可以成立的数学结论

### 6.1 同一候选对上的有限集合选择

令四组合为 \(00,10,01,11\)，其中 00 是现有 MEM/PRED，另外三个分别替换一个或两个组件。先要求 source 00 满足绝对 old guard，否则终止该案例；将满足预先声明的 gate 改善和旧任务约束的组合纳入 \(\mathcal F\)，并保留已验证的 00 作为不变选项。选取

\[
j^*=\arg\min_{j\in\mathcal F}\widehat L_{gate}(j),
\]

并按更少变更、再按 mask 整数处理平局，则 \(j^*\) 在这一个冻结候选对的可行集合上不会比其他可行选择的 gate 损失更大。现有 v2 的选择模块和冷复核分别计算这些条件，测试覆盖有限组合与实际单点/组采纳。[S8]

这个结论不涉及下一轮会训练出什么候选，不保证新的确认样本、更长任务流或不同数据分布上的支配关系。不同方法采纳后具有不同参数轨迹；不能用单步有限集合结论替代长期实验。

### 6.2 局部改善为何不能直接相加

二分类 logistic NLL 的 logit 二阶导数在 \([0,1/4]\)。对一个样本，MEM 与 PRED 的 logit 改变量分别为 \(a,b\)，则四组合交互项

\[
I=\ell(s+a+b)-\ell(s+a)-\ell(s+b)+\ell(s)
\]

可写成二阶导数的双重积分，故 \(|I|\le |ab|/4\)。对样本平均仍有 \(|\overline I|\le \overline{|ab|}/4\)。该界说明仅知道两个局部改进量不够，还需考虑组合交互；它不决定交互符号，也不保证两个同时采纳更好。复核程序从保存的模型和确认输入重新计算相应数值。[S8]

### 6.3 将经验 gate 改善变成明确范围的期望改善

冻结候选后再取得独立的新鲜评价样本，且每个独立单位上的损失事先限制为 \([0,B]\)。对 \(M\) 个预先声明的比较/约束、\(n\) 个独立单位和失败概率 \(\alpha\)，配对损失差的一个统一上界半径为

\[
r=B\sqrt{\frac{2\log(M/\alpha)}{n}}.
\]

若经验差加 \(r\)、再加预先声明的确定性成本差仍低于负改善阈值，则相应有界期望风险满足该阈值。完整假设和条件概率证明见 [S9]。新鲜样本包括输入及派生信息，不能在冻结候选前被候选生成器查看；有状态评分应对独立 episode 重置状态，或把整条相关轨迹作为一个独立单位。

当前重复使用 old panel 的原始无界 NLL 实验不满足这套完整条件，因此上述界没有被追溯套在 v1/v2 结果上。若以后采用截断 NLL，必须同时报告截断频率和未截断尾部行为，不能把截断后的目标当成原始 NLL 的保证。

本轮对一个有界两点分布做了精确二项式尾概率核算：在 \(B=1,M=3,\alpha=0.05\) 时，\(n=32\) 的半径约 0.50586；真实均值改善 0.2 的候选仅约 2.482% 能通过。\(n=512\) 时对应通过率约 95.371%。因此评价样本成本可能比小 head 的参数更新成本更重要。这是声明分布下的离散核算，不是 Hepta 真实任务的检验功效估计。[S9]

## 7. 最新计算神经科学怎样影响下一步

下列文章已由正式期刊/会议发布；其中 BTSP 与兴奋/抑制误差信号论文是期刊提供的同行评审提前版本。这里提取机制与对照需求，不将生物实验的结果当作 Hepta 的实验结果。

| 正式研究 | 有用的观察或机制 | 本项目的具体推断与对照 |
|---|---|---|
| Cone、Clopath、Costa，Nature Communications，2026-11-14 | gBTSP 研究行为时间尺度可塑性如何参与前馈和递归网络学习 | MEM/PRED 的 eligibility 应明确时间与作用范围；将短迹、长迹、明确局部反馈和 BP 参照放在相同延迟任务中比较。[R1] |
| Rossbroich、Zenke，Nature Communications，2026-12-08 | 定向改变兴奋/抑制平衡可编码局部带符号误差信号 | 前向状态、局部学习反馈和稳态调节应是不同端口；先验证同一目标下的方向与成本。[R2] |
| Perks、Petkova、Sawtell，Nature，2026-09-02 | 连接组、记录和计算模型揭示多处可塑性在特定感觉预测回路中协同 | 用联合反事实和连接消融检验协同；单点学习通过不足以推定回路改善。[R3] |
| Bowler 等，Nature Neuroscience，2026-09-03 | RNN 与小鼠研究显示早期经验结构影响后续策略与概括 | 除更长训练外，还要控制课程顺序和任务提示；跨任务复用应在新组合上测量。[R4] |
| Rosseau 等，ICML 2026 | 通过动力等距研究持续学习的可塑性维护 | 同时记录新任务学习速度、有效秩和休眠单元；把维护计算纳入总成本。[R5] |
| Vock、Meisel，Nature Communications，2026-12-18 | CritL 在所研究任务中调节网络动力学，并改善持续学习表现；最大奇异值并不描述完整谱 | 已对本项目开发样本的 GRU 状态 Jacobian 做解析/有限差分核对及完整谱诊断；这是状态敏感度测量，尚未实现或验证该论文的输入输出 CritL 方法。[R7] |
| Zhao 等，ICML 2026 | 经验因果干预显示，部分自演化代理可能忽略或误用压缩经验 | MEM/LEARN 应加入删除、打乱、替换经验的干预；版本变化或答案改善不足以证明真正使用了经验。[R6] |

细胞类型特异的更新规则、多时间尺度反馈和结构化连接值得研究，但它们尚未提供一个可直接搬入产品、并保证通用智能持续增长的完整算法。把这些机制转化为带对照的可执行变化，才是本项目需要完成的工作。

## 8. framework 的接线与 HIA 顺序

研究回路、原生数值执行和普通 Agentd 应汇合到同一条版本链：真实输入固定 population 与组件身份，既有 authority 验证本次执行，实际 backend 产生数值和计量，原始 owner 保存结果，再由独立评价控制候选发布。恢复原请求读取其原结果；新的请求才读取新的已采纳版本。

当前主线实际可见的是 `AuthorityLeaseVerifier`、不透明 `LeaseVerifiedUseToken` 和 worker 的 FinalUse 校验路径。`SharedComputePermit`、`CellExecutionLease`、`CircuitExecutionLease` 不是此次精确基线里可以直接调用的既有类型，不应为了完成图示而制造宽松替代许可。[S3]

`bbe2f802` 已将完整 feature 请求、选定 runtime、数值结果及测量放入同一个独占 journal；待定操作为终态回执预留空间，重启时从实际数组重建摘要。后续 A/B 接线已经将完整 FeaturePlanV2 与实际 FinalUse worker、ordinary control 和 worker metrics 两份持久日志连接；C provider 在 main `2ac92f4` 实际加载固定 Sequence Reader 参数、观察 executable 映像并执行真实 Q24 算子。最终库门 161/161、0 skipped、retries 0，fix/fmt 后九文件与测试源码一致。冷恢复覆盖同一测试进程中的 drop/open；测试发行方仍为明确 fixture。普通 Agentd bootstrap、真实未消费 feature grant issuer、Cell/Circuit 当前 admission 仍需接通。旧 microbatch V1 摘要语义保持独立。[S10]

HIA 开发顺序应为：冻结 MEM kernel 的功能与恢复一致性 → 真正可消费的 ordinary inference 路径 → 一个局部更新器及其完整状态 → 时序 kernel → 多组件共同版本发布。每一步都同时保留参照实现与任务质量评价。Q12/Q24 数值正确、HIA 机器码被实际调用、任务质量改善和产品使用新模型，是四个各自需要证据的事项。

原生验证中已有实际模型调用和冷读回计数；对原请求的冷恢复没有再次调用该模型算子，不表示整个恢复流程零计算。GNU ar/objcopy 的构建 profile 也仍需如实记录，不能因此声称工具链已经全量自举为 HIA。[S7]

## 9. RSI 应怎样成为可验收目标

建议将验收对象固定为改进器 \(A\)、初始系统 \(S\)、任务分布 \(\mathcal D\) 和总预算 \(b\)。一次比较从相同 \(S\) 出发，允许两个改进器消耗相同数据和全部计算预算，然后在此前未用于选择它们的任务族上评价实际行为。成本包含候选训练、失败候选、评价、数据处理、持久化、重试和服务。

“学习率由程序改了”“保存了一批新权重”“有一次候选通过”只覆盖这个过程的一部分。递归层至少需要新改进器 \(A_{t+1}\) 对未来系统改进的净收益，优于旧改进器 \(A_t\) 和预算匹配的普通搜索；还需在多轮独立任务上保持旧能力与恢复能力。评价者的目标和授权边界不由改进器自行改写。

即使每次在固定且有下界的目标上至少改善 \(m>0\)，也只能推出这种固定幅度改善次数不超过 \((J_0-J_{min})/m\)，前提是其余操作不改变目标值。这个事实说明“无限固定速度自我提升”不能由单步门控推出。开放任务分布、变化目标、结构扩张和新能力，需要另外的定义与实验。

下一项 RSI 研究应让 LEARN 在固定候选生成与预算分配空间中学习，再检验它能否在新的任务族上更有效地产生后续改进。完成这个最小闭环后，再扩大算法与结构搜索空间。

## 固定源码和结果

[S1] 主线原生 population consumer：[`8e76d87`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e76d87df1a8d8d62b49565137b79d6ed58aee7c)。

[S2] 原生运行状态接线：[`e0385bd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e0385bd113d27568abcb475562941a243409f9c0)。

[S3] 完整数值推理回执：[`bbe2f802`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbe2f802c42748a3fbc53ad04937058f0dc459d9)。

[S4] [七类初始定义与责任](../../scripts/hepta_cells/POPULATION.md)，以及最初审计报告 `Hepta_Seven_Cell_Audit_20261219_ZH.md`。最初清单的 12,595 tracked 文件是范围盘点，不是已逐行审完的声明。

[S5] [冻结 v1 完整确认](JOINT_CONTINUAL_CONFIRMATION_V1.md)、[全部 seed 数值](results/joint_continual_confirmation_v1.json)、[作图程序](plot_joint_continual_v1.py)。

[S6] [冻结 v2 四组协议](joint_continual_protocol_v2.json)、[完整确认和成本范围](JOINT_CONTINUAL_CONFIRMATION_V2.md)、[全部 seed 原始数值](results/joint_continual_confirmation_v2.json)、[明确标记的冷复核摘要](results/joint_continual_cold_summary_v2.json)。科学源码冻结于 `423817d64e5f07251c0dc9d9bf4f0b75506e46af`；v1/v2 协议和 seed 不同，不能据均值变化宣称跨版本因果收益。

[S7] [原生资格验证及精确 adapter 身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec/research/seven_cell_audit_20261219/NATIVE_CORE_QUALIFICATION.md)。该分支来自现有 HIA 产品候选；未改写原有 HIA 分支。

[S8] [四组合选择实现](../../scripts/hepta_cells/joint_continual_selection_v2.py)与[独立冷复核](../../scripts/hepta_cells/joint_continual_verify_v2.py)。

[S9] [新鲜 gate 的完整推导](FRESH_GATE_DERIVATION.md)、[精确二项式核算](check_fresh_gate_bound.py)及[原始结果](results/fresh_gate_exact_binomial_v1.json)。

[S10] [实际 Sequence Reader provider 和最终行为门](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ac92f4bc93dca813b7954177371a08df951ebb1)，其三片提交各 285、500、631 变动行；完整首次失败和成功日志在 `Hepta_Sequence_Reader_Provider_Evidence_20261219.tar.xz` 中。[多轮风险与功效成本](FRESH_GATE_MULTIROUND_COST.md)已提供精确有限分布核算，生产统计预算账本仍未接入。

## 正式研究来源

[R1] Cone, Clopath, Costa. *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*. Nature Communications, 2026-11-14. https://www.nature.com/articles/s41467-026-79000-y

[R2] Rossbroich, Zenke. *Encoding local error signals by breaking the balance of excitation and inhibition*. Nature Communications, 2026-12-08. https://www.nature.com/articles/s41467-026-79423-7

[R3] Perks, Petkova, Sawtell. *Connectome analysis of a cerebellum-like circuit for sensory prediction*. Nature, 2026-09-02. https://www.nature.com/articles/s41586-026-10690-6

[R4] Bowler et al. *Structured experience shapes strategy learning and neural dynamics in the medial entorhinal cortex*. Nature Neuroscience 29, 2552–2565, 2026. https://www.nature.com/articles/s41593-026-02409-7

[R5] Rosseau, Müller, Nowe. *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/rosseau26a.html

[R6] Zhao et al. *Large Language Model Agents Are Not Always Faithful Self-Evolvers*. ICML 2026, PMLR 306:162243–162268. https://proceedings.mlr.press/v306/zhao26aw.html

[R7] Vock, Meisel. *Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse*. Nature Communications, 2026-12-18. https://doi.org/10.1038/s41467-026-79645-9 。对应本项目开发诊断见 [PRED 状态敏感度](PRED_STATE_SENSITIVITY_V1_ZH.md)；该诊断不声称任务质量、临界性或可塑性已经改善。
