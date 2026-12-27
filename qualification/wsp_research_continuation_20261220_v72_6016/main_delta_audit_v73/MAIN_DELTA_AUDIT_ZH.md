# Hepta Neuron / WSP 主线增量审阅 V73

审阅客户端日期：2026-12-20。仓库中含 20261221 的目录名及运行时间按原件保留，不能解释为客户端当前日期。

固定范围：hepta-private-ci 的 [6d52a895bec13a449d6c7e9248b688779bf1ffdc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6d52a895bec13a449d6c7e9248b688779bf1ffdc) → [6134c56f77601ed72253dc75ff39f902f8b0bf6d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6134c56f77601ed72253dc75ff39f902f8b0bf6d)。

## 1. 结论与覆盖

这段主线增加了真正的端到端负结果、前瞻比较及更具体的故障归因。它没有给出可直接采纳到 Pocket4 的成功修复。最影响后续实验的改变是：不能继续把同一 MSE 的求解精度、局部动作约束或解析特征目标的改善，作为实际策略收益改善的替代。

本次完成 40 个线性提交的比较。原单次 compare 截断为 300 路径，已改为 8 段、每段 5 个提交、各段均低于 300 路径，合并得到 473 个唯一变更路径。完整比较保存在 COMPLETE_FILE_INVENTORY.json 与八份原 compare 回执；不把最初截断结果称为全量。选择审阅的 42 份文本、源码或实际 JSON 共 495,445 B，逐件核对 UTF-8 原字、Git blob SHA1 和 SHA256，身份见 SOURCE_MANIFEST.json。JSON 中与结论有关的字段原样投影到 ACTUAL_RESULT_FIELD_PROJECTION.json，没有重新计算模型指标。

本审阅新增模型/读出执行、DP、训练、参数修改和数据采样均为 0。此前 58f88→6d52 的审阅及 Q147 冻结协议保留原字。本次没有追逐后续浮动 main，也没有把其他支线实验写成自己的复现。

## 2. 已保存 Head196 轨迹把退化定位到真实可达边界

[保存轨迹因果诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_head196_saved_causal_diagnosis_20261221_0b80/README.zh.md) 对既有 305 个已曝光世界、134,211 状态、七候选做精确保存量分析；[实际 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_head196_saved_causal_diagnosis_20261221_0b80/event_v3/output/RESULT.json) 明列 Actor、hidden/head、fit、optimizer、DP、PMF 新调用均为 0。

关键新增事实：

- joint196 四头误差均下降，非 teacher 最优状态从 31,064 降至 29,276，但 learned/independent 的平均 legacy 根收益仍分别下降约 0.04396 / 0.03477。
- development_174/state18 从 Continuation1 切到 Continuation2，首次分歧概率为 1。该 world 的 own legacy regret 约 0.74022，全部归于 Continuation；terminal regret 为 0，调用数仍为 7。不能把这一实证失败归因于 STOP 或“调用更多”。
- 134,211 状态有 83,950 个精确 H48+mask key，其中六组、13 个成员的完整 teacher 最优集合交集为空。同一 key 的确定性读出无法同时令所有成员 teacher 最优；这不是根收益不可提升、所有表示都失败或必须扩大模型的证明。
- 两 law、两价值语义、305 世界、七候选共 8,540 条首次分歧恒等式通过。own-C regret 与 occupancy 的身份只在 own/learned legacy 合同下核验；不能套成 independent teacher 最优性，也不能把 CVaR 拆成线性 regret。

这加强了“目标与行动边界错位”的证据。它与本任务 Q147 原 99 组 / 129 状态的联合支持特征诊断是不同样本合同，不能直接混合冲突计数、teacher 或全量 18,545 条约束。

## 3. READ49：局部可行修复与前瞻根收益分离

### 3.1 旧局部 margin 修复的质量仍失败

[READ49 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_read49_margin_repair_20261221_a467/README.zh.md) 给出单 bias 的上下界冲突；扩成 48 个权重加 bias 后，最小范数 QP 满足全部 450 个固定限制，增量范数约 0.501786。完整 305 世界上 learned 平均根变化约 −0.000887589，independent 约 +0.003496017，调用约增加 1.09917；independent 有 86 个负根。

故有限 margin 约束通过仍不能接纳。learned 均值、调用、平均每世界 CVaR 的方向同时不利，在报告明确的非负调用价与风险价目标下被 E6 支配。independent 的小均值增加也要支付新增调用与一次性成本，不能把费用留空后称 NDU 正增益。

