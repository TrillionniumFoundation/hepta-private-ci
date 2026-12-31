# 源映射、查重与从四原子端点到动态输出组合的剩余接点

本轮限定只读现有研究与实现，没有运行模型、编译 Rust、执行旧测试、训练或风险求根。完整读了 READ_SOURCES.json 的 17 件；该文件记录实际字节数、SHA256 与绝对路径。观察到本地 repo HEAD 为 c11481263abbf48c01b4b5ae5c928df5b2810f0b，但工作树不被假定干净，也不被称为远端最新 main。对新目录外的用户文件没有修改。

## 1. 已有理论足够明确，不能重复计为新闭合

以下相对路径均位于 research/ndu_completion_20261219/：

| 完整读取的来源 | 已有结论 | 本轮处理 |
|---|---|---|
| continuation_theory/MERTON_RESOURCE_CONTROL_ZH.md | entropic HJB、预算 shadow price、独立时间分配的顶点策略、SPD 二次投影与 simplex KKT、条件 residual 值差 | 不再以基本 KKT 为新结果 |
| conditional_bridge_20261219/MERTON_RESOURCE_ALLOCATION_ZH.md | 区分真实 payoff 暴露、独立样本数、花费比例与工作时间；Gaussian 条件组合；整数预算反例 | 不能统一叫 portfolio 后套同一公式 |
| continuation_theory/GENERATIVE_PORTFOLIO_PROTOCOL_ZH.md | 完整公开历史、未知语义 belief、真实生成/精修/停止及成本；有限 entropic Bellman | 真实动作核和在线可见信息仍是必要接口 |
| conditional_bridge_20261219/DYNAMIC_PORTFOLIO_ZH.md | 共同风险时钟、逐生成动作合法配分修正、精确边占用梯度；context CE 与均值不同 | 不重复训练梯度主公式 |
| continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md | 多结果单调性 sharp 条件、一般 recursive 误差非单位传播、不同偏好 profile 不可交换 | 本稿固定已选 χ²-simplex profile |
| conditional_bridge_20261219/GENERAL_RECURSIVE_NDU_ZH.md | 全状态 SDE/BSDE、encoder 初值伴随、反馈 reduced derivatives、控制扩散项与 Q 的完整交叉 | 不把当前 critic AD 当真实 credit |
| conditional_bridge_20261219/MODEL_AND_STATE_ERROR_ZH.md | entropic TV 联合核误差、encoder 纤维直径、真实全历史与编码策略差、critic/model 分拆 | 新增 L²/W2 路线，解决 TV 对连续位移可恒为 1 的问题 |
| main_integration_20261220/ENCODER_STATE_SUFFICIENCY_ZH.md | 仿射 NDU 的折扣推前次概率、必要充分交换条件、reward/clock/联合核误差 | 不声称重构良好便是控制充分 |
| continuation_theory/CONTROL_THEORY_ZH.md | 随机路由与同时配置不同，量化风险，失败额度与有限计划前沿 | 不把输出概率当资源动作 |

另外完整复读了已保留的：
- ndu_r372_dynamic_actor_envelope_v1/ACTOR_LAW_CURVATURE_ZH.md；
- 同目录 COMPLETE_Z0_ACTOR_CONTRACT_ZH.md、ENDPOINT_RESIDUAL_GATE_ZH.md；
- ndu_r372_probability_endpoint/probability_interval_v2.py。

已有动态 actor 稿已处理 nominal p 与风险 q 的区别、完整 Z₀ 交叉、非零 critic 误差、分段曲率、端点 residual 以及巨大 body 界不能自动给有用步长。本次新证明不重复这些；它给完整 joint-law 误差一个无概率 floor、可由配对 readout 矩实现的入口。

## 2. Rust MP1 的真实职责

完整读 codex-rs/hepta-ndu/src/ 下 modality_portfolio.rs、modality_portfolio_protocol.rs 及两份 tests。源码和测试都表明：

