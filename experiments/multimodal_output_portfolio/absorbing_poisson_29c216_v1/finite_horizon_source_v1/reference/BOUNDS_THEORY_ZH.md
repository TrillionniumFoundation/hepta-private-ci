# 吸收单跳 Poisson：递归效用、比较与有限时域误差

## 0. 版本、信息及费用坐标

版本 absorbing-poisson-recursive-utility.v1。本片只有理论与源公式；没有执行公式、风险 primitive、QP、ODE、模型、codec、目标、H 或 Git。旧 MM4、B2、N7、标量 C0、Brownian 时钟和已冻结风险包不变。

固定一个 development context，状态为 alive 或吸收标记 (m,j)。模态速率 r_m≥0，条件概率 w_mj≥0、Σ_j w_mj=1。首次事件即结束控制和 running driver。事件 (m,j) 的终端效用是 G_mj；到 T 未跳变的效用是 G_0。全部 payoff、law、偏好和控制集固定，不把目标侧保存表当线上可见 critic。

runtime_hia 的新 adapter 尚未冻结；本稿不把其草稿或消息当实际准入。作者已明确拟选：

\[
C=\mathrm{static}_{15}+\mathrm{critic},\quad
c_m=\mathrm{dynamic}+\mathrm{current}_m+\mathrm{terminal}_m-\mathrm{static}_{15},
\]
\[
Y_{mj}=G^{gross}_{mj}-c_m,\quad G_0=G^{gross}_{stop},
\qquad\mathrm{reported\ value}=u-C. \tag{0.1}
\]

因此 Y_mj−C 恰为原相同分支完整净收益。以下 G_mj 可取 Y。也可以另定义全部净终端，但必须标为不同效用坐标：若 y=u−C、净终端为 G−C，跳差、a、v 不变，正确耗散却是 −ρ(y+C)−κ(y+C)³，而不是 −ρy−κy³。只有零速率、κ=A=0时，两种未经相应平移的定义也相差 C(1−e^(−ρT))。外扣 common 与净 G 放入同一未平移方程一般不等价。

不要既在 G 内扣 c_m，又作为 running fee 再扣。新增 d_m r_m²/2 是独立新 rate cost，不冒称原价包含它。common 的真实现金位置与 Stop 是否能避免费用须另列。

## 1. 数学合同与风险性质

C 控制集是固定非空紧集，0∈C⊂R_+^M。接原 QP 时取

\[
\mathcal C=\{0\le r_m\le\bar r_m,\ k^\top r\le B\},
\quad k_m>0,\ B\ge0. \tag{1.1}
\]

凸性便于 QP；ODE、最大值达到和可测选择只需紧性。假设 d_m,ρ,κ,A≥0、T<∞。原 QP 数值入口仍要求 d_m>0，理论允许 d=0 不等于该入口支持它。

\[
\phi(s)=\tanh^2\sqrt s,\quad g(s)=-A\phi(s),
\quad a_m(u)=\sum_jw_{mj}(G_{mj}-u),\quad
v_m(u)=\sum_jw_{mj}(G_{mj}-u)^2,
\]
\[
h_r(u)=\sum_mr_ma_m(u)-\tfrac12\sum_md_mr_m^2
+g(\sum_mr_mv_m(u))-\rho u-\kappa u^3,\quad
H(u)=\max_{r\in\mathcal C}h_r(u). \tag{1.2}
\]

研究 u_t+H(u)=0、u(T)=G_0。剩余时间 s=T−t 下：

\[
U'(s)=H(U(s)),\quad U(0)=G_0,\quad s\in[0,T]. \tag{1.3}
\]

所有递推沿剩余时间，不能把终值问题当同号的正向日历方程。控制集、过滤、law、driver、费用坐标、时间单位不得递归中临时变化。

已冻结 rate theory 的初等证明足以闭合风险前提。x=√s、t=tanh x、c=1−t²时，

\[
\phi'(s)=tc/x,\quad
-\phi''(s)=\frac{c}{2x^3}(t-x+3xt^2).
\]

