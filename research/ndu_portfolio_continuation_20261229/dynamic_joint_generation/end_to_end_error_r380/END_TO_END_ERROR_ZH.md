# R380：原 NDU 的 encoder—联合生成核—连续控制端到端误差界

状态：SOURCE_ONLY。本文没有执行新模型、训练、风险求值、H 求根、isqrt、provider 或候选验证菜单。原 R377/R378 动态源码、192 状态实际结果及其顶点证明均不改写。

本文接合已分别审阅的风险原语、近似状态误差、连续动作覆盖和有限图梯度，不把这些基本不等式称为新的普遍优化原理。新增交付是：在同一原目标下给出完整的误差接口，说明旧精确策略如何迁移到一个改变后的 learned joint decoder，以及何种缺失前件会使这个迁移无效。

## E0. 唯一采用的 profile 与控制对象

固定 β_t≥0、δ_t>0：
F_t(p,Y)=μ−β_t δ_t(ψ−1)，
μ=Σ_i p_iY_i，v=Σ_i p_i(Y_i−μ)²，ψ=sqrt(1+v/δ_t)。

原参数化一般不等于 μ−β(sqrt(δ²+v)−δ)。本稿不通过更换 δ 族、风险偏好或单调扩展来修补原 F 的边界。

单个继续动作的 backup 为
B_t^a V(s)=H_{t,s,a}^{−1}(F_t(P_t^{s,a}, γ_t V(S′)−C)+b_t(s,a))。                 (E1)

同一事件必须同时给出 S′、完整联合输出及随机费用 C；C 已在风险内部。b 是原合同放在风险之后、H 之前的确定项。直接 STOP 值为 G_t(s)，不经过 H。若实际 setup 属于独立节点，必须保留那个节点，不能把随机费用改成其均值或更换费用所在层。

H_{t,s,a}(u)=(1+δ_t ρ_{t,s,a})u+δ_t λ_{t,s,a}logcosh(u)。
允许直接采用任何已经严格给出的 H_u≥m_t>0；对上述族可用
m_t≤inf_{s,a}[1+δ_t ρ_{t,s,a}−δ_t|λ_{t,s,a}|]。
当 λ≥0 时可写 ρ−λ。H(0)=0，正斜率下界使其在实轴严格递增、满射。

主定理先限于有限时域、有限完整状态集 S_t 和有限事件集。动作可为紧致 simplex 及其闭的预算子集。转移概率、费用、b、H 对动作连续，动作域非空，故各层最大值存在。完整状态包括实际 prefix、年龄、剩余预算、隐藏状态所需 belief 和终止标签；不能仅因下一层输出字母表有限就断言完整状态有限。

给定完整状态与动作后，p、C、b、H 和 γ 是冻结的模型原语，不依赖正在测试的 continuation 表 V；若实现把 critic 值再次输入 decoder，应把那项固定为状态/参数或另行分析，不能沿用本稿的 Lipschitz 因子。

跨时刻的策略类必须矩形：每个可达完整状态的合法动作可独立拼接。期望全程资源约束若没有进入完整状态，就不满足这个条件。所谓最优是这个冻结控制问题中的最优，不是对神经参数 θ 的全局最优。

## E1. 原 F 的单调域与共同不变盒

同一有限事件表示上，对 Y_i 的普通偏导为
q_i=∂F/∂Y_i=p_i[1−β_t(Y_i−μ)/ψ]，Σ_i q_i=1。                               (E2)

p_i>0 便于 score 微分；本稿的值误差界不取 log，在共同支撑并集上也允许 p_i=0。固定正支持不能替代 q_i≥0：名义概率正不表示风险后的权重正。

如果所有真值、模型值以及比较中间段的 payoff 都位于同一个宽 D_t 的区间，且
β_t D_t≤1，                                                               (E3)
则 q_i≥0，F 对各分量单调、保持常数并满足 sup 范数 1-Lipschitz。等号情形只给非负；不声称所有权重严格正。也可采用更精确的全域权重条件，但必须覆盖全部动作和全部所用 continuation，不能只检查已选动作的终点。

