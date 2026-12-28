# 当前生产训练接线审计与最小全局信用适配

固定生产版本：d6473aee54ef87f1ec191b66015b4e4e5a70b857。新增候选未编译、未运行；无 H、科学入口、模型训练、模型下载或普通 ref 写入。没有触碰另一个 agent 的 52 源候选或 cohort branch-cost V2。

## 一、结论

已审生产路径没有把 Encoder 参数、状态动力学和全图递归效用接成一个可调用的端到端梯度。实际可确认的是三段分别存在：共享 Encoder 的受绑定前向；真实 owner/费用/clock 上的有限联合 law Riccati 求值；通用的局部统计、信用路由及不可变参数更新提案接口。这三段不能因共享 digest 名称便视为已经完成 backward。

本次定位的最小可实现缺口是：已完成、已付费的 Riccati 图虽然保存原联合 counts、每行 mean/exp 包围、完整 child 与 strict winner 信息，却没有可供训练使用的全局反向信用出口。候选添加同一私有 EpisodeRiccatiGraphV1 上的 continuous_value_pullback。它利用原 primal，输出终值、条件概率和 logE 的 cotangent 包围，不新建 utility、不改 P、不重新拟合 law、不再调用 Encoder。

该候选补上“有限 canonical NDU 图 → 明确坐标的全局敏感度”这一段。该策略是图自身的严格选优策略；没有另行同策略证明时，它不自动是一个真实参数化 actor 的执行梯度。它没有补上真实 Encoder/model VJP，因此不能称为全基础模型训练、完整自然生成训练或已经实现端到端优化。

## 二、与已有审计去重

已全文读已有 AUDIT_ZH.md，Git blob 1248937ba213b5f44f6a34279fa342d920fc5abb，13,526 B，SHA256 0e06bae77964e57121da1598cff5aed713737bdc31f55681b851ffa41abbde4b；对应 SOURCE_PINS.json 为 afdda4e91fcdd2666c93dd4f7dd98b0262ae3fbe，2,221 B，SHA256 736611be7803f24b14b4c5aee367f66871d23357f65044445f8367d916ee8be0。

当前 head_learning_contract.rs、cell_update.rs、plasticity/temporal_credit.rs 与该八文件审计中对应 blob 完全一致。本次没有重复其通用训练理论，也没有重新执行旧 28 KB actor–critic、true adjoint、actor 更新或图验证入口。新增工作是按当前私有账户/图的实际生产类型落一个有界反向数值接口。

此前文稿中主仓 Riccati“尚在资格”的时间状态不倒用于当前版本：Root 已接受当前 38 源正常门、真实 native 接合及后续 fix/fmt/capture，并发布 d6473。这里继承这些原件身份，不重跑，也不把它们当作新增 backward 的测试。

## 三、实际函数链与缺口

以下路径均相对 codex-rs，完整内容和固定 pins 随包保存。