括号 N 满足 N(0)=0、N′=2t²+6xtc∈[0,8x²]。故

\[
0\le\phi(s)\le\min(s,1),\quad0<\phi'(s)\le1,\quad
0\le-\phi''(s)\le4/3. \tag{1.4}
\]

零点为可去解析点：φ(0)=0、φ′(0)=1、φ″(0)=−4/3。因此 −A≤g′≤0、0≤g″≤4A/3。零能量应沿原解析分支，不能用含零分母的近似。

## 2. 精确单跳与动态递归 utility

固定可测 r(t)∈C。alive 时标记 (m,j) 强度 λ_mj=r_mw_mj，总强度有界，首次事件非爆炸，生存率 exp(−∫Σr_m)。之后吸收，不再运行 driver。该有限标记模型是新的随机模型，不是把旧确定性 paid frames 宣称为 Poisson 样本。utility Y 唯一；Z 的唯一性只按强度测度 λ_mj dt 几乎处处理解，零强度坐标无可观测作用。

在仅由已接受单跳记录生成的自然过滤内，alive 的历史只有“尚未跳变”和时间；预跳可预测策略可取时间的可测函数。没有额外连续信号、外部随机化或未来标签。加入新信息、预算状态或外部噪声须扩展状态，不能引用本标量合同。

设停止后的补偿计数鞅为 Ñ，定义

\[
f_r(y,z)=-\tfrac12\sum_md_mr_m^2+
g(\sum_{mj}r_mw_{mj}z_{mj}^2)-\rho y-\kappa y^3. \tag{2.1}
\]

在随机期限 τ∧T 上，递归 utility 满足

\[
dY_t=-f_{r(t)}(Y_t,Z_t)dt+\sum_{mj}Z_{mj,t}d\widetilde N_{mj,t},
\quad t<\tau\wedge T,
\]

事件终端取 G_mj，否则在 T 取 G_0，吸收后保持该值。pre-jump 值 u^r(t) 对应 Z_mj=G_mj−u^r(t)。将未补偿跳变漂移加入，恰得

\[
u^r_t+h_{r(t)}(u^r)=0. \tag{2.2}
\]

这直接构造了有限状态递归 utility。v_m 是 E[(G−u)²]，不是 Var(G)：即使条件 payoff 确定，随机等待的补偿跳变仍有非零二阶强度。没有把 Brownian Z 或 native scalar increment当成此跳幅。

唯一性使任意两段 utility flow 可组合；中间时刻代入真实 continuation utility，不重置为 G_0。固定 driver、过滤、law和费用位置给时间一致性。跨阶段重新拟合偏好、重复扣 sunk fee 或更换效用坐标不在定理内。吸收后 driver 必须为0；若继续耗散已吸收 payoff，则需要另一套时间相关 absorbing value。

## 3. 最优 ODE 的存在、唯一及不变盒

\[
L=\min(0,G_0,\{G_{mj}\}),\quad
U=\max(0,G_0,\{G_{mj}\}),\quad I=[L,U]. \tag{3.1}
\]

G_0 必须进入盒。每个紧 u 区间上 h_r 的导数有与 r 无关的界，故 H 局部 Lipschitz、连续且最大值达到。局部解唯一。

在 L，idle给 H(L)≥h_0(L)=−ρL−κL³≥0。在 U，全部 G−U≤0、g≤0、二次 rate cost≤0、耗散≤0，所以每个 h_r(U)≤0，H(U)≤0。一维首次越界论证给 I 不变；解留在紧 I 内不能爆炸，任意有限 T 有唯一 C¹ 解。这个最优盒结论不需要 child 单调门。

### 3.1 最优盒不自动覆盖全部策略

idle只证明最大值 H(L) 向内，不能证明任意 h_r(L)≥0。反例：所有 G、G_0 为0，A=ρ=κ=0，d>0，固定正 r 的初始导数是 −d r²/2<0；最优值仍为0。

取合法速率上界 \(\bar r\)，设

