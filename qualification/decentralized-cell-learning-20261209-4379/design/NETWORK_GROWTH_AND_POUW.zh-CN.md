# 多用户学习网络的增长条件与有用工作边界

日期：2026-12-09（America/New_York）。这是本轮的设计与推导文件；以下尚未接入的机制明确作为设计，不作为已部署能力。主线基准为 Hepta `7b19b2269f57776d464d0f5364dd601a2765ba2b`、Chain `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`；相关 Chain 统计候选为 `97fac0fd3fc37bc971be6341bfebd8cd4b070847`。

## 1. 可以建设的对象

目标是一个从获授权的外部 agent 交互中持续学习、由可组合 Cell 承载能力、按独立净效用采用更新的模型系统。外部 agent 提供观测或教师信号；学生模型的状态、更新和推理必须由自己的已版本化参数与运行时承载。只有在断开教师调用后仍能完成新的任务，才能将这部分能力归给学习后的系统。

入口应记录可观察的请求、回答、工具参数和结果、环境状态引用、用户采纳或纠正、任务结果及资源消耗。每个 episode 绑定用户/组织作用域、教师与版本、环境与工具版本、实际编码器/动作语义、授权用途、时间和有向因果关联。并发工具调用通过 request_id、parent_id、tool_call_id 和 completion 关联；不能仅靠墙上时钟排序。截断流、缺失工具结果和未定运行状态保留 unknown。

外部服务没有提供的隐藏状态、推理、动作概率和反事实奖励保持缺失。不能用学生事后计算的概率冒充教师 propensity。仅有输入输出即可做某些行为克隆或任务蒸馏；要做有保证的离策略估计，还需要支持集、正确行为概率或其他明确的可识别性假设。

主线 `h7_trajectory_store.rs` 的资格入口拒绝 Feedback、非零 reward 和 propensity/support。应建立面向学习的 episode 合同和实际消费者，保持已有生命周期证据的含义。不能通过放松旧资格入口的拒绝条件，就宣称端到端学习已经打通。

更近的 `fix/learning-feedback-and-eval-contract-26fe`，固定到 `3ffe1e370c2759322f6598b1221e11e7521f4c8e`，已有真实终态反馈投影、候选/基线实际字节绑定的 evaluator seam、累计 family risk 和防相同 fence 重放。这些是有用的进展。该分支的全树调用检索中，新 API 仍只见定义、导出和测试；反馈回调要求纯重放，artifact evaluator 的测试是 synthetic OPE fixture。实际模型 provider、在线 daemon 消费和全局风险 owner 仍需接线，不能把主线限制泛化成全项目没有这些组件，也不能把组件测试泛化成真实多用户学习已经完成。

主线本身也有真实但范围有限的 daemon 训练路径：`with_shared_terminal_runtime` 配置启用 owner 后，`shared_terminal_runtime.rs` 接受 Freeze/Train/TrainBound/Publish/Load/Predict，进入 `shared_terminal_cell.rs` 或 `shared_terminal_bound_training.rs`，再调用 `hepta-bellman-operator/src/owner_terminal.rs` 的冻结和拟合函数。它使用 LedgerWriter 认证的 Decision/Terminal Outcome 及 Memory Replay 来源，并在训练、装载、使用时重验。当前是同一 run snapshot/objective/actionset 下的 constant-state terminal-value tabular profile，至多 4096 条来源记录、128 个动作，配置默认关闭。这是已有的有限训练闭环，不能说主线只有轨迹记录；它与一般第三方 agent 到多种神经 Cell 的连续学习之间仍有具体的语义与接线距离。

## 2. 被动轨迹的可识别性边界

考虑两个动作 a0、a1。所有教师日志都选择 a0，回报为 0。环境 A 的 a1 回报为 +1；环境 B 的 a1 回报为 −1。两者生成完全相同的已观测日志。

若学生选择 a1 的概率为 p，它在 A 的单步 regret 为 1−p，在 B 的 regret 为 p。因此任何仅依赖这些日志的方法，在至少一个环境中的 regret 不小于 1/2。增加同分布复制日志不能改变这一结论。

