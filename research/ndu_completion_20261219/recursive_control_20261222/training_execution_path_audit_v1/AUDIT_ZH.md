# Encoder、生成状态、全局 NDU 与训练执行链路审计

## 结论与固定范围

把文字、声音、图片、视频编码成生成过程的初始状态，再对生成资源、细化动作、停止时机和输出组合求动态最优控制，在思想和数学结构上可行。已经验证的代码与证明支持继续实现这条路线。完整训练系统需要把真实生成动力学、条件联合分布、实际资源费用和参数更新接到同一个目标。

本次补充审计固定 main 为 a09f6a410113eea200c5d4651d1c61d8dc7e0fea。此前全仓树清点得到 18,322 个叶节点；这个数字表示结构覆盖，不表示每个文件已经逐行完成语义审查。本文件完整审查八个与训练、权重编辑、连续神经元和实际执行直接相关的源文件，字节与 Git blob 见 SOURCE_PINS.json。共享 Encoder、F32 接入及原 owner 的审查和执行证据沿用已提交结果。

下述主仓能力来自固定源码；新研究实现来自各自固定提交，不倒算成 main 已经具有的能力。

## 1. 应当优化的状态与对象

令原始多模态输入为 x，Encoder/投影器给出 X_0=E_phi(x,mask,alignment)。X 是后续生成的状态，P 是 NDU 的偏好状态，二者含义不同。视频时间索引、音频与图像对齐、缺失模态掩码及已产生的输出，必须进入状态或可恢复的历史摘要。只有摘要对后续条件分布充分时，才能采用低维 Markov 控制形式。

可用状态写成 S=(X,H,P,B,C,theta)：H 包含 first-passage/reset、等待年龄或其他必要历史，B 是剩余资源，C 是累计费用，theta 是当前冻结的模型版本。推理回合中的动作 a 可以是某模态的细化、跨模态联合更新、输出或停止；连续配置 w 是更细的资源分配变量。训练外层提出 theta 的候选更新，并在验证与版本切换边界采用它。

假设连续部分满足 dS=b^a dt+sigma^a dW，递归效用满足 dU=-f(S,U,Z,a)dt+Z dW，终端评估为 R(S_T)-C_T。在适当的可积性、比较原理、控制可测性和状态充分性条件下，局部 HJB 为：

\[
\partial_t V+\sup_{a\in A(S)}
\left\{b^a\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma^a\sigma^{a\top}\nabla^2V)+
f(S,V,\sigma^{a\top}\nabla V,a)\right\}=0.
\]

真实 Emit/Refine 菜单含离散停止、跳变、实际执行与 ACK，应采用混合控制或相应动态规划/QVI。一次模型调用的真实返回和费用不能由 HJB 预测值代替。

