# 真实 HCSNQ001 初态映射与可见状态 continuation critic

状态：方法及接口增量；不声称完成全模态训练或改善确认集。旧冻结实验不变。

## 1. 复用既有真实算子

[main c85ff8b 的 hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/hcsn_qvi.rs) 有8个cell，每个cell为boundary、40 active masses、8 remaining-age masses、1 escape mass，总计400实数。这是完整population概率律，不能用旧16维点状态RK4或通用tanh recurrent body替代。输入64→5 encoder可使用tanh；后续仍执行原真实QVI。

[既有reverse.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221/reverse.rs) 和[离散伴随推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221/REVERSE_DERIVATION.md) 已反传真实Euler输运、velocity、phase观察、FIFO、first-passage通量和新boundary坐标的B3 reset。本轮新增输入相关初态接口，不把这些已有导数算作新发明。

旧 [ndu_continuation/fit_policy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_continuation_20261223/fit_policy.py) 已用可见前缀拟合continuation，并先固定child policy再构造parent target。本轮增量是实际full-law QVI状态、受约束输入初态及joint exponential-moment target。

## 2. 受约束初态的输入及参数VJP

令encoder输出x∈R⁵，齐次输入x̃=(x₀,…,x₄,1)。原模型θ∈R¹⁶⁶，新增B∈R⁸ˣ⁶：

\[
u_i=\theta_{68+i}+B_i\widetilde x,\qquad
b_i=LOW+SPAN\,\sigma(u_i).
\]

LOW=−0.45、HIGH=−0.05。有限实参数在精确数学中得到内点；极端浮点可能舍入到端点，实际验收服从native contract。参数布局为flat[0:48] reshape(8,6)，bias在最后一列。

### 2.1 ResetDeposit冷启动

m_i=D(b_i)、age_i=0、escape_i=0，D为原normalized B3 deposit。B=0精确复用原初态路径。设真实轨迹给出的初态cotangent为(b̄,m̄,ā,ē)，则

\[
\xi_i=\bar b_i+\sum_j\bar m_{ij}D'_j(b_i),\quad
g_i=SPAN\,\sigma'(u_i)\xi_i,
\]
\[
\bar B_{ij}=g_i\widetilde x_j,\quad
\bar x_j=\sum_iB_{ij}g_i\;(j<5),\quad
\bar\theta_{68+i}=g_i.
\]

若原B3权重w的和为s，则D′_j=(w′_j s−w_j s′)/s²；w′包含相对坐标对boundary的−1/SPACING。必须保留归一化导数。B3跨格支撑有相应平滑性，不把floor标签当作连续导数，也不遗漏有效权重的导数。

### 2.2 FullSimplex population

M∈R⁸ˣ⁴⁹ˣ⁶，p_ik=softmax_k(M_ik x̃)，按40 active、8 age、1 escape拆分；flat[48:] reshape(8,49,6)。48+2352=2400参数。

\[
h_{ik}=p_{ik}\left(\bar p_{ik}-\sum_l p_{il}\bar p_{il}\right),\qquad
\bar M_{ikj}=h_{ik}\widetilde x_j.
\]

此模式boundary链用ξ_i=b̄_i，不通过deposit；输入梯度再加Σ_ik M_ikj h_ik。Σ_k h_ik=0对应logits共同平移不变性。完整simplex保证每cell质量合法，**不证明reset冷启动可达**。有限softmax参数不能精确复现原deposit中的零质量格；基线包含性由显式ResetDeposit分支提供。正式冷启动比较使用ResetDeposit，warm population另立任务契约。

### 2.3 沿真实算子接线

原reverse.rs末端内置“initial mass=D(boundary)→θ₆₈…θ₇₅”。正确扩展先返回独立initial-state cotangent，让初始化adapter独占上述链；不能先走原deposit再走adapter。新qvi_batch.pullback已经拆分此处，initial_pullback只调用一次。

同一x同时决定初态和每tick输入时：

\[
\bar x=\bar x_{initial}+\sum_t\bar x_{input,t},\qquad
\bar\omega=J_{E_\omega}(input)^\top\bar x.
\]

离线图像任务可读取完整当前图像；流式音视频只能用已到达帧。输入相关映射不授权读取未来信息或标签。

真实离散一步含b⁺=b+h v、m⁺=P(v)m+a₀D(b⁺)、FIFO和固定端点杀出通量。反传必须保留a₀⟨m̄⁺,D′(b⁺)⟩→新boundary→旧boundary与v，同时保留P′(v)m、phase fields的boundary与mass导数。当前first-passage是population通量，不是单样本阈值跳变。结论只适用于所实现离散概率律；没有自动证明连续PDE极限、另一个event solver的pathwise梯度或通用大模型可训练性。