- Owner 的输入是 caller 提供的五个数值：Emit 与 Text/Audio/Image/Video 的 Refine；owner 不计算 Bellman、联合生成核、语义 continuation 或神经梯度。
- 固定 profile 预算 351232 MAC，初始化 3584，四 decoder 总和 330240，每次 refinement 8704，最多两次；这正好保留两次 refinement 加 emit。它不是任意连续 allocation simplex。
- Ready→AwaitRefinement/AwaitOutputs→Ready/Sealed 的状态、version、digest、未选模态不得改动、实际输出确认等约束是真实实现；digest 与实际参数/输出的绑定也不证明隐藏状态充分或价值正确。
- 所有表项有限、成本精确、菜单完整。不可行动作值须为 0；策略模式还可强制 Clean/Committed。不能把这里的值域当数学无约束控制。
- 按固定顺序用 f64 的 best.value+1e−12 处理近似并列。它不是理想 exact argmax；给定 η 需覆盖真实机器加法/比较，不能直接把所有尺度下的真实 gap 定成精确十进制 1e−12。
- 协议是受限 MP1 TSV，行长 4096、未完成 EOF 拒绝、session/version/动作确认都绑定。测试校验这些 owner/协议性质；本轮没有运行测试，也不把其源码断言当新的 PASS。

因此最小生产接合是：为五个值提供同一版本的真实 joint backup 及逐动作误差，并将实际选择 gap η 与预算/执行反馈合在一起。若未来要连续同时分配资源，需要新的 action 型别和真实联合执行核，不能只在 caller 侧换一个权重数组。

## 3. 拟议 sqrt Hamiltonian 的有效范围

对明确给定 C⪰0、κ>0、β≥0 的子问题
H(a)=rᵀa−β(√(1+aᵀCa)−1)−κ||a||²/2，
其 Hessian 为
−κI−β[C/s−(Ca)(Ca)ᵀ/s³]，s=√(1+aᵀCa)。
括号矩阵 PSD，因此在紧 convex simplex 上唯一最优并满足 KKT。这个数学事实可用，但已有研究已覆盖相关凸优化结构；它并未证明真实生成器恰有该 Hamiltonian。

若真实 σ(a)=Σa_mσ_m，完整 HJB 还有
½tr[σ(a)σ(a)ᵀD²V]，即动作二次矩阵
D_mn=tr(σ_mσ_nᵀD²V)。
C_mn=(σ_mᵀ∇V)ᵀ(σ_nᵀ∇V) PSD，不代表 D 可删。一个充分凹性条件是 κI−D 正定；有 baseline σ₀ 时还要保风险中的 affine offset 与二阶交叉。

精确反例：一维 σ(a)=a、V(x)=x²/2、x=0、r=0、κ=1/2、a∈[0,1]。此处 C=0，而 D=1。删去 continuation Hessian 得 −a²/4、选 a=0；完整局部项为 +a²/4、选 a=1。故“C PSD + κ>0”不能单独支持真实 HJB 的强凹性。

独立工作时间 σ_m√a_m 产生仿射方差，也不是 aᵀCa。sqrt 风险的负平方根对这种仿射方差反而是凸项。decoder nominal 概率 p 则另有已证固定 payoff 下 F̃ 对 p 凸的性质。以上三种变量不可交换。新增二次正则若不是真实费用，应承认修改目标，不为迁就 interior portfolio 而免费加入。

本轮因此选择更强的实际缺口：真实 joint law/encoder 误差怎样进入同一递归目标，而非新增一套已经知道怎么做的 KKT 测试。

## 4. 本稿新增的可核连接

NDU_JOINT_COUPLING_ERROR_ZH.md v1.1 已完整证明：