Merton 的思想是将组合权重作为动态控制，联合处理状态变化与未来效用。输出生成需要重新定义收益、风险、可行动作和资源约束；经典金融资产的可交易性、自融资、线性财富动力学及 CRRA 结构，不能仅靠名称沿用。理论背景见 [Merton 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf) 和 [Duffie–Epstein 1992](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。

已提交的连续四输出基准在明确的凹进展假设 q_i'=w_i-w_i²/2 下，证明均匀分配对所有随机适应控制严格最优，并给出准确 HJB 恒等式和损失表达式。内部最优解来自已声明的凹进展结构。若生成元对组合权重仅线性，最优解通常落在极点；NDU 非线性本身不能保证四种模态同时分配资源。[证明与复核提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bdecec85f0e13ba66972f9d8c164121b3dd70aaf)

## 2. 主仓实际训练与执行能力

| 代码路径 | 已实现的具体内容 | 接到全局 NDU 仍需完成的部分 |
| --- | --- | --- |
| [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/weight_edit.rs) | 冻结特征上的仿射编辑；两次重正交化行 QR；检查表示后参数改变量、约束残差与 L2 范围；上限为 256 维、16 输出、512 行 | 真实目标和保持约束；原生数值格式转换；重新测量完整状态、风险与 NDU |
| [head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/head_learning_contract.rs) | 最大 64 维 Q24、16 动作、65,536 行的整数 Gram/RHS；保留样本身份；同语义或显式动作排列下精确合并 | 合法目标估计与求解器；全局先验只加一次；接入真实参数版本采用 |
| [cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell_update.rs) | learner 不可变提案接口；绑定 owner、版本、数据、掩码和 credit；检查返回参数 ID、代数和申报预算 | 具体学习器、真实执行预算、完整 NDU 评估及通过后采用 |
| [temporal_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs) | 时间因果检查、反馈与动作/模型对齐、eligibility 与调制组合、分组裁剪、全局 L1 投影；区分原始转录与可见前缀 | 输入的 eligibility 和调制信号须对应全局目标的梯度或可验证改进方向 |
| [real_time_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs) | 区分奖励/状态/更新/eligibility 时钟；检查 boot/domain/scope；实际延迟衰减；冻结可见反馈 | 模型 Jacobian、NDU adjoint、参数地址连接；真实设备费用与时钟校准 |
| [task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/task_head_native.rs) | 固定权重、零局部状态的非线性 task Head；f32 输入输出、f64 累加；gate、GELU、低秩残差；文本/图像组合布局与两模态 presence 要求 | 输出为建议性任务类别；持续生成控制、四模态 decoder 和 NDU 学习器另需实现 |
| [hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 166 参数、8 cell；40 active 格点、8 age 槽、独立 escape 台账；显式 Euler 分布推进、FIFO 等待、新边界坐标下 reset；5 特征到 10 logits | 实际多模态 Encoder/生成状态接入；条件输出分布及 NDU；固定小模型尚不是自然四模态基础模型 |
| [cell_inference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell_inference.rs) | 持久 admission 后调用；失败/未知结果保留 pending；真实时钟/排队检查；恢复须同一请求与原始输入，只读查回而不重复执行 | 把 HIA 数值组件放入正式控制接口，将完整费用和模型版本接到同一采用边界 |

这些模块分别解决数值编辑、统计聚合、信用路由和实际调用。它们有实质代码和边界检查，但尚需接成同一个全局 NDU 优化器。

本次没有将未来反馈误报为缺陷：底层 temporal_credit 拒绝未来动作；real_time_credit 对未来反馈先检查时钟域，再排除不可见内容。代码也区分原始取证转录与可见因果摘要。

## 3. 维度与数值格式的接入工作

已验证的研究路径使用 384 维任务特征和 800 维策略输入，不能直接传入上限 256 维的 weight_edit，也不能直接作为上限 64 维的 HeadStatistics 输入。这个结论针对直接调用；其他 Head 可有不同宽度和布局。

可以固定任务相关的低秩更新子空间，记录原始特征到编辑坐标的映射、秩条件、误差和保持约束，再将更新展开回实际权重。另一条路线是在明确内存、稳定性和时间预算下扩展求解器，用真实维度的独立参考验证。

仅提高常量上限不能解决残差和秩退化。f64 候选也不能自动成为 Q24 round-to-nearest-even 原生参数；必须在最终量化值上验证保持约束、动作间隔、裁剪、实际输出和 NDU。

目标改进决定是否需要这些更新。若当前有限注册策略类已有严格最优结果，单纯改变同一状态的动作分数不能获得超过该类最优值的真实效用。

## 4. 训练须连接真实目标的敏感度

对固定完整终端费用与条件联合分布的有限生成图，服务节点可写成：

\[
U_n=F(E_n,m_n),\quad m_n=\sum_jp_{nj}U_j,\quad
F(E,m)=\frac{4Em}{4+(1-E)m}.
\]

令 D=4+(1-E)m，则：

\[
F_m=\frac{16E}{D^2}>0,\qquad F_E=\frac{4m(4+m)}{D^2}.
\]

方向导数必须同时包含后继值、条件概率、偏好/系数、持续时间和终端费用：

\[
dU_n=F_m\sum_j(p_{nj}dU_j+U_j\,dp_{nj})
+F_E\,4E_n(d_n\,da_n+a_n\,dd_n).
\]

终端处 dU=dR-dC。Encoder 改变初始状态时还需 dX_0/dphi；生成模型改变转移规律时需条件分布导数。固定动作菜单、可见信息、费用语义和参数版本，是解释此链式法则的前提。离散动作切换处需适当策略梯度、受控搜索、分段分析，或平滑模型及其偏差控制。Z 不是参数梯度。

[全局 adjoint 推导与原图验证](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/50dc27430ca7c4cbd7743cf72c4abe6d20295ebe) 已提交到下方固定研究目录。这些公式明确需要优化的因果路径，真实模型 Jacobian 与合法分布学习仍须接入。

先前未约束的分数代理更新降低拟合损失，却改变 47/240 个动作，实际图出现 2/64 错误，真实 NDU 从约 -0.1675081 变成约 -0.2307801。后来带动作保持约束的更新降低代理损失、保持全部 240 个动作，真实 NDU 维持原值。拟合改善不能记为完整目标增益。原始失败和成功对照均保留在研究目录。

## 5. 已接通的路径与下一层责任

F32 输入经过 stem、共享 Encoder 的真实返回值形成四个带来源的 latent block，接入原 owner 的 joint choice、实际 refinement 与输出 ACK。[PR 8828](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8828) 最终源为 80c6fd8e5464e23587d62ad3c16ba2122ab88f7f，保留原固定 eta joint objective。本文件形成时，新增 Riccati/common-clock 类型正在独立执行正常 Rust 资格检查。

费用位置必须正确。若 U_T=R-C_T，通常 F(E,R-C) 不等于 F(E,R)-C。改用 W=U+C 时，driver 和 Z 也须同步变换。只在服务节点减一次即时费用会改变目标，甚至反转动作排序。[推导与反例](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2cc0db4e650907475b23849f915427a81cec93fa)

| 待接通环节 | 完成证据 |
| --- | --- |
| 跨选择/ACK 费用与时钟 | owner 或明确封装保存 committed 与 pending 台账；失败不前移；后续 table 不能重置已支付费用或时钟 |
| 图上数值误差 | 传播局部流、终端和分布误差，保留共享后继条件概率，给出根值区间 |
| 选择与计算停止 | 最优下界严格超过其他上界才确认；重叠返回未决，并按可证明收益决定细化 |
| 四模态真实输出 | 固定真实 checkpoint、投影器、decoder；真实联合结果、跨模态一致性和缺失模态评估 |
| 参数采用 | 候选冻结、原生量化、实际输出和 NDU 验证、版本切换及失败恢复贯通 |
| 资源收益 | 同输入/参数/语义测量；拆分算术融合、后端、编码、封装、调度及完整过程费用 |
| 外推评估 | 未参与方案选择的未来任务/数据；完整目标与不确定性；保留训练与评估边界 |

## 6. HIA 的实际作用

HIA 可作为明确数值与执行合同的原生后端。已完成的 owner 路径使用同一 ELF 和更新的固定参数，实际执行 112 次原生策略调用，逐个核对四个分数与动作，保留 128 次实际 task Head 调用。896 是被替代的 critic Head 逻辑计数，新版本没有实际执行这 896 次。

原图 400 个节点、6,800 个操作字段与完整 NDU 保持一致，支持这次替换保持已注册语义。[实际执行与独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9145ac06a5d2cb8097b44e11287b8a99463279cd)

速度与完整费用收益由同语义 Reader/Python 融合/HIA 对照和后续端到端测量回答。HIA 的作用是实现和执行方法，不会自动补出缺失的生成规律、目标或统计外推证据。

## 7. 证据入口

以下目录位于 research/ndu-completion-control-20261219-ec2b：

- research/ndu_completion_20261219/recursive_control_20261222/f32_encoder_joint_main_a09_v1/
- research/ndu_completion_20261219/recursive_control_20261222/four_output_concave_progress_v1/
- research/ndu_completion_20261219/recursive_control_20261222/production_riccati_q48_v1/
- research/ndu_completion_20261219/recursive_control_20261222/cost_location_v1/
- research/ndu_completion_20261219/english384_policy_realization_20261222/ndu_training_bridge_v1/true_global_adjoint_v1/
- research/ndu_completion_20261219/english384_policy_realization_20261222/additive_lift_v1/actor_construct_v1/hia_native_actor_v1/owner_guarded_fit64_v2/

本文件补充已有研究与开发入口。执行用时、日期和标识以原始记录为准，没有据此声称持续运行时长、自然四模态能力或所有 blocker 已闭合。