令下一层 continuation 盒为 [−B_{t+1},0]，0≤C≤Cmax_t，−δ_t R_t≤b≤0，0≤γ_t，且 G_t∈[−Gmax_t,0]。则可以取
D_t=γ_t B_{t+1}+Cmax_t，
B_t≥max{Gmax_t,(γ_t B_{t+1}+Cmax_t+δ_t R_t)/m_t}。                            (E4)

证明：原 F 在共同单调盒内介于最小与最大 payoff 之间；负 RHS 经 H^{-1} 后不少于 RHS/m_t。因此 (E4) 保证 STOP 和继续动作都落在 [−B_t,0]。真算子和近似算子必须各自满足共同盒，不能由旧 checkpoint 的盒自动推及更新后的 decoder。

定常情形若 m>γ，B≥max{Gmax,(Cmax+δR)/(m−γ)} 且 β(γB+Cmax)≤1，则得到一个共同不变盒及后文的压缩。若 γ=1，不能漏掉分母 m−1。有限时域不要求 m>γ，但需要逐层有限 B_t。

## E2. 三种可直接使用的单节点扰动界

以下均采用同一 β、δ，且随机变量平方可积。记 D=Y−Yhat，中心化变量 CY=Y−EY。

第一条在原 F 的全域成立，不需要单调：
|F(Y)−F(Yhat)−ED|≤βsqrt(δ) sd(D)，
|F(Y)−F(Yhat)|≤K_2 ||D||_2，K_2=sqrt(1+β²δ)。                              (E5)

证明：风险项除去常数等于 βsqrt(δ)||(sqrt(δ),CY)||_2；增广 Hilbert 空间的反三角不等式给第一式，随后对 |ED|+βsqrt(δ)sd(D) 用二维 Cauchy。两变量可由任何完整联合耦合表示；仅给各模态边际并不提供这个耦合。

第二条在共同单调盒上成立：
|F_p(Y)−F_p(Yhat)|≤||D||∞，
|F_p(Y)−F_p(Yhat)|≤(1+βD_t)E_p|D|。                                      (E6)

沿同一个 Yhat+uD、0≤u≤1 积分 (E2)。所有 q_i 非负、和为1，且 q_i≤p_i(1+βD_t)，分别得到两式。必须覆盖整条比较段；不是把一个基点的 critic 权重用于整段。

第三条比较同一 payoff 表在不同名义 law 下的值。约定
TV(p,phat)=½Σ_i|p_i−phat_i|。
若 Y 的范围宽 D_t，则
|F_p(Y)−F_phat(Y)|≤K_TV TV(p,phat)，K_TV=D_t+βD_t²/2。                       (E7)

均值项的界为 D_t TV。由 Var_p(Y)=min_c E_p(Y−c)²，最优 c 在 payoff 区间中；固定 c 后平方的范围宽至多 D_t²，因此 |Var_p−Var_phat|≤D_t² TV。风险关于 variance 的导数绝对值为 β/(2sqrt(1+v/δ))≤β/2，得到 (E7)。此式允许不同支持；零质量项不需要定义 score。δ 没有丢失，它在这个粗导数上界中消去。

(E5) 即使在非单调域成立，也只能直接支持固定策略值的比较。不能只把 Bellman 传播因子改为 γK_2/m，就声称逐层 max 仍等于完整策略树最优；那一步需要 E1 的单调性和矩形策略类。

## E3. 从 encoder 与真实 joint decoder 到一个 backup 误差

用 e_t:S_t→Z_t 表示拟采用的有限模型标签；Z_t 也是有限集。对模型值表 W:Z_{t+1}→[−B_{t+1},0]，提升为 LW(s′)=W(e_{t+1}(s′))。

模型每个动作 u 有明确真实执行动作 a=iota_{t,s}(u)。iota 必须由实际可获得的信息实现，不能读取未观测的 hidden label；若依赖宿主 prefix/budget，它们就是策略实际信息的一部分。必须证明它在真实 s 下合法；概率很小的预算越界也不能由小 value 误差自动豁免。若选择将越界作为有界失败状态，必须把它加入真实 kernel 和目标，而不是抹掉该事件。

