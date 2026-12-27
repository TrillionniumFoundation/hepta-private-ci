# Hepta 的细胞系统、递归自我改进与 HIA 开发路线

研究截止：2026-12-26（America/New_York）。源码依据见 [SOURCE_AUDIT.zh-CN.md](SOURCE_AUDIT.zh-CN.md)，实际历史复算见 [RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md](RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md)。本文区分已实现机制、研究假设和拟议接口。

## 1. 对三个问题的判断

**Hepta 可以继续建设以持久状态 cell 为基本单位的仿生 agent system。当前执行、所有权、恢复和局部学习基础值得保留；现有证据尚未证明真正的递归自我改进，也没有证明全面超过现存 agent。** 下一步应把可分化、可学习、可改变连接的计算单元接入真实执行链，在完整成本和独立任务流上检验收益。

**基本干细胞应是共同计算与生命周期契约。** 合适的起点是一个统一契约、两个可训练计算模板、七个功能谱系。它们分别解决接口一致性、数值动力学和功能分工。一个 cell 不是一个 OS 进程、一个完整 LLM 副本或一个独立 NDU 主体。

**框架需要针对性的结构调整。** 保留 DecisionCell → Circuit → Organ → CNS，以及 owner、generation、journal、outbox、FinalUse、恢复和回滚。重点重构角色与执行绑定、真实 owner 输入装配、反馈归因、状态迁移和独立采用流程。

这是工程可行性判断，不是智能上限定理。DGM 已研究 agent 代码的迭代修改与档案搜索；ALMA 已研究记忆结构、检索和更新规则的元学习。Hepta 应与这些方法比较，不能预设其他 agent 都只有固定 prompt/workflow。[R13–R14]

## 2. 把 RSI 定义成可测问题

| 层次 | 被改变的对象 | 必须观察的效果 |
|---|---|---|
| 状态适应 | 工作记忆、缓存、递归状态 | 冻结程序正确利用后续经验 |
| 参数或记忆改进 | head、适配器、检索参数、长期记忆 | 独立任务流净效用提高，旧能力满足预定容差 |
| 学习机制改进 | 信用分配、连接、分化、重置和候选规则 | 同预算优于固定机制的持续学习曲线 |
| 递归改进 | 产生与选择改进的程序自身 | 新改进器在未参与选择的后续任务上产生更好或更低成本的改进 |

记系统为 \(S_g=(\theta_g,\mathcal G_g,M_g,\psi_g)\)：参数、连接图、记忆设计与改进器。一次 \(J(S_{g+1})>J(S_g)\) 只说明一次改进。评价改进器需要冻结父系统、分布 \(P\) 和预算 \(B\)，独立比较

\[
\Gamma(\psi;S,P,B)=\mathbb E[J(\operatorname{Improve}_{\psi}(S,B);P)-J(S;P)] .
\]

同时报告保留、失败率和全部搜索成本。同一搜索器重复运行不自动证明 \(\psi\) 变好；多代结果须保留失败候选、重启和拒绝更新。

若同一目标 \(J\in[0,1]\)，沿一条单调链每次接受至少提升固定 \(\delta>0\)，则提升次数最多 \(\lfloor1/\delta\rfloor\)。回滚或重置造成的下降须另行计入。固定有界 benchmark 不能支持固定幅度的无限提升；扩展任务前沿需要新的评价约定。[证明与条件](SELECTION_VALIDITY.md)

## 3. 一个契约、两个模板、七个功能谱系

建议表示 cell 为 \(\mathcal C_i=(I_i,v_i,G_i,\theta_i,x_i,e_i,m_i,P_i,B_i,L_i)\)：身份与版本、执行蓝图、私有参数、快速状态、eligibility、慢速巩固/调制状态、类型化端口与获准能力、预算、谱系及来源。一步计算产生新状态、消息和 effect proposal；外部效果仍由执行 owner 管理。

共享编码器/基座由上层持有，同批输入编码一次；cell 保留小头、适配器和状态。增加独立模型需要实测收益支持。必须区分逻辑 cell 数、独立参数数和活跃计算量，不能把复制两个头到大量槽位当成多技能涌现。

| 初始模板 | 实现方向 | 初始职责 | 对照 |
|---|---|---|---|
| 共享语义特征 + 私有 head | 冻结特征源，小型头，显式不确定性 | PERC、MEM、VERIFY | 同预算多分支稀疏头、检索头、低秩适配器 |
| 有界时序状态 + 多输出 head | GRU 作参照，比较稀疏递归与 HCSN/解析动力学 | PRED、CTRL、ACT | 精确状态转移、局部 eligibility、同预算 BPTT |

