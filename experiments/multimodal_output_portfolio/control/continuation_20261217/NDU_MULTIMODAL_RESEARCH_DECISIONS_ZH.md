# NDU 多模态 output portfolio：研究判断与实现决策

本页连接本轮仓库审计、条件推导和实际实验，给出一个可执行的设计判断。来源状态截至 2026-12-17 22:50 纽约；后续原件恢复和数值收紧以 CURRENT_STATUS 的新条目为准。本页不是新增实验报告。

## 1. 判断

encoder 将输入变为受控 forward 的初始条件，再用递归 NDU 配置多个生成过程的动作、计算量、停止和最终输出，是可定义、可实现的方向。它适合形成训练目标、critic、生成器和推理控制器共同工作的架构。现有证据支持其数学可行性、局部接口和有限参考计算；还不足以推出真实四模态质量优势或共享神经参数的全局最优。

“Merton 型”最有用的部分是预算约束、随机动态、反馈决策和联合风险。全局任务质量通常没有金融资产的线性可加收益，因此只在已明确的局部二次子问题中使用 Merton 解析结构。通用部分应从递归控制问题本身导出。

固定主仓 main 8e49e8b6d8ce994d898e19e336b2aa9c6884374c 的全树/模块覆盖见 [workspace audit](workspace_module_inventory_8e49/)。已清点 12,592 路径、239 Cargo 文件及 190 workspace 成员；55 件完整源码/文档与明确局部范围的语义审阅不等于全树逐行证明。真实学习链、Hepta Cell 和原生执行部件已经存在，剩余工作集中在共同控制语义及端到端接线。

## 2. 精确定义对象

令输入 x 包含文字、声音、图像、视频及任务要求。编码上下文 c=Eθ(x)，初始生成状态 X0=Iθ(c,ξ)，其中 ξ 是记录分布和身份的生成噪声。把条件上下文保留为后续状态的一部分，避免只有一个初始向量却在后续失去任务条件。

控制状态至少包括：

- 每种输出模态的当前 latent、生成时钟与完成状态；
- 剩余计算预算、已发生费用、必要模态约束及可行动作 mask；
- 条件上下文、共享信息与有身份的已付费缓存；
- 如果仅 latent 不足以决定未来联合 law，则补充历史/信念状态。

状态充分性应针对收益、后继状态和终端完成的联合条件 law，而非只保证重构 MSE 小。非线性效用还可能依赖过去费用与未来风险的相关性；普通后验并非总是充分。条件与反例见 [encoder 信息状态证明](ENCODER_INFORMATION_STATE_NDU_ZH.md)及[交叉审阅](CROSS_MODEL_THEORY_REVIEW_ZH.md)的固定来源。

动作 a 可包含模态调用、各分支更新步数、精度、候选保留/丢弃、停止/完成及计算分配。动作组合必须真正可执行：同一时刻的 branch portfolio 不意味着可免费看到每个候选完成后的质量。

用 Pθ(ds',dr|s,a) 表示真实联合转移和即时收益/费用。终端 G 必须评价实际输出和跨模态一致性。若 STOP 之后还有 decoder、随机采样或费用，就将完成过程纳入 terminal kernel；不可把未生成的必需模态视为已完成。

## 3. 一般 NDU 的控制形式

一般连续形式为：

\[
Y_t=G(S_T)+\int_t^T g(u,S_u,Y_u,Z_u,a_u)\,du
      -\int_t^T Z_u^\top dW_u,
\qquad \sup_a Y_0.
\]

这里 Z 是 BSDE 的噪声积分系数，不能混同 encoder latent、梯度或正 partition。g 的单调性、增长条件、可积性与控制可行性决定方程是否良定。仅写出这条方程并不解决这些条件，也不自动获得求解效率。

若受控状态为扩散且值函数足够光滑，相应 HJB 为：

\[
\partial_t V+\sup_{a\in A(s)}
\left\{b_\theta(s,a)^\top\nabla V+
\tfrac12\operatorname{tr}(\sigma_\theta\sigma_\theta^\top D^2V)+
g(t,s,V,\sigma_\theta^\top\nabla V,a)\right\}=0.
\]

真实生成器还可以有离散 token、调用、reset 和跳变；此时用其实际转移核或混合生成元。没有必要为了类比金融模型而把所有模态伪装成同一连续扩散。

固定 η>0 的 exponential certainty equivalent 是一个可处理的子类。有限时域、无额外不一致折扣时，设正 partition U：

\[
U_H(s)=e^{-\eta G(s)},\qquad
U_k(s)=\inf_{a\in A(s)}
\mathbb E[e^{-\eta r_k}U_{k+1}(S_{k+1})\mid s,a],
\qquad V_k=-\eta^{-1}\log U_k.
\]

这仍是对真实联合 law 的备份。把 E[r] 和 P(S') 分别存储，一般不能恢复 E[e^{-ηr}U(S')]。本轮 [JointAtom 参考接口与实际结果](joint_observation_reference/results/mac_20261217_v1/)用精确经验联合原子展示了同边际、不同配对引起排序反转，并保留旧风险中性摘要兼容性。