下面是一组足够、可逐字段检查的接口。把真实与模型下一事件写在同一个有限标签集 Ω 上，名义 law 为 p、phat；事件标签包含 shared latent 的需要部分及所有输出联合事件。共同支撑并集中的零质量事件须有合同明确的有界延拓；未知条件分布不能补猜。真实 next label 为 e(S′_i)，模型 next label 为 zhat′_i；费用为 C_i、Chat_i。对所有所需 s、u、W，给出
TV(p,phat)≤eps_p，
E_phat 1{e(S′)≠zhat′}≤eps_state，
E_phat|C−Chat|≤eps_C1。                                                     (E8)

匹配 law 后的 payoff 差满足
E_phat|γW(e(S′))−C−γW(zhat′)+Chat|
≤γB_{t+1}eps_state+eps_C1。                                                (E9)

因而一个完全不要求 W 对标签平滑的风险误差是
eps_F≤K_TV eps_p+(1+βD_t)(γB_{t+1}eps_state+eps_C1)。                         (E10)

若另有同事件 sup 误差 eps_Y∞，可用 eps_Y∞ 替换 (E10) 第二项；若另有 L2 耦合误差 eps_Y2，则可用 K_2 eps_Y2。取各个真实成立的界的最小值，而不是假定它们都已测得。

如果 W 已被证明在某个相容状态度量下 L_W-Lipschitz，可进一步用
eps_Y2≤γL_W [E d(e(S′),zhat′)²]^{1/2}+[E(C−Chat)²]^{1/2}。                  (E11)

(E11) 的 W 必须属于已保持的 Lipschitz 值类；任意有限值表或含 hard threshold 的任意 continuation 不具有这个前提。没有它时，使用 (E8) 的完整标签错误概率或直接核对 kernel TV。

再给 |b−bhat|≤eps_b，并在同一值盒给 sup_u|H(u)−Hhat(u)|≤eps_H。由于两逆的斜率下界至少 m_t，
|B_true^a LW(s)−Bhat^u W(e_t(s))|
≤eps_model,t:=(eps_F+eps_b+eps_H)/m_t。                                     (E12)

这里 eps_H 的 u 是值变量，不是动作。对于同一 H 族，可用
eps_H≤δ_t[B_t eps_rho+logcosh(B_t)eps_lambda]。                              (E13)

这个公式包含参数经 encoder 改变 H 系数的误差。不能把原 floating H 求根的点输出自动当作严格逆；数值误差将在 E6 单列。直接 STOP 需要 |G(s)−Ghat(e_t(s))|≤eps_G,t；最终模型算子误差取继续上界与 eps_G,t 的最大值。

## E4. 可从实际模型获得哪些输入，哪些仍是前件

一个有限神经 encoder 的向量误差 ||Ehat(x)−Eref(x)||≤eps_E，本身不证明充分状态。要把它放入 (E8)，至少还需一个与真实完整状态相容的预测参考，以及覆盖全部可达区域的 decoder 模量。例如
eps_p≤eps_struct+L_p,z eps_E+eps_fit，
eps_C1≤eps_cost,struct+L_C,z eps_E+eps_cost,fit。                             (E14)

这里 eps_struct 是真实同事件 joint law 相对参考模型的偏差；不能因训练 loss 很小就设为0。所有 L 与 eps 必须覆盖所有真实可达状态、合法动作及模型选用的初态。只在已访问样本、已选动作或冻结基点观测的误差不能充作这个统一输入。

若采用明确的新生成合同
p(h,y_1,...,y_M)=w_h∏_m p_m(y_m|h,z,a)，
且比较模型具有同一个 latent 标签和条件独立结构，则可以计算
TV(p,phat)≤TV(w,what)+Σ_h what_h Σ_m TV(p_m(.|h),phat_m(.|h))。              (E15)

证明：先加减 what_h∏p_m，再用乘积 law 的逐因子 telescoping；边际化 h 不增加 TV。这里比较的是条件于同一个 h 的 decoder，不是只比较最终各模态边际。真实 decoder 若不满足这种条件独立结构，需要另加完整 joint misspecification；共享 latent 也可能有 persistent belief，不能每一步重新抽样来偷换真实状态。

