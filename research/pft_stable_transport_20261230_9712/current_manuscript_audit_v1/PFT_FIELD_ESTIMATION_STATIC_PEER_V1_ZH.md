# PFT field-estimation 与 controlled fluctuation：固定提交独立静态审阅 V1

## 结论

受审仓库为 TrillionniumFoundation/hepta-papers，固定提交 b7d754cd9549595dda77432accbc3c9d0a62b87b。本轮完整审阅 appendix/08_field_estimation_geometry.tex，以及 sections/02_framework.tex、05_feedback_control.tex、05_observation_estimation.tex；按依赖读取 sections/03_analysis.tex 与 appendix/01_proofs.tex 的指定小节。没有把取得的 30 份源文件称为全篇审完，也未重复 root 对全耦合 FBSDE appendix/02 的审阅。

**这些结果支持“已知训练系统上的局部随机控制与降维误差核算”，不支持“只知道大模型输入和答案就反推出全部权重”，也没有建立一般去中心化无 BP 编辑方法。** 本轮没有发现指定主定理在其明示假设内的实质代数或概率证明错误。关键障碍是强结论需要的前提没有由 input / answer 提供；终端目标的类型也不同。

有三条特别重要的边界：

1. 正则二次跟踪是软目标。即使精确求出论文的一步最优控制，终端残差一般仍非零。
2. controlled-fluctuation 极限固定维数、梯度总体、batch size 和有限时间，并令 h→0；控制只改变 O(√h) 的局部波动，不能据此承诺任意尺度的全权重重构。
3. 弱收敛不自动给一般非线性观测的二次期望成本收敛。下文给出满足该 CLT 全部条件、但平方场成本发散的符号反例；这是对额外推论的限制，不是对原定理的反例。

本轮仅静态阅读、符号证明、身份核对和文档封存。新数值、图、模型、求解器、测试、云执行、Git 修改均为 0。原论文未改。

## 1. 精确来源与阅读范围

|文件|完整字节身份 SHA-256|本轮范围|
|---|---|---|
|appendix/08_field_estimation_geometry.tex|cc9ba54fb8a31e9095c1d1c1794886d2e77ec045524851091f1499dec5faf442|625 行全文；27026 B；Git blob 6d3dd87f2ac12c6aa41662524e6fc91fcb4751e6|
|sections/02_framework.tex|1a4778dfcf194e1a8eda5130e572c7876a3839f42bf185e9d6266dbab7f9185e|104 行全文|
|sections/05_feedback_control.tex|1e6051a19cc18d2e409be7ca3ff467cb1b324b4e09c3da74133ad1223d4623ff|203 行全文|
|sections/05_observation_estimation.tex|7718576f8260c3bfcacd1eaae4f2982bc081418f14af6e04dbb25cf48117f81c|50 行全文|
|sections/03_analysis.tex|3ac54c32c3a08450e1ae9f05086238a0d4710ffc084ef7fe8db6e07f24992f34|有限 Bellman/adjoint；nonlinear field value identity、budget 与 selection/refresh 接线；非全文审阅|
|appendix/01_proofs.tex|b24c31937addf91da607fc4ce5cd951dbc76c85743835d311adcdfb187ad8a09|finite-value/adjoint；nonlinear-value、rolling-value、finite remainder；common one-step；非全文审阅|

六文件的完整 Git blob、字节与 SHA-256 均同 root 提供的 SOURCE_MANIFEST_V1.json 匹配。完整原件在本包 source/ 中，部分阅读文件保留完整原字节但在 scope manifest 中明确标记。SOURCE_MANIFEST 的 30 文件库存仅为来源上下文，不扩张本轮阅读结论。

固定来源：

- [附录08](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex)
- [framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/02_framework.tex)
- [feedback_control](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/05_feedback_control.tex)
- [observation_estimation](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/05_observation_estimation.tex)
- [analysis](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/03_analysis.tex)
- [相关证明](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/01_proofs.tex)