一般 driver 依赖 y/z 时，必须使用相应递归算子。不能直接把 exponential 子类的备份当作全部 NDU。项目原理论与该子类的对应、符号和范围见 [跨文档审阅](CROSS_MODEL_THEORY_REVIEW_ZH.md)及其来源索引。

## 4. Merton 型子问题的正确位置

如果某一步已经得到合法的条件增益 μ、协方差 Σ 及风险参数 γ，可形成局部目标：

\[
\max_{w\in\Delta,\ c^\top w\le b}
\left\{\mu^\top w-\frac\gamma2 w^\top\Sigma w\right\}.
\]

若 Σ 正定、仅有 sum(w)=1 且内点，解满足：

\[
w=\frac1\gamma\Sigma^{-1}(\mu-\lambda\mathbf1),\qquad
\lambda=\frac{\mathbf1^\top\Sigma^{-1}\mu-\gamma}
{\mathbf1^\top\Sigma^{-1}\mathbf1}.
\]

有非负、预算或模态覆盖约束时应解相应 KKT/active set。直接把无约束解逐项截断再归一化，一般不满足这些条件。若 Σ 奇异或条件增益不是二次近似可覆盖的范围，须使用不同求解器及误差合同。

这个 μ 必须已经包含有效 continuation，Σ 必须来自同一控制语义下的联合变化。即时得分、不同状态的 critic 或离线生成后的真值不能免费代替它们。该局部二次优化也不证明共享神经参数的全局最优。

已实现的 HIA 有界赔率选择器属于另一个明确冻结的有限动作子问题，173-op 原生/VM 已有真实算术验证。其严格赔率近似界和 oracle 不自动覆盖真实 critic、模型核或 F64 sampler 的误差；各层误差必须一次性、按正确单位接到总控制界中。

## 5. 训练分工

最小可研究架构应明确四组身份：

1. encoder/generator/decoder 参数 θ，决定真实输入表示、动态与终端输出；
2. critic 参数 ψ，拟合固定评价目标的 continuation；
3. controller 参数 φ，依据同一状态选择可行动作；
4. 外部评价 profile，定义质量、成本和跨模态一致性，不能由候选免费改写。

若 scorer 被允许无代价增加常数 c，entropic 报告值会增加 c，即使输出完全不变。因此评价准则必须固定，或有独立监督、校准和明确的可比较定义。合法的 preference 控制可以进入带成本的预定义 driver family，但不同目标的数值不能当作原目标改进。

先训练/接通固定生成器下的 controller 和 critic，再研究联合更新，是一种便于定位问题的实现顺序。联合训练也可直接定义，但验证必须覆盖模型变化，不能只沿旧模型的 Q 优化策略。

一般递归 NDU 的反向计算含 driver 对 y/z 的导数及递归伴随。本轮两阶段精确参考验证的是固定、无 z 依赖 driver 的 g_y 链式因子；未验证非零 g_z 伴随或连续 BSDE 求解。原相同学习率下遗漏 g_y 的 proposal 反而增益更大，这一观察保留；相同原概率 L2 位移的严格比较及一个共享参数反例说明，原学习率比较不能检验梯度公式是否正确。见 [实际等位移结果](../global_ndu_20261216/recursive_two_stage/matched_step/results/mac_20261217_v1/)。

对同时更新 encoder、generator 和 policy 的候选，关键残差是新算子作用于旧值：T1 V0−V0。必须加上新 law、terminal、初始分布及可达域的变化。[联合模型/策略改进定理](JOINT_MODEL_POLICY_IMPROVEMENT_ZH.md)给出单调有限时域的条件展开；它没有消除新 law 的测量与误差估计要求。

## 6. 推理循环与实验闭环

可执行推理循环是：编码并记录初值/噪声/预算；根据同一当前状态构造 legal actions；计算带身份的 continuation 或区间；解 portfolio；实际执行选中动作并扣真实费用；更新状态/信念；直到终端完成或预算规定的强制完成。回退策略必须在相同生成模型与费用下有效；生成器已经更新时，仅回退旧 policy 不等于回退旧系统。