LEARN 初期复用确定性训练/候选工作流，承担协调职责。原七谱系分支本来就是一个生命周期、两个模板，默认只开放 MEM/PRED 两个逻辑 cell 可塑；这是实验配置，不是生物规律。Laya 等 checkpoint 可以作为基座候选，但要经过真实激活、预测、参数编辑和保留检验。现有 stem projection 接受已编码数值特征，不能据此宣布原始多模态编码管线完成。

### 七谱系与 main 十一个角色

| 谱系 | 建议绑定的 main 角色 | 语义 |
|---|---|---|
| PERC | Representation | 输入表征及模态/时间元数据 |
| MEM | MemoryRead | 内容、来源、时效与不确定性 |
| PRED | Predictor | 可由未来结果核对的预测 |
| CTRL | Value、Decision、Planner、Router | 价值、选择、规划和路由各有输出契约 |
| VERIFY | Evaluator | 任务内检查；独立升级采用权留在外部 evaluator |
| ACT | ActionProposal | 建议动作，实际 effect 由 owner 执行 |
| LEARN | Plasticity | 参数/结构候选，不自行批准采用 |
| 横切能力 | Communication | 类型化消息与资源约束 |

这是拟议适配，尚不是 main 生效的 execution binding。独立 EVAL 也不必算作第八个可训练谱系。

保留七谱系作为首个可复现配置，再比较一个共享计算族、三个合并计算族、七谱系和按 main 角色进一步拆分的配置。任务与执行权限不变，参数、活跃 FLOPs、消息、记忆、延迟和训练预算匹配。逐类消融，再测可塑 cell 数和实例数。最优数量由净收益与干扰决定，不能预先宣称恰好七类最优。脑细胞图谱的层级、多维分类也不能直接给出软件类型数。[R1]

## 4. 最新研究怎样改变实现方向

以下是待检验的机制迁移假设。神经科学结果不能替代 Hepta 自身的训练与任务证据。

| 原始研究 | 机制假设 | 具体开发影响 |
|---|---|---|
| 2026 树突向量化教学信号 [R3] | 前向与反馈分支分开，信用随 cell 而异 | 有来源的逐 cell 调制，对比共享标量与向量反馈 |
| 2026 树突计算与 foundation model [R4] | 内部多分支状态与稀疏计算影响容量/成本 | 同预算多分支 cell 与单头对照，先测内部结构 |
| 2025 多巴胺时间—收益分布 [R5] | 联合表征收益大小、到达时间与不确定性 | PRED/CTRL 多时域 critic 与风险敏感 NDU 接口 |
| 2025 星形胶质多日痕迹 [R6] | 快速经验与慢速稳定化分开 | MEM 暂存、巩固与撤回；慢状态不成为事实权威 |
| 2025/2026 CCN1 稳定回路 [R7] | 稳态维护与可塑性协同 | 低活性、饱和、资源压力遥测与有界更新 |
| 2026 海马星形胶质时序 [R8] | 慢状态与情境和行为阶段相关 | 情境/时间索引；相关性不直接证明记忆内容存储 |
| 2024 持续学习可塑性丧失 [R9] | 新任务可学性与旧任务遗忘不同 | 同时测学习斜率、保留和失活比例，检验有界单元更新 |
| e-prop [R10] | eligibility 与教学信号组合 | 对照 BPTT/可解控制，测局部近似的信用误差 |
| MICrONS、Graph CA、CAX [R2,R11,R12] | 类型、连接与活动共同决定计算 | 固定流程、全连接通信、稀疏自适应图同预算比较 |
| DGM、ALMA [R13,R14] | 可执行程序和记忆设计可搜索 | 改进器、档案、代际选择和迁移的直接基线 |

树突信用信号的存在不意味着任意局部更新都会提高全局效用；胶质细胞参与稳定也不意味着新增一个名称就完成稳定学习。每个假设应对应可去掉的机制和预先指定的结果。

## 5. NDU、局部学习与因果信用

全局 NDU 是系统目标。局部预测误差、分类准确率或购买收益只是形成候选的代理量，其价值必须通过任务结果、延迟、资源、失败和尾部风险共同检验。可测试的局部更新为

\[
e_{i,t+1}=\lambda_i e_{i,t}+s_{i,t},\qquad
\Delta\theta_i=\operatorname{Project}_{\mathcal R_i}(\eta_i M_{i,t} e_{i,t}).
\]