| 实际源与函数 | 已实现内容 | 没有实现的环节 |
| --- | --- | --- |
| hepta-neuron/src/shared_encoder.rs：SharedEncoderDriver::encode；SharedEncoderOwnerV1::encode_for_cells | 每次请求调用真实 driver 一次；核 encoder/generation/input/output digest；形成私有 SharedFeatureBatchV1，所有 Cell 共享同一 Q24 slice | trait 没有 backward/JVP/VJP、权重地址、预量化 tape 或梯度返回 |
| hepta-ndu/src/modality_portfolio_f32.rs：F32PortfolioLayoutV1::encode；F32PortfolioSessionV1::encode_and_initialize、refine_from_f32 | 真实 F32 binding/stem/shared Encoder 返回进入四个带来源的 Q24 latent；refine 按原 phase，只替换选定 slot，其他 slot/provenance 保留 | 没有从连续参数到实际状态更新的导数；Q24/整数截断与 digest/StableId 状态不能自动当作可微状态 |
| hepta-bellman-operator/src/joint_world_model.rs：fit_joint_transition_model、predict_joint_transition | 对完整 (state_id,action_id,next_state_id,exact outcome) 原样本分组；不可变模型返回 exact counts 与来源；未知 pair abstain | 查询键是离散 StableId，拟合是经验计数；没有 latent→条件概率 Jacobian、score、参数化 reset/duration law |
| hepta-ndu/src/riccati_joint_model.rs：evaluate_joint_counted_riccati_metered_v1 | 从不可变模型正常 predict，核来源/完整 continuation；收费在 clone/read 前；调用原 counted kernel | 没有行导数或训练目标回传；detached prediction 只是报告 |
| hepta-ndu/src/riccati_counted_law.rs：evaluate_counted_riccati_v1 | exact counts→向外 Q32 mean→原 Q38 exp40/Q48→Riccati；费用仅在终端净值 | 没有 mean/logE 的反向数值包围 |
| hepta-ndu/src/riccati_graph_solve.rs：run；riccati_graph_episode.rs：EpisodeRiccatiGraphV1::solve | 完整有限公共 DAG 反向求值；共享 child 计算一次；原 strict 判定；完成态私有、同全局工作账户 | 没有从 root 向共享 child 累加的 cotangent 输出；这就是本次增量 |
| hepta-neuron/src/head_learning_contract.rs：HeadStatisticsV1::from_rows、merge_exact | 有界 Q24 Gram/RHS、样本去重及语义绑定 | targets 由外部提供，不自动等于全局 NDU credit |
| hepta-neuron/src/plasticity/temporal_credit.rs：accumulate_temporal_credit_q24 | 动作/反馈对齐；eligibility×modulator；裁剪、L1 投影；未来反馈隔离 | eligibility/modulator 自身的模型 Jacobian/全局目标正确性尚由外部提供，文件明确 shadow-only |
| hepta-neuron/src/cell_update.rs：CellUpdatePortV1::propose、propose_cell_update | 核不可变候选版本、dataset/credit/mask 和申报预算；不采用 live 权重 | credit_profile_digest 不是梯度证明；没有具体 NDU learner、真实 backward 或候选总体 NDU 验收 |
| hepta-ndu/src/covariance.rs：solve_backward_regression | 解 ZΣ=B；输出 utility×driver 的原增量坐标系 Z；条件数/残差诊断 | Z 不是参数梯度，没有到 Encoder 权重的链式收缩 |
| hepta-ndu/src/recursive.rs：evaluate_recursive_utility | 有界 Q32 affine discounted 路径递推，明确 zero-noise、非 learned FBSDE | 与 canonical Riccati 不同，不得用它替代当前全局效用 |
| hepta-ndu/src/sngr_graph_shadow.rs、sngr_affine_shadow.rs | 分别为 additive synthetic DAG、零噪声 affine shooting reference | 源注释明确不实现 nonlinear NDU/learned stochastic solver，不是缺失 backward 的替代品 |

核心 HeptaNeuron 文件的固定 Git blobs：
shared_encoder.rs de693d7e60bbee25ce132f63c6c93d643e65f5a7；
head_learning_contract.rs 591b360f9a251b9a7965cecd6afcc26879241e76；
cell_update.rs 98450a43ac2306f79dfe309628be23108f020094；
temporal_credit.rs 4fa8526ddc0de488366f243de065049d5e11c4aa。
joint_world_model.rs 仍为 3b2712484c257e5ae2d61fb57fa523c6669e0cd3。

## 四、为什么不能把 Z 当训练梯度

当前 ZEstimateV1 注释和 solve_backward_regression 的方程都是 ZΣ=B，行数是 utility dimension，列数是 innovation/driver dimension。它刻画回归到观测增量上的敏感度，不是某个参数块的导数。