## 2. 论文实际需要已知什么？

这里的 X_0 是包含参数、优化器记忆和上下文的训练状态，不是用户给语言模型的 prompt。终端 V_T=Φ(X_T) 是未来成本的边界函数，不是把自然语言答案直接写成参数场的边界值。

|对象|论文中的条件或取得方式|单个 input / answer 是否提供？|
|---|---|---|
|完整状态 X=(U,M,C)|所有改变的参数、momentum/Adam moments、未来采样所需上下文|否|
|训练更新 Ψ、损失与梯度 marks g_i|声明的优化器、loss、数据总体和采样法则；自适应优化器需完整非线性更新|否|
|参考轨迹 x 或离散均值参考|已知均值梯度 ODE，或已知更新的条件平均|否|
|场 H 与 C=DH|事前固定的 loss panels / 观测图及其导数|否|
|反馈所需 A、F、D、R、Q|优化器 Jacobian、loss Jacobian、Hessian/方向乘积、噪声投影|否|
|初始/占用分布与滤过|当前状态、参考、观测到达、动作选择、下一 fresh minibatch 的先后关系|否|
|成本 Φ、r、λ、h 与控制空间 B|额外选择的目标、尺度、允许干预方向与代价|答案最多参与指定目标；其余不是由答案推得|
|误差与可信接受门|实际条件均值/协方差、模型残差、估计置信事件、实际参数/原模型复核|否|

论文把这些信息的用途写得相当明确：梯度来自声明的 token loss，方向 Jacobian/Hessian 产品由 AD 取得；reference、observation、derivative 和 execution 均应计成本。把这些条件隐藏在“parameter field”或“boundary condition”名称后，不会消除它们。

## 3. Controlled fluctuation：证明成立，局部尺度必须保留

受审定理 pft:controlled_fluctuation 的对象为

U^h_{k+1}=U^h_k−h ĝ_{k+1}(U^h_k)+h√h B(t_k)α(t_k,Z^h_k)，
Z^h_k=(U^h_k−x(t_k))/√h，  ẋ=−ḡ(x)。

它固定有限 T、参数维数、有限总体 g_i、概率 p_i 和 batch size b。minibatch 跨时间独立，且独立于初始状态。B 有界连续；α 在时间连续、在状态统一 Lipschitz 且线性增长；ḡ 的前两阶导数有界，中心化 g_i−ḡ 及其一阶导数有界；Z_0^h→Z_0 于 L⁴。

### 核对结果

原证明的关键尺度正确：

- 参考 ODE 单步误差 O(h²)，除 √h 后为 O(h^(3/2))。
- 均值梯度 Taylor 非线性余项为 O(h^(3/2)|Z_k|²)。
- 归一化噪声增量为 −√h ξ_{k+1}，条件二阶矩 O(h)、四阶矩 O(h²)。
- 一共 O(1/h) 步，余项总期望 O(√h)。
- 离散 martingale maximal inequality 与 Gronwall 给统一四阶最大矩；bracket 收敛到 ∫Σ(x_t)/b dt，Lindeberg 四阶上界为 O(h)。

因此极限的扩散协方差 Σ(x_t)/b、漂移 A_tZ+Bα、A_t=−Dḡ(x_t) 正确。扩散矩阵只依赖确定性参考时间，驱动噪声是加性；这使证明中用连续驱动路径与 Gronwall 作解映射成立，不存在把一般乘性 Itô 解映射误当一致拓扑连续的错误。联合初始状态由其与 fresh marks 的独立性、L⁴ 收敛和 martingale CLT 接线。

H 的局部 C³ 条件在紧参考管内给 Taylor 界；归一化余项 O(√h sup|Z^h|²) 依统一四阶矩在概率中消失。局部延拓对弱极限无影响，离开固定管的概率趋零。这个结论不是全空间非线性 H 的矩估计。

### 不能从它推出什么

定理结论是相对于事先给定均值训练轨迹的局部波动极限。其矩估计明确给出