### 3.2 E6 父策略优势守卫是实质方法改进

[方法与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_e6_guard_bp_confirm64_20261221_a467/METHOD_AND_PROOF.zh.md) 不再使用 Q* 作为改善证书，而用同一固定父策略的 Q^E6。已全读实际 guard_data.py 与 fit_guards_padded.py：

- 177 个开发世界、76,984 状态均进入基线核验，12,656 个 READ 合法状态构成守卫；两个 law 都明确作为开发输入。
- utility 臂禁止任一 law 的负效用优势跨界；cost 臂再禁止任一 law 的正调用优势。
- 目标按事前规则选取，保留父路径祖先，以确保严格正优势目标仍可从根到达。
- HiGHS 求可行点，SLSQP 求最小范数；这是没有神经反向传播的小型优化，并非完全零导数算法。
- 初版实际 F64 target margin 差约 8.23e−17，真实拒绝保留；新版本在新世界曝光前将 RHS 收紧 1e−12，并从实际序列化参数重新执行读出及精确 margin 检查。
- padded 两直接臂增量范数约 0.00389308 / 0.00417868；受限凸 QP 的精确 dyadic 原始/对偶差约 1.48e−13 / 2.03e−13，只约束该 QP 的解误差，不是全局 NDU 最优性。

在有限 DAG 上，P 为新策略的非终端转移，A 为父策略一阶优势，有

\[
\Delta V=(I-P)^{-1}A,\qquad (I-P)^{-1}=\sum_{k=0}^{K}P^k\ge0.
\]

所有相关状态 A_U≥0 给出相同 law/记账语义的状态价值不退化；再有 A_N≤0 才给出任意统一非负每调用价格 c 下 V−cN 不退化。它不自动涵盖 CVaR、异质资源价格、任意 NDU 或新环境。

### 3.3 最新 64 个前瞻世界中直接编辑没有根收益

[实际前瞻结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_e6_guard_bp_confirm64_20261221_a467/results/fresh_evaluation_AGGREGATES.json) 与 evaluate_fresh.py 已核对。family、数据生成与动作先后封存，使用 32 IID + 32 OOD，排除 4,368 个历史签名但保留本批重复；所有旧 305 已曝光。本次 64 是一次前瞻评价，今后再用必须标作历史。

| 新 64 臂 | learned / independent 平均根增益 | 每 law 负根 | 平均调用变化 | 风险 |
| --- | --- | --- | --- | --- |
| utility READ49 | 0 / 0 | 0 / 0 | 0 / 0 | 根 CVaR 不变 |
| cost READ49 | 0 / 0 | 0 / 0 | 0 / 0 | 根 CVaR 不变 |
| Adam 1e−3、5000 步 | +0.0268624 / +0.0330085 | 25 / 25 | −0.610670 / −0.611605 | 平均每世界 CVaR 损失增加约 0.006695 / 0.006709；各 27 个风险更差根 |

两直接臂确实改变了 9 / 12 个状态动作，但全部 64 根均精确零变化。utility 有每 law 7 个状态价值下降；cost 在 learned / independent 分别有 8 / 16 个负状态。开发有限域守卫没有变成新域全状态保证。

Adam 的旧 305/开发均值仍为负，不应只列新 64 的正平均。十二个事前主 arm-law 比较的 [同时 Hoeffding 下界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_e6_guard_bp_confirm64_20261221_a467/results/PROSPECTIVE_POPULATION_BOUNDS.json) 均未证明总体正平均。其结论覆盖冻结黑名单条件下等权域混合；不是任何生产分布。

## 4. 新对照是真正 MLP 反向传播，但仍不能作等预算排名

[network.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_full_mlp_bp_20261221_a467/network.py) 已全读：85→48→4、4324 参数，tanh 隐层、四输出、sigmoid Belief 和六动作映射，反向梯度贯穿 W1/b1/W2/b2。不是 Pocket4 的 321.9M 基座训练，也不是只在固定 H48 上做 PGD。

[实际 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_full_mlp_bp_20261221_a467/RESULT.json) 保留两学习率、各 5000 步、1000/5000 四臂，10,000 总 optimizer steps、2,560,000 BP 样本行。开发目标是合法动作掩码下两 law 的 Q^E6；基线 loss 0.01877465，1e−3/5000 降至 0.00250789，全部 4324 参数改变。总 CPU 29.7653 秒；两条 5000-step fit 各约 5.9943 / 6.3759 CPU 秒。

