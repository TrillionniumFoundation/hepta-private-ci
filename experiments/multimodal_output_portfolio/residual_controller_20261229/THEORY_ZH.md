# 用策略残差部署有限 NDU 控制器

## 1. 范围和完整策略坐标

只沿用 finite_ndu_hcsn_bridge_20261229 冻结的两日期、四过程、八事件、完整七维创新、固定 HCSN 服务流与固定成本。冻结文件不修改。本文没有自然 encoder/decoder，也没有声称神经网络参数目标是凹函数。

令早期服务份额 x∈R⁴，观察 J=j 后的晚期新增份额 y_j∈R⁴。全部确定性历史反馈策略由 q=(x,y_1,…,y_4) 表示，可行域为

\[
P=\{x,y_j\ge0:\ \mathbf1^Tx+\mathbf1^Ty_j\le1,\ j=1,\ldots,4\}.
\]

早期 q 不使用尚未揭示的目标；y_j 只是预先声明的反馈映射，在 J 揭示后选择对应行执行。整数部署是 P_K=P∩(K⁻¹Z)²⁰。P 紧、凸，且 ||q||₁≤4−3||x||₁≤4，故 L1 直径不超过 8。

设 α=51B/160，g(s)=(1−exp(−αs))/(1−exp(−α))，B∈[.25,2]，d=λ_sB≥0。G_j(s)=−||g(s)−e_j||²。沿用 H(u)=(1+Δρ)u+Δλlogcosh(u)，a=1+Δ(ρ−λ)>0、C=1/a。完整策略价值定义为

\[
L_j(q)=H^{-1}[G_j(x+y_j)-d\mathbf1^Ty_j],\quad
Y(q)=(G_1(x),\ldots,G_4(x),L_1(q),\ldots,L_4(q)),
\]
\[
F(q)=H^{-1}\{m(Y)-d\mathbf1^Tx-\Delta\beta[\sqrt{1+\|Z(Y)\|^2}-1]\},
\quad Z(Y)=\sum_e p_eY_e\Sigma^{-1}\xi_e.
\]

概率和创新不依赖动作，使用实际 Σ=Σ_ep_eξ_eξ_eᵀ；中心化与协方差线性求解沿用冻结代码。要求严格单调门 Δβmax_e||Σ⁻¹ξ_e||<1。晚期是 Z=0 的独立确定性 profile。此处根 U 和 Z 均由候选策略求得，没有 U/Z 解析答案作为输入。

## 2. 完整策略 F 的凹性，不借助动作 max

在 [0,1] 上 g′=αexp(−αs)/(1−exp(−α))>0，g″=−αg′。记 ℓ₀=g²、ℓ₁=(g−1)²，则

\[
\ell_0''=\frac{2\alpha^2e^{-\alpha s}(2e^{-\alpha s}-1)}{(1-e^{-\alpha})^2}>0,
\quad
\ell_1''=\frac{2\alpha^2e^{-\alpha s}(2e^{-\alpha s}-e^{-\alpha})}{(1-e^{-\alpha})^2}>0.
\]

第一个严格号使用 α≤.6375<log2。因此每个 G_j 严格凹。H′≥a>0 且 H″=Δλsech²u≥0，故 H⁻¹ 递增且凹；L_j 是联合凹函数。

单步算子 T(Y,c)=H⁻¹[m(Y)−c−Δβ(√(1+||Z(Y)||²)−1)] 对 (Y,c) 联合凹：函数 H(u)−m(Y)+c+Δβ(√(1+||Z(Y)||²)−1) 联合凸且对 u 严格递增，其非正子水平集就是 T 的 hypograph。严格单调门还给出 T 对每个 Y_e 严格递增。将凹的 G_j、L_j 和线性的 c=d1ᵀx 代入，按凹性及逐坐标单调性直接得到 F 在 P 上联合凹。

