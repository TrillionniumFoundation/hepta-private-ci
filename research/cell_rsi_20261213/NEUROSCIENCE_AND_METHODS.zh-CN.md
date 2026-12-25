# Hepta 七类细胞：研究映射与决策感知学习方案

研究截止：2026-12-13（用户时区）。本文为并行审计的研究笔记，不宣称下述候选方法已由 Hepta 实现或复现。

## 1. 仓库事实边界与结论

根审计已确认 `research/seven-cell-owner-closure-20261209-36b8` 的 `962e8614` 上，七条 lineage 是 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN**。`scripts/hepta_cells/population.py` 的干细胞兼容关系为：

| 干细胞 | 允许的 lineage | 参数模式 |
|---|---|---|
| `shared_semantic` | PERC、MEM、VERIFY | `shared_head`；frozen 或 heads |
| `stateful_temporal` | PRED、CTRL、ACT | GRU/diag_ssm；frozen 或 kernel_and_heads |
| deterministic | 所有 lineage | retrieval/rule_verifier/numerical/tool_wrapper |

人口范围 7–128；`max_plastic_cells` 默认 2、硬上限 3。另有独立的 11 个 `CellRoleV1` 语义角色，不能与七条 lineage 当成同一分类。以上事实来自根审计的源码检查；本笔记未独立运行该分支。

**直接推论：七条 lineage 不等于七种已经训练成功的神经模型。** 在上述兼容表内，LEARN 尚无 semantic/temporal 神经干细胞入口；它可以先是确定性的有界学习协调器，但不能因此宣称已经形成会改进自身学习算法的元学习器。

**总体可行性判断：** cell 可以成为有状态、可组合、可塑的计算单元，值得继续研究。细胞命名、七类 enum、局部算子正确性不能证明 RSI，也不能证明优于全部现有 agent。研究目标应分解为电路能力、持续学习、结构适应、改进机制自身的提升。

七类是当前工程划分，不是生物常数。全鼠脑图谱报告 34 classes、338 subclasses、1,201 supertypes、5,322 clusters；文中的七个分析 neighbourhoods 明确不属于该细胞类型层次。[S1]

## 2. 最新研究对七条 lineage 的映射

以下映射是设计推论，不把论文中的神经元类型直接等同于软件角色。

| Lineage | 应有的计算契约 | 研究启发与证据边界 | 可落地的首阶段 HIA 实现 | 必须测量的功能 |
|---|---|---|---|---|
| **PERC** | 将带来源和时序的输入变成可供电路使用的特征、置信度及缺失掩码 | 2026 树突与 attention 研究支持考察 cell 内部结构和可扩展计算的折中；作者是模型设计类比，不是证明真实树突实现 attention。[S2] | 冻结编码器适配器＋HIA 特征归一化、投影头、掩码和置信校准；先移植固定形状头，再扩展内部区室算子 | 模态/分布变化下的任务充分性、校准、延迟；控制特征与参数预算 |
| **MEM** | 有来源、版本、时间跨度的存储、检索和巩固；区分运行态记忆与参数记忆 | 持续学习中可塑性丧失与遗忘不同；低效单元重置、正则和表示秩维持提供可比较基线，不能从增加记忆单元推导长期学习成功。[S3,S4] | 确定性环形缓冲、索引检索、快慢状态槽和回放采样；冻结语义底座上的有界 adapter | 新任务学习速度、旧任务保持、污染/陈旧信息替换；与同预算回放及正则比较 |
| **PRED** | 条件转移、实际结果与不确定性预测；明确哪些 action 有观测支持 | 2026 电鱼连接组＋记录＋模型显示 ON/OFF、交叉连接及多阶段快慢可塑性可协同预测；不是 call/put 重新命名的充分依据。[S5] | 优先 diag_ssm 的状态更新、输出头和 reset 语义；将 chosen-only outcome critic 与 actor 分离 | 校准、分布外误差、决策加权误差和实际效用；比较单/双通道、交叉/非交叉、单/双时间尺度 |
| **CTRL** | 在可执行动作集合上，依据任务净效用、支持范围和预算选择策略 | 神经调制可改变同一细胞的功能表型；局部稳定不保证全局功能。[S6,S7] | HIA masked action logits、概率归一化、可重放采样、预算状态；采用本文第 4 节的有支持策略优化 | 实际收益与机会损失、资源成本、动作概率校准、覆盖范围；不能只用 PRED MSE |
| **VERIFY** | 检查约束、证据一致性和实际任务结果；与被优化预测器保持独立评价语义 | 2026 homeostasis 模型显示，局部活动指标只有在能区分好坏可达电路配置时才可能维护全局功能。[S7] | 先确定性规则/数值 verifier，后增加显式标记不确定性的语义 verifier；验证结果不可由候选自行改写 | 误受理/误拒绝率、漏检的电路失效、对独立结果的预测能力 |
| **ACT** | 把动作契约交给具有权限的执行适配器，并返回真实结果、成本与副作用回执 | NCA 的局部异步推理给出可用局部计算实例，但未证明通用工具代理能力；通信局部性还带来传播步数成本。[S8] | 确定性工具边界、请求序号、超时/重试语义、状态回执；学习只消费实际执行记录 | 端到端成功率、实际延迟、重试成本和重复副作用；学习器不得把想象结果当回执 |
| **LEARN** | 根据有观测支持的信用和目标提出参数/结构更新；保留谱系与回滚 | 2026 局部信用分配有至少两条可比较路线：树突 target propagation 与 E/I 误差编码；它们尚未证明能普遍替代 BP。[S9,S10] | 有界确定性优化器先行：选中结果更新 critic、策略效用更新 actor、干细胞状态迁移；最多同时更新的 cell 数量作为实验变量 | 更新产生的净效用、样本/计算效率、长期可塑性；改进器与冻结改进器的等预算对照 |

