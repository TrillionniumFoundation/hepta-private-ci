# HCSN / Hepta Neuron：训练目标、完整状态与可加载权重的语义增量审计

## 结论与适用基线

本轮固定 main 为 `cc50d7e0cabefe53f9da8f02d29b139f72107122`，研究分支为 `39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232`。这是对这两个已取得树的源码审阅，不把其后 Root 的提交、构建或模型结果倒填到本基线。完整 tracked-tree 库存沿用已封存的 repository-progress-refresh；本轮另读 60 个唯一对象、1,090,395 B，其中 46 个源码对象 385,951 B、5 个测试源码、4 个历史记录、4 个文档和 1 个归档成员索引。59 个对象不在上一轮 120 条记录中。逐文件身份及范围见 READ_COVERAGE.json；目录库存与语义阅读分别记录。

**目前存在真实的完整概率质量分布、reset-aware forecast、Q/belief 网络、可微训练和 native 推断；缺的是这些不同数值与目标合同在生产调用链上的明确合流。** 不能把“仓库没有 Q/belief”作为结论，也不能把某个分类 CE 或已知有限 CTMC 的 Q 拟合当成此次 η=5 根 entropic NDU 的端到端优化。上一轮已核的 research NDU 可行集回执修复继续有效，本轮不新增重复门。

两个固定分支也必须分开：本轮选定的 141 个源码路径在 main 全部存在，research 存在 61 个且这些同路径 blob 全部相同，另 80 个在该固定 research 树不存在。Reflected/normalized-BP/phase 新工具和 WSP 原源副本主要属于这 80 个，不能把 main 中的实现自动计为研究分支已合并。所列 141 路径中，本轮全文语义/测试源码阅读覆盖 main 47 个、research 22 个，另各 1 个沿用已审同字源码；其余分别 93 和 38 个明确为未读。

本轮没有发现需要立即改写已读生产数值核的确定运行错误，因此不提交猜测性生产补丁。交付重点是三项可实施缺口：恢复实际训练源闭包；保持 law/objective/布局身份完成权重加载接合；把真实 continuation producer 接入原 Native loop。后两者应与 runtime_hia 的同一条 per-step provider 合流，不能另造 owner。

## 1. 实际调用链与目标