\[
C_{\max}=\tfrac12\sum_md_m\bar r_m^2,\quad
L_{\rm all}=L-T(A+C_{\max}),\quad J=[L_{\rm all},U]. \tag{3.2}
\]

对任何可测策略，ℓ(s)=L−s(A+Cmax)是下解：ℓ≤L≤所有G，跳变项和耗散非负，g≥−A、二次项≥−Cmax。U是共同上解。一维 Carathéodory 比较给所有策略值位于 J，保证有限期存在唯一。此界保守、先验，不依赖待求策略。

若要用 I 内的压缩控制实际策略损失，须另证明该策略也在 I，或在 J/更紧的完整共同盒重新检验单调门。源码明确分开 optimal 与 all_policy 两种角色。

## 4. Child 比较与耗散的真实条件

S=Σr_mv_m(u)、R=Σr_m时，固定 law、r、偏好：

\[
\partial_{G_{mj}}h_r
=r_mw_{mj}[1+2(G_{mj}-u)g'(S)], \tag{4.1}
\]
\[
h_r'(u)=-\sum_{mj}r_mw_{mj}[1+2(G_{mj}-u)g'(S)]
-\rho-3\kappa u^2. \tag{4.2}
\]

对包含0、全部G及所有比较值的共同盒 J_0=[l,b]，令 D=b−l、M=max(|l|,|b|)。充分条件

\[
2AD\le1 \tag{4.3}
\]

给 child 偏导非负、h_r′≤−ρ。零速率、零概率或边界等号只能给非负，不能无条件严格比较。

取 \(\bar R\ge\sup_C\sum r_m\)：

\[
K=\bar R(1+2AD)+\rho+3\kappa M^2,\qquad
M_H=\bar R D+C_{\max}+A+\rho M+\kappa M^3. \tag{4.4}
\]

则 |h_r|,|H|≤M_H、|h_r′|≤K、H为K-Lipschitz。在单调门下，对 x≤y，

\[
-K(y-x)\le H(y)-H(x)\le-\rho(y-x), \tag{4.5}
\]

每个 h_r 同样成立。逐 r 的差分上下界取最大值即可证明，不假设 selector唯一、连续或H到处可微。

两套 child/Stop payoff 有序时，若同一盒覆盖两表及比较中的所有值，law、C、偏好和rate cost相同且(4.3)成立，沿 payoff 连线积分(4.1)得到H有序，再由一维比较得到最优值有序。固定表下两初始 continuation 差至多以 e^(−ρs)缩小。变law/变动作集时不能直接用此结论。

一般跳BSDE比较还要求跳方向线性化 γ_mj≥−1；这里单点导数除以强度是 2g′(S)z_mj，两解间的线性化取整个向量连线上的该导数平均。共同盒门沿该线给同一下界，零强度坐标的driver导数也为0。线性化的跳乘子1+γ非负，因此有序终端/driver差保持非负；严格正性另需严格门和正概率事件。自然单跳过滤下的utility已由唯一ODE构造，无需借一般BSDE存在定理；扩为外部随机适应控制时，须另给有界解、共同域及可积鞅前提。

## 5. 可测最优控制与验证

h连续、C紧，argmax是非空紧值、闭图；最大值连续，可测紧值选择给Borel r*(u)。可用逐坐标最小的确定性tie rule固定选择。严格凹性不是存在条件；未过严格曲率门时，不声称最优控制唯一、连续或可微。

日历策略 r*(t)=r*(U(T−t)) 可测且有界，给合法单跳强度，沿它 h_r*=H，因此达到U。任意可测Markov策略W满足相应ODE，而H≥h_r逐点成立；标量比较给W≤U。固定表上的此验证只需局部Lipschitz与共同有限解，不需child单调门；不能反推不同payoff表总是可比较。

随机验证可写为：最优候选过程V在任意r下满足

\[
dV=-[f_r(V,Z)+\Delta_r]dt+Z\,d\widetilde N,\qquad
\Delta_r=H(V)-h_r(V)\ge0.
\]

在声明的共同域跳比较条件下V支配该r的递归utility，r*令residual为0。该论证不把控制目标改成普通线性期望，也不把目标侧表变成部署输入。