**分类建议：** 保持七条 lineage 的角色兼容性，将生理式特征作为正交 trait：快/慢时间尺度、兴奋/抑制作用、是否局部可塑、调制敏感性、内部区室、输入输出端口。2026 PNAS 记录发现受体激活重排功能聚类，支持区分稳定身份与可变计算表型。[S6] 数量 7、128 或可塑上限 3 均应被当作当前工程预算，不应包装成生物或理论最优值。

## 3. HIA 分阶段实现与验收

1. **执行与状态契约。** 固定端口类型、形状、时间、缺失掩码；区分参数、快慢状态、资格迹、调制变量；实现完整 snapshot 和可重放事件顺序。用真实输入输出证明 HIA 路径执行了状态更新；仅校验元数据不够。
2. **可比较的微电路。** PERC→MEM/PRED→CTRL→ACT，VERIFY 从实际回执计算目标，LEARN 消费带 propensity 的观测。先移植低维 head、diag_ssm 和确定性规则；不假定 HIA 已具备任意张量/训练后端。
3. **学习机制对照。** 固定容量与计算预算，比较 BP/adjoint、资格迹＋调制、树突局部规则、E/I 局部误差；任务质量相同时比较 wall time、显存和通信。双通道、快慢可塑性和交叉连线分别消融。
4. **人口与结构可塑性。** 比较同质 cell、固定七类、七类＋traits、允许合并/分化的同预算体系。结构更新对比随机重连和功能相似重连；MICrONS 的功能相似连接规则只是有用先验，不能代替任务信用。[S11]
5. **递归改进。** 先证明真实任务收益，再证明改进器生成有效修改的效率提升；与相同候选次数、计算预算、任务流的冻结改进器比较。DGM 和 PAST-Bench 提供自修改与跨 session 归因的参考，但不是无限 RSI 的证明。[S12,S13]

## 4. chosen-only 在线信用：为何 MSE 下降却决策退化

根审计报告：先前 selected-only 更新降低预测 MSE，但 DEV choice errors 从 2/12 变成 4/12；ordinary same-mask SVD 也出现该问题。这是待解释的观察，不应因拟合指标改善而宣布闭合。

### 4.1 缺少的是决策可识别性及目标一致性

只最小化

\[
L_Q(\theta)=\sum_i[Q_\theta(x_i,a_i)-u_i]^2
\]