有限 softmax 输出给出一个无需概率 floor 的概率误差入口。若全部 logits 的误差向量为 d，则
TV(softmax(l),softmax(l+d))≤osc(d)/4≤||d||∞/2。                            (E16)

沿直线积分 dp_i=p_i(d_i−E_p d)，且一个取值于宽 osc(d) 区间的随机量的平均绝对中心偏差不超过 osc(d)/2。因而 L1 差不超过 osc(d)/2，得到 (E16)；可再与1取最小值。有限 raw logit 使支持为正，但不能由此把 decoder 概率的拟合误差当作已知。

硬量化、STOP threshold 或 first-passage 边界可能破坏 (E14) 的 Lipschitz 前件。只有实际输入与边界有已知裕量、在误差内标签不变，或明确给出越界概率，才能控制 eps_state。否则保留完整 label mismatch 项。原 HCSN reset/age/budget 仍需各自语义接合；一个四原子 loss 例没有验证它们。

有限总体 law 的统计估计也可直接接入 (E7)。假设预先冻结 K 个 state/action 行、每行至多 N 个完整联合事件，每行 n_k 个条件 iid 样本，模型/事件标签在采样前已固定。以经验频率 phat 估计 p，则概率至少 1−zeta 的共同事件上
TV(p_k,phat_k)≤min{1,(N/2)sqrt[log(2KN/zeta)/(2n_k)]}，全部 k 同时成立。       (E17)

简证：对每个 Bernoulli 指标，中心对数矩母函数在0的一阶导为0、二阶导至多1/4，故不超过 s²/8；Chernoff 优化给双尾 2exp(−2n_k x²)，对 KN 项取 union bound。该粗界可被更紧的已证明方法替换，但不能只给“同批无偏”就省去共同事件。采样行若依历史适应选择，必须条件于过去保持新样本独立，并给各轮错误概率的可和预算；未访问连续动作仍需 E5 的覆盖。

有限 tail 若只知总质量 tau 和真实 payoff 区间 [L,U]，可逐节点以 L/U 两个常值尾代表构造界。在共同单调盒内，按 (E6) 得该节点风险区间宽不超过
(1+βD_t)tau(U−L)。
必须在每个递归风险节点使用，不可把完整 episode 叶 law 扁平化。这个宽度可计入数值/模型 backup 误差，但不是不存在的 decoder 总体数据。

## E5. 连续 portfolio 动作的真实覆盖

令 A_t(s) 是真实连续动作域，A^grid_t(e_t(s)) 是有限模型动作标签，每个 u 经 iota_{t,s} 执行。定义覆盖误差 a_t≥0，要求对所有所用 W：
0≤T_t LW(s)−T_t^grid LW(s)≤a_t，                                        (E18)
其中两者使用相同真实 kernel、费用、STOP 和 H，grid 只缩小合法动作集合。

如果存在动作网格半径 r_t，且所有 W 在整个 continuation 盒上一致满足
|B_t^a LW(s)−B_t^{a′}LW(s)|≤L_A,t ||a−a′||，
则 a_t=L_A,t r_t 足够。比如 event 标签的 next state 固定、费用关于动作 L_C-Lipschitz、law 的 TV 模量 L_p、b 模量 L_b、H 在值盒上的模量 L_H 时，
L_A,t≤[K_TV L_p+L_C+L_b+L_H]/m_t。                                      (E19)

若真实 next state 也随动作改变，(E19) 必须增加其完整贡献：可用 (E9) 的 label-mismatch 模量，或在已保持的 Lipschitz 值类上用 (E11)。不能将 a·V 当作真实后继值，不能把 Σa_m K_m 的单模态抽签替换成同情景多输出 kernel，也不能因静态 affine exposure 的目标凹就推出 p(a)、S′(a) 下的动态动作目标凹。

有限状态 hard threshold next-state map 可能使任意邻近动作的 backup 相差固定量，因而没有趋零的网格误差。此时保留具体有限动作比较，或证明真实概率 kernel 的连续模量，不能继续用一个未成立的 Lipschitz 常数。

