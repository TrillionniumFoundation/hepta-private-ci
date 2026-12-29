# Cell 系统、干细胞与 RSI：架构判断和研究出口

审计日期：2026-12-29。源码基线为 `b46b15eb8009597e4dda0f06fd6603537869bed5`；另检查 `f564ad396e3142fa306b6a40305c6c24b33f539d` 的七族运行／信用研究，以及 `4c70ce172c273b4acd582653c9253a76ae28609f` 的 RSI／启动组合研究。逐族实现事实见 [SEVEN_CELLS.md](SEVEN_CELLS.md)。本文件的架构方案是设计建议，不是已完成部署或新的训练结果。

## 1. 可实现的方向与尚未成立的结论

以 Cell 为基本单位是可行的工程方向。这里的 Cell 应是有持久身份、受约束状态转移、明确输入输出、成本记录和局部可塑性的计算单元，而不是给七个对话 Agent 换名字。已有的 owner、journal、checkpoint、typed role、信用与后继快照机制，已经给出了相当具体的实现基础。

但必须分别证明三个命题：

1. **系统可以持续改变。** 参数、读出、记忆写入规则、路由或拓扑能形成可恢复的后继版本。
2. **改变能带来任务净收益。** 在固定的信息与资源条件下，独立未来任务上的质量、成本和旧知识保持优于充分强的对照。
3. **改进过程本身在变好。** 继承的改进器能让相同父代在相同可见数据及预算下产生更好的后代，而且此效果可在新任务和后续代际重现。

第一个命题不是第二个的证明；第二个也不是第三个的证明。当前证据支持若干有界的第一类能力和专门任务上的学习结果，但没有建立一般的第三类结论，更没有建立对所有现存 Agent 的全面优势。

仓库自身已经提供了反例性信息：REG125 八代真实 C 得分 3250/4160，高于冻结路线的 3225，但低于直接采用的 3260 与 ExtraTrees 的 3265；外层继承／重置产生相同决策。REG129 是已固定行集的重分配诊断，不能重新包装成新的盲测。应保留这些结果，让它们决定下一轮设计，而不是增加运行时长来稀释它们。来源：[REG125_RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_RESULT.md)、[最新研究总览](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/README.md)。

### 1.1 对照对象必须包括已经会自我修改的系统

“现存 Agent”不能仅指固定 prompt 加工具的循环。ICLR 2026 的 [Darwin Gödel Machine](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf) 已研究让 coding agent 修改自身代码、用编码基准实测并保留多样化档案；因此，自动修改自身并做经验筛选本身不是 Hepta 独有的研究目标。Google DeepMind 的 [AlphaEvolve](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) 将 LLM 候选程序、自动评价与演化搜索组合起来；同样不能把“有候选—评价—选择循环”本身当作超越现有范式的证据。这些结果的任务范围也不能直接外推为一般 RSI。

Hepta 值得检验的组合是：细粒度持久状态、异质时间尺度、局部可塑性、可学习电路、同一所有权链上的实际执行和下一代消费，以及 HIA 数值成本。这是本审计提出的比较方向，不是已确认的独创性或优势声明。对照应包括固定 Agent、带显式记忆的 Agent、同预算代码／策略搜索，以及已有自改进方法；尽可能固定基础模型、可见输入、工具权限和训练／评价资源。必须同时记录质量、适应速度、遗忘、恢复和端到端成本，分别报告 Pareto 权衡，不能用某一个低层算子的加速宣布全面替代。

## 2. 干细胞应选什么

建议采用**一个生命周期接口、至少两种候选可学习内核，以及单独的精确记忆状态**。不要先宣布某个参数规模的 HCSN 是唯一最优干细胞，再把所有功能强行放进同一种动力学。

### 2.1 共同的细胞身份

共同接口应至少绑定以下对象：