已有 Natural36 不是这个在线闭环。它是固定 8 图的同图像特征重构，36 个预设计划，既没有 NDU learner，也没有像素或四模态输出。1/7/25 步各自完成 [0,1] 网格，共享初噪声而不共享中间状态。若作为整条宏动作，必须收取整条轨迹费用；若要 STOP/CONTINUE，需要同一中间状态、同一后继推进语义及可部署的 continuation。

本轮真实结果在 matched 条件下显示：一步标准化 MSE 约7.5，明显较差；7→25 的 NFE 从14到50，raw cosine 平均收益极小，第三噪声还下降；25步 MSE 两 posterior 均低于标准化零基线，但八图检索不能代替独立语义质量。原负比较和所有 seed 保留。[接线静审](../real_backbone/muni_natural_features/NATURAL36_WIRING_SEMANTICS_AUDIT_ZH.md)未找到足以解释这些现象的具体归一化/后验/CFG 接错。

下一项应复用已存在的 FieldSession/rollout，将它接到准入的自然请求、当前状态特征和完整费用合同。其 FINISH 用当前已付费 field 构造到 u=1 的 Euler 大步并反标准化输出；它不执行剩余所有细网格步，也不在接口内调用外部 scorer，后续媒体解码/评分须按真实终端合同另接并计费。以独立、固定评价比较静态预算、随机合法分配、风险中性及递归 NDU，并分开报告模态质量、一致性、成本和失败率。训练/评价划分、共同初噪声耦合与完整负结果必须在执行前固定。现有8图诊断不足以承担泛化比较。

同图像重构还保留已可访问的 identity-copy 基线；在非负额外费用和同一单调重构目标下，不能承诺生成控制器优于直接复制。已有 FieldSession 的最小请求适配、因果特征与费用缺口，以及尚未形成可执行闭包的 caption→image-feature 准入，见[当前措辞和接口核查](../real_backbone/muni_natural_features/NATURAL36_WORDING_AND_CONTROLLER_GAP_ZH.md)。

## 7. HIA 的作用与真实边界

HIA 适合实现有清晰离散语义的动作 mask、预算账本、portfolio 求解、联合原子备份、资源/状态版本绑定以及可重复的 host ABI。本轮有理选择器的真实 830 native + 830 VM 调用已经通过；新的2304条TT action-value consumer仍在原CI队列，不能借用旧830条的结果。

将高维 encoder/flow/decoder 真正迁入 HIA，还需要张量布局、浮点与混合精度、并行 reduction、attention、自动微分/伴随、GPU/NPU 后端、checkpoint 与算子误差合同。当前小整数控制核的原生正确性不代表这些神经张量能力已完成。

可行的增量路径是在已经固定的边界上先让 HIA 接管控制与账本，再逐步迁入有明确行为和性能证据的神经算子；最终是否全 HIA 由实际覆盖决定，不能把 Python 驱动或外部 PyTorch 执行重新命名为 HIA 原生。HIA 能帮助实现与验证控制语义，不能补出不存在的数据、critic 误差界或全局神经优化定理。

## 8. 未闭合项的验收条件

| 项目 | 已有证据 | 还缺的决定性证据 |
|---|---|---|
| 共同控制状态 | encoder/历史充分性的条件证明 | 真实可达域充分性或可用近似误差界 |
| 非线性备份 | 经验 JointAtom 与9个backup/11拒绝实际通过 | 总体联合 law、可信目标与外层 driver 接线 |
| controller 训练 | 有限递归梯度/等位移严格参考 | 同模型实际 critic 与共享权重端到端收益 |
| 85参数候选 | 联合子树改善区间显著收紧 | 原冻结候选严格正号；当前区间仍跨0 |
| 实际数值 | 有理HIA控制核与原生执行 | 浮点生成/采样误差到控制目标的总界 |
| 自然输入 | 固定图像特征链36组已执行；已有 FieldSession/FINISH 源码 | 自然请求与因果特征接线、独立质量评价及四模态输出 |
| 工程闭环 | 账本、回执、回滚与局部实现 | 生产消费者、完整重启/版本/费用一致性 |
| 原件完整性 | JointAtom全件、Natural小件及原JSON | Natural剩余数组、原Colab19件、TT新原生原件 |

不能用一个完成百分比把这些不同性质的任务合并。理论可行、接口可执行、有限算法正确、真实学习收益和生产完成是不同结论；每一项应由其对应证据关闭。