## E6. 数值误差、残差与实际选择的同一性

令 What_t:Z_t→[−B_t,0] 为返回的值表；数值输出也须在盒内。记 exact 模型 backup 为 Bhat，实际有界近似为 Btilde。如果每个动作和 STOP 都有
|Btilde−Bhat|≤nu_t，
则 max 的误差同样至多 nu_t。nu_t 必须在 value 单位：风险 RHS 误差除 m_t，H 的真实函数评价误差除 m_t，真实 root residual 也除 m_t。未知的 floating/libm 误差不得写成0。

定义同一 What_{t+1}、同一数值 backup 表上的
eta_t=sup_z|What_t(z)−Ttilde_t^grid What_{t+1}(z)|，
g_t=sup_z[Ttilde_t^grid What_{t+1}(z)−Btilde_t^{pi(z)}What_{t+1}(z)]≥0。       (E20)

π 必须是这张表中的合法动作，真实部署使用已经纳入合同的 iota(π)。不能把保存候选的梯度点、另一份 kernel 或另一代 checkpoint 用来计算 eta/g。若实际 binary64 写入的控制不同，应验证写后动作仍合法，并把 kernel/cost 的执行误差加入模型误差或动作误差。

严格区间 [L_a,U_a] 也可直接产生可核上界：max_a L_a≤T_exact≤max_a U_a；选定动作 π 的 greedy gap 不超过 max_a U_a−L_pi。这样可以在已知值表上计算 exact 残差上界，之后不再重复添加同一 nu。下面统一采用 (E20)，设
eps_t=max{eps_model,t,eps_G,t}+nu_t。                                      (E21)

若另有训练 critic，则它的 Bellman 残差、值盒和总体 joint law 接合必须按 (E20)/(E21) 给出；critic 的 AD 输出或优化器驻点残差本身不提供这些量。

## E7. 有限期端到端 regret 定理与完整证明

取 c_t=γ_t/m_t。设 E0–E6 在全部所需状态、动作和 continuation 上共同成立。真最优值记 V_t^*；部署 π 的真实值记 V_t^π；终端误差满足
sup_s|What_T(e_T(s))−G_T(s)|≤e_T。

分别定义
A_t=sup_s|What_t(e_t(s))−V_t^*(s)|，
P_t=sup_s|What_t(e_t(s))−V_t^π(s)|。
则
A_t≤eta_t+eps_t+a_t+c_t A_{t+1}，
P_t≤eta_t+eps_t+g_t+c_t P_{t+1}，A_T,P_T≤e_T。                             (E22)

证明第一式：在 What_t 与数值 grid max 之间加减，再加减真实 grid backup 和真实连续 max；四项依次由 eta_t、eps_t、a_t、c_t A_{t+1} 控制。最后一项来自同 law、同动作下原 F 的 sup 范数 1-Lipschitz 及 H^{-1} 的 1/m_t-Lipschitz；STOP 不依赖 continuation，max 保持同一界。

第二式：What_t 与所选数值 backup 的差至多 eta_t+g_t；再加 eps_t 到真实同一动作 backup，最后加 c_t P_{t+1}。不需要 π 是真 greedy，也不需要 argmax 随参数可微。

单调性与矩形策略类保证逐层 Bellman 最大化等于真实有限时域策略最优：固定第一动作后，下层各状态可独立拼接最优 continuation，单调风险保持其排序；倒序归纳即可。没有这个前件，前两项仅是算子比较，不能称策略 regret。

由三角不等式，
0≤V_0^*(s)−V_0^π(s)
≤Σ_{t=0}^{T−1}(∏_{j<t}c_j)(2eta_t+2eps_t+a_t+g_t)
  +2(∏_{j<T}c_j)e_T。                                                     (E23)

这是“两项比较误差之和”的上界，不断言实际 regret 本身满足相同逐点递推。连续动作覆盖 a_t 只在最优比较中支付一次；数值误差已在 eps_t 中，不能再无故加一遍 g 的误差。有限 T 可以 c_t≥1，此时乘积如实放大，不宣称统一稳定。

