# 平方根 NDU 到连续输出控制：局部一致性、组合 Hamiltonian 与有限 fuel QVI

状态：独立条件数学稿；没有新科学、模型、求解器、H、云或 Git ref 操作。旧源码、费表、时钟和实际结果不改。本文证明的是明确定义的新步长族的局部一致性及若干有限比较不等式；不声称当前83/818图、一般PDE、BSDE或神经训练已经收敛。

## 1. 同一条件 law 上的有限步算子

固定当前可见完整状态、控制和一步条件概率 (p=(p_i)_{i=1}^m)，(p_i\ge0,\sum_i p_i=1)。零概率列可以保留，但不对它作除法。令 (h>0,\beta\ge0)，

\[
\bar v=p^Tv,\quad \mathcal V_p(v)=\sum_i p_i(v_i-\bar v)^2,
\quad S_h(v)=\sqrt{1+\mathcal V_p(v)/h},
\]
\[
G_{h,p}(v)=\bar v-h\beta\{S_h(v)-1\}. \tag{1}
\]

一步均值 \(\bar v\) 与固定外部任务测度 \(\mu_{task}\) 是不同对象。所有值比较使用同一 (p,h,\beta)；若 p 随参数或动作变动，固定 p 的导数不是全导数。

设共同闭值盒 (K=[L,U])，宽度 (D=U-L)，整个比较域满足

\[
\beta D\le1. \tag{2}
\]

**命题1。** 在 (K^m) 上，(1)保序、现金可加、凹且sup范数1-Lipschitz。若 βD<1，正参考支持上具有统一严格正权重。

证明。置 (C_p=\operatorname{diag}(p)-pp^T\succeq0)，则

\[
\partial_{v_j}G=q_j=p_j\left[1-\frac{\beta(v_j-\bar v)}{S_h(v)}\right],
\quad\sum_jq_j=1,
\quad(1-\beta D)p_j\le q_j\le(1+\beta D)p_j. \tag{3}
\]

共同盒内的线段积分给保序和 \(|G(v)-G(w)|\le\|v-w\|_\infty\)。不需要把 (w\pm\epsilon\mathbf1) 移到盒外。现金恒等式 (G(v+c\mathbf1)=G(v)+c) 在代数上对所有实数c成立；作为受限问题结论时，两端还须在准入域。特别地，(G(c\mathbf1)=c)，盒内 (\min v_i\le G(v)\le\max v_i)。

对任意z，

\[
z^TD^2G(v)z=-\frac\beta{S_h}z^TC_pz
+\frac\beta{hS_h^3}(z^TC_pv)^2
\le-\frac\beta{S_h^3}z^TC_pz\le0. \tag{4}
\]

最后用PSD Cauchy–Schwarz和 (v^TC_pv=h(S_h^2-1))。故凹性对全部实数v成立；保序和1-Lipschitz不能由凹性推出，必须保留(2)或验证整个比较线段上的 (q\ge0)。现金方向必为零曲率；β=0、零概率列或退化噪声不应被称作严格凹。证毕。

当前 (K=[-1/16,1]) 的D=17/16。flow的β=1/2给比例界[15/32,49/32]；initial的β=1/4给[47/64,81/64]。这些界对所有h>0成立，不把risk h缩小自动等同物理细化。当前源在此正支持盒内使用与概率约束G+相同的正KKT分支；出盒或负q时不得把裸公式称作全域保序G+。

## 2. 只需一步矩的一致性定理

记 (v=\phi(t,s))，(Y_h^a=\phi(t+h,S_h^a))。对全部当前合法控制a一致假设

\[
E[Y_h^a]=v+h\mathcal A^a\phi+h e_m^a(h),\qquad
\operatorname{Var}(Y_h^a)=h Q^a\phi+h e_q^a(h), \tag{5}
\]

其中 (Q^a\phi\ge0)，β、\(\mathcal A^a\phi,Q^a\phi,\ell^a,v\) 统一有界，\(\sup_a|e_m^a(h)|\to0,\sup_a|e_q^a(h)|\to0\)。真实方差非负，故Q+e_q≥0。这里ℓ是**有符号运行效用率**；有正成本c时写成收益率减c，与后文的凸成本函数分开。

声明新的缩放合同