- `cell_id / lineage / generation / family / role`：身份、谱系和职责。
- `kernel / parameters / state_schema / numeric_profile`：可重放的具体实现及数值语义。
- `scope / objective / input_ports / output_ports`：数据和目标的边界。
- `checkpoint / clock / operation_id / evidence_owner`：持久状态、时间、去重和可追溯结果。
- `compute / memory / communication / deadline`：完整成本预算。
- `plasticity_rule / evaluation_profile / next_snapshot`：可以怎样学习、如何评价、何时成为可用后继。

它与 robust 分支的泛型 `CellDefinitionV1<K>`、sealed `CellKernelV1` 和 role seal 方向一致。职责、内核类型、状态格式和外部效果权限必须是不同维度；不能用一个 role 字符串替代其他检查。当前运行应固定已采用的版本，分化及参数变化产生新的身份／快照，保留可恢复的旧版本。

### 2.2 两种可学习内核和一类精确状态

| 对象 | 用途 | 选择原则 |
|---|---|---|
| 共享表征／读出内核 | 编码、语义特征、价值／预测读出和可组合的任务头 | 在相同输入信息与总成本下，与线性／树模型、小型成熟序列模型比较；先证明表示有用，再扩参数量。 |
| 时间动力学内核 | 连续时间活动、延迟信用、短期状态和可控事件响应 | HCSN 是重要候选；Sparse、TemporalTrace、GRU／SSM 等是必要对照。比较长时域误差、可训练性、保留能力与实际成本。 |
| 精确记忆状态及受控适配器 | 事实、原始证据、地址、first/latest、HOLD／WRITE／RESET | HOLD 不随事件衰减；写入必须有依据，错误必须可纠正／撤回。可学习的是检索、压缩和写入策略，不是把所有持久事实变成易漂移权重。 |

MEM 内部还应分开“已经接受的事实”和“可被新证据更新的 belief”。最新 RSI 分支已用污染写入实验说明：精确保留错误数据仍然是错误。精确 HOLD 的数值正确性不能替代来源真实性或检索相关性。[已有记忆／活动组合分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/validation/MEMORY_ACTIVITY_COMPOSITION.md)。

### 2.3 分化多少类

保留当前 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 七个功能族**。它们适合组织当前工作，但“七”不是从神经科学推导出来的最优常数。实际接口已有 11 roles，robust 分支允许 17 个 family-role 组合：十个专属组合，加七族分别承载的 Communication。

不要把族数、Cell 实例数、内核种类、模型参数量混为一谈。一个族可以包含很多实例和多种内核；多个族也可以共享冻结的表征。新亚型应由可重复的功能差异决定：消融能否发现独立贡献、是否需要不同的持久状态／时间常数、是否减少干扰、净收益能否覆盖额外通信和维护成本。没有这种证据时，不增加新的顶层族。

## 3. 现有 framework 应保留和重构的部分

**建议定向重构执行与学习接口，继续使用现有所有权和生命周期架构。** V8 已有 40 个 canonical modules，明确 single owner、Agentd 薄组合、Codex App Server 会话／工具主干、next-snapshot learning，以及认知存储、评价、证据、操作与授权边界。这些是支持可恢复细胞系统的资产。[V8 开发计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/docs/DEVELOPMENT.md)。

需要重构的重点是：

1. **执行接口从固定 Sparse 过渡到有类型的内核／状态组合。** 本轮已整合25份 typed/mixed 核心源文件，随后加入 V2 数值核和 typed 历史查询；最新历史读取阶段363项测试及三个直接消费者编译通过。实际消费者安装及全部学习接口仍待接通。不能将接口绑定和恢复测试当成七种自然任务能力。
2. **装配入口与实际 provider 接通。** RSI 分支已有原子 bootstrap，但真实 invocation provider、独立 outcome 采集、学习 adapter 仍须来自实际部署。已有 Arc 身份／trust 校验应继续使用。
3. **建立普通请求的学习事务。** 从真实 Decision、执行结果、独立 Outcome、守恒 Credit，到冻结数据、候选、独立比较、采用或保持、下一次实际消费和冷恢复，逐段保留 owner 身份。
4. **将预测／记忆／控制的专用学习接口接到有类型后继。** 目前泛型执行不等于 `propose_cell_update` 已泛型化，更不等于所有 role-bound kernel 已有训练和采用路径。
5. **区分快速计算图和较慢的学习／资源控制图。** 高频数值核在同进程或批处理内交换有类型状态；跨 owner 的持久事实使用现有日志与确认机制。七个 Cell 不应每一步都各自触发一轮 LLM/MCP 调度。

