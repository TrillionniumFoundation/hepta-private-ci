# 固定 η、固定终端解码器：readout 分数误差与策略 surrogate regret

状态：只读源码审查与数学推导，0 新 world、DP、PMF、fit、模型或 native 调用。本文不改变任何已冻结实验。源版本绑定见 SOURCE_REVIEW.json。

## 1. 对应的真实接口与目标

审查对象为新命名 new_lsq159_package_v1/candidate 下 exact.py、gram.py、solve.py 和 selection.py。风险阈值固定 η=1；它不是球约束谱解的乘子 λ。

每个增广节点 i=(physical_state, exact_fee) 位于有限 DAG，合法continuation转移核归一且整个策略在有限步终止。这些核/终端效用必须对应同一law。行动1/2/3为合法 continuation 子集 C_i，终端集合为{0,4,5}。源码要求三个终端均合法。fixed_terminal 用实际 F64 终端分数、原最低索引 tie 规则选出 T_i；它与学生 decode 的三个终端分数采用相同计算表达式。

记 t_i 为被选终端的实际 F64 分数，作为精确有理词解释。学生的任一终端选择必是 T_i：其他终端的 F64 分数不大于 t_i，平分时 T_i 的终端索引最低。因此虽然学生 argmax 在全部合法行动上执行，其可选终端仍只有 T_i。有效受限动作集为 D_i=C_i∪{T_i}。

令当前节点的共同调用价 c=1/100。终端 U_i(a) 是 exact.terminal_utilities 定义的
E[R−5(−R−η)_+ | i,a]，
**不含当前调用费**。它已经包括终端累计 fee 的奖励及 hinge 效果。节点价值 V 包含当前与未来调用费。两者不能混淆，否则会重复或漏扣一次 c。

定义 A_i=1+5(h_+−h_-)/2，h_z=(fee+z−η)_+。源码 terms 精确核 A_i∈[1,6]。受限 teacher：
Q*_i(T_i)=U_i(T_i)−c；
Q*_i(a)=−c+Σ_j P_i(a,j)V*_j，a∈C_i；
V*_i=max_{a∈D_i} Q*_i(a)。

最后的全局 −η/4 常数仅在根目标中扣一次：
J_η(π)=V^π_root−η/4。
它不应该在每个 continuation 再扣，也不影响同 η 策略的 regret。

## 2. 分数坐标与精确 Bellman 价值的对应

定义理想分数
q*_i(T_i)=t_i；
q*_i(a)=t_i+[Σ_j P_i(a,j)V*_j−U_i(T_i)]/A_i，a∈C_i。

则对所有 a∈D_i，严格恒等式成立：
Q*_i(a)=U_i(T_i)−c+A_i(q*_i(a)−t_i)。

因此 max q* 与 max Q* 的顺序一致，且遵守同一最低索引平分规则。当前调用费在终端与 continuation 相对比较中相消；V*_j 已含未来调用价。exact.restricted_teacher 的 target_q 正是此表达式，U 的 docstring 也明确排除了当前调用费。

这个锚定只需要单一固定终端 T_i。它不声称其余终端的实际 F64 分数与精确效用保持统一仿射关系。数值舍入或冻结 belief 使其他终端在精确效用上更优时，损失被留在下一节的终端自由度 gap 内。

## 3. Exact performance-difference identity

令学生 π 在同一冻结 DAG 上按实际有限 F64 分数 s_i(a) 贪心选合法行动，包含原 tie 语义。终端分数未改，因此 π_i∈D_i。令 μ_i^π 是从根出发访问增广节点 i 的概率；在 DAG 中每节点最多访问一次。

定义真实的局部 surrogate gap
g_i^π=V*_i−Q*_i(π_i)≥0。
学生价值递推为 V_i^π=r_i(π_i)+Σ_j P_i(π_i,j)V_j^π，其中终端没有后继。于是
V*_i−V_i^π=g_i^π+Σ_j P_i(π_i,j)(V*_j−V_j^π)。
沿有限 DAG 展开，得到严格恒等式：
V*_root−V^π_root=Σ_i μ_i^π g_i^π。
根的 −η/4 常数相消，所以左边也是受限最优 fixed-η surrogate 与学生的差。

概率为零的正式节点/边没有贡献；它们仍可作为拟合支持，但不能用 teacher 的访问概率替代这里的 student occupancy。随机策略若仅在实际贪心最大集合内随机，可对行动求条件期望得到同式。若算法允许非贪心探索，需要另加相应行动选择 gap。

这个恒等式的条件是同一 law、同一合法动作/费用/调用和完整条件核。训练 learned law 的 q* 与 μ 不能直接移用到独立评价 law；后者若无自己的绑定 teacher，则不拥有本节的数值 regret 证书。