若损失直接依赖某tick的event_count，需另加h·kill·event̄到该tick旧active[0]；最终logits伴随不会包含未接入图的event reward。token和image两个head的feature cotangent须相加后反传共享QVI。离散Emit/Advance的argmax边界一般不可微；监督critic拟合不被称为argmax的普通路径导数。

当前资格目标为depth0/8/32/64的readout加完整400维terminal-state线性函数，并检查76个body、10个held-input、48个adapter坐标及8个合法full-law零质量和方向；每个用两个步长，共284比较。这覆盖真实reset/phase和初态链，仍是有限输入上的数值资格。native golden的128步单轨迹对齐不扩张为所有输入、所有IEEE极端值的证明。

## 3. Critic观察与实际joint utility

推理特征固定415维：400维真实law state、8维readout、5维当前held input、depth和remaining budget。readout含累计upper-boundary均值及当前upper boundary；depth0按当前boundary同时填mean/final。当前law本身不记录累计readout，删掉这段可见记忆会破坏decoder的状态充分性。held input决定后续驱动，也必须保留。

`visible_state.py`严格接收真实状态、累计量、held input和资源账本，没有label或评价真值字段。当前输入图像当然可以经过encoder提供x；这与把标签或未知目标直接作为critic特征不同。类型白名单也不能证明任意上游没有把真值暗塞进某个浮点数，仍须核对数据流。

实际token为K∼Categorical(p)，图像ŷ在给定状态下固定，净回报

\[
R=\tfrac12\mathbf1[K=y]+\tfrac12(1-\operatorname{MSE}(\hat y,y_{image}))-C.
\]

连续像素与实际uint8/PNG解码后的ŷ可分别评价，不能把前者冒称后者。令I=1−MSE，则精确条件指数矩为

\[
Z=e^{-\eta(\frac12 I-C)}
\left[1-(1-e^{-\eta/2})p_y\right].
\]

这与exp{−η[.5 p_y+.5 I−C]}不同。标签和target image只用于离线回报/target；推理只得到预测条件moment或其CE。若图像及费用也随机且与token相关，要积分完整joint law，不能相乘独立边际或用平均费用代替。

这里限定固定η、无entropy/KL奖励、β=1的terminal entropic CE specialization。一般非线性NDU driver、时变η、β≠1或F递归变换不能直接换成同一个terminal moment；必须先固定相应Bellman aggregator。本接口没有声称精确离散化一般连续NDU。

取事先固定的完整净回报界L≤R≤U，定义a=exp[−η(U−L)]>0及

\[
M(s,a_{action})=E[e^{-\eta(R-L)}\mid s,a_{action},\pi_{child}],
\quad Q=L-\eta^{-1}\log M.
\]

实现用线性ridge回归拟合M，再clip到[a,1]。这是对moment的回归，不是拟合每个样本的conditional CE再取均值。root全局值为L−log E_context[M]/η；平均conditional CE是另一个诊断。

child policy必须先固定，且只看visible state选动作，再用该路径的离线joint reward取parent target。`frozen_continuation_targets`执行这个索引，不在含label的future target数组上取min。对每个label样本先找未来最佳真实回报会形成clairvoyant continuation，即使最后用回归隐藏标签也不会纠正这个目标错误。

model_fit训练encoder/body/head；critic_fit拟合continuation；validation选择完整候选策略；confirmation只评价冻结选择。child和parent复用critic_fit可用于拟合，但不能把同批误差变成独立泛化保证。每次真实controller调用包括Emit都计费；剩余预算还须预留最终controller和decoder。`choose`的目标已包含全部费用，只在账本扣费，不从Q再减一次。抽象tariff与实际MAC/耗时另列。

## 4. 控制误差、root误差与费用的精确条件

**命题1：moment误差到value误差。** 若全部相关可见状态和合法动作上，M与经clip后的M̂均在[a,1]，且|M̂−M|≤ε，则

\[
|\widehat Q-Q|\le e(\epsilon)
=\frac1\eta\log\left(1+\frac{\min(\epsilon,1-a)}a\right).
\]

证明：两个正数的较大/较小比不超过1+min(ε,1−a)/a，再取对数。代码`value_error_bound`实现该界。ε是必须另外建立的**uniform误差**，不是训练MSE、某批最大误差或拟合参数自动给出的常数。clip只保证范围，不保证ε足够小；界可能很松。

**命题2：近似greedy代价。** 固定合法动作集合且|Q̂(a)−Q(a)|≤e，令â最大化Q̂，则max_a Q(a)−Q(â)≤2e。证明为Q(a*)≤Q̂(a*)+e≤Q̂(â)+e≤Q(â)+2e。τ=0时真正categorical CE最大值在Q最大的simplex顶点取得；critic argmax近似该值，不是softmax actor自动获得这个保证。

