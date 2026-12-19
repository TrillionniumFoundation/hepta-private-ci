# 首次命中/存活混合 law 的训练导数合同

## 1. 已有结果与本页新增接口

已实读 [FROZEN_LAW_VJP_ZH.md](../FROZEN_LAW_VJP_ZH.md)（c9a61dd）、[JOINT_LAW_VJP_ZH.md](../JOINT_LAW_VJP_ZH.md)（8dedd33）、[renewal_reference_v2.py](../renewal_reference_v2.py)（3dda28a）与 [initial_gap_kernel.py](../initial_gap_20261217/initial_gap_kernel.py)（607ec10）。前者已有 first-passage CDF 的四坐标导数及 count-tail VJP；后者的 n=0 score 已是本页的 killed-gap score。已有 joint VJP针对固定时长的 count/voltage 收益，不是停止在第一次命中的时间/终点混合观察。

本页复用这些解析结果，新增同一混合 law 的共同观察坐标、joint score、零均值与可积性、reset后参数路径，以及可变clock的边界处理。当前采样工程结果另行归档；本页没有新增代码执行、数据、cohort、抽样或训练。数学对象仍是单标量常系数 Brownian held segment，不替代native active40或相关多neuron停止分布。

## 2. 固定正clock的共同观察空间

固定h>0，参数χ=(g,μ,σ,b)，g>0、σ>0、b>0。初始电压v=b−g，未重置增量Δ_t=μt+σW_t，τ=inf{t:Δ_t≥g}，D=τ∧h。在实数模型中，观察空间是两个不相交分支：
\[
\mathcal O=(\{\mathrm H\}\times(0,h))\ \sqcup\
(\{\mathrm S\}\times(0,\infty)).
\]
hit观察O=(H,s)，survival观察O=(S,u)。其共同基准测度是分支计数测度乘各自Lebesgue测度；不把参数相关的reset-gap原子b或survival-duration原子h当作独立连续观察。

令q=σ²h，z=g−u−μh，a=2gu/q，κ(a)=a/(e^a−1)，0<κ≤1。无条件分支密度为
\[
f_\chi(s)=\frac{g}{\sigma\sqrt{2\pi}s^{3/2}}
 \exp\!\left[-\frac{(g-\mu s)^2}{2\sigma^2s}\right],\quad0<s<h,
\]
\[
p_\chi^0(u)=\frac{e^{-z^2/(2q)}}{\sqrt{2\pi q}}
 (1-e^{-a}),\quad u>0.
\tag{1}
\]
于是∫₀ʰf ds=H_g(h)，∫₀∞p⁰du=1−H_g(h)。同一次joint观察只计一次密度，不能再额外加一个重复的Bernoulli事件score。

这也说明采样实现中的“先I、再条件hit time”没有丢掉事件概率：若改写为条件密度f/H，其score必须减∂logH，而hit Bernoulli score加回∂logH，才得到下表。survival条件密度p⁰/(1−H)同理。不能把条件hit score单独当joint score。

## 3. 四坐标解析score

以下偏导固定表中观察s或u，且g、μ、σ、b彼此独立：

| 坐标 | hit：∂log f(s) | survival：∂log p⁰(u) |
| --- | --- | --- |
| g | 1/g−(g−μs)/(σ²s) | −z/q+κ/g |
| μ | (g−μs)/σ² | z/σ² |
| σ | −1/σ+(g−μs)²/(σ³s) | (z²/q−1−2κ)/σ |
| b，固定g | 0 | 0 |

survival行恰是旧initial-gap kernel的n=0分支，不重写另一套law。hit行来自first-passage density的普通微分，不能拿旧n≥1的固定clock count/gap score替代。τ的密度与N_h≥1事件之后的terminal-gap分布携带不同信息。

b的零law偏导只在固定g的坐标成立。若实际独立坐标为(v,μ,σ,b)，则g=b−v，当前段的S_v=−S_g、S_b=S_g。若网络直接输出g与b，则用前表及真实encoder Jacobian；两种坐标不能混用。

### 3.1 零均值的分支核验

在局部紧参数邻域g≥g_min>0、σ≥σ_min>0、有限h和μ上，后述支配条件允许交换微分与积分。对j∈{g,μ,σ}，
\[
\int_0^h f S_j^{\mathrm H}\,ds=\partial_jH_g(h),\qquad
\int_0^\infty p^0 S_j^{\mathrm S}\,du=-\partial_jH_g(h).
\tag{2}
\]
故E[S_j]=0；b行恒为0。不能要求每个无条件分支单独score均值为0。

这些右端可以直接用旧文§1独立核对。设x=(μh−g)/(σ√h)，
I=exp(2μg/σ²)Φ((-μh−g)/(σ√h))，则
\[
H_g=-2\phi(x)/(\sigma\sqrt h)+2\mu I/\sigma^2,\quad
H_\mu=2gI/\sigma^2,
\]
\[
H_\sigma=2g\phi(x)/(\sigma^2\sqrt h)-4\mu gI/\sigma^3,\quad
H_h=f_\chi(h).
\tag{3}
\]
这里H_g左侧表示对距离g的偏导，而H_g(h)在其余地方表示从距离g出发的CDF。