这说明小 MLP 的传统训练本身可以很便宜。直接编辑要连同父 Q/调用 DP、目标建立、实际读出、风险评价、失败版本和回滚计价。不同参数支持、目标和预算的实验只能回答各自质量；不能以“零 BP”或只看 QP 求解耗时宣称更省算力。

## 5. 风险与 STOP：哪些结论可直接用于后继协议

[安全行动证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_action_geometry_risk_20261221_0b80/Hepta_Action_Margin_Reward_Risk_Proof_20261221_0b80_ZH.md) 与 [STOP/Belief 几何](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_action_geometry_risk_20261221_0b80/Hepta_STOP_Belief_Risk_Geometry_20261221_0b80_ZH.md) 已全读；这里是源码约束下的数学研究，没有新的 147 参数质量实验。

风险充分条件：对一个根固定父策略 CVaR 最优阈值 η，令 G=(-R−η)+。新策略在所有可能到达的状态同时满足 A_R≥0、A_G≤0，则均值不减且该根 CVaR 不增。父 η 的 hinge 条件保守：可能拒绝均值和 CVaR 实际都改善的策略。逐根阈值给逐根风险，不能自动给 pooled CVaR；混合策略可行集也不能直接由 CVaR 对随机变量的凸性推出凸性。

固定 H48/Belief 的 147 参数安全锚限制可线性化，但较小动作索引会赢平局，因此针对较小索引的不安全动作必须保留严格正 margin。零编辑安全、受限 QP 最优、实际序列化赢家安全、根收益严格改善分别是不同条件。实际 dot 的浮点结果仍要核验。

当前双终端评分为 ±(2p−1)，STOP 为 0。双终端及 STOP 都合法时，只有 p=1/2 且合法 continuation 均≤0 才选 STOP。理想 sigmoid 对应零 logit 超平面；实际 binary64 有窄舍入平台，不能夸张为“任何有限点上完全无法弃权”。新增共同风险偏置可以产生区间，但它不在原 196 参数家族中。

固定全局 η、λ 与累计费用 f，可以解析得到两个终端相对 STOP 的同尺度效用 ±A(f,η)(2p−1)−ρ(f,η)。要保持 episode 风险目标，Continuation 必须用相同总回报、费用与阈值语义；只给终端加惩罚不能宣称 NDU 全局最优。该结构问题不能替代已观测的 development_174 Continuation 归因。

## 6. HCSN：精确算子之外的可达性是新实际障碍

### 6.1 inverse-force v2 已执行，却没有编辑成功

[实际 RESULT 与负结果报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/inverse_force_20261221/RESULT_REPORT.md)、force_solver.py、force_collocation.rs 已审。原 checkpoint 166 参数中只允许 32 个 upper raw 坐标；4×8 个 effective 系数设计行包含 bias/self/lower-boundaries/−Call/+Risk。固定头用解析 e_y−softmax(logits) 与 8×8 ridge 构造特征目标，无 body BP/JVP/VJP，但使用输出 CE 导数，因此不是全流程零导数。

原 5999 fit 中固定 256 面板，1495 development 已曝光且仅最终评价，official test 未读。四个 scale 1、0.5、0.25、0.125 的假设固定头目标均降低 CE；但各自原生轨迹在首个不可达点停止，要求的逆 sigmoid q 分别约 1.00000153、1.00057781、1.00023000、1.00010688。全局边界盒与 |v|≤0.6 都没有越界，仍不满足更强的逐步动态可达条件：

\[
0.98125 b+0.01875\,LOW<b_{\rm next}<0.98125 b+0.01875\,HIGH.
\]

实际 4122 forced-law 步全部成功，拒绝发生在下一次 law_step 前。回归求解 0、成功修改 0、最终模型 SHA 与原始完全相同。不能归因为正增益回归限制，也不能拿假设目标 CE 充当自由运行模型 CE。

同 32 raw 坐标 VJP-SGD 24 步的 fit CE 0.8309538→0.8303603，正确 195→194；development CE 0.8831986→0.8825207，正确仍 1135。两路线预算、参数几何、forward 工作和实现成本不同；inverse 因提前失败较快不构成训练加速。

### 6.2 v3 是有证明的自适应后继，但尚无成功执行证据