定常无限期：在共同不变闭值盒上，若 c=γ/m<1，真最优、exact 模型和固定策略算子均为 c-压缩。逐次迭代收敛到唯一固定点，几何级数证明
sup_s(V^*−V^π)≤[2eta+2eps+a+g]/(1−c)。                                    (E24)

从固定点到无限期控制值还需实际无限序列目标按同递归合同定义且有界、矩形可测策略；在本稿有限状态/紧致连续动作条件下，最优 stationary selector 存在。它不是对 episode 终端 law 一次性应用 F 的承诺目标。

若 m=γ=1、C=b=0、H(u)=u，确定性自循环且 STOP 值−1，则在 [−1,0] 上 T(V)=max(−1,V)=V。每个值都为固定点，不能去掉严格压缩条件。有限时域定理仍然成立。

## E8. 旧精确策略的迁移、严格动作间隔与初态

若旧有限模型已经证明某策略 π_old 对其完整连续动作域精确最优，则可直接用值比较迁移它：只要新真实模型与旧模型在全动作、全 continuation 盒上满足 eps_t，且动作/状态提升仍合法、旧模型的动作标签覆盖真实全部合法动作，
regret_new(π_old)≤2Σ_t(∏_{j<t}c_j)eps_t+2(∏_{j<T}c_j)e_T。                 (E25)

这里旧模型的连续动作问题已精确解决，因此不需要再付它的 grid cover；也不需要宣称旧顶点证明对新 kernel 仍成立。证明直接比较两个完整连续动作算子的最优值与同一固定策略值：每步差均至多 eps_t 加 c_t 倍的下一层差，分别递推后相加。这里不把旧有限顶点菜单在新模型的 (E18) 覆盖误差擅自设为0；旧模型的完整连续最优性与全动作误差承担了比较。若旧动作没有覆盖真实动作，则必须另付 (E18) 的覆盖项，或把比较最优限制在确实覆盖的策略类。若旧最优性只有 gap delta_old，另加这项，按同一比较起点计量。

这是对 R377/R378 已保存有限策略的可用接点：旧策略执行可以保持零在线搜索，而真实 learned decoder 的性能保证取决于新增的完整 kernel/encoder/cost 误差。原 192 状态精确性不产生这些误差的数值，也不承担真实模型生成的费用。

旧有限菜单上严格动作间隔大于两倍新旧 action-value 扰动，可保证该有限菜单的选项不变。但连续 simplex 中，一个顶点与其它顶点有严格 gap，不表示它与所有邻近连续动作有统一正 gap。任意小的连续局部扰动都可能在顶点附近产生更优内点。除非重新证明交换/顶点缩减在整个扰动类上成立，不能把旧的顶点 gap 当作新连续问题的 argmax 稳定性。regret 界 (E25) 不依赖这种错误的 argmax 连续性。

初态目标先约定为 mean-conditional J=E_{x~rho}V_0(s_0(x))。若 (E23) 对所有 x 一致，则同一真实 rho 下直接积分，无需再加初态分布误差。若报告的是另一份 rhohat 下的数值，V_0∈[−B_0,0] 给出额外评价误差 B_0 TV(rho,rhohat)，或者用真实初态耦合和已证明的值 Lipschitz 界。

若训练目标是对 input/output 混合 law 再做一次 NDU，则初态必须作为一个风险节点加入 E1–E7，包含其 law、费用和 H；不能把 mean-conditional 的保证直接转给它。限制策略类、共享网络参数或跨初态约束也可能阻止逐状态最优策略拼接，此时只能对明确的受限策略集合重新建立近似选择 gap，不能沿用全状态 Bellman 最优性。

若 γ 本身也近似或依事件改变，使用非负上界 gamma_max_t/m_t 传播，并在 payoff 路径误差增加 B_{t+1}|γ−γhat|；不能把折现偏差藏进值残差。

## E9. 全正权重、原单调盒中的最小联合误差反例