| 路线 | 已有逐边源码 | 实际损失或决策量 | 到生产的断点 |
|---|---|---|---|
| R12 joint filtering | [contract.model_terms / FinancialOutputs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/contract.py) → [DistributionCell.forward](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/models.py) → [fit / load_fit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/training.py) → [Estimator / sequence_predictions](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/inference.py) | 20 状态完整后验的交叉熵 + 0.25 内容标签 NLL；训练有验证集选 checkpoint | 用真实 finite-generator native operator 过滤，但仍是工具运行路径，ctypes 路径不构成签名 artifact-owner 准入 |
| Joint current-at-due | [训练数据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_data.py) → [Owner / Oracle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_task.py) → [Policy.representation / forward_rows](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_model.py) → [objective / train](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_train.py) → [NumpyPolicy](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_deploy.py) | 合法动作 Q MSE + belief BCE + 0.1 mass KL + 0.1 bank MSE；Q 的教师是已知有限 CTMC/拟合 decoder 的期望 utility DP | 当前树中的源码副本缺 original package 的部分兄弟依赖；native JSON 消费是研究工具接口，不能由文件存在推为普通 CLI 已接 |
| Reflected 8-cell | [Network.forward](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_network_20261221/network.rs) → [Linearization / VJP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_network_20261221/reverse.rs) → [pilot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_network_20261221/pilot.rs) 或 [comparison](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_comparison_20261221/training.rs) | 十分类 log-softmax CE；pilot 更新 166 参数，comparison 更新有效 32 坐标并保持 134 字不变 | 原始 166 f64 权重没有变成原 HCSNQ001 law；还没有与 Agentd 生产模型身份相接 |
| Fixed-upper phase | [PhaseNetwork.run / pullback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/fixed_upper_phase_network_20261222/network.py) → [batch_gradient / joint_train](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/fixed_upper_phase_pilot_20261222/run_seed.py) | 分类 CE + head/body 正则，训练 30 个 controller 参数与 70 个 head 参数 | 这是固定边界、两状态 RK4 profile，不能装作 full-law FIFO/reset 神经元 |
| 生产 PEN loader | [load_pen_phase / predict_pen_phase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) → [HcsnPenPhaseV1.predict](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 24-cell f32 十分类 logits；无 optimizer；返回 DENY_ALL advice | 只接 HCSNPD01 的已签名、DatasetDerived、Replay/currentness 合同；没有从 logits 到当前 NDU/action law 的自动转换 |
| Streaming ridge consumer | [HcsnShadowReadoutV1.load / predict](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | 七个 host 提供的 frozen-flow features 的线性读出 | 核原 graph/base/support/request 和 frozen flow，但不生成 feature，不采用候选，不派发；源码明确只接受 LegacyStepInitialActiveRisk |

生产 Native CLI → GenerationExecutionSession、Cell/currentness 与实际 completion 的边已经在上一轮报告逐边核过。本轮不把研究工具中的 Native port 替换为该生产入口；也不把 `ContinuationQ` 枚举名或七维 feature 的 `continuation_value` 字段当成其数值来源证明。上一轮报告 blob 为 `7415d49d92240dbabb23026dfd0754136954bcc7`。

## 2. 三种容易混同的 Q、belief 与 NDU

### 2.1 Joint Q 是已知模型的期望 utility continuation

[joint_task.Oracle.q](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_task.py) 的 STOP 为 0；SUBMIT_0/1 分别为 (1-2p) 和 (2p-1)，其中 p 是条件于当前已完成观测、预测 deadline6 标签的概率。WAIT/READ/REPAIR 对合法下一状态作概率加权，并减这一步实际定义的费用。READ 的 hypothetical outcome 包括 failure 和两个完成时刻观测。它没有读取未来真实标签；Oracle 只进入 TRAIN target / 事后评价，不进入 Owner 的 policy-facing 状态。

因此这里的 Bellman backup 是期望 utility，而不是 $-\log \mathbb E[e^{-5R}]/5$。完整质量与 forecast bank 具有实际语义：33 状态 mass 包括 31 个 active 点和两个 memoryless refractory 模式；9 个 bank 值是 next、next2、deadline6 三时点、三个严格阈值的尾概率。[Policy.representation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_model.py) 逐条重放已完成 history，并沿未来公开 drive/duration 传播；没有向策略输入 oracle posterior。

### 2.2 训练目标不是 policy-gradient，也不是全局 NDU

记合法动作集合为 $A(s)$，教师为 $q^*$、posterior $p^*$、mass $m^*$、bank $b^*$，实际损失是：
$$
L=\mathbb E_s\left[\frac{1}{|A(s)|}\sum_{a\in A(s)}(q_\theta(s,a)-q^*(s,a))^2\right]
+\mathrm{BCE}(z_\theta,p^*)+0.1\mathrm{KL}(m^*\Vert m_\theta)+0.1\mathrm{MSE}(b_\theta,b^*).
$$
系数来自原 [joint_protocol.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_protocol.json)。行为收集阶段使用 frozen-at-that-round 的 argmax/fixed/exploration 行为；随后 `objective` 重新构建可微 forward。训练没有通过已执行的离散 argmax 决策反传，也没有把 teacher 当模型特征。把这个损失改名为 NDU、对 Q 的均值再取 exp、或将 belief BCE 改成逐条件 CE，都不能补上根目标。

另已读的 [hcsn_unknown_generator_r19 model.fit / infer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/experiments/hcsn_unknown_generator_r19_20261101/model.py) 是四值有限 transition-particle mixture：六个公共 TRAIN WRITEs 拟合初始/转移计数与一个混合参数，推断枚举未见写入并按似然重加权。它是有来源限制的普通概率参考，不是新神经核、全局 NDU 训练或任意未知真实生成器的精确 posterior；不能用该目录名替代上述模型义务。

原 R12 的 posterior CE、Pendigits 的十分类 CE 和本轮 digits 的 entropic certainty equivalent 共享“CE”缩写而定义不同，必须在 API / manifest 的 objective 字段里区分。

### 2.3 若新增 entropic profile，应复用转移而重新定义整个目标

这是后继定义建议，尚未实现。对于固定已知 law、有限 deadline6、总效用 $R=Y-C$，以未来费用为基准定义 continuation moment：
$$
M_\eta(s,a)=\sum_o P(o\mid s,a)e^{\eta\Delta c(s,a,o)}M_\eta(s_o),\qquad
M_\eta(s)=\min_{a\in A(s)}M_\eta(s,a).
$$
本任务在给定 state/action 后当步费用不依赖观测结果，故可以把 $e^{\eta\Delta c(s,a)}$ 移到求和外；其它任务不能未经核实作这个简化。STOP 的未来 moment 为 1。若 $p=P(X_6>0\mid s)$，SUBMIT_0 的叶值是 $(1-p)e^{-\eta}+pe^\eta$，SUBMIT_1 是 $pe^{-\eta}+(1-p)e^\eta$。这必须先对隐藏标签求 $\mathbb E[e^{-\eta Y}\mid s]$，而不是 $e^{-\eta\mathbb E[Y\mid s]}$。有随机策略时还需乘入其真实动作概率。过去已付费用可以作为当前状态下共同正因子 $e^{\eta C_{\mathrm{past}}}$ 分离，不能在每层重复收费。根 P 分布在最后聚合 moment，再取 log。

可先给原 `Oracle` 加独立命名的 moment-profile 教师和导出声明，复用 `legal/due_request/successor`；这只得到新的监督目标，**仍不等于对真实离散策略的全局根 NDU 梯度优化**。如要直接优化根 moment，必须再给出完整适应性 policy law 与动作概率梯度/正确的 score-function estimator，或已允许的有限列优化。现有 expected-Q 默认路径应保持原义。上述有限模型定义也不等于一般递归随机偏好的 BSDE 解。

## 3. 梯度与状态：已读代码没有支持“所有通路都被 detach”的结论

| 位置 | 实际处理 | 必须保持的边界 |
|---|---|---|
| R12 FinancialOutputs | forward 取 detached NumPy 值，backward 用已保存的完整十输入解析 Jacobian 返回参数和距离 cotangent | 这是显式一阶 custom-autograd bridge；没有由此得到二阶可微性或任意设备支持 |
| R12 DistributionCell | generator、matrix_exp、完整 mass Bayes normalization 均在图中；export 才 detach | `clamp_min(1e-12)` 下方的 log-loss 梯度按代码为零，不能声称无截断目标 |
| Joint renewal | [原 DifferentiableRenewalCell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_kernel.py) 的有界 raw→physical、截断 Gaussian reset、generator、matrix_exp 连通 | 验证用 detach 只作域判定；reset 是指数恢复的有限 CTMC，不是任意 age law |
| Joint full/affine Markov | nominal generator detach 仅用于参数初始化；forward 线性生成 rate matrix；Adam 后投影非负 | rate 边界须做单侧验证；不能拿未受约束中心差分解释投影后的可行方向 |
| Joint collection | no_grad 行为收集与 target 构建；每轮优化重新调用完整模型 | 缺的是离散行为对总体目标的梯度，而非 mass 内部已断图 |
| Reflected VJP | [law reverse](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_network_20261221/reverse_law.rs) 与 [phase reverse](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_network_20261221/reverse_phase.rs) 保留 B3 deposit、FIFO、reset 放回、新 boundary 及全时间反传 | 只覆盖其 fixed-L / reflected-escape-zero profile；不能套给原吸收 escape profile |
| Comparison / frozen head | 完整166 VJP后投影32，或只对90个 readout做 Newton | 明确冻结部分，不把子空间优化称全网络训练 |
| Phase RK4 | 保存各级 stage 后对离散 RK4 映射 pullback；joint pilot 接真实分类 seed | 不是连续 ODE 精确解的导数，也不是含 reset 事件的混合系统导数 |

[frozen_readout_ce.Head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/frozen_readout_ce_20261222/run.py) 的实际目标为 $\sum_i CE_i+\|W-W_0\|^2/2$，Hessian 加 I；前 608 个 body 字节保持，优化最后 90 个 head f64。[phase pilot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/fixed_upper_phase_pilot_20261222/run_seed.py) 则保留初始化 fit statistics，只更新 U/bias 与 head；没有以 development 重新拟合 normalization。

## 4. Call/Put、first-passage 与 reset 不能按名称合并

[native_value_channels](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/native_value_channels_r22_20261102/channels.rs) 输出的是金融 boundary、equity、first-hit F、discounted first-hit G、debt。它不是两个独立 vanilla Call/Put 交易期权，也不包含神经训练循环。[boundary_channels](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/boundary_channels_20261221/channels.rs) 的近边界 Green-integral 分支保留 first-hit 的右导数，其积分是固定数值求积；它本身没有增加 reset。

[reflected Fields/Phase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_boundary_20261221/reflected_ops.rs) 的第二通道明确定义为 $h(2-h)$ 及 refractory amplitude，$h$ 是该 fixed-L law 的 discounted hit；Call/Risk 进入 controller 的符号是 $-g_C C+g_R R$。上边界的流量被放回最后 active bin，escape 固定为零；下边界进入 FIFO，恢复后重新 deposit。event_rate/reset_cost 虽可计算，并没有自动进入上述分类 CE 损失。

[native-financial reference Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/native_financial_r20_20261101/reference/unified_cell_r12_20261031/cell.py) 的 repeated-event count 与 first-event probability 使用不同 augmented/killed generator。它的 centered rates、线性 reset 插值及 phase-major/content 交错排列，也与 [实际 R12 training contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/contract.py) 的 upwind rates、平滑 Gaussian reset、bit-major 排列不同。reference 文件不能代替训练实际调用的 contract。Joint kernel 则是第三个明确的 31+2 状态 law；其 matrix_exp 包含区间内任意次数的边界/恢复循环，但没有声称精确 Brownian first-passage 或任意 refractory-age 状态。

PEN 的生产 f32 kernel 又使用 24 个确定性 threshold/reset cell，dt=0.2、阈值0.5，并由 drive 上界证明每步最多一次 hit。PhaseNetwork 的两状态 RK4 甚至没有该 reset。将这些 law 共享同一权重 magic、state schema 或风险标签，会改变模型，而不是单纯接接口。

## 5. 数据、导出与实际验证的界限

- [R12 fit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/training.py) 的 train/validation 用不同 seed，但每20更新及终末会按 validation posterior CE 选 best；该 validation 是选择集，不能再称未曝光 holdout。
- [joint protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_protocol.json) 固定五 fits、64 TRAIN/16 validation worlds、分离 confirmation seed 域与 IID/OOD；final 完整更新按 CPU deadline 保留，validation 只作诊断。这里本轮核的是 producer / protocol，不替代全部 historical cohort 原件的独立复核。
- Reflected pilot / comparison 使用固定训练日程，1495 development 在最终参数后评价；comparison 源码直接标明 exposed development。Phase pilot 同样先锁所有 fit endpoints 再计算 development features。这个先后顺序不使此前已曝光的 dataset 重新成为 holdout。
- [TRAINED_EXPORT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json) 与 [HCSNQ001 predictions test](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs) 对1495 development保留 Torch FP32→native f64 的明确容差和 argmax 一致要求；这既非位相等，也非区间误差证明。raw / anchored readout折叠保持各自已声明合同，不把其1495正确数推广到新域。
- [joint_native_full_tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/digital_joint_20261102/joint_native_full_tests.rs) 实际只枚举 renewal/full_markov/gru 三族的 mass/bank/Q/logit/belief 对照，容差5e-12；**当前该源码未覆盖 affine_markov**。测试需真实 `HEPTA_JOINT_GOLDEN_DIR`，本轮没运行，也未伪造该目录。
- [历史 EXECUTION](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_normalized_bp_20261222/qualification/EXECUTION.json) 与 [历史 stdout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/reflected_normalized_bp_20261222/qualification/tests.stdout) 记有8/8（6新+2继承）归一化逻辑资格。原 raw stdout SHA 与发布时去首尾空行后的 SHA 分列；本轮核到的是记录及规范化发布文本，不能把它记成新训练或全域梯度验证。
- [native CTMC core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/unified_cell_r12_20261031/native/core.rs) 有4096维/16384 segments/512项内层帽及 Poisson 尾项预算，且不隐式归一化传播结果。精确实数尾界与机器浮点舍入仍是不同证据；它不自动给出本轮160-bit/Q52认证。

## 6. 最小实施与验收次序

### A. 先恢复可运行原源闭包，不再复刻新 neuron

当前 main 的 WSP 目录保存的是部分原源码证据，`joint_model` 的相对 `joint_kernel` 和 `joint_train` 的 `joint_budget` 等并不在该目录；`source_identity()` 还要求 campaign、launch、compiled_dp、deadline_reference 和两个旧任务包。完整树核实了这些特定 relative 缺件。14,316,376 B training archive 的3550成员索引不含 Python/Rust source，因此不能只解包这个“结果归档”就声称原训练源闭合。

本轮已经从 archive 明示的原 source commit `36e9ddd099e09688593bccf2c32d1dfabc39ac99` 真实读回 kernel 与 budget：kernel blob `c387cb9bbe524b5391bd9eec7ea9d3b68bfcc820`，budget blob `6ce65d5d2b7fdd9148a0ce2fcd43c523a1b40778`。不是找不到原实现；应在原 package 布局恢复剩余确切依赖并固定其 identities。不要在 WSP 副本里新写替身 kernel，也不要把旧 preread owner 直接连到 43-public / 33-mass 的新 schema。两套 Owner/State/receipt 的时点不同。

**验收**：完整原 relative import/source_identity 闭包；original joint policy/export 与新包相等；一条 due-time 因果轨迹、failure/repair/early submit/deadline6，观测前不读取 packet，合法 action/fee/mass/bank 重放一致。该验证在原有限工具范围内，不等于生产 CLI 或真实四模态通过。

### B. 复用已存在 profile / artifact owner，增加准确的模型适配

若选择 HCSNQ001，应从它的真实 decode/encode 与 state law 接原 artifact owner，填入明确的 schema/runtime/device/objective/compatibility/normalization/lineage；若选择 reflected，则使用其独立 law profile 和对应 loader，禁止给 166 个 f64 原始参数字加旧 magic 冒充旧 QVI。若选择 joint JSON，按其33状态、43public、9bank、85→48→4及具体 objective 校验。原 [PEN loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 不应放宽以吞掉这些其它格式。

**验收**：跨 law/维度/dtype/profile加载必须拒绝；实际原权重导出后再加载，所有保留输入的 whole-state/完整输出比较按明确数值层执行；参数变化时重放 history，不能把旧 moving-coordinate mass 偷换到新 boundary；affine族须补真实 golden后独立覆盖。f32/f64/量化差异不能用名字或 tolerance之外的 allclose掩盖。

### C. 在原 Native loop 接一次当前 producer，再讨论新目标

沿上一轮已给调用点，由原 current Cell / 完整公开 history / 允许动作 / profile / 实测资源生成同次候选；继续消费研究分支已修的私有 NDU feasibility 结果与原 FinalUse/completion。旧 joint Q 只有期望 utility 语义，先标明它是 estimator 与误差未知；没有完整 joint law / counterfactual coverage 时，不得直接构造“已认证 entropic value”。

**验收**：相同可见 history 下行动一致、不同未观测标签不能改变输入；模型/权重/normalization/Cell/current-resource 与候选一一对应；不完成/取消/unknown不得升格；一次真实 action→actual output→validator→completion 链应单独验证。不能以分类准确率、ridge fit、有限矩阵梯度或本轮三策略表层LP取代这条链。

真正优化全局目标的后继只应在上述语义已经锁定之后增加显式 objective profile；保留现有默认分类/期望-Q路径与旧结果。新的训练要先有有限解析/差分用例证明概率与 reward/cost 两通路，随后才批准实际数据和预算。这里没有批准新训练，也没有用已曝光 USPS 或1495 development选择参数。

## 7. 未读范围及可直接并入 CURRENT_RESEARCH_STATUS 的差量

SELECTED_MODULE_COVERAGE.tsv 完整列出本轮选定目录中的源文件与两个固定树身份。UNREAD 不是失败。原来541路径库存和先前覆盖保持引用，不把这次60对象计数当全仓语义审计。未展开的 direct target/solver、local_checks、部分 native build/FFI、完整 data preparation、原 joint campaign/launch/compiled-DP/confirmation artifacts，仍需按下一实际实现选择有针对性补读；不需要为此重做已核数学或重新训练。

建议状态差量：已有可微 full-mass CTMC/forecast 与 reflected VJP、实际 Q/belief 训练和 native 工具消费；已核训练目标分别为 posterior/classification CE 或 supervised expected-Q，而非默认全局 η5 entropic控制。生产 HCSNPD01 与 research HCSNQ001/reflected/joint JSON 尚有明确 model-law/profile/producer 缺边。新增 60 对象完整身份，保留既有 NDU feasibility 修复、真实单路径比较失败和本轮所有有限实验边界；0新H、0模型、0训练、0宿主写入、0ref变更。