[reachable v3 方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/reachable_inverse_20261221/METHOD.md) 用每例一个共同 β=min(1,B/2)，B 是全部 80×4 个有符号逆 sigmoid 约束到端点的最短比例；同一 β 作用于全部八维特征及四个 scale。在原 q0 严格位于 (0,1) 的精确算术条件下，保留原两侧至少一半 slack，并保留 CE 下降方向。

它没有给 checkpoint 无关的正步长下界；饱和、下溢、边界差分舍入、共享32系数不可拟合仍可能失败。不能为 β 加人为正下限或 clip q 来“闭合”。

[HISTORY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/reachable_inverse_20261221/HISTORY.md) 与失败档案身份明确：第一次编译 Rust E0599，科学 owner 未启动；修订只是 [0.0_f64;8] 类型显式化，修订编译与科学通过仍待独立回执。此固定 head 没有可引用的 v3 成功训练结果。

### 6.3 梯度一致性不等于质量成功

[三路线 body-training](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/qvi_sensitivity_20261221/TRAINING_REPORT.md) 实际固定四个 DCT 方向、25×32 SGD：reverse、四 JVP、central FD 梯度路径一致，development CE 约降 0.000162，正确数 1135→1134。训练 wall 分别约 1.257 / 2.752 / 5.229 秒；没有重复、交错次序或同质量优势证据。JVP 是梯度，FD 是梯度估计，都不是梯度免费 WSP。

### 6.4 First-Passage / Reset 的对象与适用边界更清楚

[固定网格与细化族说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md) 分清 8-cell/40 active/8-age 的人口概率律、FIFO 延迟、new-frame B3 reset 与永久 upper escape；它不是采样二元尖峰，也没有凭 frozen-boundary valuation 声称已求解非定常全局 QVI。

有限网格可证质量守恒、边界区间不变和有效邻域 C2；质量稳定并不保证反馈 Jacobian 条件良好。原永久 escape 下无限时极限最终全部逃逸，是对象身份，不是有限时实测失败。细化须同时调整 active、age、dt、killing-rate 和输入重复以保持物理时长，不能仅扩网格仍固定 80 步。常边界 discounted-hit/renewal 灵敏度有 O(h²+dt) 结果；完整 moving-boundary/full-feedback 理论已有带前提的旧证明，本轮不能错误称项目仍完全没有该理论，也不能声称自己重证了依赖链。

[边界金融通道增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/tools/hcsn/boundary_channels_20261221/DERIVATION.md) 使用原 He–Xiong equity/first-passage/debt 合同：equity 的 value matching/smooth pasting 不能强加给一般非零的一侧风险导数，也不能凭它构造一个共享两边界条件的独立 vanilla put。Reset 和神经耦合仍需单独动力学。当前冻结 Q147 的语义 feature tap 应继续忠于自身模型，不能从不同金融通道模型偷换特征含义。

## 7. 实际 PRICE 支持修复的能力边界

[固定 512 行仿射结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/hepta-wsp-uniform-affine-saved512-20261221-0b80-r1/README.zh.md) 与 RESULT 原件确认：将 7×7 概率读出 T 改成 S=(1−7/M)T+(1/M)11ᵀ、M=2²³，49 个 F64 字实际回读通过；512 次保存输入应用消除 8 个无限 NLL，但预测 0 变化。

已曝光 480 行仍只对 115，原先验为 193；NLL 新有限值约 1.88202，仍差于先验约 1.70398。该构造的理想类排序对所有输入保持，能力边界是事前可证明的。它修复概率支持，不修复这些 argmax 错误。它改变读出表示精度，不是原基座/LoRA 同参数预算；旧 552/NOOP FAILED 与 UNKNOWN 不被这一成功抹掉。

## 8. 公开 WSP 复现的新证据应怎么借用

[WeightCode/ALTER 汇总与实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_public_method_reproduction_20261221_a467/README.zh-CN.md)：

- 官方 WeightCode SCAN 固定程序重放改 257 参数，新组合 0/2568→2563/2568，旧 996/1000 保持；六个张量子集消融全部保存。E、W、bias、E+W、E+bias、W+bias 新准确率分别 0%、0%、23.3645%、0%、79.5950%、26.5966%，全编辑 99.8053%。
- 输入集合审计发现程序枚举触及 299 个新测试输入及全部1000旧测试输入，未提供这些测试标签。因此只可称标签留出，不可称输入未见。
- 本轮没有重新调用 LLM 发现编辑，没有 SCAN 同预算训练对照。ALTER 仅小矩阵代数检查，整个 ALTER 方法有前置梯度 LoRA。