仅约束被选择动作的拟合，不约束未选择动作的值或相对排序。共享头、低秩更新和可塑 kernel 都可能同时改变多个动作的差值。相同 mask 不会消除这个目标错配。

反例：原估计为 \(Q(A)=0.6,Q(B)=0.4\)，日志只执行 A，观察 \(u(A)=0.2\)。更新成 \(Q(A)=0.2,Q(B)=0.4\) 将被选动作平方误差从 0.16 降到 0，随后策略转选 B。存在两个与全部日志完全一致的世界：B 的真实期望为 0.1 或 0.9。切换在前者有害、后者有益。**日志本身无法区分二者。** 这里两个世界是不可识别性证明，不是给训练器补造的 B 标签。

因此，确定性日志、未覆盖动作、未知选择机制三者不能靠更漂亮的低秩更新变成可靠的反事实监督。缺失的 action coverage 必须通过真实观测或明确且可检验的结构假设补足。

### 4.2 净效用是学习信号，预测 MSE 是辅助指标

每次实际执行记录

\[
d_i=(x_i,\mathcal A_i,a_i,p_i,u_i,\text{episode},\text{policy/version},\text{intervention ids}),
\]

其中 \(p_i=b_i(a_i\mid x_i,H_{i-1})\) 是**执行前**的真实行为概率，而不是事后给 argmax 补一个 softmax。任务净效用预先定义为

\[
u_i=s_i-\lambda_t\,t_i-\lambda_c\,c_i-\lambda_f\,f_i,
\]

包括真实完成质量、实际时间/计算成本与失败代价。探索和候选验证的成本也应入账。尺度和系数在实验前固定；需要统计界时预先有界化到 [0,1]，同时保留原始效用指标，不能靠事后剪裁掩盖损失。

**机制变化：** PRED 学习结果与不确定性；CTRL 直接优化净效用策略；LEARN 根据选中动作的真实残差与已知 propensity 分配信用。二者不再通过“拟合更好所以 argmax 一定更好”间接捆绑。

### 4.3 决策感知候选目标：保守的策略改进，而非仅改 critic

先从训练折得到 critic \(q^{-i}(x,a)\)，在独立折上学习/评估策略。对候选 \(\pi\)，定义 doubly robust 得分

\[
\psi_i(\pi)=\sum_{a\in\mathcal A_i}\pi(a\mid x_i)q^{-i}(x_i,a)
+\frac{\pi(a_i\mid x_i)}{p_i}\,[u_i-q^{-i}(x_i,a_i)].
\]

只有 \(u_i\) 是结果标签；未选择动作上的 \(q\) 明确是模型预测，不是虚构回执。已知正确行为概率、充分支持、合适的条件独立与分布假设下，重要性残差校正消除 critic 的期望偏差。[S14,S15] 校验所需的基本恒等式是

\[
E_{a\sim b}[\psi(\pi)\mid x]
=\sum_a\pi(a\mid x)q(x,a)+\sum_a\pi(a\mid x)(\mu(x,a)-q(x,a))
=\sum_a\pi(a\mid x)\mu(x,a).
\]

在不确定/样本不足的动作上保持基线概率或限制变化，采用与 SPIBB 同类的支持约束思想，但不能直接挪用其有限 MDP 定理证明此系统。[S16]

令 \(d_i(\pi)=\psi_i(\pi)-\psi_i(\pi_0)\)，拟议训练目标为

\[
\max_{\pi\in\Pi_{\rm support}}
\overline d(\pi)-\beta\sqrt{\widehat{\mathrm{Var}}(d)/n}
-\lambda\,E_x\mathrm{KL}(\pi\Vert\pi_0)
-\gamma C_{\rm update}.
\]

这是一个**待实验的 Hepta 候选目标**：针对策略效用、估计方差、策略移动幅度及更新成本共同优化；不是引用论文已经证明适用于 Hepta 的结果。critic 应先冻结或 cross-fit，再优化 actor；允许 actor 反向修改评价用 critic 会重新产生自证偏差。

固定 critic 时，其数据项的梯度可直接写成

\[
\nabla_\phi\overline\psi
=\frac1n\sum_i\left[\sum_a\nabla_\phi\pi_\phi(a\mid x_i)q^{-i}(x_i,a)
+\frac{\nabla_\phi\pi_\phi(a_i\mid x_i)}{p_i}(u_i-q^{-i}(x_i,a_i))\right].
\]