另有不依赖CDF相消的drift核验：两分支统一
\[
S_\mu=(\Delta_D-\mu D)/\sigma^2=W_D/\sigma .
\]
D≤h，因此bounded stopping的Brownian鞅恒等式给
\[
E[S_\mu]=0,\qquad I_{\mu\mu}=E[S_\mu^2]=E[D]/\sigma^2\le h/\sigma^2.
\tag{4}
\]
这只对所声明的停止观察成立；没有声称σ改变时完整连续Brownian path也有同一个dominating measure。

### 3.2 正、零、负drift

有限h的(1)对任意有限μ都成立。μ<0时，P(τ<∞)=exp(2μg/σ²)<1；“永不命中”的质量已包含在有限h的survival分支，不应把f再强行归一为1。μ=0时虽最终命中概率为1，Eτ却无限；本页使用D≤h，不能把有限clock恒等式无条件延伸到h=∞或用1/Eτ替代first-passage hazard。跨μ=0取无限时域极限也不自动与参数微分交换。

## 4. 可积性及可用的二阶矩界

定义P₀=1−H_g(h)，A=exp(μg/σ²)。下面是实数、不含F64误差的保守界：
\[
I_{gg}\le\frac{4A+2P_0}{g^2}
 +\frac{2\mu^2}{\sigma^4}+\frac{2}{\sigma^2h},
\tag{5}
\]
\[
I_{\sigma\sigma}\le\frac{4A+4+8P_0}{\sigma^2}
 +\frac{2(2|\mu|g+\mu^2h)^2}{\sigma^6}.
\tag{6}
\]
结合(4)，全部固定clock score都在L²；cross Fisher由Cauchy–Schwarz控制。

证明要点：令f₀为同g、σ下μ=0的完整waiting-time密度，则
f_μ(s)=A exp(−μ²s/(2σ²)) f₀(s)。在f₀下Y=g²/(σ²τ)服从χ²₁，E(Y−1)²=2。hit分支中
S_g=(1−Y)/g+μ/σ²，
S_σ=(Y−1−2μg/σ²+μ²s/σ²)/σ；
用(a+b)²≤2a²+2b²及s≤h得到hit部分的(5)(6)。survival中p⁰≤φ_q(z)、κ≤1，Gaussian全空间的E[z²]=q、E[(z²/q−1)²]=2给出剩余部分。

这也给出局部dominated differentiation：hit在s↓0处有exp(−c/s)压过score的任意有限负幂，survival在u→∞处有Gaussian尾压过多项式。对一个远离g=0、σ=0、h=0的紧邻域，可以选统一可积包络。payoff及其导数仍须满足对应支配；score有限二阶矩本身不保证任意无界entropic权重可积。

若χ=χ_θ(history)，固定观察历史下S_θ=J_χᵀS。条件Fisher可按J和上界传播；history随机时保留E[||J_χ||² B(χ)]，不能无条件把两个期望相乘。固定clock/compact物理域也不意味着recurrent network的完整Jacobian自动有界。

### 4.1 新观察的g→0尺度与softplus条件

新增hit-time观察使旧count/gap Fisher上界不能原样迁移。固定μ=0、h>0、σ>0，有
\[
g^2 I_{gg}\longrightarrow2\quad(g\downarrow0).
\tag{7}
\]
hit项等于E[(1−Y)² 1{Y≥g²/(σ²h)}]，趋于2。survival项满足
\[
g^2\int p^0(S_g^{\mathrm S})^2du
 \le 2g^2/(\sigma^2h)+2P_0\longrightarrow0.
\]
这是完整joint观察的极限；不是条件于hit后的单独Fisher。

若g=s₀ softplus(ρ)，s₀>0固定，则g'=s₀(1−e^{-g/s₀})≤min(g,s₀)。在g≤G、|μ|≤M、σ≥σ_min、h≥h_min>0时，(5)给
\[
I_{\rho\rho}\le
4e^{MG/\sigma_{\min}^2}+2
 +2s_0^2M^2/\sigma_{\min}^4
 +2s_0^2/(\sigma_{\min}^2h_{\min}).
\tag{8}
\]
若ρ又由encoder产生，还要乘其完整Jacobian或保留相应加权矩。μ=0时I_ρρ趋于2，而非零。它是抑制g⁻²尺度的条件性参数化结果，不是g=0边界的可微性证明，也不扩大当前采样器的紧数值域。h↓0没有此统一界；本页不把“任意正clock可输入”升级为“所有clock上的score方差有统一常数”。

## 5. 物理重构与可训练接口

观察先detach为(H,s)或(S,u)，随后按同一坐标重构：

| 分支 | duration | post-gap | post-voltage | 下一次同barrier gap路径 |
| --- | --- | --- | --- | --- |
| hit | s，固定观察 | b_θ | 0 | J_g,next=J_b |
| survival | h，固定外部clock | u，固定观察 | b_θ−u | J_g,next=0 |