动态拼接要求未来可行控制与信息状态具有矩形性。本固定C/自然单跳过滤满足。每时刻k·r≤B不自动保证累计资源∫k·r≤Btotal；可保守要求T sup_C k·r≤Btotal，否则须增加剩余预算状态、重新证明PDE/DP。旧paid-frame次数不自动等于Poisson等待的真实运算成本。

## 6. 零速率不是即时Stop

h_0(u)=−ρu−κu³，所以零速率等待仍耗散正效用。当前ODE仅规定到T没跳才输出，不能说已经包含免费即时Stop。

若入口前可立即输出，须单独比较费用位置正确的Stop与continuation。例如共同费用相同才是 max(G_0,U(T))−common；若Stop可避开critic等费用，必须分别计费。

每时刻可Stop则为剩余时间障碍问题

\[
V\ge G_0,\quad \min\{V-G_0,V_s-H(V)\}=0,\quad V(0)=G_0. \tag{6.1}
\]

本固定、自治、一维、常数Stop的特殊合同下，H(G_0)≤0则始终Stop；H(G_0)>0时ODE从G_0上升到可能平衡，唯一性禁止穿过平衡反向。因此这里等于max(G_0,U(s))。时间变化payoff、费用、预算或额外状态不继承此简化。

一次启动费K若在入口支付，只在continuation外扣一次；若事件发生才付，属于对应G；若启动时间可选，需要started状态。不可每个Euler步重复扣K。

## 7. 严格局部solver如何进入值界

已有risk+同一QP在固定u上求

\[
J(u)=\max_{r\in C}\{\sum r_ma_m(u)-\tfrac12\sum d_mr_m^2+g(\sum r_mv_m(u))\}.
\]

原返回若给 J^-≤J≤J^+，则

\[
H^\pm=J^\pm-\rho u-\kappa u^3. \tag{7.1}
\]

primitive宽度、网格余项、QP primal/dual gap全部进入J±，不能只报网格项。若已选择的可行r_hat具有真实目标下界J_r^-，

\[
0\le H(u)-h_{\hat r}(u)\le\delta=J^+-J_r^-. \tag{7.2}
\]

下界必须绑定所选witness，不得用无关联的最优下界伪造可实现控制。每个新u改变a/v；另一个u的QP witness不能无验证复用。

既有执行primitive仍要求A∈[0,1]、energy∈[0,1024]、固定192bit/exp域±64，非零sqrt下端0时拒绝；原QP256bit门不放宽。理论更广参数不等于原数值入口支持。SOURCE_PINS仅绑定证明所读源，不替实际原返回真实性。

若近似曲线z与U留在共同耗散域，|z′−H(z)|≤ε(s)，则

\[
|U(s)-z(s)|\le e^{-\rho s}|U(0)-z(0)|
+\int_0^s e^{-\rho(s-t)}\epsilon(t)\,dt. \tag{7.3}
\]

ρ=0取连续极限。有限节点的solver上下界不能自动认证连续曲线residual，必须补下节离散余项。

## 8. 固定步长 interval Euler

预先固定N≥1、h=T/N，不因结果改变节点。最优盒I上用K、M_H，要求单调门及hK≤1。精确Euler map E_h(x)=x+hH(x)单调、Lipschitz≤1−ρh；边界向内给E_h(I)⊂I。

因|U′|≤M_H、H为K-Lipschitz：

\[
|\mathcal F_h(x)-x-hH(x)|\le R_h=\tfrac12KM_Hh^2. \tag{8.1}
\]

无需H/selector二阶可微。当前enclosure[l_k,b_k]⊂I，两端真实solver返回分别H(l_k)∈[ell_l,u_l]、H(b_k)∈[ell_b,u_b]，下一步为

\[
[\,l_k+h\,ell_l-R_h,\ b_k+h\,u_b+R_h\,]\cap I. \tag{8.2}
\]

这是与已证明不变盒相交，不是盲clip失败。保留相交前后原件，空交拒绝。退化端点可复用同一次完整原返回，不暗增调用。