这说明强能力增长需要新增信息：学生诱导状态上的教师标注、受控探索、具有动作覆盖的离线材料、可验证的环境结果，或者明确的任务结构。它不排除在这些条件成立时超越一个固定教师。其工程意义是把“更多用户”转换成“更多有效覆盖”，而不是仅统计进程或轨迹条数。

## 3. 更多 Cell 的实际收益来自哪里

设当前可用专家集合为 S，每个专家在任务 x 上的净效用为 v_i(x)，其中已扣除其直接执行成本。增添专家时，既有专家的功能及其直接成本保持不变；共享 encoder 或批处理改变成本的情况应重新评价完整候选。假设可以保留原基线 b，且这些最大值可积。理想、知道所有真实效用的选择器值为

\[
V^*(S)=\mathbb E_x[\max\{v_b(x),\max_{i\in S}v_i(x)\}].
\]

增加一个专家 j 的理想增益恰好是

\[
V^*(S\cup\{j\})-V^*(S)
=\mathbb E_x[(v_j(x)-\max\{v_b(x),\max_{i\in S}v_i(x)\})_+].
\]

这个等式不赋予真实路由器 oracle 信息。若真实路由器有 regret R(S)，共享协调开销为 C(S)，则系统值是 V(S)=V*(S)−R(S)−C(S)。新增 Cell 有净收益的充要比较为其 oracle 增益大于路由 regret 增量和协调成本增量。更大的候选池可能增加负担；精确重复的专家不会增加上述 oracle 值。

该式仅分析选择一个现有专家的特例。组合电路可以产生超出专家选择上界的功能，必须把完整组合视为新候选进行评价。例如两个单独无预测力的输入可通过 XOR 组合产生有用功能。单 Cell 的一步边际门因此不能替代组合提案与联合消融。

对于 L²(P) 中的冻结闭线性功能子空间 S，设 Y,z∈L²(P)，旧预测已经是平方风险投影 P_S Y，r=Y−P_S Y，新增特征的正交残差 z_perp=z−P_S z。当分母非零时，最优增加该单方向的总体风险下降为

\[
\Delta R=\frac{\mathbb E[r z_\perp]^2}{\mathbb E[z_\perp^2]}.
\]

它需要新的可解释残差方向。参数数量和进程数量均不能替代这个条件。有限样本拟合的该值仍需要独立评价，不能作为总体收益的自证。

## 4. 固定表示下可以真正无 BP 的分布式更新

设每个节点使用同一实际特征函数、坐标顺序、目标列语义和模型版本。节点 s 持有 X_s、Y_s、样本数 n_s，并积累

\[
A_s=X_s^\top X_s,\quad B_s=X_s^\top Y_s,\quad N=\sum_s n_s.
\]

全局按样本平均的 ridge 目标为

\[
J(W)=\frac1N\sum_s\|X_sW-Y_s\|_F^2+\lambda\|W\|_F^2,
\qquad
W^*=(\sum_s A_s+N\lambda I)^{-1}\sum_s B_s.
\]

以上明确要求 N>0、λ>0。这是可合并充分统计量，不需要对固定 features 进行 BP。合法分批和到达顺序不改变数学目标。重复批次必须原子拒绝再次累加 (A_s,B_s,n_s)，不能只去重 N；新 encoder 或目标列顺序必须进入新统计 epoch。平均客户端局部最优 W_s 一般不是该全局解。非 IID 不改变对所声明池化经验目标的精确求解，但不保证该目标代表目标用户分布。λ=0 需要另外处理伪逆与可识别子空间，不套用本节逆矩阵和除以 λ 的公式。Fed3R 的正式工作已经展示这一方向，因此不把该公式宣称为新算法发明。

若令 H=ΣA_s/N+λI，Q=ΣB_s/N，候选残差 E=H W_hat−Q，则

\[
J(W_{\rm hat})-J(W^*)=\operatorname{tr}(E^\top H^{-1}E)
\le\|E\|_F^2/\lambda.
\]