\[
\gamma_h=(1+\rho h)^{-1},\quad\rho\ge0,\qquad
T_h^a\phi=\gamma_h\{G_{h,p_h^a}(Y_h^a)+h\ell^a\}. \tag{6}
\]

固定调用费没有被暗中换成费率；(6)是新的运行费率假设。

**定理2。** 所有child值和比较函数处于同一合法盒、(2)对全部控制一致时，

\[
\frac{T_h^a\phi-v}{h}\longrightarrow
\mathcal H^a[\phi]=\mathcal A^a\phi+\ell^a-\rho v
-\beta\{\sqrt{1+Q^a\phi}-1\}, \tag{7}
\]

收敛一致于控制。若 (M_H\ge\sup_a|\mathcal H^a[\phi]|)，则明确上界为

\[
\sup_a\left|\frac{T_h^a\phi-v}{h}-\mathcal H^a[\phi]\right|
\le\gamma_h\left(\sup_a|e_m^a|+\frac{\bar\beta}{2}\sup_a|e_q^a|\right)
+\frac{\rho h}{1+\rho h}M_H. \tag{8}
\]

证明。(5)直接代入(1)，用 \(|\sqrt{1+x}-\sqrt{1+y}|\le|x-y|/2\)（x,y≥0）。精确地

\[
\frac{T_h^a\phi-v}{h}=\gamma_h\bigl[\mathcal A^a\phi+\ell^a-\rho v+e_m^a
-\beta(\sqrt{1+Q^a\phi+e_q^a}-1)\bigr].
\]

减去(7)即得(8)。没有交换任意极限与积分；全部量是有限条件一步矩。若运行率为ℓ_h，误差加 \(\gamma_h\sup_a|\ell_h-\ell|\)。若值计算另有每步误差η_h，生成元误差加η_h/h，故需要η_h=o(h)，固定正误差门不够。

在同一动作集上，\(|\sup_a f_a-\sup_a g_a|\le\sup_a|f_a-g_a|\)，所以控制上确界也局部一致。无需每个h取得最优，但若把sup解释成可部署策略值，另须矩形非预见策略类及可测ε-selector。动作集A_h(s)随h变化时，还须证明其内/外逼近和Hamiltonian连续性，不能仅核几个控制点。

## 3. 扩散族及可检查的余项阶

考虑新一步接口

\[
S_h^a=s+h b_a(s)+\sqrt h\,\sigma_a(s)\xi,
\quad E[\xi\mid\mathcal F_t,a]=0,\quad
E[\xi\xi^T\mid\mathcal F_t,a]=I. \tag{9}
\]

本节离散API的ξ具有有限支持，与第1节有限m定义一致；不以连续高斯law替代实际有限law。条件law相对于含当前输入、state、控制、law参数及共享噪声的同一可见历史；分别边缘独立性不能代替联合条件law。全部一步线段在合法域内，控制一致有 \(\|b_a\|\le B\)、\(\|\sigma_a\xi\|\le S\)。

令 \(\phi\in C^{2,3}\)：空间一至三阶导数由M1、M2、M3界住，时间一、二阶由Mt、Mtt界住，\(\|D_s\phi_t\|\le M_{tx}\)，均覆盖一步线段和时间片。则

\[
\mathcal A^a\phi=\phi_t+b_a\cdot D\phi+\tfrac12\operatorname{tr}(\Sigma_aD^2\phi),
\quad Q^a\phi=D\phi^T\Sigma_aD\phi,\quad\Sigma_a=\sigma_a\sigma_a^T. \tag{10}
\]

置 (K_h=M_t+M_1B+\tfrac12M_2(B\sqrt h+S)^2\)，有

\[
|e_m^a(h)|\le\tfrac12M_2B^2h+\tfrac16M_3\sqrt h(B\sqrt h+S)^3
+M_{tx}(hB+\sqrt hS)+\tfrac12M_{tt}h=:R_m(h), \tag{11}
\]
\[
|e_q^a(h)|\le2M_1SK_h\sqrt h+hK_h^2=:R_q(h). \tag{12}
\]

