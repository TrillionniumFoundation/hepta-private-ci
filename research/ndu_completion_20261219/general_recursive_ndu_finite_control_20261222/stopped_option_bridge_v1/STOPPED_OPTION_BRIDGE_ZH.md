# 停止区间、信息流与 reset：有限控制接连续 NDU 的桥接定理

版本 source-only v1。本包不执行候选、H、宿主、HIA、模型或旧资格，不改原32科学实验及任何判据。新有限对照也未运行。本文新增的是**停止区间评价算子的等价条件**，不是再次证明固定有限 DAG 的 backward max。

## 1. 现有结果的边界与本次新增内容

已发表 finite recursive、条件预算、近似改进、critic/actor、two-scale 和 radius 分别解决：给定完整有限算子的控制、根承诺的条件分配、给定算子误差的改进、固定合成 critic 更新、跨参数 epoch 的有证接受，以及静态根样本重加权。[F,B,A,C,T,R] 它们都没有构造真实连续生成片段到那个有限算子的等价映射。

目前缺少的不是又一个 scalar optimizer，而是以下对象：一次生成片段在何时停止、区间内观测如何揭示、driver 如何沿时间累计、资源在每条路径上如何消耗，以及 reset 如何传递续值与已支付账本。相同端点概率、平均耗时甚至相同“耗时/输出/总费用”联合分布，都不足以确定一般递归 NDU。

本包给出四项新结果：
1. 原 NF 无 z 标量 driver 在有界停止区间上的存在、比较、唯一 flow，允许必要的总鞅跳；
2. 用该 flow 与显式 reset 构造有限 option 算子，证明其与受限连续过程精确相等；
3. 一个可检查的 encoder/状态压缩充分条件，以及 affine driver 可直接接已有有限原语的系数式；
4. 三类缺信息反例和一个原 Wε 的条件矩形化反例，全部可用固定有理运算复核。

## 2. 原定义逐项对应

固定内部 NF 稿定义
du=hθ(u,c)dt+σθ^h(u,c)dM^h，u0=φ(c0)；
dV=−[fθ(c,u,V)−λL(u,θ)]dt+dM^V，VT=0。[NF:551–567]
原文此处的 driver 不以 z 为参数。控制 θ 是该固定模型允许的 preference-control；定义系数的离线网络参数 ψ 在本次评价 epoch 固定。

仓内 NDU_FBSDE_SPEC 进一步声明 decoder/终端 G、指定噪声回归、g(y,z)、有限事件及停止/截断记录。[S] 本文先准确覆盖 NF 的 scalar y-only profile；一般 g(y,z) 的扩展条件列在 §10。NF fully-coupled 附录允许 forward 依赖 V/Z，这不在本包定理范围。[NF:1137–1177]

UPA 内部修订稿的明确目标是 additive E∫g，其精确区间算子包含全部获准 within-step controls；非扩张与 UAT 依赖另外声明的充分状态、DPP 和 consistency 合同。[UPA:135–182,201–269,399–458] 这些不能自动转成任意神经递归 driver 或本次有限 option 目录的全控制最优证明。

NF 的动态一致性文字将新 continuation 接到旧前缀积分时，若 f 依赖 V，前缀的 V 也须重解。本包用唯一停止 flow 完成这一步，不冻结旧前缀 driver 值。[NF:819–830; M]
原 internal .tex 不是已取得的 SSRN 初版全文或正式刊发表证明；完整版本/范围见 SOURCE_BINDINGS.json。

## 3. 受控片段与支付合同

固定有限 T、最大 N 次事件、参数/数值/评分/费用/目标 epoch。过滤 (F_t) 满足通常条件，控制只能使用获准公开信息；实际金标可以用于合法离线评分，但不能成为未公开的动作信息。以下停止 flow 的过滤是已声明的评价信息流，并须与控制信息约束相容；隐藏评分标记可在最终终止后揭示而不授权后续控制。若 driver 适应一个更大的隐藏信息过滤，不能直接把它的条件均值当作本文 driver；须另给部分信息评价合同，或保留过滤对及控制不可见性的完整证明。