```mermaid
flowchart TD
    I[真实输入与来源] --> F[冻结的 Cell 计算图]
    F --> A[动作提议与实际执行]
    A --> O[独立 Outcome]
    F --> L[原有 Ledger 与 Credit]
    O --> L
    L --> U[候选参数或拓扑]
    U --> E[独立未来评价]
    E --> D[采用或保持]
    D --> N[后继快照与冷恢复]
    N --> F
```

这里的“原有”很关键：不要另造一个 Nervous System 中心来绕过现有 CNS、ledger 或 operation owner，也不要让可学习组件自行改写评价规则或已有权限边界。

## 4. 理论上还缺什么

### 4.1 单核稳定与闭环稳定

当前输入条件化的 HCSN 共享基座特意去掉了同层 previous-boundary 对 rates 的反馈，才获得冻结 rates 下的三角仿射步和可组合 scan。把它放回任意反馈电路，会改变原来能证明的性质。[实际 HCSN 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/tools/hcsn/direct_stem_20261227/upstream/model.py)。

对第 i 个 Cell，若已经证明

\[
e_i(k+1)\le q_i e_i(k)+\sum_j g_{ij}e_j(k)+\epsilon_i,
\]

则需在共同合法比较域内分析逐项非负的误差增益上界矩阵 `G = diag(q_i) + (g_ij)`，并要求 `epsilon >= 0`。一个足够条件是存在正权重向量 `w` 和 `0 <= eta < 1`，使 `G w <= eta w`；这给出加权最大范数下齐次误差传播的收缩，以及非零扰动下的累计误差界。带符号连接权重或 Jacobian 中的正负抵消不能代替这一非负上界。各单元 `q_i < 1` 本身不足以推出该条件，异步旧消息还需要有界延迟及明确更新顺序。这里是条件性设计要求，尚未测得整个 Hepta 网络的这些常数。

本轮进一步从真实 TemporalTrace V1 整数更新中推导出量化停滞反例：tau=86,400,000,000微秒、dt=1微秒，初态0、后续drive=2^24，每步仍为0。有界性成立，严格收缩与唯一吸引子不成立。该误差不能从组合界中删除；应保留旧版本并引入经过单独验证的高精度状态。完整假设、归纳与误差递推见 [typed_integration/ARGUMENTS.md](typed_integration/ARGUMENTS.md)。

随后阶段 C 已实现并验证这个版本化改法。V2保留Q61完整状态，在相同初态、输入和时钟下，相对未量化隐式欧拉的内部误差至多0.629个Q24最小单位，投影误差后小于1.629个。Rust有361项实际通过，独立Colab整数与有理数检查也已回收；该界不包含闭环输入变化、连续ODE离散误差或局部信用估计偏差。多个量化固定点仍存在。见 [新数值合同与证明](temporal_v2/NUMERICS.md)、[实际验证](temporal_v2/VALIDATION.md)。

精确记忆方向可以有增益 1。已有研究已给出活动状态受有界记忆误差驱动时的条件性界：

\[
E_x(k)\le\eta^k E_x(0)+\frac{1-\eta^k}{1-\eta}(\beta M+\epsilon).
\]

其中 `E_m(k) <= M` 是必须独立成立的前提。活动状态决定写入时，还需证明写入边界、地址和接受结果的稳定性；不能将“起始记忆相同”误作“后续写入永远相同”。该推导已有上述研究文件，本轮不将其重新记作新证明。

### 4.2 全局 NDU 与局部信用