证明。对z=hb+√hσξ作二阶空间Taylor；漂移/噪声交叉均值因Eξ=0消失，漂移平方≤M2B²h²/2，三阶余项≤M3‖z‖³/6。时间项相对hφ_t(t,s)的误差≤hMtx‖z‖+h²Mtt/2，除以h得(11)。再写Y_h−v=√hZ+e，Z=Dφ·σξ，EZ=0、|Z|≤M1S、|e|≤hK_h。展开方差，用|EZe|≤M1S hK_h、Var e≤h²K_h²得(12)。代入(8)给完整O(√h)生成元误差。

同控制各atom有相同漂移，因此振幅界更紧为osc_i Y_i≤2M1S√h。只要2β̄M1S√h<1，正参考支持的q_i>0。这确认光滑test function的小步分支，**不代替整个数值值盒的保序/不变域证明**。一般偏斜有限噪声三阶矩非零，不自动将O(√h)提升为O(h)。

若物理步长为δ、risk h=cδ（固定c>0），而discount是(1+ρδ)⁻¹，则风险生成元为

\[
-c\beta\{\sqrt{1+Q/c}-1\}. \tag{13}
\]

若discount改为(1+ρcδ)⁻¹，耗散项则是−cρv。两个合同必须分别记录，不能只换风险时钟标签。

## 4. 稀有的大提交保留非局部项

固定有限mark集合，令条件强度λ_j≥0，Λ=Σ_jλ_j有统一上界。无跳跃概率1−hΛ、mark j概率hλ_j，且hΛ≤1。一次mark可以同时改变多个模态、cache、已提交前缀和预算。当前步的强度、目的地R_j(s)固定于(t,s,a)。先定义冻时刻随机变量 \(\widehat Y_h=\phi(t,\widehat S_h)\)，其中无jump时 \(\widehat S_h=s\)，mark j时 \(\widehat S_h=R_j(s)\)。它不同于第2节推进时钟的 \(Y_h=\phi(t+h,\widehat S_h)\)。记

\[
d_j=\phi(t,R_j(s))-\phi(t,s),\quad
M_J=\sum_j\lambda_jd_j,\quad Q_J=\sum_j\lambda_jd_j^2.
\]

其均值与方差有精确关系

\[
E[\widehat Y_h]=v+hM_J,\qquad
\operatorname{Var}(\widehat Y_h)=hQ_J-h^2M_J^2. \tag{14}
\]

对这个冻时刻变量，归一化方差误差为−hM_J²，风险生成元误差至多βhM_J²/2。不能把(14)不加修改地称为时变Y_h的精确关系。例如φ(t,s)=t且Λ=0时，真实EY_h=t+h。

推进时钟后，假设φ及其时间片中所有mark值仍在同一宽D闭盒，\(|\phi_t|\le M_t\)、\(|\phi_{tt}|\le M_{tt}\)，均对控制一致。逐mark时间Taylor给

\[
\left|E[Y_h]-v-h(\phi_t(t,s)+M_J)\right|
\le h^2(2\Lambda M_t+M_{tt}/2), \tag{14a}
\]
\[
\left|\operatorname{Var}(Y_h)-hQ_J\right|
\le h^2(4\Lambda D M_t+\Lambda^2D^2). \tag{14b}
\]

证明：Eφ_t(t,Ŝ_h)−φ_t(t,s)=hΣλ_j[φ_t(t,R_j)−φ_t(t,s)]，其绝对值≤2hΛM_t，余下时间Taylor≤h²M_tt/2。再置d_j^+=φ(t+h,R_j)−φ(t+h,s)，有|d_j^+−d_j|≤2hM_t和|d_j^+|,|d_j|≤D；于是|Σλ_j[(d_j^+)²−d_j²]|≤4hΛDM_t。时变Y_h的精确方差为hΣλ_j(d_j^+)²−h²(Σλ_jd_j^+)²，得到(14b)。

因此纯jump族满足第2节的矩假设，均值中必须包含φ_t。有限强度jump与第3节扩散组合并满足同样的控制一致矩展开时，

\[
\mathcal A^a\phi=\phi_t+b_a\cdot D\phi+\tfrac12\operatorname{tr}(\Sigma_aD^2\phi)
+\sum_j\lambda_j^a[\phi(t,R_j^a(s))-\phi(t,s)], \tag{15}
\]
\[
Q^a\phi=D\phi^T\Sigma_aD\phi
+\sum_j\lambda_j^a[\phi(t,R_j^a(s))-\phi(t,s)]^2. \tag{16}
\]