这个上界只验证对应经验目标的求解精度，不认证节点数据真实、统计量可由所声明用户产生，也不证明测试任务泛化。A_s 半正定并不足以阻止任意污染 B_s；来源、样本权重和去重须绑定共同的数据与目标合同。统计量本身也可能泄漏信息；单样本 XᵀY、XᵀX 并不天然匿名。

## 5. 从参数更新到有用工作需要独立的五个环节

1. **数据与执行来源。** 验证用户授权、模型/程序/输入身份、实际执行和可回收输出。哈希只绑定字节，不能单独说明数据真实或计算正确。
2. **任务效用。** 在事前定义、与候选选择隔离的任务 cluster 上比较完整 parent 与 successor。损失、成本和保留门一起计入；缺失数据返回未判定。
3. **贡献归因。** 单独评价联合 successor，保留去除 Cell/边/更新的消融。不同更新对同一个 parent 的收益不能直接相加；完全重复的功能不能因参数化变化重复领奖。
4. **唯一采用与奖励。** 绑定 parent 的 compare-and-swap、唯一贡献标识、原风险预算和全局不可回滚的结算顺序。多个本地 SQLite 文件不自动建立这一顺序。
5. **开放网络共识。** 将共识权重建立在明确攻击模型、诚实进展、攻击者信用尾界、最终性和长期组合证明上。模型评价服务费、改善奖金和共识 credit 分别满足各自合同。

Chain 当前候选已分别处理本地统计、执行 custody 和 service-work 结算边界。联合共识配置的 13 项开放义务仍为 HOLD_NO_GO。它们不能由本轮输入解析修复、编译成功或一次效用检验 crossing 自动关闭。

## 6. 条件性统计采用的可证明范围

设冻结候选 j 的实际 cluster 净增益为 Z_t，可得保守下界 L_t≤Z_t。使用事前固定的边界和 margin m 将它变换为 X_t∈[−1,1]。在无效候选的条件零假设 E[X_t|F_{t−1}]≤0 下，对只依赖过去的下注 λ_t∈[0,1]，

\[
M_t=\prod_{s=1}^t(1+\lambda_sX_s)
\]

是非负超鞅。因此 P(sup_t M_t≥1/α_j)≤α_j。固定非负权重、总和为 1 的账户混合仍满足同一结论，事后取最大账户则不能无条件保留它。

若每个候选使用被全局唯一分配的 α_j，且 Σ_j α_j≤β，则并合界给出跨候选发生任何该类误采用的概率不大于 β。这里的条件期望、候选冻结、未泄漏评价、唯一预算及适用分布都是真实前提。新的 owner 名称、账本副本、数据重标或旧面板重用不会自动满足它们。

在 iid 有效 cluster 的特定模型中可以分析功效；在有限最大 cluster 数下，小正效应仍可能无法判定。重复测量同一用户或同一任务不能被无条件计为独立样本。部署后的任务分布和成本漂移需要新的评价 epoch，而不是永久沿用一次通过。

### 6.1 可以严格表述的网络增长保证

在同一个任务分布 P 与效用定义下，设每个候选比较的对象都是完整联合 Circuit，直接执行、共享编码、通信、路由和维护成本均已进入 U。候选、父版本与统计边界在评价前冻结；每个检验在给定完整全局过去历史后仍有效，不能只条件于各 owner 的局部历史；α_j 在观察该候选的评价数据前分配，且全局几乎处处满足 Σ_j α_j≤β。对随机可预测 α_j，误采用事件的并合概率不超过 E[Σ_j α_j]≤β。只有检验越界的候选才允许采用，采用以同一个全局不可回滚 owner 对 parent 做原子 compare-and-swap。

则以至少 1−β 的概率，全部被采用候选都不属于其所检验的无效集合。特别地，若零假设就是该完整候选相对其父版本的真实期望净效用不增，且实际采用 parent 精确等于上一个已采用版本，则所有采用步骤都具有正净增益，整个版本序列的真实净效用单调增加。证明是对每项条件有效检验作全概率积分，再用总 α 的并合界；在没有任何误采用的事件上，沿唯一 parent 链逐步相加。

