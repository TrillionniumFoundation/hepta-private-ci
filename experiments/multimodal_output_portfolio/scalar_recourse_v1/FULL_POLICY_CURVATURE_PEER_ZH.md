# 全20维强凹证明：独立同行审阅

状态：SOURCE_ONLY／SYMBOLIC_ONLY。审阅者 /root/runtime_hia。全文读取证明及两份原源码；未导入候选、未运行数值入口、模型、H、solver 或编译，未修改原证明、模型或普通 Git 引用。

## 结论

在原文声明的完整八事件 law、完整七维创新、固定20维可行多面体、非负两段费用、非正值域、terminal-concavity 门及严格风险单调余量下，式 (1)–(8)、(10)、(11) 的推导成立，未发现遗漏因子或无效的凹性合成。式 (4) 确实控制完整20维，式 (6) 的 Γ≥μ‖q−q*‖² 无需额外因子2，边界最优也适用。

唯一建议的公式域补正是式 (9) 显式限定 **τ≥0**。后文已说“选正步长”，因此这不推翻其意图；只是不能把所写不等式解读为任意实数步长。下述意见不把 F64 observed residual 升格成实数证书，也不把完整控制空间强凹性转成共享神经参数强凹性。

## 1. 原件、源码和范围

原 bundle：

- Git blob：41801af6f9fe86acf000b7e829869e870032580c
- UTF-8：35009 B
- SHA256：f07b8c858a5e6f9b4b6abe6cb744067ef77c7b5a9cbeb3a85c34fabd9dc8a1b0

全文读取并核对的五成员：

| 成员 | bytes | SHA256 |
|---|---:|---|
| PROOF_ZH.md | 11134 | 84a578cd3abbc8d51b71ccc35367eefc104465fe50458d26689ff5948f59cff4 |
| SOURCE_BINDING.json | 1720 | 9db6e1c6f1d12a4c6c2b1a7a34cffc3501c1ab46c5605e496b2802e447ed388d |
| original/finite_control.py | 11199 | 640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261 |
| original/policy_residual.py | 8008 | 7d9d13a68ce5cc53572066d752fd32c399b3987ad4450f4219ee3e44629ba140 |
| PEER_NARROW_NOTE.original.txt | 632 | 1909319f39cb5c0173b52b3f2d28602b0a70e5a5f4237ec1bb776e344041ec46 |

绑定 commit 为 31d260c8bfb49391f11be8cf73d928e331c7e391。源码中的 α=51·budget/160、完整事件概率、两次 roots、late_rhs、early fee、全 (5,4) 梯度与 support 均与证明目标相接。finite_control 的整数枚举和 policy_residual 的连续完整多面体是不同优化域，不能互换资格。

源码的真实费用位置是 late RHS 扣 d·Σy_j，根 RHS 扣 d·Σx；roots 内原 reward/time 参数正好产生这些项，证明没有少乘或多乘 t。完整创新在实数中给 covariance=tI 和 ‖Z‖²=Var_p(z)/t。源码的浮点矩阵逆、根求解和容差仍需单独误差包围。

## 2. 曲率、风险与完整耦合

### 2.1 Terminal 和逆函数

令 r=e^(−αs)、A=1−e^(−α)，则

−d²[−(g(s)−τ_target)²]/ds²
=2(α/A)² r(2r−1+τ_target A)。

在 s∈[0,1]、τ_target∈{0,1}、α<log2 下，r>1/2；r(2r−1) 的导数4r−1为正，故共同下界正是式 (1) 的 k_T。没有把 target=1 分支误当最坏分支。

可行性给 G≤0，费用非负给 L≤0；F≤mean≤0，再给 V≤0。因此所有相关 H 逆值非正，确有 ℓ≤H'≤a、1/a≤ψ'≤1/ℓ、ψ''≤0。两层 1/a 均有依据；外层及 late 的 ψ'' 项符号都可安全舍弃以求保守曲率下界。

### 2.2 八事件风险余量

设 s²=1+Var_p(z)/t。偏导