这里b是非补偿jump记法中的连续漂移。若使用补偿Poisson SDE，必须同步改变漂移与生成元中的减项，不得把同一强度均值算两次。对于O(1)提交，(15)的差值不能无条件用Dφ·(R_j−s)替换，(16)也不能省掉jump平方。只有另行建立小跳跃极限，才可作这种近似。

如果随机费用K_j在该分支的risk输入内部扣除，(14)应改用d_j=φ(t,R_j(s))−K_j−φ(t,s)；其平方也含K_j。把它仅以平均运行费Σλ_jK_j扣除，是另一个风险位置不同的目标，需要明确声明。即时可选择reset则是第7节的干预算子，不因同有“跳变”一词而等同外生稀有jump。

## 5. 固定critic与joint law下的Merton类份额子问题

本节在固定state、W、critic、输出方向D、相关矩阵R、时钟比例和费用合同下优化份额α；不在这一步同时训练上述对象。设四个输出的共享噪声增量为D diag(α)ξ，Eξ=0、Cov ξ=R⪰0。令d_i为D第i列，s_i=d_i·Dφ，并置

\[
Q=\operatorname{diag}(s)R\operatorname{diag}(s)\succeq0,\qquad
B=R\circ(D^TD^2\phi D). \tag{17}
\]

若critic Hessian在D张成的方向上非正，则B⪯0。直接证明是：对任意z，zᵀBz=E[(diag(ξ)z)ᵀ(DᵀD²φD)(diag(ξ)z)]≤0。这保留跨模态相关项，没有把四次独立选择冒作同时输出组合。

若均值贡献对α仿射、成本c(α)凸，physical/risk时钟比c₀>0固定，则条件Hamiltonian为

\[
H(\alpha)=k+r^T\alpha+\tfrac12\alpha^TB\alpha-c(\alpha)
-c_0\beta\left(\sqrt{1+\alpha^TQ\alpha/c_0}-1\right),
\quad\alpha\in\Delta_4. \tag{18}
\]

c₀是时钟比，c(α)是成本，两者不同。成本有限、下半连续时H上半连续，紧单纯形上至少取得一个最大值。若成本也光滑，令A=√(1+αᵀQα/c₀)，风险项的Hessian为

\[
-\beta\left[\frac Q A-\frac{(Q\alpha)(Q\alpha)^T}{c_0A^3}\right]. \tag{19}
\]

PSD Cauchy–Schwarz给括号矩阵⪰Q/A³：沿z方向，用(zᵀQα)²≤(zᵀQz)(αᵀQα)，剩余系数恰为1/A³。因此(18)凹。若在单纯形切空间T={z:1ᵀz=0}上，−B+D²c⪰m₀I、Q⪰m_QI，且m₀+βm_Q/A_max³>0，则H在Δ₄强凹，最优份额唯一。可取A_max=√(1+max_i Q_ii/c₀)，因为PSD二次型是凸函数，单纯形上的值不超过各顶点最大值。

β=0、s_i=0或Q奇异不导致算法可以使用Q⁻¹；也不必然导致多个最优，因为其他曲率或Q在T上的曲率仍可给唯一性。边界最优的光滑KKT是存在λ，使∂_iH≤λ且α_i>0的坐标取等号。非光滑凸成本可用H的合法超梯度，不得把不存在的普通梯度用于判据。

任意可行α和超梯度g满足

\[
0\le H^*-H(\alpha)\le\max_i g_i-g^T\alpha. \tag{20}
\]

若已验证普通梯度区间g_i∈[l_i,u_i]，一个完全有理的外上界是

\[
\max\left\{0,\max_i\left[(1-\alpha_i)u_i-\sum_{j\ne i}\alpha_jl_j\right]\right\}. \tag{21}
\]

这是当前固定critic/law的全单纯形conditional gap；不是全W优化、全树最优或真实codec质量差。如果实际现金/路由约束形成更小集合，(20)可作为松上界，但算法的线性最优化和新步必须留在真实可行集合。若成本包含P·1_{α_i>0}这样的固定调用费，通常不再是本节凸成本；应分离有限active-set模式或证明别的全局界，不能静默删除费用。

### 5.1 平方根风险的二次近似误差

对所有x≥0，精确恒等式为