1. 在两边完整 joint law 的任意 Γ 上，风险密度 lifting 保持 χ²/payoff/penalty；conditional expectation compression 用 Jensen 降 χ²，penalty 非减保证风险等价。两方向均证明，不要求概率 floor 或相同支持。
2. D 为两边完整 readout 差时，
   m−β√δ·sd(D) ≤ R_P(Y)−R_P′(Y′) ≤ m+β√δ·sd(D)；
   再得 √(1+β²δ)||D||₂。标准 Borel/L² 及相容 Polish 度量明确。
3. 完整 joint reward/cost/discount/next-state 的耦合给本地 b；参考 backup 残差 ρ、实际 action gap η 另列。
4. 有限全历史树中 e_k=b_k+ρ_k+α_kγbar_k e_next，a_k=η_k+α_kγbar_k a_next，部署相对真实全历史最优损失≤2e₀+a₀。
5. 风险比较的 L² 因子不重复乘到统一 continuation 误差上。STOP 单列，setup/outer h 依原层次保留。
6. 四原子人工 payoff、原未截断 profile、mean conditional 与 mixed-law NDU、硬预算与语义门均保持不同范围。

这些结论没有代填未知自然语义 Lipschitz 常数，也没有将经验样本矩当作真总体矩。有限菜单使用完整手工有理 law，只资格数学接合，不产生自然模型质量结论。

## 5. 从已合格端点到原目标的最小实际差距

“已合格四原子端点”在本轮是 Root 给定的已完成前提，本轮没有重跑或重新审计其实际原件。它已经提供一套固定 native 参数端点→十 logits→定义的联合 law→人工 payoff 的有效计算链。

剩余接点不是把这四个 payoff 改名为四模态：

- **输入/状态：** 同一多模态 context 的公开内容、mask、hidden/body/age、belief、真实预算与 STOP 型别必须进入完整初值和后续更新；少量 readout features 不自动充分。
- **动作/核：** 至少两个真实可执行且确实能改内容的 generation/refinement/allocation 动作；联合核包含输出、费用、耗时、失败、反馈和下一状态。
- **评价：** 固定语义质量与跨模态一致性/完成约束，有独立评估；人为线性二元 payoff 不外推自然媒体质量。
- **误差：** 模型与真实过程的 Γ 或其 moments 对有关历史与全部候选动作覆盖。参考 critic 精确只控制模型内部残差。
- **优化：** 控制问题内层误差与 encoder/decoder 参数更新分开。端点改善、近似策略最优和全局网络最优是三种结论。
- **部署：** 将 b/ρ/η 接到 owner 实际值来源、成本和输出确认；存在概率小的非法动作仍须结构拒绝。

因此主文改善了一个方法论 blocker：把连续状态误差与当前风险偏好相接的合法路径。真实联合核、语义 readout 和全动作覆盖仍需实际来源，不能以条件定理宣布已经闭合。

## 6. HIA 与相关外部论文的范围

HIA 有用的下一小核是有限 Γ 边际/非负检查、中心化矩、向外 sqrt 包围与误差递推。它们对应本稿严格公式，不承担未知媒体语义、decoder law 或全局学习的证明。现有 MP1/HIA 动作选择器也不因此升级为完整 NDU 求解器。

本轮读取两份官方摘要页面：
- Han–Razaviyayn–Xu, ICML 2025, “Stochastic Control for Fine-tuning Diffusion Models: Optimality, Regularity, and Convergence”：https://proceedings.mlr.press/v267/han25g.html
- Albergo–Boffi–Vanden-Eijnden, JMLR 26(209), 2025, “Stochastic Interpolants: A Unifying Framework for Flows and Diffusions”：https://www.jmlr.org/papers/v26/23-1605.html

对应官方 PDF 的工具读取返回 internal error，未取得其完整假设与证明。摘要分别描述线性动力学控制/KL regularization 的 PI-FT，以及 stochastic interpolants 的 transport/Fokker–Planck 与二次训练目标；这不授权将其全局收敛结论移用于这里的 sqrt/χ² recursive 目标、HCSN reset 或任意非凸神经参数。本稿不依赖两论文的定理，也不将仅摘要阅读称为全文审查。