**命题3：有限控制时域的root误差。** 假定：可见状态充分；转移/输出joint law和费用定义相同；每层全部可达状态及合法动作都有上述误差e_t；child target来自已固定的合法可见策略；共有至多H次控制且可提前Emit。固定η的conditional entropic backup单调、对常数cash-invariant，故对continuation值的sup norm为1-Lipschitz。向后归纳得

\[
0\le V^*_0-V^{\hat\pi}_0\le2\sum_{t=0}^{H-1}e_t.
\]

归纳关键是本层相对固定child的选择损失≤2e_t，而将该child换成最优child至多增加下一层uniform误差。对context再取同一η的root CE仍为1-Lipschitz，因此全局root值损失也不超过该和。这里Q*的“最优”仅针对**相同状态/动作/预算/费用的有限控制问题**。没有把另一种未付controller费的静态政策暗放进同一动作类。

若另一个已明确的Bellman backup对continuation的Lipschitz系数为L_t，递推改为δ_t≤2e_t+L_t δ_{t+1}。一般NDU须先证明这个系数及状态充分性；不能直接套β=1的结论。

**费用条件。** 设gross回报为G、新增实际费用C满足0≤C≤K。无论C是否与G相关，都有CE(G)−K≤CE(G−C)≤CE(G)。更精确地，令dP̃/dP=e^(−ηG)/E[e^(−ηG)]，则

\[
CE(G-C)=CE(G)-\eta^{-1}\log E_{\widetilde P}[e^{\eta C}].
\]

这保留费用与低回报路径的相关性。只有常数费用才直接等于减该常数；用E[C]代替并无一般保证。若相对基线的gross优势为g，近似控制损失界为2Σe_t，新增费用最多K，且两者均满足同一硬预算，则g>2Σe_t+K是净root改善的充分条件。若Q及ε本来已按完整净费用定义，K不能再次扣除。

允许离线validation在“固定静态路线”和“完整dynamic critic政策”之间选择，可保留无需逐例调用critic的static bypass。若每个输入都用一个meta-controller选静态/动态，则该meta-controller的真实费用也要计入。基线包含性不能由免费oracle门控伪造。

## 5. 可执行增量与已完成资格

实现边界如下：`initial_encoder_math.py`复用qualified QVI B3，仅核对2400参数初态及VJP；`visible_state.py`提取415维可见状态；`moment_profile.py`计算完整joint law的指数矩；`visible_moment_critic.py`负责ridge拟合、冻结预测、费用及reserve约束选择。`verify_initial_and_critic.py`验证真实QVI上的初始化组合、joint target、相关费用、输入隔离和预算拒绝；`verify_native_initial_adapter.py`另读实际Rust probe输出，逐字段比较初态、真实step及VJP，无输出时不冒称native已经通过。

推理入口为`visible_batch(trace, depth, remaining_budget, held_input)`与`critic.choose(state, costs, controller_units)`；不接受label参数。Advance的reserve至少含未来一次controller及decoder，只预留decoder会在最终Emit欠费。完整net-return target已扣全路径费用；choose只更新账本，不能再从预测Q重复扣费。

本地接口资格使用固定teacher和人工生成的24组输入/评价目标，**不是digits主实验**，不提供泛化结论。ResetDeposit/FullSimplex共32个两步长联合方向比较，最大scaled error为2.35314955304767e−10；24个真实QVI state的moment回归训练MSE为1.2564061428498847e−6，常数预测为2.969819256451793e−6；24个决策全为Emit，此结果完整保留。相关费用反例真实CE=0，平均费用替代错误得−0.331250686839466；token例joint CE=0.47155479237924336，平均质量plug-in为0.58。实测0.4402018139990105秒。

完整receipt在`results/initial_critic_qualification_v1/qualification.json`，包含每个方向、source/teacher SHA及时间。它不意味着critic优于static，也不把有限差分检查当作通用浮点证明。

主训练协议已固定为checkerboard输入32可见像素，预测token和32缺失像素，并复制可见像素构成8×8补全图。原完整输入→自身重建任务的copy捷径已在真实训练前排除。公开1797例digits仍是项目已使用的benchmark，本次model_fit/critic_fit/validation/confirmation划分不会抹去历史接触。训练优化context×四个static exit的均匀root CE，再拟合可见critic；不是对最终selected dynamic policy联合反传。`joint_model.exact_output_law`本身执行uint8数组量化，实际PNG roundtrip还须单独receipt。动态耗时必须来自按Emit/Continue实际懒执行的轨迹，不能用离线预计算全64tick的耗时冒称节省。