全局目标提供评价方向，但标量目标不是每个突触／参数的正确学习信号。采用 eligibility × teaching signal，至少要明确可见信息、延迟、行为与目标分布、支持域、局部导数、截断偏差以及总成本。向量 teaching signal 的有效性需要任务级消融和真实因果记录；随机或全一反馈不能被当成精确梯度。

权重编辑可以在有边界的局部位置提供快速候选，但应与梯度法、闭式读出和无编辑基线比较。能编辑权重、能通过数值验证、能改善独立未来任务是三个验收层。当前不能由 HCSN 的解析结构推导“BP 已可全面退役”。

#### 4.2.1 有限 NDU 参考与数值 Cell 如何接到同一决策合同

新增主线的有限非线性 NDU 求解器已经提供一个明确参考：固定一维周期状态、三个动作及有界时间网格；转移非负、实际噪声协方差可逆、隐式根唯一且 Z 通道满足单调门时，有限 Bellman 归纳覆盖全部非预见历史策略。固定源的 ROG 资格和本轮独立只读复核见 [NDU_MAIN_INCREMENT.md](validation/NDU_MAIN_INCREMENT.md)。其根预算不覆盖全部浮点舍入、连续离散化或学习近似误差；进入 Cell 图时应将这些误差项分别加入。

下面给出数值状态误差影响动作的一个条件性桥梁。对有限动作集合，设真实分数为 `Q(s,a)`，实现分数为 \(\widehat Q(\widehat s,a)\)。假设在明确的状态域内，每个动作的 Q 对状态具有共同的无穷范数 Lipschitz 常数 L，且实现近似满足统一误差 δ。若 \(\|\widehat s-s\|_\infty \le \epsilon\)，则三角不等式直接给出

\[
\max_a|\widehat Q(\widehat s,a)-Q(s,a)|\le E:=\delta+L\epsilon.
\]

令 `ahat` 为实现选中的最大分动作。若实现最大分与所有其他动作的分差 `gammahat>2E`，那么对任意 `a!=ahat`：

\[
Q(s,\widehat a)-Q(s,a)
\ge\widehat Q(\widehat s,\widehat a)-\widehat Q(\widehat s,a)-2E>0.
\]

所以这次动作与真实最大分动作一致。没有该分离条件时，仍有单步分数损失

\[
0\le\max_a Q(s,a)-Q(s,\widehat a)\le2E.
\]

这里 ε 可以在**同输入、同初态、同时间**的已证明范围内取 Temporal V2 的投影误差界；若 Q 使用物理 Q24 尺度，应把 `<1.629` 乘以 `2^-24`。输入先经其他编码或缩放时，还须加入相应误差／Lipschitz 因子。有限 NDU 的根项、读出近似项和机器数值项分别贡献 δ，不能把单一根残差当作整个 δ。

对动作又影响后续 drive 的反馈系统，可在共同外部创新、确定的同动作输入生成和相同初态假设下归纳：只要前面动作一致，下一步仍具有同输入 trace 条件；本步再由上述分差门证明动作一致。这个归纳只持续到第一个无法证明分离的时刻。它提供将数值界接入 CTRL 验收的方式，尚未给出当前任务的 L、统一 δ 或所有时刻的分差，因此没有据此关闭闭环误差或 RSI 缺口。

### 4.3 RSI 的可识别评价

最新 RSI 分支已提供 [improver_identifiability](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/improver_identifiability) 的四格协议及可运行消费者。应复用其完整范围和错误预算，不另造一套相冲突的评分器。

后续实际实验必须交叉比较两个父代 `M0/M1` 和两个改进器 `A0/A1`，在固定可见数据和预算下生成四个后代，并在冻结后的新任务评价。对每个父代直接比较 A1 与 A0 的净效果；再用差分比较其交互。只有两个对角观察无法识别改进器效应。

统计单位是独立的改进 episode／任务块，不是同一随机后代上的每一道相关题。对反复候选选择预先分配错误预算；不能把已用于挑选的评价集再当独立终测。评价不仅记录最终得分，还要记录学习效率、原能力保持、失败子组、完整执行成本、采用与下一代实际消费。