\[
\frac x2-(\sqrt{1+x}-1)
=\frac{x^2}{2(\sqrt{1+x}+1)^2}\in[0,x^2/8]. \tag{22}
\]

令H_quad把(18)的风险项替为−βq/2，q=αᵀQα。则

\[
0\le H(\alpha)-H_{quad}(\alpha)
\le\frac{\beta q^2}{8c_0}
\le E_{quad}:=\frac{\beta(\max_iQ_{ii})^2}{8c_0}. \tag{23}
\]

如果某α̂对二次子问题已验证gap≤g，则原平方根子问题gap≤g+E_quad。证明：H*≤H_quad*+E_quad，而H(α̂)≥H_quad(α̂)。这里利用单侧误差，不需要机械加2E_quad；另外的双侧系数误差E仍可能另加2E。无约束逆矩阵公式只有在相应矩阵可逆、β>0、且解满足实际单纯形/边界条件时才是候选；一般精确风险还通过A(α)非线性耦合。已经实现的3dd6/R1条件allocation检查器可承接(18)这类子问题，但本节不声称其当前数据已满足真实网络critic的全域凹性或全域误差条件。

### 5.2 输出份额与计算份额必须分开建模

输出份额α决定各模态在共同增量中的贡献；计算份额κ决定实际分配的内核调用、token/物理步数、精度、带宽和运行时间。一般动作应写成a=(α,κ,路由,提交/设置模式)，其系数是b(s,α,κ)、Σ(s,α,κ)、R(s,κ)和成本c(s,α,κ)。当前(18)固定κ和其条件系数后才优化α。如果改变κ会改变D、R、模型误差或critic，必须计入这些变化，不能沿用固定系数凹性定理。

整数调用数、head mask和已提交不可撤回前缀是离散动作/状态。连续计算份额是另一个松弛合同，需给可实现的取整/调度方案、预算可行性和统一算子误差，不能只把实际调用次数改写为百分比。α(s)、κ(s)须对当前可见历史可测，不能读取未来噪声或未释放目标。一步生成元在当前s冻结控制a；这不需要把策略导数额外塞入Itô的state生成元，但训练共享参数时仍须计入控制系数和初态的链式导数。

预算变化例如dB=−c_cash(s,a)dt，另加实际提交和reset点费用。效用内成本是目标的一部分，现金B是可行性账；除非显式定义第二种惩罚，不得又把同一现金减少量重复从效用扣一次。当前四模态物理实现使用固定quarter份额、固定ticks/h/折扣和有限提交模式；这证明有限接线功能的范围，不证明动态连续portfolio或计算份额训练已经完成。

## 6. 信息状态、停止及点费用

若连续控制要承接当前有限生成任务，状态至少区分四模态latent、cell/质量分布记忆和FIFO历史、剩余现金、完整raw与decoded output、已提交不可撤回前缀、entry/setup已付标记、当前输入与W相关origin、可见信息/target fence、物理/模型/决策时钟和剩余reset fuel。不能仅以400个浮点state词声明Markov充分性；遗漏raw、费用标记或历史可能使同一简化state具有不同合法后继和停止值。

Stop值g包含实际终端质量及该时刻明确应付的emit点费用。固定费用不通过时间细分消失。对于fuel k≥1，即时reset算子定义为

\[
\mathcal M_k V_{k-1}(t,s)=
\sup_{r\in\mathcal R_k(s)}\{V_{k-1}(t,R_r(s))-K_r(s)\}. \tag{24}
\]

空可行集时省略该选项。R_r必须描述完整现金变动、raw/output carry、origin指向、entry标记、prefix和各时钟；不能只把physical state置零或重新prepare。即时reset不乘γ_h，也不把K_r写成hK_r。若实际reset耗费正物理时间，则应另建带时间推进/折扣的转移，不能沿用(24)。

每次reset严格令k减1，其他动作不恢复k，因此任何样本路径至多K次reset，排除了这类干预的Zeno积累。它不自动排除未计入fuel的其他即时动作Zeno；setup或路由切换若也是即时动作，需独立fuel、严格耗时或其他非积累条件。固定setup费可通过entry状态和有限模式切换处理。固定decision费只有在每次真实decision才收，不能直接视为连续运行费率。

## 7. 候选停止/reset QVI及其尚未关闭的条件