取连续控制 t∈[0,1]（等价于二资源 simplex 的 (t,1−t)）。这个控制改变定义的同事件双输出生成核，不表示随机抽一个模态。四事件按 (0,0),(0,1),(1,0),(1,1) 排列；两个输出均为负 binary loss，固定 readout
Y=(0,−1/2,−1/2,−1)。

真实联合 law 与名义 law 定义为
p_t=(1+2t,3−2t,3−2t,1+2t)/8，
phat_t=p_{1−t}。                                                          (E26)

所有 t 上两者每个事件概率至少1/8；每个模态边际都恰为 (1/2,1/2)。因此逐模态分布误差为0、readout 误差为0；设 encoder、成本及 H 也完全相同。

取原 profile β=1/4、δ=1，H(u)=2u（ρ=1、λ=0），b=0、C=0、γ=1；下一层直接终端 G 表为 Y，根 STOP 值取−1。payoff 盒为 [−1,0]，βD=1/4，处于严格单调域。直接计算
μ_t=−1/2，
v_t=(1+2t)/16，
V_t=−1/8−sqrt(17+2t)/32。                                                 (E27)

真实唯一最优 t=0；名义唯一最优 t=1。名义策略在真实模型的 regret 为
(sqrt(19)−sqrt(17))/32>0。                                                 (E28)

它严格位于 9/1280 与 3/400 之间：预声明有理端点
103/25<sqrt(17)<33/8，
87/20<sqrt(19)<109/25
可仅用整数平方核实。这没有调用 sqrt、isqrt 或 H 求根。

所以“各模态概率完全拟合＋encoder 数值无误差”不足以令 eps_p=0；同事件 joint law 的相关性误差会反转控制。该例不依赖风险非单调，也不声称 portfolio 一般应该选顶点。配套最小脚本只核四原子矩、边际、全区间正支持的 affine 端点及这些有理平方关系，不运行 decoder 或风险求解器。

另两个范围反例仅用于检查前件，不安排重复计算：
1. 原 F 在单调盒外可能反向惩罚改善：β=δ=1，p=(1/4,3/4)，Y=(−1,−5) 时 ψ=2、q_1=−1/8、F=−5。把第一个 payoff 提高到0后 F=−(11+sqrt(91))/4<−5。若把这一步嵌入两层树，局部更好的 continuation 未必是根节点更好的策略；沿用逐层 max 的全策略最优解释会失败。
2. 两个完整状态被 encoder 映成同一标签，两个动作的确定性 payoff 分别为 (0,−1) 与 (−1,0)，H=2u。全状态策略各选正确动作得0；只看相同标签的策略不能同时正确，均匀初态的最好值为−1/4。与自身重复的 encoder 向量误差虽为0，预测充分性误差并非0。

## E10. 实现与验收含义

后继只需在现有有限 kernel/backup 接口增加完整误差输入和 provenance，不需要另造一个重复风险求解器：

- 冻结原 β、δ、H、费用层次、STOP、初态目标与动作/预算合同。
- 保存同一事件的输出、next-state 标签和费用，不只存每模态均值/方差。
- 给 eps_p、eps_state、eps_C、eps_b、eps_H 及覆盖全域的来源；未知量保持未知。
- 每层保存共同 B、D、m、c，单独检查 βD≤1 与真实动作可行性。
- 将严格数值 interval、实际值残差 eta、实际选择 gap g、动作覆盖 a 接入 (E23)；使用原表策略则核 (E25) 的模型距离前件。
- 明确训练中概率 score 和路径/费用/H 梯度都被正确接线，只能帮助优化拟合；它们不能代替上述总体误差输入。
- 一次接受的神经参数更新、有限 held-out 成绩、原生接口资格和全域政策 regret 是不同结论。

当前真实未闭合项不是上述递推的代数，而是一般多模态 learned encoder 的充分状态误差、同 context 完整联合输出与费用的条件 law 误差、真实预算/STOP/reset 语义，以及覆盖全部可达状态/连续动作的数值常数。原固定有限实例证明和保存原件没有给出这些实际常数。得到它们之前，(E23)–(E25) 是明确可检验的条件结论，不是已经实现的全模态模型全局最优。