完整连续状态可写为
S_t=(t, X_t, u_t, cache_t, mode_t, β_t, A_t, I_t, K_t, n_t; epoch)。
β 为剩余物理容量，A 为已累计支付/收益，I 为必要的信息状态，K 为完整策略承诺，n 为剩余事件数。坐标是否可删由后面的等价条件决定，不由名称“encoder”决定。初始 φ/encoder 及输入处理的真实费用在开始时一次登记。

若有限隐藏状态 X 的未来 joint segment law 已证明闭合，公开 belief 可按 π'(x')=Σ_x π(x)P_a(o,x'|x)/ℓ_o 更新，ℓ_o=Σ_x,x'π(x)P_a(o,x'|x)>0；o 必须包括实际观察时序、停止时刻与 reset 信息。零质量支不除法。更一般情形须保留隐藏历史的条件 law；任意神经向量不自动是 π。隐藏累计收益相关的固定 entropic 特例还可能需要原 σ(x)=E[e^{-ηA}1_X|公开历史]，而一般 f 不保证仅 (π,σ) 足够。[M §5] 所有这些量只能由已获准观察更新；不能从未来标签构造。

在事件 σ，选择目录中的一个 option a：其内部适应控制、允许观察、停止规则
τ=min{首次命中 D_a、已声明截止时刻、合法 failure/Emit 时刻}
以及所有输出/失败/reset 路径都固定。τ 必须是相对实际公开过滤的停止时刻，σ≤τ≤T；非终止事件严格减少 n。有限 N 是实际合同，不由“non-Zeno”一词推得；截断未完成轨迹必须有原先声明的终端/failure 值。

物理支出过程 K_{σ,t}=∫σ^t c_s ds+Σκ_j，c_s,κ_j≥0；包含选择、加载、共享前缀、decoder、验证与 reset。每条正概率路径要求整个区间支出及边界费用不超过当前 β。连续非负支出时可用最终总额检查；跳跃费用须在发生前有预约或明确拒绝/终止语义，不能花费后再截成0。共享前缀只支付一次。

在 τ 的已观察结果 e 上，公开更新 S'=R_a(S_{τ-},e)，β'=β−K_{σ,τ}。reset 可以清缓存，但不能无定义地清累计支出、时间、根输入承诺或风险信息。若费用未被公开观察，不能把真实 β 当作控制器已知数：须保留安全支持/信息状态。

定义 Fτ 可测的边界续值映射 J_a(ω,v)，逐 v 保序；在各 option 上统一满足 |J_a(ω,0)|≤J0<∞ 及 Lipschitz 常数 L_J<∞，终止 G 也统一有界。因此有界 continuation 盒产生 |J_a(v_e)|≤J0+L_J max_e|v_e| 的有界 terminal，符合引理1。终止时使用真实 G；普通继续用 J(v)=v；合法 impulse/payment 可用已声明的 J。对一般递归效用，物理花费不自动等于“从 v 减去同一个数”，单位/位置须原合同指定。

本文每个片段的 terminal 是 J_a(V_next)，随后下一片段以 V_next 开始。这定义了明确的 hybrid utility。J≠identity 的 reset 不是原连续 NF 方程凭空包含的功能；若写成一个全局 càdlàg 方程，还须保存对应 impulse/jump 项，不丢掉它们的 bracket 或补偿。

## 4. 原 y-only NDU 的有界停止 flow

固定一个 option 的 forward 和内部控制后，设其实际渐进 driver F(t,ω,y) 满足：
|F(t,0)|≤c0，|F(t,y)−F(t,y')|≤L|y−y'|，均匀且可核；
terminal ξ∈L∞(Fτ)；σ≤τ≤T。forward 不依赖本次待解的 Y。
解定义为
Y_t=ξ+∫t^τ F(s,Y_s)ds−(M_τ−M_t)，σ≤t≤τ，                 (1)
M 是相对完整过滤的平方可积总鞅。若只指定一部分噪声，须写 M=∫Z dW+N 并保留必要的正交 N；不假定指定噪声具有表示性质。

**引理1（存在与唯一）。** 在上述条件及 ξ∈L∞(Fτ) 下，(1) 有唯一有界适应解 Y；M 的增量唯一。记 E^F_{σ,τ}[ξ]=Yσ。

**证明。** 在全部 [0,T] 上将 driver 乘 1_{σ≤s<τ}，terminal 放在 T；τ 后解恒为已知 ξ。取确定性分割，每段长度 δ 满足 Lδ<1（L=0不需细分）。给定段末有界值 ζ，对渐进可测的有界适应过程 y 定义
Φ(y)_t=E[ζ+∫t^{segment_end} 1_{σ≤s<τ}F(s,y_s)ds|F_t]。
conditional expectation 的 sup 范数不扩张，故 ||Φ(y)−Φ(y')||∞≤Lδ||y−y'||∞。逐段 contraction 给唯一解；F(t,0) 有界及有限段数保证有界。取条件期望鞅的 càdlàg 版本并减去 driver 积分，得到适应 càdlàg Y 和平方可积 M。相同 terminal 的两解在每个短段相等，向前段归纳，故唯一；限制到 [σ,τ] 即 (1)。□

**引理2（比较、稳定与停止 tower）。** 同一 forward/option/过滤/driver 下，
ξ≤ξ' ⇒ E^F_{σ,τ}[ξ]≤E^F_{σ,τ}[ξ']；
||E^F[ξ]−E^F[ξ']||∞≤e^{L d}||ξ−ξ'||∞，若 τ−σ≤d。
对 σ≤ρ≤τ，
E^F_{σ,τ}[ξ]=E^F_{σ,ρ}[E^F_{ρ,τ}[ξ]]。             (2)

**证明。** 令 ΔY=Y'−Y，定义
b_s=(F(s,Y'_s)−F(s,Y_s))/(Y'_s−Y_s)，两值相等时取0。
|b|≤L。Λ_t=exp(∫σ^t b_sds)>0，由有限变差乘积公式，
d(ΛΔY)=ΛdΔM。
有界积分因子和平方可积鞅保证停止后的积分是真鞅；条件期望给
ΔYσ=E[exp(∫σ^τ b_sds)(ξ'−ξ)|Fσ]。                (3)
正性给比较，绝对值及 exp≤e^{Ld} 给稳定界。这里不要求 F 对 y 非减；scalar 连续方程与显式 Euler 的比较条件不同。
将原唯一解在 ρ 前后限制，后段 terminal 是 ξ，前段 terminal 是 Yρ；把两段接回仍满足同一个 (1)，唯一性给 (2)。这不是把已求的旧前缀积分固定后换 terminal。□

相同条件下若 F≤F' 逐点，线性化之外增加非负 drift 差，在 (3) 加相应非负积分，得到 driver 比较。严格 terminal 改善在条件正概率上可经正积分因子传播；额外 clip/reset 平台可破坏严格性。

引理涵盖一般过滤上的 y-only driver，包括确定观察时刻的鞅跳。它没有为 z-dependent 跳 BSDE 自动签发比较，也不把 martingale 数值残差设为0。

## 5. 可检验的停止算子充分性

给公开事件历史 h，编码 s=E(h)，option a 的公开后继标签 e∈E(s,a) 有限。定义
B_{h,a}(v)=E^{F^{h,a}}_{σ(h),τ(h,a)}[J_{h,a}(v_{e})]，   (4)
v 是每个可区分后继的 continuation 向量。同一公开后继中的隐藏 atoms 不得选择不同 v 或预算。

**停止算子等价条件**要求对同一 s 的全部合法 h：
- 动作/终止/边界优先级、剩余秩和可实施 successor 映射一致；
- 对整个实际 continuation 盒，(4) 是同一个确定函数 B_{s,a}(v)，且 J/driver/过滤来源相容；
- 全部正支的 path-cost、安全余额和条件资源变换属于同一个已核合同；
- 允许的 continuation 仅用 s 及随边传递的合法承诺，并且这些策略可公开拼接。

这是可证伪的精确条件：一个 v、一个同 fiber 历史对，若 B 不同就否定压缩。检查一个当前 critic 点、常数 v、边际输出或行为策略均不足以证明整盒等价。

一个实用充分证据是完整**filtered segment law**相等：包括区间内每次公开观察的时序、停止时长、forward路径/driver输入、总噪声表示、费用与 reset 的共同条件 law，而不是只保存终端随机向量的 law。原模型的解析不变量可以提供这种证据；有限 phase automaton 可逐 phase 验证。条件随机过程的同 law 必须保留过滤/可观察性，不能把早揭示与晚揭示当成同一次抽签。

**连续 encoder 的一组可检查充分条件。** 在明确不变域上，完整状态 X 满足已知 Brownian SDE；E(t,X) 为 C^{1,2}，且对每个获准的固定 Markov E-反馈内部控制（其额外记忆已加入状态），Itô 得到的投影 drift 与完整 diffusion 矩阵都仅依赖 (t,E,a)。投影 SDE 系数满足使强解唯一/强 Markov 成立的条件。driver、支付率、停止集合、观测、终端和 reset 也都因子化经过该投影；实际未来控制不额外读取被丢弃的历史。则投影给出上述 filtered-segment 等价关系。
证明：Itô 使投影服从同一个闭合 SDE；固定反馈下强唯一性与独立未来 Brownian 增量使给定当前投影的未来过程 law 不依赖 fiber 内原始历史；因子化的停止/支付/reset 保持此结论。引理1的条件期望/Picard 构造只消费该 law，所以 (4) 相同。资源路径同理。□

这组充分条件并非声称现有 encoder 满足：ReLU 非 C² 时需正确的分段/广义 Itô 及可能的局部时项；一般跳过程需额外 jump-kernel 因子化；只比 diffusion covariance 而不绑定 designated-noise 联合关系不能推广到 g(y,z)。finite deadline 常迫使时间/age 留在状态；若随机停止时刻有连续支持且会影响未来，有限状态 quotient 通常不能直接成立，应保留连续时间坐标或另证统一近似误差。hidden成本或累计风险则需要相应 filter，单个平均值不够。

## 6. 精确桥接定理：有限 option-DAG 等于受限连续生成

满足上述停止算子等价条件，有限 rank 的可见增广状态 s（包括条件承诺 b、path余额 β）；有限且非空的**已核** option/child-allocation 目录 C(s)。其任意正支都合法终止或严格降秩。每个目录元素包括真实 child 可行 witness；不把未知条件资源当0。

资源递推使用同一物理 law：
C_s=E[c_a+T_a C_{s'}|s,a]，T_a≥0逐坐标。           (5)
根同 μ 的 moment、−Q、pixel、cost 标记按 [B] 一次定义并运输；一般 NDU 目标 B 与这些资源分开。父门为 E[c_a+T_a b_e]≤b_s，另核每条 path cap。若把完整路径标记直接用条件期望运送，c=0,T=I 仅是该评价坐标的定义，不是物理费用免费。

**定理1。** 每个有限目录 policy σ 的连续片段/边界评价等于
U^σ(s)=B_{s,σ(s)}((U^σ(s_e))_e)；
所有该目录 policy 的最优连续值等于
V(s)=max_{a∈C(s)}B_{s,a}((V(s_e))_e)。             (6)
每个被选策略满足根条件资源与每条正支 path cap。

**证明。** 终端直接使用同一真实 G 和其费用。假设所有较低秩成立。由引理2，对选中 option 的真实连续轨迹，从停止时刻以后得到的 child 值，经过同一 J 后恰为 (4) 的 terminal；唯一 flow 给当前值 (4)。等价条件使它仅依赖 s，即第一式。由引理2与保序 J，B 保序。任意目录 policy 的 child 值不超过归纳最优值，故其当前值不超过第二式；有限菜单的最大动作及已选 child witnesses 可公开拼接，确实达到该值。资源方面，child C≤b_e，T≥0使 (5) 不超过父分配门；path余额逐正支独立归纳。有限秩完成证明。□

有限目录还包括固定有限的承诺分配，因此存在最大值，不需要臆造连续预算 argmax。若允许连续 allocations 或全部内部控制，需要另外的紧性/可测选择/闭性证明；本定理不提供它们。

(6) 的时间一致性保留**同一个已承诺预算状态和参数/目标 epoch**。观察后把 b/β重置为根值，或依据被遗忘信息选择 child，不属于这一定理。只对同一个 option 目录最优；没有证明所有连续可适应控制、所有 decoder 或共享 NN 的全局最优。目录差 Δ_option 必须另给，不把 fixed-policy 参数拟合或结构 UAT 当作其上界。

## 7. affine driver 的最小可实现桥

若区间内 F_s(y)=r_s−λ_s y，r、λ为有界适应过程，与待解值无反馈，定义 D_{σ,t}=exp(−∫σ^t λ_sds)。从乘积公式直接得到
B(v)=E[D_{σ,τ}J(v_e)+∫σ^τ D_{σ,t}r_tdt|Fσ]。     (7)
若 J(v_e)=k_e+d_e v_e、d_e≥0，令
p_e=P(e|Fσ)，A_e=E[1_e(Dk_e+∫D r)|Fσ]，
B_e=E[1_e D d_e|Fσ]≥0，
则 B(v)=Σ_e(A_e+B_e v_e)。                           (8)
这些是 joint stopped quantities，不能用 Eτ 或分别平均的 r、λ替代。p 是物理概率，B_e不是概率；期望费用仍用真实物理 law。

对 p_e>0，把已有 finite step 设置 h=1、noise_dimension=0、r_e=A_e/p_e、beta_e=1−B_e/p_e、gamma=0、relu=[]，得到
Σ p_e[y_e+r_e−beta_e y_e]=Σ(A_e+B_e y_e)。
它的比较括号 B_e/p_e≥0；clip 仅在证明整个相关盒不触发时才是同一个连续算子。零支显式移除；正支成本/时间与完整表示仍须另外保留。不存在新 z=0 的物理噪声断言：此零维接口是只计算已解析积分后的 affine value map，残差不能冒作连续过程没有鞅。

因此可实现的最小修正是增加 stopped-flow 系数/边界/时序的证明材料，再用原 finite step 计算值。其 beta 是**已积分折扣**1−B_e/p_e，不是把连续 λ直接当 Euler beta。一般非线性 F(y) 没有这种有限 affine 系数压缩；须保持分段算子或有效全盒误差，不能强塞进同一表。

## 8. 两个端点不足反例及 reset 对照

### F1：first passage 与平均耗时

一个隐含阈值时钟以速度1运行，只有到达时公开停止。option D 的阈值恒2；option R 的阈值为1或3，概率各1/2。相同终端输出0、相同 reset 标签；Eτ=2，支出率1所以期望支出也同2。T=3，F=log(2)(1−Y)，terminal0。此 driver 是 NF literal y-only affine 子类。
(7)给 D值1−2^-2=3/4，R值1−(2^-1+2^-3)/2=11/16，差1/16。
把随机时长换成其均值会错给 R=3/4。若 path预算2，D合法，R的τ=3正支非法；平均支出相同不能救它。fixture用 quarter资源单位、原 finite step 2次合法映射和1次指定预算拒绝；无数值 exp/log。

### F2：耗时/端点/费用全部同 law，信息时序仍改变值

σ=0,τ=1，X为0/1各半，terminal X，费用均固定0。
F(t,y)=0(t<1/2)，F(t,y)=½clip_[0,2](y)^2(t≥1/2)。
该 F 全局 Lipschitz（常数2）且 F(t,0)=0；这里只是定义的合成费用0，不是生产未知收费置零。
后半段内未触 clip 的精确 backward ODE map 为 Φ(x)=x/(1−x/4)。
早揭示：X在1/2公开，Y0=EΦ(X)=2/3。
晚揭示：X仅在1公开，Y0=Φ(EX)=4/7；T的鞅跳必须保留。
两者同 endpoint joint law，差2/21。常数 continuation 时两个算子相同；v=(0,1)即能区分，所以只核常数/一个 critic 点不够。参考还核 Φ_{1/4}∘Φ_{1/4}=Φ_{1/2}，并拒绝离开该闭式有效 clip 域的调用。

### F3：reset 只清 cache，保留真实时间和剩余容量

初始 T=3，path容量13/4。scout在时刻1或2各半首次命中；支出等于经过时间，并在边界另支付 reset 1/4。reset 把缓存内容清成同一值，但合法状态是 (t,β)=(1,2)或(2,1)。
此合成 profile 的 utility F=−log(2)Y，physical资源另受硬帽；reset 在 utility 上是identity，已明确没有额外 monetary utility扣项。
child Emit即时终止值1/2、费用0；Refine需2时间/2费用后终止值3，因此其停止值为3/4。
只有早分支可 Refine。四个完整 child maps EE/ER/RE/RR 的形式值分别3/16、7/32、1/4、9/32；ER/RR各有一条τ=4且费用17/4的非法支。
合法全历史最优 RE=1/4，期望物理支出11/4，path最大13/4；只读清空 cache 的同动作实现只能选EE，值3/16。若把时间/容量重置，误收 RR=9/32。这是状态和reset接口失败，不能用更准critic修复。fixture在相同有限域独立枚举4maps，并比较真实增广状态的backward选择；另付费用原 finite step核 child与root affine值。

## 9. 原 Wε 本身不是条件矩形集合

固定四种root输入，Wε=(1−ε)U4+εΔ4，先只观察 A={1,2} 或 B={3,4}，终端标记Y=(0,1,0,1)。设 a=(1−ε)/4。
任一原 law每坐标≥a，所以根最坏 E Y=2a=(1−ε)/2；把全部额外质量放到0标记即可达到。

在A内单独取最坏 P(Y=1|A)，可把ε全部放到输入1，得到a/(2a+ε)；B同理。但两处同时这样做需要重复使用同一根额外质量。
用A/B各1/2拼成的 law，其正标记坐标为 a/[2(2a+ε)]<a (0<ε<1)，故不属于 Wε。
ε=1/512时，根最坏值511/1024；错误条件DP为511/1026。该对照是原根集合的代数形状，不是真实四输入实验，不调primary半径。

合法做法：固定某个μ评价完整策略后在根比较；或运输全部固定根标记/承诺；或另证保留跨分支耦合的增广游戏。仅有Bayes posterior集合不代表跨历史预算耦合已经保存。若实际请求完整揭示，根μ控制的是请求之间的评价权重，更不能在每个生成节点再次抽取它。

radius的通过区间只描述根support。此前两输入/512样本的任何通过或失败都不构成条件矩形性证据，原科学判据保持不变。[R]

## 10. 接到 g(y,z)、近似训练与 HJB 时须补什么

对于 Brownian 完整表示、scalar globally Lipschitz F(y,z)、有界 z斜率且相应指数真鞅条件成立，可线性化 y与z并用明确变换测度重做 (3)。一般 jumps、未列正交噪声、quadratic driver 或 fully-coupled forward 不能只凭“Lipschitz”套本文。现有限 g(y,z) 的条件回归 Z/Z_F/正交残差是一个已声明的离散规则，不是停止 BSDE 的连续 integrand；必须有独立 stopped-operator defect 证明。[F]

设真停止 B 保序、L_B≤e^{L d}L_J，数值原语 Bhat 在同一完整 continuation 盒内有误差≤δ_s,a，terminal误差≤ε_T。把这些真实δ输入已发表[A]可得
E_s=δ_s,a+L_B max_e E_e（固定policy），相同可行目录取动作max。
两份完整可执行policy比较还需各自误差；预算另用有来源ζ和每条正支门，不由E小推出可行。不同时间粒度/中间clip/不同reset都可能改变目标，不是仅数值误差。
critic/actor/two-scale的η必须包含这份停止算子缺陷；现有合成精确step取η=0不赋予真实神经片段同样许可。[A,C,T]

一个可核 HJB verification 接点如下。额外假设充分Markov状态、完整Brownian扩散、光滑有界v及可积性；对每个实际控制，
∂t v+L^a v+F(t,s,a,v)≤0，v≥G_Emit，v≥J_reset(v∘R)；并在截止 T、failure 及其他强制终止边界逐项满足 v≥G_terminal。
强制reset边界取等，path/条件资源菜单按上文限制。
Itô使v的drift为−F−k，k≥0；与真实值线性化后，(3)多出非负∫Λk，故v上界所有该类策略。若一个合法反馈使所有到达处及其实际截止/failure/其他终端边界均取相应等号、按真实停止/边界执行，则其值等于v。这是有条件 verification，不是已证明存在该光滑v；边界/跳项缺失时不用同一个普通HJB。

Merton公式还需要真实可交易资产、财富状态、自融资、约束、市场信息与相应完备性。输出token、模态或网络权重不是自动满足这些条件的资产。可复用的是控制/资源/续值的组织；不能把现有有限portfolio的linear-MAC或两个输入收益代入金融公式宣称同一问题已解。

## 11. 最小交付接口与停止条件

新的 stopped-option contract 至少绑定：
epoch与原目标/driver；encoder初值和初始费用；σ/τ及过滤/观察时序；内部控制可实施性；全部positive outcome、Emit/failure/reset；整盒B或有效区间oracle及比较/稳定界；完整path费用和条件资源变换；边界J；后继状态/承诺；原始来源和未认证项。
未知停留时间、库函数、机器/scorer误差、非线性/票/加载/decoder费用都保留unknown，不能把存在定理当作数值producer。

本包的四个fixture是有限随机时钟/观察过程的解析特例，使用有理停止flow与原finite算术。它们核反例、精确affine接线和reset状态；不求解一般连续FBSDE，不重新运行20/26/42/74/98/64/156旧资格。相关新执行字段全部null，Root单次执行后另存actual。

可继续的实现路径是先为一种实际option证明其停止算子等价条件或统一误差界，再将它放进既有条件预算/critic接受合同。若只能得到端点表，或算子比较/过滤/资源缺项，就返回缺失项并保留旧已核bundle。不得为了得到“通过”把一般NDU退回另一个静态CE而沿用原标签。

## 引用

[NF] TrillionniumFoundation/hepta-papers，3ddf2f71bd0feb1100519ac10fa270805ed5ffb0，papers/Neural_foundations__ECTA_/source/ECTA.tex，blob93e6a870384a0bad9b57ea091810ed4142ea1675。
[UPA] 同仓647bd8d8ae1b0e4c81b46b47c919ce00dc27e19a，papers/Universal_Preference_Approximation/source/main.tex，blobd8ee80c6ddb25d64d4d7edeb3ed6f13d159665b8。
[S] NDU_FBSDE_SPEC.md，blobd7ecc62df03eb1cf9456787b5cc7d916c414b258。
[M] 方法关系revision02，正常ref e8730714c5499a9f621cc3be0172f0afa9cd1b13，主文f5b1638f74d9f4cc9451854a1a04fd8f6a46c15d。
[F] 有限递归source_v2，正常ref9cedb2a584a0144911efed109effbd9bbe5bfb57，证明97445b8e5bf430b83ab6fe966c68ff7f89651e66。
[B] 条件预算证明1ae6f0c09df6af5d8196b511666b96aefee5d2fd；[A] 近似改进证明1feb5b41d093161c56342078df817dc962b15a2b。
[C] critic/actor证明0c6321b205b8dbdeac33e0eb53df7c816823a29f；[T] two-scale证明e5f20a0fb99006a8e8e2efed5bc2493d12e44390。
[R] 根半径证明b1a6fecbd0f95aba59588a771ca974b20eff5111。完整大小/SHA、读取范围和来源版本见SOURCE_BINDINGS.json。