这给 CTRL/LEARN 一个具体可实现的 update，而不只是增加通过/拒绝门槛。若先用低维线性/softmax 头，实现可以从小矩阵和标量累积开始；HIA 的实际语法和数值原语需按已有后端落实。

**没有 propensity 的现有数据：** 不猜测概率，不声称 DR 估值有效。只能用于 chosen-action critic 校准、拟合诊断和受限更新；如果根本没有替代动作支持，保守策略集合可能只剩基线。这是信息限制，不是实现失败。

### 4.4 通过实际探索补信息，并专注决策边界

在经批准的仿真或低风险任务集上，用

\[
b_t=(1-\epsilon)\pi_0+\epsilon e_t
\]

收集真实 chosen-only outcome。\(e_t\) 可以把预算集中于有较大效用不确定性、且接近切换边界的可执行动作，同时保留足够支持和精确概率记录。未被执行的动作仍不产生标签。改变探索分布后，必须按新的真实 \(p_t\) 校正。

边界定向探索是比平均覆盖更有针对性的候选机制：资源用于减少“哪一个动作更好”的不确定性，而不是只减少所有已选样本的平均平方误差。必须比较均匀探索、无探索、定向探索在相同探索次数和总成本下的净收益；不能先假定它更高效。

### 4.5 暂无新观测时，抑制低秩更新对无支持排序的扰动

为了避免 chosen-only 更新无意改变缺少证据的动作比较，可在旧 replay 上使用决策差值约束：

\[
|\Delta Q(x,a)-\Delta Q(x,b)|\leq\kappa\,|Q_0(x,a)-Q_0(x,b)|,\quad 0\leq\kappa<1.
\]

对非零旧 margin，这可保持被保护比较的符号。固定特征的线性 head 中约束是精确线性约束；若更新 recurrent kernel，Jacobian 线性化不构成全局保证，必须对实际候选输出再算 margin。旧 margin 为零时应保持 tie 或单独处理。

可作为候选生成器求解

\[
\min_\Delta L_Q(\theta_0+\Delta)+\lambda\|\Delta\|^2
\quad\text{subject to unsupported-margin constraints}.
\]

这不是把旧模型预测当成真标签，而是明确的行为保守约束；它能减少有害跨动作扰动，也会保留一些旧错误，**不能证明能力提高**。有了真实替代动作证据，才允许相应比较越过旧边界。它与直接策略效用更新是两个可分别消融的机制。

### 4.6 选择与证据强度

冻结候选后，用未参与候选生成的观测比较实际/估计净效用；跨任务和 seed 做配对报告。若有 M 个事先冻结候选、独立有界样本且 \(|d_i|\le B\)，Hoeffding 与 union bound 给出的简单同时下界为

\[
\mathrm{LCB}_j=\overline d_j-B\sqrt{2\log(M/\delta)/n}.
\]

这是在所列假设下的推导，不适用于随意反复查看同一 DEV 后继续搜候选。12 个案例通常不足以排除小幅收益或退化；2/12→4/12 是需要解释的退化观察，不是统计显著性的自动结论。重要性权重很大时界会很宽；截断权重可降方差但引入偏差，需显式报告，不能默认为无偏。

**多步任务限制：** 上述是 contextual-bandit/固定决策上下文形式。若 CTRL 改变未来状态分布，需以整段 trajectory 做 off-policy 评价或顺序实验，不能将单步 DR 分数直接当成长期 NDU 保证。同一回合有多个 cell 更新时还要记录干预谱系，避免把共同结果任意分摊给某个 cell。

## 5. 可直接交给实现者的实验最小集