## 4. readout 误差的局部与全局上界

把所有实际学生 F64 输出解释为精确有理数。定义
ε_i=max_{a∈C_i}|s_i(a)−q*_i(a)|；
C_i为空时取ε_i=0。终端误差精确为0。

取任一理想最优行动 a*_i。由于学生确实贪心，
q*(a*)−q*(π)
=[q*(a*)−s(a*)]+[s(a*)−s(π)]+[s(π)−q*(π)]
≤|e_i(a*)|+|e_i(π)|≤2ε_i。
这里弱比较已覆盖严格/平分情形，不要求用一个人为正 margin 改写 tie。

乘以 A_i 并使用上一节恒等式：
0≤V*_root−V^π_root
≤Σ_i μ_i^π A_i(|e_i(a*)|+|e_i(π)|)
≤Σ_i 2μ_i^π A_i ε_i。

如果理想或学生行动之一是 T_i，其误差项为0，可用 A_iε_i；两者行动相同则 gap精确0。无 continuation 的末端节点完全无此类误差。若每条路径最多有 H_C 个可继续决策节点，A≤6、ε_i≤ε_max，则粗界为12H_C ε_max。使用 H_C≤6 需要原 tick0..6/末端无 continuation 的合同；不应只从特征里的 remaining_tick/6 猜测这个上限。

## 5. 自由终端 teacher、表示族与优化误差分开

源码还计算允许全部终端的 unrestricted teacher V^free，并逐节点核 V^free≥V*。因此
V^free_root−V^π_root
=[V^free_root−V*_root]+Σ_i μ_i^π g_i^π。
第一项正是 lost_terminal_freedom_root_gap。它是这个冻结终端 decoder 所损失的自由度，不是全159参数类的最小可表示误差证书，也不是需要更多训练步数就必能消除的误差。

第二项来自学生在受限动作集中的选择。它可包含固定特征/共同159坐标的逼近误差、半径与ridge取舍、优化未充分、目标舍入和实际推理舍入。一个 compiled LS 目标的近最优证书不能自动将这些项分离，也不能证明策略类的全局最小 regret。

## 6. F64 目标写入与真实推理误差

源码保存 continuation 的残差目标。设 p_i(a) 是父 head 的实际 F64词，y*_ia=q*_i(a)−p_i(a)，bar_y_ia=RN64(y*_ia)。max_exact_residual_to_f64_error 记录 max|bar_y−y*|，只包括残差写入误差ρ，不包括随后 parent+residual 的加法舍入。

对159向量θ与冻结F64特征φ，定义实数解释的拟合误差 l_ia=θ_aᵀφ_i−bar_y_ia，真实实现误差 ν_ia=s_i(a)−[p_i(a)+θ_aᵀφ_i]。则精确分解为
s_i(a)−q*_i(a)=l_ia+ρ_ia+ν_ia。
θᵀφ指输入词的精确实数点积；实际decode是NumPy matvec再加parent，零θ另有跳过matvec的路径。不能把ν未经后端合同设零，或直接移用旧64维F32界。

低开销的已保存字节上界无需重做53项Fraction点积。若有实际decoder分数、parent、bar_y词及每world的ρ_max，可取
hat_ε_i=max_{a∈C_i}|F(s_i(a))−F(p_i(a))−F(bar_y_ia)|+ρ_max。
它覆盖拟合与推理的共同效果，满足ε_i≤hat_ε_i。没有实际score字节时，只靠理想线性预测不能宣称覆盖真实算术。

源码 rounded_label_changes 会受残差写入与parent相加影响，但不量化一般159 matvec误差。字段名 free_node_targets_with_rounded_label_change 实际比较的是受限action，而非unrestricted action，报告应按真实比较对象解释。

## 7. 从训练 MSE 到 occupancy regret

gram.py 对W个训练world逐world等权，每world n_w 个合法continuation行-动作对等权。名义实数权重 w_i=1/(W n_w)。定义E_i=Σ_{a∈C_i}e_ia²，E=Σ_i w_i E_i，其中e=s−q*。这是“真实分数对精确teacher”的MSE，不自动等于编译二次型数值。

在同一有限world混合上令D_i=μ_i^π/W。平均surrogate regret满足
R≤2Σ_i D_i A_i sqrt(E_i)≤2sqrt(K_π E)，
K_π=Σ_{C_i非空}(D_i A_i)²/w_i。
第二步是加权Cauchy–Schwarz。D_i>0的误差节点必须有w_i>0；缺失支持不能静默删掉，应记未闭合或K=∞。