若端点返回宽度η_l、η_b：

\[
width_{k+1}\le(1-\rho h)width_k+h(\eta_l+\eta_b)+2R_h. \tag{8.3}
\]

点近似每步|hatH−H|≤ε_k则

\[
E_{k+1}\le(1-\rho h)E_k+h\epsilon_k+R_h. \tag{8.4}
\]

若显式采用向已证I的投影，误差不增；不能隐式修改算子或吞异常。源码默认区间组合，没有新risk/QP/ODE执行器。

最后外扣同一精确common，区间两端同减、宽度不变；common有区间误差时反序扣端点，系数1。本新ODE没有旧C0 inverse，不额外乘inverse灵敏度。

## 9. 已选真实策略的有限时域loss

局部solver界不等于完整策略资格。预先固定策略：剩余时间[s_k,s_k+h]持有在z_k取得的可行r_k；在日历时间反向对应确定可测策略。

设U和该策略W都在共同盒J_0，z_k∈J_0，|U(s_k)−z_k|≤E_k，同点gap≤δ_k。通过单调门时H及h_r的割线斜率都在[−K,−ρ]，故gap的Lipschitz常数可取C_gap=K−ρ。下面的速度 M_H 可使用更紧的最优盒 I 上界，因为只控制真实 U 的时间变化；K 仍必须来自完整共同策略域：

\[
H(U(s))-h_{r_k}(U(s))
\le\delta_k+C_{\rm gap}(E_k+M_H(s-s_k)). \tag{9.1}
\]

D_k≥U(s_k)−W(s_k)≥0时，

\[
D_{k+1}\le e^{-\rho h}D_k+
D_\rho(h)(\delta_k+C_{\rm gap}E_k)+C_{\rm gap}M_HJ_\rho(h), \tag{9.2}
\]
\[
D_\rho=(1-e^{-\rho h})/\rho,\qquad
J_\rho=h/\rho-(1-e^{-\rho h})/\rho^2 .
\]

ρ=0分别为h、h²/2。不新增exp的纯有理保守版本：

\[
D_{k+1}\le\frac{D_k}{1+\rho h}
+h(\delta_k+C_{\rm gap}E_k)+\tfrac12C_{\rm gap}M_Hh^2. \tag{9.3}
\]

用的是e^(−x)≤1/(1+x)、Dρ≤h、Jρ≤h²/2。必须有可行witness、value误差、共同策略域，不能只凭当前最优盒I使用它。

若共同all-policy盒未过child单调门，固定表下最优与策略的顺序仍成立，但不能用耗散压缩。普通K-Lipschitz界及预声明hK<1给

\[
D_{k+1}\le
\frac{D_k+h(\delta_k+2KE_k)+KM_Hh^2}{1-Kh}. \tag{9.4}
\]

由D′≤KD+gap、gap的2K界、e^(Kh)≤1/(1−Kh)得到。这是增长界，不冒称非扩张或跨payoff的单调BSDE比较。必须预选两种保证模式，不能失败后悄悄换语义。

同一common最后扣除时上述regret不变；和可避免common的静态Stop比较须加真实费用差。若再做规范化同law context CE，单调性可组合各row值区间；原machine raw-log质量偏移不能删除。

## 10. 源接口与未执行状态

source/poisson_bounds.py只用Fraction组合几何、两个盒、interval Euler、点值误差、持有策略loss；不导入风险/QP、不算tanh/exp、不选控制、不解ODE。H enclosure与可行witness真实性是外部严格solver义务，返回显式conditional_on_supplied_enclosures。

本目录只做身份与AST/compile-only，没有actual N、节点、ODE值、策略收益或新的QP返回。未来runner须首次调用前冻结N、参数来源、费用坐标、调用计划、solver网格和资源，逐返回先保留后检查；失败不扩域、不增bit、不增steps、不换样本。

新Poisson profile是保存finite law/payoff上的新控制模型，不是原Brownian/标量C0，不是生成器学习、硬质量提高或真实硬件计费验证。