[WeightLoop 官方复现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_weightloop_official_replication_20261221_0b80/README.zh.md) 是合成例和18测试；150 查询 MSE 0.00464081→0.00195881，改128输出权重，隐藏偏置不变。其零输出初值使所有隐藏方向差分为零，不能用此合成例声称内部电路已被修复。示例无BP，整事件测试含80步Adam。固定特征 ridge 的下降恒等式只保证规定正则训练目标；径向截断一般不是球约束各向异性QP最优解。

[CoreTab/CoreWSP 审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/hepta-wsp-coretab-contract-and-transfer-audit-20261221-0b80-r1/README.zh.md) 仍为静态审查，没有新Agent/网络运行。可迁移的是把明确规则编译成参数并保留来源。其严格无拟合合同与我们的LP/BCD/PGD不同；开发标签和多轮反馈仍是信息来源。连续 f,p 风险式含双线性项，有限 ReLU 网络不能在非退化开集精确表达；有限真实费用枚举可条件性构造，但要覆盖所有合法新路径、声明 Actor 输入和统一 Continuation 语义。不能把结构扩展伪装为原受限权重族内修复。

## 9. Pocket4 与原研究的状态连接

[主线独立 Pocket4 快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6134c56f77601ed72253dc75ff39f902f8b0bf6d/research/wsp_pocket4_status_20261221_1952_0b80/HeptaTrader_Pocket4_Weight_Status_20261221_1952_ZH.md) 核对了候选/adapter，未重读约644MB基座；训练守卫报告零运行新训练、来源连接失败、候选无新forward trial。它是另一次已保存观测，不能覆盖本任务实际 Pocket4 的分时原件或当作原子快照。

本任务新证据在 ../neuron_pocket_source_health_v72/：有界完成段 QUOTE0 / FAILURE362，全为 SOCKET_CONNECT_FAILED；实际 producer/launcher/helper 端点字节绑定，网关同端点、同 mnt/net namespace，但端点 lstat 不存在，网关自身 unix 表也没有监听项。该段原件、config两个不同对象、设备时间、05未知执行身份均独立保存。不能通过训练、改权重或刷新 heartbeat 修复缺失行情。最小后续调查应是实际 gateway build 与启动→bind/listen 错误；当前没有修改服务或发 quote。独立 HOST_FULL_MEMORY_PSI_PRESSURE 准入问题也仍未归因。

## 10. 对当前 Q147 和后续系统的行动影响

当前工作应继续完成原 99 组 / 129 状态、五 feature×Q1/Q2 的 exact mean 与 L/U 诊断，不修改冻结输入、目标或资源合同。十列 exact mean 同时为零时是共享 uniform split 下的联合阻碍；单列 L>0 或 U<0 只支持该129子集与未限系数方向，不代表全18545约束、完整策略或NDU已修复。最新主线没有替代这项证据。

实际下一阶段应按以下门分开闭合：

| 门 | 本次增量提供了什么 | 仍需真正的证据 |
| --- | --- | --- |
| 状态表示 | 六组 teacher 最优冲突与 Q147 待测语义 tap | 哪个允许特征解开指定限制、保留全量可行性与参数预算 |
| 轨迹可达 | HCSN v2 明确逆 sigmoid 越界；v3相对slack证明 | 编译成功、实际浮点可达、非零有效目标与自由运行质量 |
| 行动与价值 | 父策略优势、安全锚、真实首次分歧归因 | 全量实际动作核验、完整路径收益与风险 |
| 新环境 | 前瞻64完整负结果保留 | 下一family先冻结后生成新验证；不重用曝光集作独立证据 |
| 原生参数事务 | 独立原生资格及回滚工作可承接 | 不把字节正确当作质量通过；失败候选保持拒绝 |
| NDU | 有明确目标的局部充分条件和真实计账 | 同质量完整成本、风险价格与复用条件；不冒称全局最优 |
| Pocket4闭环 | 缺行情端点与资源准入独立定位 | 正规服务修复与新鲜行情后，重新产生真实评价机会 |

以上是实质增量审阅，不是“所有 blocker 已闭合”的声明。原失败、UNKNOWN、缺失运行回执和未执行方案继续保留为各自状态。