现有失败还包含可直接指导改法的结构性结论。[REG125_TIE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_TIE.md) 已证明：三路二元投票的每个外层权重都严格小于半数时，严格过半合成等于多数票；其八个训练末候选没有越过该区域，外层又不反馈内层更新，因此继承／重置外层面对任意相同 B/C 标签均得到相同采用历史和动作。仅延长这个外层的重复计算不提供可识别改进器效应。

[REG128_BOUND](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG128_BOUND.md) 进一步在固定三种内层速度、候选集合、原 B 选择门和第零代下枚举等价决策表，报告即使外层事后知道未来标签，总分上界也只有3257，低于固定强对照3265。该界限定于这些已固定任务和策略族；不能外推为所有 HCSN 或 RSI 的不可能性。它足以说明下一轮应改变内层信息／候选决策面并审查 B 的选择误差，不能把增加外层权重精度当作通往当前主判断的路径。这两项是已有推导，本轮补审其限制与研发含义，没有将其登记为新证明或新独立样本。

对同一固定分支的后续 GROW 复核已补充这一结论：开发程序确实改变过拟合和动作；预冻结跨站检验中 H 路线仍保持空程序，四次后继检查均未改变动作，联合收益门未过。RESERVE 的33/45是已揭示数据上的开发配置数，并放宽了原站间预算约束。应继续推进能改变决策的学习程序，同时保留独立未来数据、强固定基线和完整等预算。详见 [后续开发、预冻结和揭示后实验的区分](validation/RESEARCH_BRANCH_UPDATE.md)。

## 5. 新研究如何改变研发选择

以下是已核验的原始论文。生物结果约束的是工程假说，不直接证明某个软件架构优越。