更进一步，q≠q′ 时，若 x≠x′，全部截止 G_j 在真混合处严格提高；若 x=x′，至少一个不同 y_j 的 L_j 严格提高。所有事件正概率、根对它们严格递增，因此 F 严格凹，连续策略最优点唯一。这里没有对动作取 max 的步骤。一般 Bellman 的 max 不保凹；神经参数 θ↦F(q_θ) 也不因此凹。

## 3. 对称 early 与只服务 target 的 late

完整七维基满足 ||Z(Y)||²=Var(Y)/Δ。目标均匀且过程相同，所以同时置换坐标和目标分支不改变 F。将任意 q 的 24 个置换平均，所得策略仍在 P，凹性给出不低于原值的 F；平均策略有 x_i=u、(y_j)_j=v、(y_j)_i=w（i≠j）。

删除每个分支的 off-target 晚期服务 w 不增加任何成本，并减少该分支的非目标输出平方误差；它不改变截止输出。晚期 H⁻¹ 与根 T 递增，所以 F 不下降。因此存在最优策略 x=u1、y_j=v e_j，u,v≥0、4u+v≤1。也可由严格凹性得到其唯一性。服务价格 d 允许闲置，不能强加 v=1−4u。

两输出 actor 使用 s=sigmoid(a_θ)、t=sigmoid(b_θ)，u=s/4、v=(1−s)t。它保证可行，其闭包覆盖上述三角形；有限 logits 不能精确取得部分边界最优点。证书始终对完整 20 维 P 计算，因此不会仅验证这两个 actor 自由度。结论依赖本节的同质、均匀目标、完整风险与固定流条件，不能迁移到任意多模态过程。

## 4. 无动作枚举的全策略上界

记 γ=∇F(q)=(γ_x,γ_y1,…,γ_y4)，m_j=max(0,max_iγ_yji)，M=Σ_jm_j。固定早期总份额 t 后，每个晚期分支可获得 (1−t)m_j；早期的最佳线性值为 t max_iγ_xi。因此

\[
\sigma_P(\gamma)=\max_{v\in P}\gamma^Tv=\max\{M,\max_i\gamma_{xi}\},
\quad \Gamma(q)=\sigma_P(\nabla F(q))-\nabla F(q)^Tq.
\]

M≥0 已包含完全闲置。可取得支撑的顶点是：若早期最大值更大，将全部预算投给该早期坐标、所有 late 为零；否则 early 为零，每个 late 独立把全部预算给其正梯度最大坐标，非正则闲置。只需扫描 20 个数，不枚举预算向量。

凹函数的一阶不等式 F(v)≤F(q)+∇F(q)ᵀ(v−q) 给出

\[
0\le F^*_{\rm cont}-F(q)\le\Gamma(q),\qquad
0\le F^*_K-F(q_K)\le\Gamma(q_K)\quad(q_K\in P_K).
\]

Γ 是实数理论中的上界。粗整数网格的最优点也可能有 Γ>0，因为证书上界使用更大的连续 P。连续 actor 比离线整数 oracle 值高不等于出现负连续 regret；整数 oracle 只作为连续最优值的下界。

## 5. 隐式梯度与根残差预算

令 v_e=Σ⁻¹ξ_e，h_j=H′(L_j)，h₀=H′(F)，z=Z(Y)，

\[
w_e=\frac{p_e[1-\Delta\beta z^Tv_e/\sqrt{1+\|z\|^2}]}{h_0},
\quad A_{ji}(s)=2g'(s_i)[1_{i=j}-g(s_i)].
\]
\[
\partial_{x_i}F=\sum_jw_{1j}A_{ji}(x)
+\sum_jw_{0j}A_{ji}(x+y_j)/h_j-d/h_0,
\quad
\partial_{y_{ji}}F=w_{0j}[A_{ji}(x+y_j)-d]/h_j.
\]

设 late/root 根方程的真实绝对残差分别不超过 r₁,r₀，其余终值、概率、投影与运算视为精确。则 e₁=Cr₁、e₀=Cr₀+C²r₁ 分别界定根误差。令 b=Δλ，L_g=α/(1−e⁻ᵅ)，a=1/C，