\(s\) 是局部敏感度，\(M\) 是有来源的调制信号，\(\mathcal R\) 是信赖域。只有当 \(M\) 对应正确的全局伴随量、路径依赖与时间传播被处理时，链式分解才可能给出精确梯度。三因子候选生成器实现了数值规则，本身不证明任意反馈都会提升 NDU。

先在可解延迟控制任务上比较：无 eligibility、eligibility+共享标量、eligibility+角色向量、精确梯度/动态规划参照。固定预算，测信用方向误差、真实回报、保留和成本；之后再接部分可观测、多模态与非平稳任务。

实际还须接通 `IndependentModulatorV1` 的公开构造与真实反馈，并记录实际行为 propensity。确定性策略未选动作的概率为零，不能用预测分布冒充行为分布做离线重要性加权。需要真实且合法的探索数据，或与数据支持相匹配的估计方法。

NDU 与 Merton 式资源/输出组合可以在 CTRL 中形成优化问题，但必须指定可控变量、约束、可观察信息和动力学。解析算子正确不能补足不可辨识的状态；PERC、MEM、PRED 必须提供有效状态与校准预测。

## 6. 框架重构：打通真实闭环

**角色与执行绑定。** 建议版本化 execution binding，绑定身份、谱系/角色、program 与 parameter digest、数值 profile、state schema、端口、预算、effect 范围和来源 frontier。这些是拟议语义字段，不宣称已有同名 ABI/opcode。构建、推理、候选、迁移和恢复都应消费同一身份；不能让类型表声明一个角色、runner 执行另一套程序。

`CellDefinitionV1` 与角色 V2 的分离需要显式适配。定义旧状态如何读取、何时拒绝、如何迁移和回滚，不能把旧记录无条件解释成默认新角色。

**真实 owner 输入。** Agentd 有七个算法 facade，但缺实际 `AgentdIntelligenceInvocationProviderV1`、真实 owner 输入装配和激活的独立评价 trust。测试 fixture 不能替代。worker-host 已有真实 SequenceReader grant/dispatch/recover 竖切，应优先复用。

由上层 host 注入 owners 或沿原进程边界组合，保持 worker-host → Agentd 的依赖方向；明确同步 `build` 与异步授权/执行边界。直接增加 Agentd 对 worker-host 的正常依赖会形成环。先接通一个具有真实参数和结果的 MEM/PRED cell，再扩展组合。

**反馈、学习和采用。** 任务结果产生有来源反馈，进入现有三因子或直接权重编辑候选机制；独立评价保留、成本与任务收益后，由 generation/CAS/ledger 采用。VERIFY 做任务内检查，外部 evaluator 持有升级评价定义和数据；LEARN 不能连同自己一起改写采用标准。

结构分裂/合并要同时定义参数、快速状态、eligibility、来源和路由的迁移。可执行 split 与 split 带来净收益是两个验收项。交付前 main 的 WSP 软保护反例中，新样本从 0/4 修复到 4/4，同时旧样本从 4/4 降到 0/4；这进一步说明软正则不能替代独立旧能力保留。[新增主线证据](SOURCE_AUDIT.zh-CN.md)

## 7. 七类的具体研究与 HIA 开发

以下接口描述为语义要求，需绑定已存在的 HIA/host 能力和版本化 schema。

| 细胞 | 核实的起点 | 下一项 HIA/模型工作 | 实证出口 |
|---|---|---|---|
| **PERC** | shared feature/stem projection；七职责分支编码 host 近邻统计 | 统一模态、时间、缺失掩码和 uncertainty；共享缓存、私有头；多分支稀疏表征 | 原始输入→特征→输出全链有来源；噪声、缺模态与分布变化下净效用提高 |
| **MEM** | 数值 MemoryCell、持久 owner；七职责分支主要存组计数 | 快/慢状态、学习检索、时间索引、巩固门控；冻结 Q12/Q24 语义 | 未来任务流优于固定检索；撤回、删除、恢复和来源正确，成本完整 |
| **PRED** | 有时序模板；部分主线 prediction=0；七职责预测是经验收益求和 | 真正未来状态/事件/收益分布头、多时域、first-passage/reset；先状态核再训练校准 | 校准和下游控制均改善，reset/OOD/长时域有强对照；不能只报 MSE |
| **CTRL** | Value/Decision/Planner/Router；阈值 mask 已含 no-read | Belief、价值与行为分布；机会成本 VOI；有限预算规划和 NDU 约束 | 同预算超过固定策略、never-read、完整候选搜索；propensity 可核对 |
| **VERIFY** | 内部检查与评价角色；分支仅比较 B 上父/候选分数 | 内部质量检查；外部评价绑定候选、父、任务和预算；HIA 验证输入关系 | 错误检测改善；升级使用 fresh assessment/有效复用；拒绝 stale/mismatch |
| **ACT** | ActionProposal 与工具 owner；read gate 有范围限制 | 建议→授权→实际执行→回执→反馈；时序技能、失败和中断恢复 | 真实受控任务完成率与成本；重试不重复副作用；权限仍归 owner |
| **LEARN** | Q32 三因子、信赖域、结构协议；本轮原生标量资格已通过 | feedback→modulator→eligibility→候选→评价→采用；直接编辑与 BP 同预算比较 | 独立收益、保留与成本通过；再比较继承/固定/重置改进器的后续能力 |