||U^h−x||_{L²/L⁴,max}=O(√h)。

在 O(1/h) 步内，每步 h√h 的有界尺度反馈总作用仍在 √h 阶。任意 O(1) 的额外权重位移、维数随 h 增长、batch size 随 h 改变、不同 curriculum 或 Adam/momentum 极限，都不是这条定理已经证明的对象。论文对 momentum 采用完整有限步 tangent，而没有凭此 SGD 定理自动给 Adam 连续极限。

它也没有给固定实际 h 的有限样本误差常数、任意目标的可达性或全模型编辑成功率。渐近 h→0 不能替代一次实际存储字段与原模型端点核验。

## 4. 投影闭合：是信息条件，不是压缩后自动成立

有限步恒等式为

Y_{k+1}=F_kY_k+D_ka_k+C_{k+1}d_k+C_{k+1}w_{k+1}+R_kZ_k^X，

F=C_{k+1}AC_k†，R=C_{k+1}A−FC。该式没有近似。忽略 RZ 才产生降维模型；q_k²=||Rm||²+tr(RSR^T) 是实际策略占用分布下的平方残差，不是仅从场维数小就获得的保证。

连续情形 M^C=Ċ+CA，F=M^C C†，R=M^C(I−C†C)。在全行秩、最小奇异值统一正下界以及 field-feedback α(t,CZ) 下，R=0 等价于 M^C 消去 ker C，也等价于所有同场全状态有同一瞬时投影漂移。噪声 CG 在该极限只随时间变化，故闭合条件没有漏掉隐藏状态依赖的扩散项；若换为一般状态依赖扩散，这条判据就不再充分。

同 Brownian 路径、同初始场和同反馈的比较里，噪声恰好抵消。Lipschitz+Gronwall 给路径积分界，再用 Minkowski 得

||sup_t|Y_t−Ỹ_t|||_{L²}≤e^(aT)∫_0^T||R_tZ_t||_{L²}dt。

原文的代数与方向正确。q(t) 必须在被评估策略的真实完整状态分布上取得；不能拿另一个 nominal occupancy 直接替代。

### 同场并不充分的精确反例

取二维确定性状态，C=(1,0)、A=[[0,1],[0,0]]，无控制和噪声。两个状态 z=(0,1)、z'=(0,−1) 有相同场 Y=0，但下一瞬时场导数分别为 1、−1；此时 R=(0,1)。这个反例不需要任何数值运行，展示了“可观测 field 相同”不等于“未来训练可由 field 决定”。

论文的 momentum obstruction 正是这一现象的具体优化器版本：loss-only C=[J,0] 丢失记忆，残差含 −hρJ_{k+1}。增加 projected momentum 改善信息，但剩余参数方向仍须核 RZ；没有证明加入两个记忆坐标便总能闭合。

连续成本传递段显式要求 Lipschitz charges。原先的二次跟踪成本不是全空间 Lipschitz；套用该段需额外有界状态或矩/差平方估计，不能略去这一条件。有限步 nonlinear-value 恒等式则另有明确可积性前提，可按其自身条件使用。

## 5. Paired observation：正确且有用，但不生成未知导数

F_k^- 包含当前完整状态与参考，之后再 iid 抽 I_j；相同索引在 u、ū 两处使用。条件独立给出无偏性及

V=Cov_I(ℓ_I(u)−ℓ_I(ū))/(n_obs h)。

由沿线积分和 Cauchy–Schwarz，任意方向 a 的方差上界为

||u−ū||²/(n_obs h) × ∫E||J_I(ū+t(u−ū))^Ta||² dt。

因此在局部 √h 位移下，方差阶为 1/n_obs；在参考处精确为零。证明正确。实际模型若有 dropout 或其他额外随机性，须把这些随机源也固定、成对耦合或纳入 I；仅相同 token window 而用了不同随机图，不能期待参考处零方差。

K、v、B 事前固定，且观测误差条件中心化，保证 effort 的交叉项消失，额外 effort trace 正确。对 nominal affine 最优 gains，Bellman square completion 给