在新时间网格、同一矩形非预见策略类、同一完整状态与合法动作定义下，有限步Bellman形式为

\[
V_{h,k}=\max\{g,\mathcal M_kV_{h,k-1},\sup_a T_h^aV_{h,k}\}. \tag{25}
\]

这里flow child取下一时刻；写成V_{h,k}只是函数记号，不是零时长自循环。为看局部一致性，(25)可等价写成

\[
\max\left\{g-V_{h,k},\mathcal M_kV_{h,k-1}-V_{h,k},
\frac{\sup_aT_h^aV_{h,k}-V_{h,k}}h\right\}=0. \tag{26}
\]

只缩放flow剩余项不改变各项非正且至少一项为零这一关系。由第2–4节，对光滑test function得到候选QVI

\[
\max\left\{g-V_k,\mathcal M_kV_{k-1}-V_k,
\partial_tV_k+\sup_a\left[
\mathcal L^aV_k+\ell^a-\rho V_k
-\beta\{\sqrt{1+Q^aV_k}-1\}\right]\right\}=0. \tag{27}
\]

\(\mathcal L^a\)是(15)去掉φ_t后的state生成元，避免重复时间导数；Q含(16)完整jump平方。k=0省略reset。若另有setup干预，需在正确模式/fuel系统中加入其障碍。

如果终点禁止reset，终端条件是V_k(T,s)=g_T(s)。这不保证V_k(T−,s)=g_T(s)：终点前仍可reset而终点突然禁止，会产生向下跳跃。连续终端延拓至少需要g_T≥\(\mathcal M_kg_{T,k-1}\)及其他边界相容条件。若终点允许reset，则终端值是按fuel向上递推的Stop/reset包络，不再只是g_T。必须先选定合同，再谈比较和数值收敛。

**这里没有证明全局QVI或BSDE收敛。** 还需要可测ε-selector/策略拼接、闭合不变函数域、状态/现金边界、合法插值、稳定性和误差控制、适用这一非局部fuel系统的比较原理，以及动作/时间/状态网格共同逼近。经典“单调、稳定、一致+比较”路线也不能自动覆盖未验证的jump、终端不连续或reset结构。

特别地，共享θ的神经策略类通常不是逐状态可拼接的矩形类。逐状态Bellman值可作为该类的松上界或训练oracle；除非证明同一个θ和允许的mask实现了所选整策略，否则不能把它称为可部署的shared-actor最优值。

### 7.1 有限图中的可计算误差累计

固定同一有限非预见图、全部合法动作、条件law和共同合法值域。设一对算子/价值模型的Stop差≤ε_s，每flow算子对同一child值的统一差≤ε_f，每reset差≤ε_r；每flow的child映射sup范数Lipschitz≤γ_h≤1，reset非扩张。任一路径至多n个flow、k次reset。逆拓扑归纳给

\[
|V-\widetilde V|\le\epsilon_s+n\epsilon_f+k\epsilon_r. \tag{28}
\]

证明：Stop贡献ε_s；flow贡献至多ε_f+child误差；reset贡献ε_r+下一fuel误差；max/sup是sup范数非扩张。对固定同一可行策略也成立。动作集不同、critic值出域或只检查已选路径时不能直接使用本界。

若n约为T/h且k固定，消失总误差要求ε_f=o(h)、ε_s→0、ε_r→0。每步固定正的算术误差、近似allocation gap或critic误差都不足以证明该极限；应验证它们形成的实际统一一步误差。有限图(28)本身不是连续PDE比较或收敛定理。

## 8. Jump BSDE比较需要符号条件

对于固定控制、相同前向条件law，可形式上写相容的diffusion/jump递归driver为

\[
f(t,y,z,u)=\ell-\rho y-
\beta\left(\sqrt{1+\|z\|^2+\sum_j\lambda_j u_j^2}-1\right), \tag{29}
\]

并采用dY=−fdt+Z dB+Σ_j U_j(dN_j−λ_jdt)的补偿BSDE记法。u_j是对应mark的完整value jump；若费用在risk内部，其定义也须包含费用。本节没有从原physical源码构造出该BSDE。

对λ_j>0，jump导数的正规化系数是

\[
\kappa_j=\lambda_j^{-1}\partial_{u_j}f
=-\frac{\beta u_j}{\sqrt{1+\|z\|^2+\sum_l\lambda_lu_l^2}}. \tag{30}
\]