F_i=p_i[1−γ(z_i−mean)/s]

与完整 source 的 projected-risk 梯度相同。加权方差给

(z_i−mean)²≤[(1−p_i)/p_i]Var_p(z)，
Var_p(z)/s²≤t。

故 F_i≥p_i[1−γ√(t(1−p_i)/p_i)]。代入 p_D=δ/4、p_L=(1−δ)/4 得原 m_D、m_L，无遗漏 t 或四事件因子。完整基底还给 ‖inverse_xi_i‖²=(1/t)(1/p_i−1)，所以此解析门与 source 的严格风险余量相接。观察到的浮点 margin 本身不构成该实数门的认证。

### 2.3 20维而非对称子族

全方向 h=(u,v₁,…,v₄) 必须保留 ‖u+v_j‖²。原式

−D²V[h,h]≥(k_T/a)[A‖u‖²+BΣ_j‖u+v_j‖²]

中的 A=δm_D、B=(1−δ)m_L/(4a) 正确。每坐标块的三个横向特征值为 B；剩余二维块 trace=A+5B、det=AB，其最小根为原 λ−。该根小于 B，因此原 λ− 确是整个五维块的最小值。μ=(k_T/a)λ− 和保守 μ₀=(k_T/a)AB/(A+5B) 都有效。

δ趋零、d=γ=0、方向 v_j=−u 的反例正确：late 最终配置全不变，只有 deadline 权重趋零，故不能给整个开放 Profile 域一个统一正 μ。

## 3. 统一菜单常数和 gap/距离

对原稿所列 t=1/2、ρ=2/5、η=3/20、γ=3/10、δ∈[1/4,3/4]、budget≤2 范围：

- a≤5/4，风险余量≥m*=1−√(5/6)；
- k_T≥2e^(−51/80)(2e^(−51/80)−1)=k_under；
- A≥m*/4，B≥m*/20；
- AB/(A+5B) 对 A、B 单调递增，因此该比值≥m*/40；
- 1/a≥4/5，故 μ_menu=k_under·m*/50，等于式 (5)。

本次 bundle 没有完整80-case菜单定义；以上核验是对其明确列出的参数范围，不是对全部实际菜单成员的另一次来源核验。实际冻结菜单归属仍应由原菜单 source/pin 绑定。

强反单调性及约束最优性给

∇V(q)·(q*−q)≥μ‖q−q*‖²，

再用完整 support 得 Γ≥μ距离²。原式 (6) 的无2系数成立；仅凭值差上界时才回到 sqrt(2ε/μ)。不需内点最优或 ∇V(q*)=0。

可行多面体具有 ‖q‖₁≤4、‖q‖₂²≤4；非负性给直径≤2√2，两个不相交的 late-product 顶点达到界，ℓ₁直径8也准确。因此式 (7) 对完整梯度误差及完整 support-minus-dot 求值误差成立。source 的 tolerance-feasible 与 observed_root_budgeted_gap 均不足以单独替代严格可行和实数 G；原文对此的限制应保留。

## 4. Envelope 及唯一最小补正

固定可行集合、C²、局部凸参数域内统一 μ>0 和 mixed bounds 下，变分不等式给 q*(θ) 的 Lipschitz 常数≤Lθq/μ；Danskin 和唯一性给 ∇θE=∂θV(θ,q*)。式 (8) 以及 L_E=Lθθ+Lθq²/μ 正确。对 approximate argmax 作 stop-gradient 的限制必要；小 Γ 不控制优化程序的 dq/dθ。

### 精确文字补正

在 PROOF_ZH.md §6 中只替换一次原子串：

原文：
“对方向h、近似梯度g_tilde、”

建议：
“对非负步长τ≥0、方向h、近似梯度g_tilde、”

其余式 (9)、预算、源码与原目标不变。原文随后已经要求“选正步长”，所以这是显式量词补正。

若要允许有符号 τ，则应改为