hit后的b是确定性状态重构，不能冒充连续抽到的gap再detach。旧固定clock count/gap law里“后续g=观察U、J_g=0”的结论只适用于相应连续U观察。若下一barrier函数改变，survival后的新gap为u+b_next−b_current，须保留两者Jacobian之差；仅数值相等并不保证导数相消。

本核只记段内资源cD+1_hit κ和效用rD+1_hit j。已付policy/action entry、尚未执行的emission reserve及最终费用仍按上层合同分别处理。若c、κ、r、j、child critic或decoder依赖θ，这些是固定观察下的payoff/state路径导数。参数相关可行mask、预算分支或mode切换须另有局部固定support或边界合同。

对可微F_θ(O)，在共同坐标和局部支配条件下，
\[
\nabla_\theta E_\theta F_\theta
 =E_\theta[\partial_\theta F_\theta+F_\theta S_\theta].
\tag{9}
\]
固定观察偏导中不再微分采样出的s/u；若改用其他合法重参数化估计，须重推其score/path分工，不能与(9)重复计算。

固定η>0、外部reward R与center c的选择合同下，令w=e^{-\eta(R-c)}、D_R=∂_θR：
\[
\nabla Z_c=E[w(S_\theta-\eta D_R)],\qquad
\nabla CE_\eta=E[wD_R]/Ew-E[wS_\theta]/(\eta Ew).
\]
已有affine-partition surrogate J=(1−Ew)/η给无ratio的
\[
\nabla J=E\left[wD_R-\frac{w-1}{\eta}S_\theta\right].
\tag{10}
\]
固定center的baseline用了E[S]=0。η=0单列E[D_R+(R-c)S]。这些是现有risk目标在新law上的接口，不改变每prompt conditional CE与joint-root目标的区别；一般NDU仍按其已声明backup/driver处理，不能自动替换为(10)。

## 6. 可变clock：两种等价坐标及边界项

首版训练合同先固定正h。若在一个h∈[h_min,h_max]⊂(0,∞)邻域内让h可微，固定s的hit密度本身没有h，但其支撑(0,h)在移动。对光滑分支payoff，
\[
\frac{dJ}{dh}
=f_\chi(h)F_{\mathrm H}(h-,h)
 +\int_0^h f\,\partial_hF_{\mathrm H}\,ds
 +\int_0^\infty p^0(\partial_hF_{\mathrm S}+F_{\mathrm S}S_h^{\mathrm S})\,du,
\tag{11}
\]
\[
S_h^{\mathrm S}
 =\mu z/q+\frac{z^2/q-1-2\kappa}{2h}.
\]
hit边界使用内部trace，不由零概率点上的任意tie赋值替代。最小反例是F恒为1：真实导数0，若省掉边界项，no-hit部分单独给−f_χ(h)≠0。

也可选固定支撑r=s/h∈(0,1)，hit密度改为h f_χ(hr)，得到
\[
S_h^{\mathrm H,r}=\frac1h+r\,\partial_s\log f_\chi(hr)
 =-\frac1{2h}+\frac{g^2}{2\sigma^2h^2r}-\frac{\mu^2r}{2\sigma^2},
\quad \partial_hs=r.
\tag{12}
\]
g、μ、σ的hit score仍取前表s=hr；no-hit采用u坐标与(11)。此时
∫₀¹h f(hr)S_h^{H,r}dr=f(h)，与survival的−f(h)相消。payoff要加入r∂_sF_H等时钟路径项；不能再额外加(11)的边界通量。

同一局部紧域中exp(−c/r)保证换积分导数。一个可用的二阶矩上界是
\[
I_{hh}^{(r,u)}
 \le\frac{A+2+4P_0}{h^2}
 +\frac{\mu^4}{2\sigma^4}+\frac{2\mu^2}{\sigma^2h}.
\tag{13}
\]
它由S_h^{H,r}=(Y−1)/(2h)−μ²r/(2σ²)及survival平方界得到。它不是h→0的一致控制。

h=min(requested_clock,remaining_horizon)、硬可行mask、terminal-first边界与带参数的STOP规则仍可能产生切换点；固定支撑变换不把这些hard guards自动变成可微。工程U_time=1的边界fixture也不属于连续训练law的普通正密度样本。

## 7. 后续最小实现与验收范围

下一实现可只新增first-order log-density/score API：输入detached mark与s或u，以及live(g,μ,σ,b)，返回(1)与前表；由同一观察坐标重构post-state/成本/payoff后接现有law-VJP接口。fixed-h先完成，再单列fixed-r的h导数。不能静默替换旧count/gap算子。

必要验收包括：两branch的normalization及(2)(3)分支score积分相消、(4) stopped-drift恒等式、hit/survival物理重构Jacobian、旧n=0 score一致性、固定观察有限差分和边界/数值拒绝。这里仅登记接口，不创建新的cohort或调用任何sampler。

解析score针对理想连续law。当前有限bases/F64反演器有独立的数值误差和拒绝出口，已有工程gate不证明其离散程序law的无偏score。若用于实际训练，需要保留该近似/失败合同及相应误差预算；不能删去失败world、把libm误差设0或将数值反演through-AD与解析score叠加。新观察下的Fisher界、固定θ控制最优与非凸网络训练最优也仍是不同命题。