\[
e_z=e_1\sum_{e\in continue}p_e\|v_e\|,\quad
d_{h0}=be_0/a^2,\quad d_{h1}=be_1/a^2,
\]
\[
d_{w,e}=p_e\left[\frac{\Delta\beta\|v_e\|e_z}{a}
+(1+\Delta\beta\|v_e\|)d_{h0}\right],\quad
t_e=d_{w,e}/a+|\widetilde w_e|d_{h1}.
\]

这是因为 z↦−βz/√(1+||z||²) 的 Jacobian 算子范数≤β，且 |H′(u)−H′(v)|≤b|u−v|。利用 |A_ji|≤2L_g，梯度误差的一个显式统一上界是

\[
\varepsilon_g=\max\left\{
2L_g\left(\sum_{stop}d_{w,e}+\sum_{continue}t_e\right)+d\,d_{h0},
(2L_g+d)\max_{continue}t_e\right\}.
\]

对任意给定近似梯度 \(\widetilde\gamma\) 和真正满足 ||γ−\widetildeγ||∞≤ε_g 的误差界，L1 直径给出

\[
F^*_{\rm cont}-F(q)\le
\widetilde\Gamma(q)+8\varepsilon_g,
\quad |F(q)-\widetilde F(q)|\le e_0.
\]

值区间可取 [\widetilde F−e₀,\widetilde F+e₀+\widetildeΓ+8ε_g]。代码报告 observed root residual 代入后的贡献；它不是包含所有浮点舍入的区间证书。有限差分样本误差是实现资格，不充当全域 ε_g。实际 flow 误差、协方差求解舍入与全部 F64 舍入仍需另行认证。

## 6. 一般有限时域 Bellman/greedy 残差

此段不要求动作目标凹。设每期 T_t^a 对下一期值逐坐标单调且 sup 范数 L_t-Lipschitz，M_tV=max_aT_t^aV，最优 V_t*=M_tV*_{t+1}。给定近似 critic \widehat V、部署策略 π，定义真正全域界

\[
r_t=\|\widehat V_t-M_t\widehat V_{t+1}\|_\infty,
\quad g_t=\|M_t\widehat V_{t+1}-T_t^\pi\widehat V_{t+1}\|_\infty,
\quad \epsilon_N=\|\widehat V_N-G\|_\infty.
\]

设 E_t=||\widehat V_t−V_t*||∞、D_t=||\widehat V_t−V_t^π||∞。三角不等式逐项得到 E_t≤r_t+L_tE_{t+1}、D_t≤r_t+g_t+L_tD_{t+1}，终值 E_N=D_N=ε_N。展开两式并相加得

\[
0\le V_0^*-V_0^\pi\le
\sum_{t=0}^{N-1}\left(\prod_{s<t}L_s\right)(2r_t+g_t)
+2\left(\prod_{s<N}L_s\right)\epsilon_N.
\]

若 action value 数值误差统一≤η_t，用数值动作值形成的残差界满足 r_t≤\widetilde r_t+η_t、g_t≤\widetilde g_t+2η_t，故相应加 4η_t。这仍要求对所有可达状态/动作真正有效的上界；任意网络 critic 的随机样本误差不能代替它。当前 actor-only 实验直接使用第 4 节完整策略证书，不宣称已训练/验证一般高维 critic。

## 7. 资格与部署含义

独立 Brent 检查根/值，有限差分检查 20 坐标梯度，SciPy 线性规划独立检查支撑公式，随机可行策略检查一阶凹上界。粗根精度实验单独检查第 5 节误差预算。训练不调用 Bellman solve，不读取测试 oracle；训练权重先冻结，之后才构建持出 K12/K24 oracle。

部署输入固定 profile，actor 产生预算策略，评估五个根与七维 Z，计算 Γ。未达预注册阈值时保留失败，并可按固定上限做非枚举模型优化；停止仍由 Γ 检查。整数动作必须显式量化并检查 carry，量化后的 Γ 和离线 regret 分开记录。这给出限定参考问题的可学习控制器与可复核残差路径，不等于所有多模态训练/推理 blocker 已闭合。