E(θ+τh)−E(θ)
≥τ·g_tildeᵀh−|τ|ε_g‖h‖−(L_E/2)τ²‖h‖²。

不能只给误差项乘 τ。符号反例：V(θ,q)=−μ‖q‖²/2 与 θ 无关，故 E≡0、L_E=0；取一维 h=1、g_tilde=−ε、ε_g=ε>0、τ=−1。未限定步长的原写法会要求0≥2ε。此反例不涉及数值执行，也不影响正步长版本。

参数步的完整线段须仍在同一合法凸邻域；source 参数端点只允许相应单侧步。改变 budget 会同时改变 α 和 d，不能用 price-only 结果代表总参数梯度。

## 5. Price-only mixed bounds 独立重推

固定 α,p,t,a,b,γ，只变 d∈[0,dbar]。c₂=b/ℓ³、G₁=α/(1−e^(−α))。

四个分量各有 |∂_iG_j|≤2G₁，故 ‖∇G_j‖≤4G₁。late 原输入 r_j=G_j(x+y_j)−dΣy_j 的 early 和 late 梯度块分别是 ∇G_j、∇G_j−d1，得到原 K。又 |r_{j,d}|≤1、‖r_{j,qd}‖=2，故

|L_{j,d}|≤1/ℓ，
‖L_{j,qd}‖≤c₂K+2/ℓ。

四个 deadline 与四个 late 的 Frobenius 界给 ‖Dz‖op≤K_Z 和 ‖∂dDz‖op≤M_Z，两个前置因子2都正确；另有 ‖z_d‖₂≤2/ℓ。

由于 F_i>0 且 ΣF_i=1，‖F_z‖₂≤1。风险 Hessian 的方括号为半正定且不超过 Q：

−F_zz=γ[Q/s−(Qz)(Qz)ᵀ/(t s³)]，0≼括号≼Q。

Q≼diag(p)，max p_i≤1/4，所以 ‖F_zz‖op≤γ/4。因此 R=F(z)−dΣx 满足

|R_d|≤1+1/ℓ，
‖R_q‖≤K_Z+2dbar，
‖R_qd‖≤M_Z+γK_Z/(2ℓ)+2。

最后 late 的 L_{j,dd}=ψ''(r_j)(Σy_j)²≤0 且绝对值≤c₂。用正权重 ΣF_i=1，而不是把四行逐项粗加，给

R_dd≤0，|R_dd|≤γ/ℓ²+c₂。

将这些界代入 V=ψ(R) 的两次链式法则，恰得原式 (10)、(11)，未发现缺漏因子。固定 budget 时 θ=service_cost 的一次和二次系数分别乘 budget、budget²，正确。

/root/initial_actual_peer 在本审阅期间对上述 price 常数作了纯符号窄核，也未发现遗漏；其未读取新完整稿或执行任何入口。本报告的全文审阅责任仍由 /root/runtime_hia 承担。

## 6. 接纳边界和操作记录

建议 Root 接纳本完整实数推导，并在正式定稿中补 τ≥0 一句。保留以下边界：

1. μ 认证完整连续策略域，不认证整数格点最优值相同，也不认证神经参数空间的强凹性。
2. 需要完整创新和正风险权重；不完整风险、移动支持、移动可行集合或未纳入的 θ-law/clock 导数不能自动继承。
3. 当前浮点目标/梯度/可行性残差仍是观察量；本证明未生成 G、eθ、区间 μ 的运行证书。
4. 统一菜单 μ 仅按声明范围成立，实际菜单逐成员来源接合不在本次两源码 bundle 内补造。
5. 没有新最优解、数值 μ、80-case 重跑、模型调用或 H 执行。

原 Git whole string始终保持精确35009 B。本地写入副本时工具曾额外加一个末尾 LF，得到35010 B／e0bed9c02ee3e54ab2b15f3138a3712416dc29ad567098ff912aa23c3c3dbf27；已仅删除这一额外 LF，并核回原 whole pin。五成员内容从未改变。这是本地传输副本修正，不是证明或候选缺陷。