旧七职责 HIA 有实际边界：每组计数最多 4096，group 为 4–31，付费宽度最多 64。连续 VOI、更多样本或新头必须版本化，不能将新语义塞入旧 mask。

### 数值迁移的先后顺序

1. 本轮完成 signed Q32 multiply 与三次顺序乘法后 clamp。逐步截断、MIN/MAX、负 subquantum、中间溢出均保留；463 冻结例和 10,000 补充返回调用通过实际 ELF 校核。
2. 接完整候选生成时比较全部 delta、排序、候选身份和拒绝语义，再接参数采用；标量一致不代表整个 generator 完成。
3. MEM/PRED 迁移前向、状态更新、reset、eligibility 与有界 buffer 生命周期，按 Q12/Q24/Q32 各自冻结期望。
4. CTRL/VERIFY/ACT 组合通过真实 owner 竖切检验调用、effect、错误和恢复，将成本计入任务结果。
5. 已有 split/merge/generation 与真实可学习自由度接通后，再做结构与改进器多代实验。

Q24 nearest-even、Q12 现有舍入、Q32 toward-zero 与完整累加后截断不能互换。冻结反例为 \(e=2^{32}+1,m=2^{31},\eta=2^{33},s=2^{32}\)：原顺序返回 \(2^{32}\)，融合或换序返回 \(2^{32}+1\)。因此代数表达相同不证明有限精度程序等价。[原语与原生证据](../../tools/cells/hia_plasticity_q32_20261226/RUN.md)

## 8. 实验应直接针对已知失败

live 记录 chosen=1116、parent=1116、never-read=1120。相对 never 多正确两项带来 32 分，却多支付 36 次读取，净差 -4；训练和宿主成本仍未计入。当前 mask 已有等价 no-read 的动作，因此要改的是购买价值表示、选择标准和未来稳定性。

被冻结的两批数据、起点和 25 条允许两代路径中，共同可改变的来源数上界达不到原 4/6 来源严格胜出的必要条件。对这个固定集合增加时长不会创造新策略。新数据、状态或生成规则可能改变集合，下一步应测这些变化；局部上界不意味着一般 RSI 不可能。

具体预注册方案见 [RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md](RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md)：

- **T0 同策略成本：** 固定动作，分别测 native、整数参考、端到端双算，补近邻、拟合、IPC、账本、冷启动和恢复成本。
- **T1 购买价值 2×2：** 当前分组收益表/正则化连续 VOI，交叉当前 B 选择/含 no-read 的预定稳定性选择。保留原价与全部四臂。
- **T2 覆盖 2×2：** 原短名单/只由 A 构建的行为多样性短名单，交叉原 B 选择/四个连续验证块固定评分。完整并集固定搜索为同预算强对照。
- **T3 机制：** 共享/逐 cell 信用、快慢巩固、固定/自适应图分别消融，记录额外成本。
- **T4 多代：** 固定、重置、继承改进器，在新完整任务流上配对比较，保留所有失败和迁移结果。

已用于选择的 C 集不能重新称作 fresh confirmation。连续学习内部时间步不是天然独立样本，应将完整任务流作为单位，跨独立重复重置所有可变状态。报告来源别、最差来源和预定混合权重，不能事后删除受损或唯一受益的来源。

本轮统计实验中，100 个零收益候选逐个做 5% 检验，至少一个误过的频率为 99.495%；单候选反复观察固定样本检验，误过频率为 33.840%。相应多重比较和序贯机制在所测零假设下约为 5%；保守 Hoeffding 参考更低。这是方法校核，不是 Hepta 能力提升，单候选 simulation 也不替代跨候选的完整证明。[结果、条件与证明](SELECTION_VALIDITY.md)

## 9. 依赖与闭合范围