1. **记录契约测试：** 执行前记录动作集合和真实 propensity，执行后只出现一个 chosen outcome；缺 p/零支持明确返回不可估计。
2. **不可识别性反例：** 两个世界共享所有已观测日志、替代动作真实值不同；实现必须给出相同离线数据结论，不能偷读隐藏值。
3. **目标错配实验：** 固定 head/kernel、相同 mask 和预算，比 selected MSE、无支持 margin 约束、direct IPS/DR actor、二者结合；总 net utility 为主终点。
4. **机制消融：** 无 exploration/均匀 exploration/边界定向 exploration；每种只消费真实 chosen reward，比较样本效率和总成本。
5. **严格外部诊断：** 仿真 evaluator 可保有全动作真值用于最终 regret/choice-error 统计，但学习与候选选择接口不得访问它；真实任务中无全动作标签时不报告虚构 regret。

## 来源

- **[S1]** Yao et al. *A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain*. Nature, 2023-12-13. <https://www.nature.com/articles/s41586-023-06812-z>
- **[S2]** Yao et al. *Dendritic computation bridges neuroscience and foundation models*. Nature Communications, 2026-10-15; version of record 2026-11-13. <https://www.nature.com/articles/s41467-026-77929-8>
- **[S3]** Dohare et al. *Loss of plasticity in deep continual learning*. Nature, 2024-08-21. <https://www.nature.com/articles/s41586-024-07711-7>
- **[S4]** Prakash et al. *Spectral Collapse Drives Loss of Plasticity in Deep Continual Learning*. ICML/PMLR 306, 2026. <https://proceedings.mlr.press/v306/prakash26b.html>
- **[S5]** Perks et al. *Connectome analysis of a cerebellum-like circuit for sensory prediction*. Nature, 2026-09-02. <https://www.nature.com/articles/s41586-026-10690-6>；全文 <https://pmc.ncbi.nlm.nih.gov/articles/PMC13784113/>
- **[S6]** Joshi et al. *Neuromodulatory control of cortical function: Cell-type-specific regulation of neuronal information transfer*. PNAS, online 2026-10-19; issue 2026-10-27. DOI 10.1073/pnas.2609893123. <https://pubmed.ncbi.nlm.nih.gov/42896062/>
- **[S7]** Stolting & Beer. *When can neuronal activity-dependent homeostatic plasticity maintain circuit-level properties?* J Comput Neurosci, 2026-05-13. <https://pmc.ncbi.nlm.nih.gov/articles/PMC13233920/>
- **[S8]** Etcheverry et al. *Reasoning with Neural Cellular Automata*. arXiv preprint, 2026-09-28. <https://arxiv.org/abs/2609.36126>；作者复现代码 <https://github.com/paradigms-of-intelligence/reasoning-nca>
- **[S9]** Galloni et al. *Cellular and subcellular specialization enables biology-constrained deep learning*. Cell Reports, 2026-04-28. DOI 10.1016/j.celrep.2026.117159. <https://pmc.ncbi.nlm.nih.gov/articles/PMC13109822/>
- **[S10]** Rossbroich & Zenke. *Encoding local error signals by breaking the balance of excitation and inhibition*. Nature Communications, accepted early article published 2026-12-08. <https://www.nature.com/articles/s41467-026-79423-7>
- **[S11]** *Functional connectomics reveals general wiring rule in mouse visual cortex*. Nature, 2025-04-09. <https://www.nature.com/articles/s41586-025-08840-3>
- **[S12]** Zhang et al. *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*. arXiv, initial 2025-05-29, latest v3 2026-03-12. <https://arxiv.org/abs/2505.22954>
- **[S13]** Xue et al. *PAST-Bench: Benchmarking the Foundations of Recursive Self-Improvement in Personal Agents*. arXiv preprint, 2026-08-04. <https://arxiv.org/abs/2608.04003>；作者代码 <https://github.com/Gen-Verse/PAST-Bench>
- **[S14]** Swaminathan & Joachims. *Counterfactual Risk Minimization: Learning from Logged Bandit Feedback*. ICML/PMLR 37, 2015. <https://proceedings.mlr.press/v37/swaminathan15.html>
- **[S15]** Dudík, Langford & Li. *Doubly Robust Policy Evaluation and Learning*. ICML, 2011. <https://arxiv.org/abs/1103.4601>
- **[S16]** Laroche, Trichelair & Tachet des Combes. *Safe Policy Improvement with Baseline Bootstrapping*. ICML/PMLR 97, 2019. <https://proceedings.mlr.press/v97/laroche19a.html>