这是一条可建设的强目标：把“更多用户自然越来越强”变成“更多候选机会、保留旧功能的结构扩展、完整 Circuit 的独立净增益检验、唯一风险与采用历史”共同提供的条件性增长。它不保证任何新增 Cell 会通过，也不保证增长速率或无界能力；有界效用的单调序列，其被采用增益总和仍有上界。重复基线、clone 或仅参数重排不能提供正的真实功能收益。

这项推论不修复泄漏的面板、重复相关 cluster、伪造成本、有限保护集之外的退化或分布漂移。若实际只检验某些任务族，结论只覆盖这些任务族；若 parent CAS、全局预算或条件抽样任一环节缺失，不能给生产系统套用上述概率结论。多项独立保留门的风险也须计入共同预算。对于变化的任务分布，应评价当前 parent 和候选在同一个新 epoch 下的净效用，不把上一 epoch 的排序当作新分布下的保证。

## 7. 高效 Circuit 的实现划分

高频的张量和状态交互应尽量在同一设备或低延迟组织内部完成；跨主机以较粗的技能、子目标、统计量和候选更新为单位交换。对每条跨主机边，至少计入延迟、字节量/带宽、编解码、排队与重试，不能只统计神经算子的 FLOPs。

令 K 为 Cell 数、每个 Cell 的出度上限为 d，稀疏结构的边数至多 Kd。它有机会避免全连接 K² 的通信规模，但不自行证明任务质量；新增的路由限制也可能丢失有用组合。按相同输入特征、动作 schema hash、目标版本和状态 epoch 提交消息，仍需真实的语义对齐验证，字符串 hash 相同不是不同教师隐空间对齐的证明。

建议将快速的数据平面（批量特征、状态、事件和技能调用）、较慢的学习平面（读出/adapter/路由/结构候选）、治理平面（独立评价、采用、风险和结算）分开。采用版本与学习计划不进入每 token 的共识关键路径。

HIA 可以表达带类型和 effect 边界的算子、受限的编辑程序、路由增益检查及确定数值 lowering。它的价值需通过实际 native 对应、工作负载正确性和完整开销体现。语言的可编译性不会生成教师未提供的信息，也不替代模型学习和效用评价。

## 8. 验收应直接对应最终目标

第一层验收是在真实获授权使用过程中产生完整可用 episode，并在自己的模型路径中完成一次冻结候选、验证和回滚。第二层是多用户或任务族隔离的测试上，多个 Cell 的联合 successor 超过同信息、同资源的集中小模型、单 Cell、固定路由和检索基线。第三层才是长周期的知识保留、组织扩展和教师断开后的自主能力。

结构消融必须包含精确重复 Cell、打乱用户/教师身份、破坏语义映射、固定拓扑、直接合并数据、普通部分共享模型，以及实际付费通信和独立评价开销。所有出现过的失败保留，已观察测试数据转成开发资料；下一轮确认需要新的冻结评价单位。

当这几层有真实收益后，再让 global owner 和结算委员会接入 learning receipts。共识资格继续按其 13 项独立义务核验。现阶段能给出的结论是：系统有可行的工程和学习路线，若干子问题有严格求解或稳定性条件；无条件的用户数增长、通用 BP 替代和开放网络 PoUW 安全尚无完整证据。

## 主要来源

- [Hepta 当前主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7b19b2269f57776d464d0f5364dd601a2765ba2b)
- [Hepta trajectory 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-memory/src/h7_trajectory_store.rs)
- [Chain V2 mixture 合同](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/CLUSTERED_NET_USEFULNESS_V2.md)
- [Chain 联合共识义务](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/config/pon/joint-consensus-qualification-v1.json)
- [Fed3R，ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)
- [Skill-MoE，ICML 2026](https://proceedings.mlr.press/v306/chen26fy.html)
- [PADD，ICML 2026](https://proceedings.mlr.press/v306/peng26l.html)
- [Switch Transformers，JMLR 2022](https://www.jmlr.org/beta/papers/v23/21-0998.html)
- [Agent Lightning v1.0 官方工程说明](https://www.microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses/)