J(π_obs)−J(π*)=(1/2)Σ E^{π_obs} tr(W K V K^T)。

这个式子已经包含噪声对后续占用状态的改变，不能再重复加一次“传播成本”；也不能把它改成在无噪声轨迹上计算。下一 transition 的条件矩必须在动作选出后仍满足模型；若把同一随机 batch 同时用于选择动作和更新而破坏条件中心化，需要重新计算。

该方法测量 field 可以只用成对 loss forward；梯度范数只出现在理论方差界中。但后续控制的 Jacobian/Hessian/动力学系数仍需另外取得。reference panel cache 的首次构造与失效刷新也不是零成本。“成对观测可无梯度”不等于“整套编辑无需导数”。

## 6. 信息分解、系数与矩误差

### 仿射信息分解

\hat Z=m+SC^T(CSC^T)†(Y−Cm) 是最优仿射预测，不必等于一般分布下的 E[Z|Y]。原稿只对 affine rules 断言正交分解，并另行说明一般可测规则使用条件期望，区分正确。

CSC^T 奇异时，零方差方向使 SC^T 对应方向为零，保证 normal equations；S⊥ 为未解释协方差。正交交叉项消失，trace(WK*S⊥K*^T) 形式正确。这反而定量说明：若被忽略方向影响最优动作，低维 field 必须支付信息损失。

### 系数 residual 展开

实际与 nominal affine conditional means 为 Ty+b、T̂y+b̂，固定策略和数组、共同初始 law 与 charges。代入 quadratic nominal value 后，L、t、ζ 的三项展开正确，尤其保留 ΔT^TPΔT/2、ΔT^TPΔb、ΔT^Tℓ 和 covariance trace。raw second moment M=E[YY^T] 不是仅 covariance；均值平方不可丢弃。

E R=tr(LM)+t^Tm+ζ 和 J−Ĵ=ΣE R 使用实际 occupancy。误差 envelope 按 operator/nuclear 对偶和 Euclidean Cauchy–Schwarz 成立，包含系数误差与矩误差的交叉上界。该公式的输入是可靠的 ε_m、ε_M、ε_L、ε_t、ε_ζ，并没有从一对模型输入输出自行估计这些量。

增广矩递推 M̄_{k+1}=T̄ M̄_k T̄^T+Q̄ 与其误差递推正确，前提是所声明的 fixed affine arrays 和 conditional-centered innovations。若 paired V 随实际状态变化、系数在线拟合或采样 law 变化，不能直接把这条固定 Q/T 递推视为新情形的精确公式；应在相应条件矩/增广状态内处理，或明确作为 nominal 近似并记残差。

同时置信事件须覆盖所有时间、矩/系数及被选择的策略；事后挑最好的候选会改变所需统计保证。论文要求 independently justified simultaneous bounds，但没有在这些命题中免费提供它们。

### 非线性与 refresh 接线

nonlinear-value 恒等式用完整 X 条件均值/协方差计算 quadratic-value 差，然后 telescope，证明成立，且不要求 Y 本身 Markov。random-Jacobian 项 (Dψ−E Dψ)Z 在有限更新余项里明确保留，均值梯度被精确微分并不能删去它。

rolling-value 的 Δ_k 是新设计 value 与旧 forecast 在同一实际完整状态上的差；符号为加号，telescoping 正确。刷新参考、重拟合系数、改变 field 不能继续使用“固定 nominal arrays”而略去 Δ_k。评估这些真实 residual、refresh 和占用矩本身有成本。

## 7. Geometry 与注意力不变性

满行秩 C 时，(TC)†=C†T^-1，故 F'=TFT^-1、D'=TD、R'=TR。与 G'=T^-TGT^-1、K'=KT^-1 一起，保持物理动作、metric norm、tracking charge 和 residual；value 系数的协变变换正确。rank-deficient 时不能无条件重算 Euclidean pseudoinverse 并期待任意非正交 T 下同样结果，原稿已明确限定这一点。