在所比较解及线性插值的共同域上，要求κ_j≥−1+ε（ε>0）是标准正权重比较路线的一项充分符号条件；还须适定性、可预测性及保证线性化权重可积的有界性/积分条件。共同jump振幅|u_j|≤D和β̄D≤1−ε给一个可检查的充分条件。零强度mark没有该跳跃积分，不除以零。若只满足βD=1，则(30)给κ≥−1，但这里不据此宣称严格比较或一切边界情况均已关闭。

为什么符号不可省：线性化后的随机指数在第j次跳跃乘1+κ_j；κ_j>−1保持正权重。在有限强度、线性化系数有界等足够可积条件下，正权重表示传递终值及driver的序。全局Lipschitz本身不保证1+κ_j非负。

**显式反例。** 取率1 Poisson过程，driver f(U)=−2U，终值ξ=1_{N_T=1}≥0。令τ=T−t，Markov解为

\[
V_n(t)=0\ (n\ge2),\qquad V_1(t)=e^\tau,
\qquad V_0(t)=-\tau e^\tau. \tag{31}
\]

其jump差U_n=V_{n+1}−V_n，逐项满足∂_tV_n=U_n；即∂_tV_n+U_n+f(U_n)=0，终值也完全相符。这是有限T上的有界解，但Y_0=−T e^T<0，而零终值的解恒为0。f全局Lipschitz，正规化jump系数却为−2；终值顺序不能传递。这个反例不依赖任何数值求解。

## 9. 原实现的三个时钟与费用不能直接细分

本节的源码身份和逐字副本在READSET.json及provenance/中，未运行这些模块。当前9e继承7876的jw_contract规定：FLOW_H=1/4、FLOW_BETA=1/2、ALPHA=5/4（所以flow γ=4/5）、INITIAL_H=1/2、INITIAL_BETA=1/4、PORTFOLIO=(1/4)^4、TICKS=16、HORIZON=2、RESET_LIMIT=1、DURATION=1、P=1/2000。原qvi_batch的DT字面值.0125、AGE=8、TAU=.1；16个tick的名义模型时间为.2，和risk .25、actuator duration 1不同，三者也都不是已校准的墙钟时间。

以下限制是从源码常量和上文精确代数得到，不把任何失败或未运行实验改称通过：

1. 固定γ=4/5时，对常数v有(Tv−v)/h=(γ−1)v/h；除v=0等特殊点外没有有限生成元。若硬拟合γ=(1+ρ_hh)⁻¹，则ρ_h=1/(4h)，不是固定耗散率。
2. 固定decision费P每h支付一次，则T/h次决策总费约PT/h。预算固定时会更早失去可行flow；它不是hP运行费。固定setup/emit/reset费用可以保留为点费用，但相应动作语义必须保持。
3. 固定仅2个flow而让h→0，总物理时域至多2h→0。要逼近固定正时域，需要新的层数/状态/预算合同；不能沿用原83或818有限节点规模作该结论。
4. 固定概率、固定幅度±d的value增量有Var=d²，风险生成元为−β(√(1+d²/h)−1)，随h→0发散。反之，若held drive有界且仅令物理积分增量O(h)，则Var=O(h²)，该风险生成元趋0，不会自动产生非零扩散风险。
5. physical state内部的概率质量扩散是条件状态演化；它不等于在递归value层已经采样了同一Brownian噪声。要得到(9)，必须核实际条件一步矩、共同噪声结构和完整状态的缩放。
6. AGE固定而DT缩小时，FIFO代表的名义延迟随之缩小。若要保留正延迟TAU，则需要新的历史近似/年龄网格，400词接口不能不经证明自动保持充分性。

原固定有限步问题仍可被按原费用与paid J检验；上述限制不否定它。它们只阻止把这个已有离散模型重新命名为已收敛的连续模型。

## 10. 固定任务测度、训练接口与hard codec边界

外部任务分布μ_task应固定。以下是两个不同、各自必须明确的目标：

\[
J_{exp}(W)=\sum_x\mu_{task}(x)V_W(s_W(x)),\qquad
J_{rec}(W)=G_{h_0,\mu_{task}}\big((V_W(s_W(x)))_x\big). \tag{32}
\]