| 工作项 | 本轮状态 | 后续验收 |
|---|---|---|
| 七谱系来源与 11 角色粒度 | 已查明并固定 source SHA | 执行适配实际消费该映射 |
| 非法 scale 测量输入 | 已修复，12 项测试通过 | 与真实新测量和 CI 一致 |
| Q32 标量数值原生化 | 已实现、编译、实际 ELF 校核通过 | 完整候选生成和参数采用接入 |
| 独立机器码精化 | 当前接口对本程序 unsupported | 扩展可检查域，检验最终 ELF |
| 七职责失败原因 | 实际复算与有限集合上界已完成 | 执行新的 T0/T1/T2，取得独立确认数据 |
| canonical provider/input/trust | 缺失依赖已明确 | 真正 MEM/PRED → owner → effect/feedback 竖切 |
| NDU 信用与学习效果 | 已有机制和待测假设 | 可解参照及端到端收益、保留、成本 |
| 多代 RSI 与全面优势 | 尚未建立 | 固定/重置/继承改进器的同预算外推比较 |

Colab/Kaggle 应优先用于确需 GPU 的表征、时序模型和任务流训练。本轮可用 HeptaRuntime 接口暴露主机与 HIA 服务，未发现可直接提交的 Colab/Kaggle worker。整数内核由实际 HIA 主机编译，并在 Linux 上验证；没有宣称使用未连接的 GPU。后续作业须绑定任务、数据、checkpoint、预算和退出条件，作业时长不代替理论或开发进度。

## 原始文献

以下是机制研究来源，不是 Hepta 实现状态的证据。ALMA 的正式大会目录和可访问的较早详细版本分别注明。

- **R1** Yao et al. *A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain*. Nature, 2023. [论文](https://www.nature.com/articles/s41586-023-06812-z)。
- **R2** MICrONS Consortium. *Functional connectomics spanning multiple areas of mouse visual cortex*. Nature, 2025. [论文](https://www.nature.com/articles/s41586-025-08790-w)。
- **R3** Francioni et al. *Vectorized instructive signals in cortical dendrites*. Nature, 2026-02-25 online. [论文](https://www.nature.com/articles/s41586-026-10190-7)。
- **R4** Yao et al. *Dendritic computation bridges neuroscience and foundation models*. Nature Communications, 2026-10-15；version of record 2026-11-13. [论文](https://www.nature.com/articles/s41467-026-77929-8)。
- **R5** Sousa et al. *A multidimensional distributional map of future reward in dopamine neurons*. Nature, 2025. [论文](https://www.nature.com/articles/s41586-025-09089-6)。
- **R6** Dewa et al. *The astrocytic ensemble acts as a multiday trace to stabilize memory*. Nature, 2025. [论文](https://www.nature.com/articles/s41586-025-09619-2)。
- **R7** Sancho et al. *Astrocyte CCN1 stabilizes neural circuits in the adult brain*. Nature, 2025-12-17 online；2026 issue. [论文](https://www.nature.com/articles/s41586-025-09770-w)。
- **R8** Senne et al. *Hippocampal astrocytic sequences emerge during learning and memory recall*. Nature Neuroscience, 2026. [论文](https://www.nature.com/articles/s41593-026-02448-0)。
- **R9** Dohare et al. *Loss of plasticity in deep continual learning*. Nature, 2024. [论文](https://www.nature.com/articles/s41586-024-07711-7)。
- **R10** Bellec et al. *A solution to the learning dilemma for recurrent networks of spiking neurons*. Nature Communications, 2020. [论文](https://www.nature.com/articles/s41467-020-17236-y)。
- **R11** Grattarola et al. *Learning Graph Cellular Automata*. NeurIPS, 2021. [正式论文](https://proceedings.neurips.cc/paper/2021/hash/af87f7cdcda223c41c3f3ef05a3aaeea-Abstract.html)。
- **R12** Faldor & Cully. *CAX: Cellular Automata Accelerated in JAX*. ICLR, 2025. [正式论文](https://proceedings.iclr.cc/paper_files/paper/2025/hash/19206a6ed5ed0aaeed440448dfc5cf7e-Abstract-Conference.html)。
- **R13** Zhang et al. *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*. ICLR, 2026. [正式论文](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf)；[详细作者版本](https://arxiv.org/html/2505.22954v3)。
- **R14** Xiong, Hu & Clune. *Learning to Continually Learn via Meta-learning Agentic Memory Designs*. ALMA, NeurIPS 2026 目录列出。[大会目录](https://neurips.cc/Downloads/2026)；[作者项目页](https://yimingxiong.me/alma)；[较早详细版本](https://arxiv.org/html/2602.07755v1)。