即使某个另行证明的连续模型满足 Z=σᵀ∇_S V，也仍需状态模型、噪声坐标/尺度与真实参数 Jacobian，才能求 ∇_θ J。σ 可能不满秩，Z 只识别噪声驱动方向；白化转换不会补出未观测方向或 Encoder 权重梯度。当前源码没有将这个缺口自动关闭。

对于 Encoder 初态 X0=E_φ(x) 与状态动力学 X_next=T_θ(X,a,ξ)，全链需要 J 的对状态/终值/law 敏感度以及 E/T 的实际 VJP；若概率变化采用 score 形式，还需共同支持、真实完整条件 law 与可积/可微前件。已有 finite adjoint 证明说明这些数学责任，但不提供真实后端 tape。

## 五、本次最小源增量

新增两个生产文件：
- riccati_graph_credit.rs：从同 Episode 对象的私有 completed progress 产生固定严格策略的全局信用；失败留 prefix、同账户收费及吸收 fence。
- riccati_credit_bounds.rs：只用整数 u128/i128、显式范围证明/checked 保护和原 Q32/Q48 primal 包围，求 F_m/F_logE 与有符号外向乘加。

新增两个 sibling 测试文件，七项固定回归。四个既有文件只作薄 module/export/test 注册。Cargo 与 WorkControl、原 encoder、原 P/owner、原 graph solver 和数值 kernel 均不改。

实际 API：

EpisodeRiccatiGraphV1::continuous_value_pullback(
    &mut self,
    output: &mut RiccatiGraphCreditProgressV1,
) -> Result<(), RiccatiGraphCreditErrorV1>

output 私有非 Clone，单次尝试。成功要求 completed=true；错误原样留 first_error、已完成节点/行/边与 charged_work_units。没有接受可伪造 public prediction/solution 的 constructor，也没有接受 fresh-account 或外部计数器来续算。

坐标输出是 dJ/dY、dJ/dp、dJ/dlogE 的连续模型包围。对可行 law 方向须 Σdp=0；对同模型参数影响的多行必须联合收缩；gross/C 的符号按终端净值分开。没有把 p 与 q=pV 两套坐标混算，没有把源计数拟合当可微模型。

## 六、仍需真实实现的三个接口

1. Encoder pullback。SharedEncoderDriver 当前只有 encode。需要真实后端在一个冻结的、明确连续语义的 forward 中保留可验证参数/输入/generation/tape 绑定，再实现对该 backend 参数块的 VJP。现有 SharedFeatureBatchV1 只含 Q24 输出，不含预量化 tensor/tape；不能只添一个返回任意向量的 trait 就称已实现。
2. 状态/条件 law pullback。当前 JointWorldModelV1 是离散经验查询表。需要声明参数如何改变真实初态、转移、公开信息、终值、费用或时钟，并提供相应 JVP/VJP/score；未知支持、first-passage/reset 和不同 filtration 需沿已有 coupling/边界合同处理。
3. 参数采用。现 CellUpdatePort 提案仍需冻结候选、实际 native 格式、完整风险/NDU 验收与原授权版本切换。降低某个 surrogate、得到本 cotangent 或持有 credit digest 都不是采用许可。

这些接口是后续设计位置，不是本候选偷偷加入的假成功路径。未来可以先选一个已知、真实可微的小生成动力学后端验证整链；但本次没有运行该实验，也没有借 controller 更新声称训练四模态基础模型。

## 七、范围与复核状态

当前只进行了源码读取、文稿推导、候选文本构造和静态 patch/pin 检查。新七例未编译/执行；正常门请求须经 Root 完整源码与预算审阅后才冻结派发。源对象可作为独立小增量候选，不覆盖 52 源分支；若其并行改动涉及共同注册点，后续由 Root 按确切新父机械接合。

初次读取旧审计的 metadata hash 调用误将字符串而非 UTF-8 bytes 传给既有 SHA helper，随后按原字节纠正并核同 Root pin；原文未变，无科学/候选入口执行。这一静态记录随包保留。