令H=Σ_{C_i非空}D_i、C_π=max D_i/w_i，还可用较粗的
R≤12sqrt(H C_π E)。
C_π是访问/拟合权重比，不是置信区间。本源码下D_i/w_i=μ_i^π n_w，关键节点的比值可以很大；许多不访问节点降低平均MSE，不能据此判断重要决策误差小。

若另一个实现先在每行内部平均合法动作，权重已改变，常数中须相应加入合法动作数。本文按真实gram.py的行-动作权重写式。训练world之外w=0的状态不能由训练MSE直接覆盖；同分布也不自动提供泛化证书。teacher occupancy不能未经界定替代student occupancy。

## 8. 编译 Gram 证书的范围

gram.py 使用F64权重、块BLAS归约、末尾对称化与F64 ridge相加。solve.py把保存G/b/c的IEEE词解释为精确有理数，核G−mI正定、实际球约束与共同λ残差。它证明这个封存二次型的近最优性，不直接证明原逐行实数MSE近最优。

令bar_f(θ)=Σ_i w_i(θ_aᵀφ_i−bar_y_ia)²+ρ||θ||²，fhat为保存G/b/c定义的二次型。若另有整个半径R球上的统一界|fhat−bar_f|≤κ_R，则
bar_f(θ)−min bar_f≤[fhat(θ)−min fhat]+2κ_R。
可由完整block-diagonal差矩阵构造
κ_R=|Δc|+2R||Δb||₂+R²||ΔG||op，
Frobenius范数可外包op范数。权重RN、归约、对称化和ridge相加必须全部计入。当前源码没有计算κ_R，不能从certified_suboptimality_upper直接跳到第7节的E。

同一权重下，误差分解给
sqrt(E)≤sqrt(E_fit)+sqrt(E_target_rounding)+sqrt(E_inference)。
逐world最大目标舍入误差ρ_w给名义等权 E_target_rounding≤(1/W)Σ_wρ_w²。实际F64权重须用其实际总质量，不能假定浮点权重恰好和为1。

这些是转换条件，不要求当前实验增添重型误差审计。缺少证据时，应保留“编译LS近最优”和“策略质量实测”两层，不补造缺失项。

## 9. fixed-η surrogate 与实际 CVaR 目标

H_η(π)=η+20E_π[(−R−η)_+]≥CVaR(π)，所以
J_η(π)=E[R]−H_η/4−E[N]/100≤J(π)。
本界可给J(π)≥J_η(teacher*)−B，但不能直接断言teacher真实CVaR J与学生之差≤B。

令ζ_η(π)=[H_η(π)−CVaR(π)]/4≥0，则
J(teacher*)−J(π)
=[J_η(teacher*)−J_η(π)]+ζ_η(teacher*)−ζ_η(π)。
若要控制真实J遗憾，还需teacher的ζ项，不能忽略。

小scalar surrogate regret，甚至较大的J，都不保证mean、CVaR、calls三预算分别通过。H_η≤risk_cap是CVaR安全的充分条件，但J_η单个误差界并未给出它。此受限DP本身也未约束在原三预算内。

共同固定η时，world混合的J_η是各world J_η线性平均，故forest occupancy identity适用。实际CVaR须在混合后的完整分布上求，不能平均各world CVaR。selection.py的pooled H区间是另一个独立质量门。

## 10. 只读源码检查结论

exact.py的U明确不含当前call，V含未来call，q*锚定与本推导一致；每条continuation的费用增量已进入child增广fee，不再额外扣一次。合法mask与最低索引tie在teacher和decoder中一致。自由终端gap、目标残差写入误差、原浮点rounded标签计数各有独立含义。

solve.py的共同球证书方向正确。若r_a=(G_a+λI)θ_a−b_a，实际θ在球内、λ≥0且G_a≥mI，则编译目标次优差≤λ(R²−||θ||²)+Σ||r_a||²/(m+λ)。该证书不保证端到端NDU或预算。

selection.py逐world累计同一完整grid的H区间，再求pooled min。每个实际损失原子到上方grid距离≤δ=2^−38时，H在右向的斜率≤1，所以min lower−δ是有效CVaR下界，min upper是有效上界，不需要20δ。Q48乘幂是其有限F64域中的精确缩放；64×128×2^48=2^61，累计不溢出int64。严格三预算/J区间门、最早scale平分规则与“回退zero不等于E6安全”的范围正确。

这些判断继承原functional_bounds正确性以及输入mean/calls确由同一完整PMF和occupancy计算/绑定。这里只读当前候选源码，没有执行任何统计、solver或新世界，也没有审计尚未提供的完整phase runner。