不能因二者使用同一任务权重就把外层期望称为完整初始NDU。确定性encoder输出z₀时，其单任务值为V(z₀)；若同一输入内部另有可学习初态lawκ_W，则应明示条件样本空间、生成概率与初始递归算子。两个不同请求不是同一输入的隐变量场景。以可训练权重重新分配两个请求，可能只偏向当前高值任务；固定μ合同和旧learned参考权重研究应分别保存，不回改原结果。

对于同一固定合法分支内的可微实数模型，固定p时

\[
D_WG_{h,p}(V_W(z_i(W)))=
\sum_iq_i\{(\partial_WV_W)(z_i)+D_zV_W(z_i)D_Wz_i\}. \tag{33}
\]

若条件law也训练，必须另加Σ_i g_iD_Wp_i，其中在单纯形切向Σ_iD_Wp_i=0上可选

\[
g_i=v_i-\frac{\beta(v_i-\bar v)^2}{2S_h(v)}. \tag{34}
\]

证明由dVar=Σ_i(v_i−v̄)²dp_i（切向）与第1节q直接链式求导；给g加同一常数不改变切向值。式(33)包含显式参数导数与state路径导数的加和。跨flow/reset还要反向传播折扣、原点归属与同一共享W；reset的origin依赖W时不能detach。Stop/max并列最优、support变化及hard decoder跳变需要方向导数/次梯度或明确固定策略条件，不能无条件套单一光滑梯度。

实际jw_projection_bridge源码明确把原paid-J与joint-U两份embedding seed合并后作一次8-output shared projection W VJP，同时记录hard_quality_and_joint_policy_held_fixed=true、hard_codec_derivative_claimed=false、foundation_tower_VJP_calls=0。这是条件cotangent接口，不能升级成完整hard-J、全部foundation tower或一般decoder训练梯度；它也不是binary rounding映射的全域经典导数。受影响参数、固定head、同点law/quality、可见输入和实际F32步长必须各有原件身份。

可检验的训练接受仍应以同一固定任务/基线/费用/完整硬输出计算出的真实paid J，以及本轮声明的NDU目标独立值包络作门。预测方向或条件surrogate上升不能替代这些门；失败与HOLD必须保留。对于新连续族，还须单独验证其每步统一误差随h的缩放，不能把少数development样本的改善外推为全控制域保证。

## 11. 本稿已闭合命题与未闭合边界

已证明的有限命题是：(i)共同闭值盒上的q权重、凹性、现金恒等式及L∞非扩张；(ii)控制一致的一步矩条件到显式生成元误差界；(iii)有限支持扩散的O(√h)余项及稀有大jump的完整非局部风险；(iv)固定critic/law条件下四模态allocation凹性、gap、边界与单侧二次近似误差；(v)有正确点费用/完整状态的候选QVI和有限图误差累计；(vi)jump比较的必要警戒、充分符号路线与Lipschitz反例。

未证明的事项包括：真实encoder信息充分性及世界law；所有实际physical/codec状态的统一时间缩放族；全控制域critic/数值误差；一般非局部QVI的比较、解存在与网格收敛；当前shared actor实现任意Bellman拼接；硬质量路径的全参数可微性；全模态foundation训练全局最优。这些不是用文稿结论自动置真的flags。

最小下一步合同见FUTURE_EXPERIMENT_CONTRACT.json：只拟验证有限合成一步矩/余项、费用反例和解析关系。它不调用现有模型，不修改原费用；尚无程序执行、carrier、root批准或actual。未实现的第二独立算术reader不得由作者自己的metadata检查代替。当前frontier消费者7727的该门继续保持独立待办。

## 12. 来源及阅读边界

本文的推导均在以上假设内自含。READSET.json列出实际读取的本地原文、字节/SHA、完整或限定范围；provenance/保存相应全文原字。继承四模态算子/预算只用于核对旧模型身份，不借已有actual证明新连续族。现有动态allocation桥及clock稿提供了问题定义，本文新给显式矩误差、jump展开、符号反例和计算份额限制；相同基本命题不宣称首次发现。

一手文献只用于说明研究背景和标准方法的适用前提，不能代替本稿的条件证明或尚缺的全局条件。引用/获取情况单独记录在REFERENCES_ZH.md；没有把未阅读论文的结论当成本次实验事实。