标准注意力的 W_Q→W_QA、W_K→W_KA^-T、W_V→W_VB、W_O→B^-1W_O 保持两个产品和输出。RoPE 条件要求 A 与实际相对旋转可交换，证明正确；cI 总满足该条件。bias 也要同步变换，整个 optimizer trajectory 要把 Ψ 与记忆一起作共轭运输，普通 Euclidean SGD/Adam 不会仅因函数不变就自动沿同轨迹。

这对“仅凭输入输出识别全部权重”构成明确障碍：即使所有输入的实数函数相同，仍可有不同的 Q/K、V/O 因子。一个 gauge-invariant field 可避开部分坐标选择，却不恢复 gauge 中的历史权重。

此外，两个 operator Frobenius energy 标量不是完备的函数标识。精确例子：一维 head 取 M^{QK}=1 或 −1，M^{VO}=1，两项能量均相同。对两个 token X=(0,1)^T，第二行输出分别为 e/(1+e) 与 1/(1+e)，函数不同。故“invariant”不能升级成“由这些 field 值唯一确定模型”。原命题没有作这种升级。

## 8. 两个应保留的严格反例与最小修补

### 8.1 精确最优跟踪不等于精确终端

论文一步问题是

min_u ½||μ+hJu−r||² + (hλ/2)||u||²，h,λ>0，

其正确最优解为 u*=J^T(λI+hJJ^T)^-1(r−μ)。令 e=r−μ，则该 local model 的剩余目标误差为

r−(μ+hJu*)=λ(λI+hJJ^T)^-1e。

只要 e≠0，正 λ 下一般不为零。取 J=1、h=λ=1、μ=0、r=1，最优 u*=1/2，端点为 1/2。这个完全可达的一维例子已说明“解了 backward / Riccati”不等于“答案硬边界被满足”。

最小修补不是改错公式，而是明确 objective 类型：如果任务要求精确端点，应改成可达性约束下的 constrained minimum-effort / QP，并独立证明/核验非线性余项、存储与真实模型目标。若保持软跟踪，就报告剩余残差及 effort 取舍。已审的 Gramian / 固定独立输出头方案属于另一种明确受约束问题，不能悄悄当作本文 soft problem 已经做到。

### 8.2 CLT 的弱收敛不能单独转成平方成本收敛

取一维、g_i=0、B=0、α=0、x_t=0，固定有限总体与 batch。令初始

Z_0^h=h^-1·1_{A_h}， P(A_h)=h^5，

独立于所有 marks。则 E|Z_0^h|⁴=h→0，满足 L⁴ 初始条件；整个轨迹保持初值。取全局 C∞ 观测

H(u)=u+exp(u²)−1，H(0)=0，DH(0)=1。

罕见事件上 U^h=√h Z^h=h^-1/2，否则为零。该定理的弱极限仍为 Y=0，unscaled field 在概率中趋零；但

E|[H(U^h)−H(0)]/√h|²
≥h⁴(exp(1/h)−1)² →∞。

所有 controlled-fluctuation 的明示假设均满足。这不推翻其 weak-convergence 结论，只推翻“因此任意二次 field cost 也收敛”的额外解释。小概率离管事件对弱极限可忽略，对无界 cost 不一定可忽略。

最小补充是对目标族加入 uniform integrability / 适当增长与矩条件。例如 H 的全局 Hessian 有界时，归一化 Taylor remainder 的 L² 范数由 √h·(E sup|Z^h|⁴)^(1/2) 控制；线性项有统一四阶矩，可进一步处理二次成本。或直接给被使用 cost 的尾部/UI 证据。仅有限 h 的可积性不足以保证 h→0 的期望极限。

## 9. 是否支持无 BP / 去中心化？实际可用部分与缺口