| 原始研究 | 对 Hepta 的具体启发 | 下一项可证伪检查 |
|---|---|---|
| Francioni 等，Nature 2026，*Vectorized instructive signals in cortical dendrites*，在线 2026-02-25。[论文](https://www.nature.com/articles/s41586-026-10190-7) | 任务中不同细胞的树突信号反映各自因果作用，扰动影响学习。LEARN 应显式分离前向活动和向量 teaching signal。 | 固定 eligibility，比较正确路由、打乱路由、标量广播、零反馈；以未见任务净效用判断。 |
| Majumder 等，Nature Communications 2026，*Complementary roles of cell-type-specific plasticity…*，2026-07-06。[论文](https://www.nature.com/articles/s41467-026-74869-1) | 特定运动定时任务中不同皮层细胞类型的可塑性承担互补作用。支持异质的学习规则和时间尺度。 | 对七族分别冻结可塑性与冻结执行；分开“学习受损”和“已有行为无法执行”。 |
| Yaeger 等，Nature 2026，*Dendritic plateau potentials drive rapid plasticity and learning in the neocortex*，2026-12-23。[论文](https://www.nature.com/articles/s41586-026-11327-4) | 树突平台电位与快速感觉表示变化相关，并有学习干预证据。适合提出事件触发、受控大步更新假说。 | 比较稀疏触发更新与持续小步更新；测旧任务遗忘、写入污染和触发后的保持，不能仅测单步速度。 |
| MICrONS Consortium，Nature 2025，*Functional connectomics spanning multiple areas of mouse visual cortex*。[论文](https://www.nature.com/articles/s41586-025-08790-w)；*Functional connectomics reveals general wiring rule…*。[论文](https://www.nature.com/articles/s41586-025-08840-3) | 结构与功能联合测量比图形相似性更有意义。 | 同成本删除、打乱、替换 Cell 连接，判断 learned circuit 是否有可重复的因果贡献。 |
| Starace 等，ICML 2025，*PaperBench*。[论文](https://proceedings.mlr.press/v267/starace25a.html) | 科研能力需要可运行代码和实际实验的分解评价。 | 对证明、实现、复现、改进分别评分；工作日志长度和运行小时数不进入能力分数。 |

这组文献不能推出七个功能族是生物最优分类，也不能推出单个全局奖励可自动完成深层信用。最新论文的具体任务、物种和干预范围必须保留。

## 6. 基于 HIA 的下一阶段开发计划

初始 live HIA discovery 声明可用的 x86-64 direct backend 和有界执行能力，同时编译器 owner 仍为 hosted Python，whole-worker self-hosted 与 whole-native-delivery qualification 为 false。随后本轮完成完整 V2 limb Core 的实际 admission、shared ELF 构建和 encoding check，详见 [hia/EXECUTION.md](temporal_v2/hia/EXECUTION.md)。Core 自反等价与同实现编码重派生均不提供 Rust/oracle 到实际机器的独立语义证明。当前 borrowed-byte entry 未取得 lowering_refinement，正常 evaluate 按 required claim 被拒，512向量准备数不能写成执行通过数。

下一项具体 HIA 工程是为这一确切程序补齐独立验证支持：双 borrowed range 与实际 wrapper、102轮有界循环及421操作、u64进借位／checked算术／wrap编码的机器语义，最后绑定 Core／object／ELF／ABI 生成可被原流程消费的精化结果。源码级算术复核已经完成，见 [HIA_TEMPORAL_REVIEW.md](validation/HIA_TEMPORAL_REVIEW.md)；该复核和有限数据准备都不替代现有 gate。接口支持完成后才继续同一冻结 workload 和完整 Cell 接入。

建议先把 HIA 用在测得成本高、语义明确的数值核及稳定 ABI 上。迁移期间，已有 Rust owner／journal 继续负责持久一致性，HIA 输出进入同一候选和评价链。保留的是模块职责、持久协议和恢复语义，并不要求实现语言永远保留 Rust；后续 HIA owner 必须在同一持久数据与故障模型下完成等价迁移，再替换对应实现。完成数值内核不等于完成训练、部署或 RSI。

| 阶段 | 直接实现对象 | 验收出口 |
|---|---|---|
| H0：共同 ABI | role/kernel/state-schema、输入布局、时钟、定点或浮点 profile、数值状态与错误返回 | 版本不兼容必须拒绝；源映射、跨调用恢复和同输入参考结果可追溯。 |
| H1：PERC／PRED | 有界投影、归一化、已有仿射更新与 scan、校准读出 | 缺失模态、序列切分、近退化参数、长时域误差、CPU／GPU／native 一致性；独立未来标签。 |
| H2：MEM | 精确 HOLD／WRITE／RESET、检索和读取适配器 | 不衰减、错误地址拒绝、撤回／修正、owner 重开与写入污染任务；区分字节保真和语义正确。 |
| H3：CTRL | 有限合法候选的 NDU／continuation 估值和成本聚合 | 合法动作集合、单位、顺序、真实执行成本正确；对照最强固定策略及成熟 Agent。 |
| H4：LEARN | eligibility、向量反馈、Gram/RHS、有限参数更新、局部编辑和回滚 | 真实来源的 action/outcome/credit；训练与评价隔离；写入后继版本，当前运行保持一致。 |
| H5：VERIFY／ACT | 结构和数值核对、类型化动作帧及结果读回 | 独立评价保留在 owner；执行和重复恢复必须经真实效果路径，数值核不能自授权限。 |
| H6：完整闭环 | 七族真实任务图、候选采用、后继消费、跨进程恢复 | 冻结同一可复现构建；成功、保持、拒绝、超时和崩溃均有记录；仍按原 16 路／4 秒测完整成本。 |

计算资源按实际任务选择：模型和科学批实验优先 HeptaRuntime 的 Colab/Kaggle 原生路由；带已有 Rust 缓存的目标 crate 回归使用已核验的 ROG 工具链。云端申请、排队、上传、执行、回收均进入成本记录，不能用纯核耗时代替端到端成本。

### 6.1 审计期间主线新增的数值采用合同

主线随后推进到 `26b5b860643ba82f8ce475b364257d4a92e355b2`，新增／更新45个研究与证据文件；`codex-rs`、scripts、docs、工作流和 justfile 对象均不变。本轮已补读 NDU 方法文稿的完整改动。其 [METHOD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/ndu_portfolio_audit_20261228/METHOD_ZH.md) 给出一个可以直接用于 HIA 迁移验收的条件性出口：固定同一有限时域、状态语义、合法动作集、目标和风险参数，若每步真实与近似 action 算子的统一误差为 `epsilon_t`，终端误差为 `epsilon_T`，则使用同一近似 action table 选最大者时，真实策略价值损失至多

\[
2\left(\epsilon_T+\sum_{t=0}^{H-1}\epsilon_t\right).
\]

这要求误差覆盖声明状态、全部合法动作和实际递推的 continuation；几个 F64 样本残差不能代替统一上界。若估值第一名的下界严格高于其他动作的上界，还可保证动作排序保持。该推导属于新主线已有工作，本轮补审并纳入开发出口，没有把它记作本轮新定理或机器验证结果。

同一文稿还明确区分“随机选一个动作”和“同时组合兼容收益”：固定 kernel 下，categorical 混合的 entropic 值不超过最佳纯动作，不会自动获得 Merton 式分散收益。CTRL 的连续资源控制必须对应真实的联合动力学、预算和输出义务；不能仅把动作概率叫作 portfolio 就获得金融模型的性质。

### 6.2 随后新增的可观测 readout 逆解

主线 `1301606207b80cc445290ab14850603a9cb3af2a` 又增加了四份 `tools/parameter_field` 研究 API／测试文件；本轮补读了 [接口与推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1301606207b80cc445290ab14850603a9cb3af2a/tools/parameter_field/README.md) 和实际 solver。该接口在隐藏特征已知、完整归一化有限 log-probabilities 已知时，用保留奇异空间上的最小改变量求解 readout，并保留先验中不可观测的分量和 common-row gauge。默认拒绝超容差残差，显式选项才接受带残差的投影最小二乘。

这适合 PRED／LEARN 的受限 readout 编辑候选：先固定 encoder、坐标系、数据来源、rank cutoff 和观测误差，再进入原有 next-snapshot 评价。它不识别未知 backbone，也不从输出 token 唯一恢复整个参数场；其文稿保留了 R17 的独立质量失败。该并发提交自带的十项测试与256行兼容性记录属于其原执行，本轮没有重跑或将其记为本轮训练结果。这里新增的是具体可复用 API，不是“已全面替代 BP”的证据。

### 6.3 可合并 readout 摘要的准确用途

主线 [mergeable readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b075c7ea4dfb2443656cb98576c0a12e247e7a59/tools/parameter_field/MERGEABLE_READOUT.md) 将固定特征、完整词表中心化 score 的二次目标表示为 `(R,G,e)`，对任意候选保留 `||R(CW)^T-G||_F^2+e`；正交残差 e 对完整损失不可省略。共同特征／词表／模型坐标且原始观测不重复时，分片可归约合并，无须中央重访全部观测；充分性仅针对该固定二次目标，不要求 IID。

实际稠密传输量包含 `8(kd+kV+1)` 字节及原始行 ID；d=128、V=50,304、满秩时约49.25 MiB，不能只写成 O(d²)，也不能由矩阵形式推定网络速度优势。任意重叠 gossip、重复合并、坐标标签真实性均不由这个摘要自动解决。

新 `recover` 返回带残差的受限最小二乘候选，不自动继承前一接口默认的一致性拒绝门。接入时必须固定特征及输出单位，独立校验拟合与质量；总平方损失摘要不能替代逐任务尾部风险、R17 mean/CVaR、未观测输入或未知 backbone 学习。原提交的测试属于其自身记录，本轮只审阅源码与前提，没有重算或登记为新训练。

**下一项科学里程碑应是：在同一生产式 owner 链上，得到改进器改变实际决策且优于强对照的独立未来结果。** 在此之前，七族类型化、状态恢复、数值核和更长训练分别是必要进展，不应合并写成“所有 RSI blocker 已闭合”。