论文确实给出有用的计算缩减：已知 field/intervention arrays 后，small-Riccati 可把 backward factorization 放到 r 维，成本 O(r³+mr²)，仍要形成 D、保留 m×r gain 并应用到参数。其 nonsymmetric field matrix 的可逆证明正确，不应当 SPD 矩阵直接 Cholesky。这个复杂度从“arrays 已给定”开始。

但构造它们仍显式使用 loss Jacobian、mean-loss Hessian / HVP、投影协方差、参考和真实观测；finite adjoint 本身就是完整复合映射的反向链式法则。可以在特定已知模型中用解析导数、forward AD 或方向估计替代某些 reverse AD 调用，但本文没有证明对任意 LLM 全权重这些替代既准确又更便宜。

精确 vocabulary grouping 对固定 backbone/features 下规定的 group-logit adapter 是函数恒等式，故该受限参数化的导数和更新一致；不等于全权重模型更新。其初始化取得全 vocab logits 和 features，以及真实执行的成本仍在。

本轮所审定理没有物理分片训练协议、异步 stale coefficients 的误差定理、跨节点快照/全局端点原子提交或网络性能结果。HIA 可以承载矩阵核、消息和状态检查，但语言本身不提供缺少的系数、滤过一致性、观测、可达性或保护保证。

|实际 blocker|本文已经提供|仍需补全|
|---|---|---|
|端点识别|已知模型上的成本控制和残差身份|输入/答案不足以确定历史参数；需明确编辑目标与选择准则|
|精确终端|soft tracking 解与预测值|硬约束可达性、原模型接受门|
|低维 field|闭合判据与 occupied residual|实际 RZ / hidden-state 与估计误差证据|
|无 BP|可小维求解、可成对 forward 观测|导数/系数取得方法、其完整成本和精度|
|去中心化|分布法则及控制的数学对象|共同模型/参考/时间、真实分片、同步/异步语义和全局提交|
|有限步可靠性|有限-step residual 身份|实际数值常数、统计同时覆盖、存储/量化与 native 验证|
|效率|明确各项成本应计入|按相同目标和精度的完整生命周期测量|

总成本至少区分：参数/optimizer/context 取得；数据与 mean reference；panel cache 与 current paired forwards；JVP/HVP/其他方向估计；Gram 与 covariance/occupancy estimates；backward solve；controller refresh；全参数或受限块更新；真实端点、保护与存储复核；数据传输、同步等待和 runtime 生命周期。不能只把小 Riccati solve 的耗时称为完整训练成本。

## 10. 接纳与修补清单

本轮接受受审范围内的以下条件性结论：paired 无偏与方差/价值 trace；仿射信息投影；固定 affine coefficient/moment residual 及其误差 envelope；带 metric 的坐标协变；适用 attention gauge；固定尺度 SGD controlled fluctuation；continuous closure/transfer；scalar joint martingale rank 判据。后者利用两个系数行的 Gram determinant，构造 predictable 单位方向后由 Lévy 表征得共同一维 Brownian；没有把 forward loading 与 backward value loading 当成同一个数。

没有建议修改这些正确公式。建议为任何面向用户的强结论补三处显式限制：

1. 标明 prompt/answer 与 optimizer state / terminal cost 的区别，说明这是 known-coefficient control，而非从端点辨识未知全权重。
2. 将 soft tracking、hard endpoint、历史参数识别三个任务分开；软目标不能自动报精确答案成功。
3. 从 fluctuation law 推 expected cost 时添加 UI/growth/矩条件，并为实际有限步、估计量与刷新给可核误差和完整成本。

这些限制不阻止继续研究可执行的受限编辑问题；它们限定了下一步必须取得的实际输入与验证对象。当前材料不能把用户提出的整体目标登记为全部闭合。

## 工作记录

六源的身份核验是元数据工作：已观察该进程 CPU 0.002096216 s、wall 0.003057246 s、RSS 10368 KiB；它不是完整阅读、工具、封存或研究成本。本包另记来源前后身份与封存成本。所有源保持原字节，审阅不执行任何科学代码。报告与 read-scope/identity manifest 一同保存 Library，Git 留给 root。

