# 有限公开 mark jump-diffusion：递归 NDU 的验证与参数梯度合同

状态：独立数学 profile，source-only；没有 H、Rust、模型、训练或数值入口。
本文不修改已有 canonical driver、停止稿、Head VJP 或任何生产源码。
四个解析回归仅为待执行设计；其中线性 driver 是数学测试，不是新生产 utility。

## 1. 公共过滤、物理 law 与停止语义

固定有限时域 T、有限公开 mark 集 {1,…,m} 和真实可行公共策略类 A_adm。
对每个策略 a，在其物理概率 P^a 下，B 是 d 维 Brownian，
N_r 是互不同时跳跃的简单计数过程，物理 compensator 为
\[
 A_r^a(t)=\int_0^{t\wedge\tau^a}\lambda_r(s,X_{s-}^a,a_s)\,ds,\qquad
 \widetilde N_r^a=N_r-A_r^a,\quad \sum_r\lambda_r\le\Lambda. \tag{1}
\]
λ≥0，Λ确定有限。a是实际公共过滤的predictable控制；不能在mark到达前用该mark。
过滤满足usual conditions，并具有B与这些补偿计数鞅的表示性质。
不同策略可有不同物理law；共同初始公开条件和policy索引须一致。
非平凡F0时使用条件期望与essential supremum，不偷换初始任务或目标。

X是声明的充分公共状态，包括age、可见belief、合法菜单、偏好P、
clock、累计费用C、pending/absorbing状态及必要的目标身份。
X可含有限mode；b/σ、∇、Hess和C1,2均针对各mode的连续坐标，
reset同时更新mode与连续坐标。B必须是公共过滤中的创新表示，不能将隐藏噪声免费交给actor。
\[
 dX=b(t,X_{-},a)\,dt+\sigma(t,X_{-},a)\,dB
       +\sum_r[R_r(t,X_{-},a)-X_{-}]\,dN_r. \tag{2}
\]
这里b是相对于非补偿dN写法的drift；不得另加一遍λ(R−X)。
reset可依赖控制，但只能使用该时刻实际公开mark。
将隐藏world/evidence ID细分成可选择的公开mark会改变问题，本文不许可。
若mark不足以确定公共reset，须先提供正确belief转移或更完整公共状态。

StillPending在本profile表示“截至t没有观察到Done”；生存信息持续更新。
λ可以依赖age与公开历史的充分状态。它不是无信息的平均服务时长。
本profile只覆盖绝对连续且有界的物理compensator：固定poll时刻披露、
确定时刻批量token、可预测原子或爆炸hazard须另建含原子补偿的profile。
不能把已接受离散tick cohort当作本连续观测profile已自动实现。

τ≤T是声明的强制停止，例如T、公开Done mark或离开开继续域D。
jump可越过∂D，故停止支付必须在实际post-reset状态上定义，不能只检查∂D。
候选v在继续域C^{1,2}；在连续退出面/T面有连续迹，并在所有可能的
post-reset停止目标上有明确有限值。有限活动允许分段Itô再加最终jump，
无需在已经停止的外部区域虚构状态演化。
终值Gτ必须属于本profile的Fτ；未来未披露输出不冒充当前已知终值。
真实assessor若另用隐藏信息，必须先证明相应终端条件化接合，不能暗加信息。

## 2. 费用仅一次；不免费改变偏好

本稿采用明确的terminal-cost语义：
\[
 dC=c_0(t,X_{-},a)\,dt+\sum_r c_r(t,X_{-},a)\,dN_r,\qquad
 G_\tau=g(\tau,X_\tau)-C_\tau. \tag{3}
\]
只有原评价合同确为gross−C时才采用(3)/(4)；若原assessor是另一已注册
G(C,…)公式，应保留该公式和真实偏导，不能为本稿改成线性扣费。
已支付费用及失败前缀不回滚。随机费用需按实际mark/公共状态保留。
这里不是准许把原来有不同时间语义的running utility任意搬到终端。
偏好P只能按既有外生/已授权动态改变，不是actor免费的utility调参旋钮。

若特意换变量W=Y+C，则K^W_r=K_r+c_r，补偿形式的正确driver为
\[
 \widetilde f(t,W,z,K^W)
 =f(t,W-C,z,K^W-c)-c_0-\sum_r\lambda_r c_r. \tag{4}
\]
直接展开dW即得；最后一项来自dN=dÑ+λdt。
不能使用f(W,z,K^W)−c_0，也不能在原G已经扣C后再添加一次jump reward。
本文后续一直使用未转换的Y，避免两套费用位置混用。

## 3. 标量BSDE与可验证充分条件

物理law下定义
\[
 dY_t=-f(t,X_{t-},a_t,Y_{t-},Z_t,K_t)\,dt
        +Z_t\,dB_t+\sum_r K_{r,t}\,d\widetilde N_{r,t},\qquad
 Y_\tau=G_\tau. \tag{5}
\]
K_r是公开mark发生时的价值跳量，不是task posterior或参数权重。
声明b/σ/reset良定，所用BSDE存在唯一适应解。
一个可实现的有限范围：f在(y,z,k)为C1，且沿所需连线满足
\[
 |f_y|\le L,\quad \|f_z\|\le B_z,\quad
 f_{k_r}=\lambda_r\,\vartheta_r,\quad
 -1+\delta\le\vartheta_r\le H,\quad 0<\delta\le1,\quad H\ge0. \tag{6}
\]
L、B_z、H均为确定有限的非负常数。
λ=0时要求f不依赖该k_r，并可设ϑ_r=0；不除零、不为零质量新增事件。
令H0=max(1,H)，则|ϑ|≤H0。
(6)给weighted-k Lipschitz界H0√Λ (Σλ|Δk|²)^{1/2}。
若采用全域(6)并有E|G|²+E∫|f(t,0,0,0)|²dt<∞，有限marks下的L2 Picard可闭合：
差值能量估计取指数权重γ，使
max{12L²/γ²,6B_z²/γ,6H0²Λ/γ}<1，即为收缩。
每步线性BSDE由条件期望与所声明martingale representation构造。
这说明条件不是空的“存在backward接口”，但没有替真实模型证明该law。

为合法移除下文局部化，另明确要求：
E sup|Y|^4、E(∫||Z||²dt)^2、E(∫Σλ|K|²dt)^2有限，
比较候选满足同类矩，并要求E(∫_0^τ|R_t|dt)^2<∞；
它与Γ的sup二阶矩保证(14)中残差期望有限。
例如所用候选及导数、系数和数据有界并满足相应S4/H4估计即可。
一般增长或只在一条轨迹观察到有限值，不替代这些前件。
这些界对要比较的整个可行类使用统一版本。

(6)是本稿便利的强充分条件，不宣称最弱条件。
若固定canonical f不依赖K，则f_k=0、ϑ=0，本稿不擅自新增K效用。
在此特例Γ可连续，但状态generator中的jump项、jump鞅与law梯度仍不可删。

## 4. 候选的非局部残差

给固定可行a，记
\[
 \bar Y=v(t,X_t),\quad \bar Z=\sigma^\top\nabla v,\quad
 k_r^v=v(t,R_r(t,X_{-},a))-v(t,X_{-}), \tag{7}
\]
停止目标上的v按第1节解释。实际均值不能在进入非线性后再改变顺序。
非局部generator与残差为
\[
 {\cal L}^av=b^a\cdot\nabla v+\tfrac12\operatorname{tr}
   (\sigma^a(\sigma^a)^\top\nabla^2v)+\sum_r\lambda_r^a k_r^v,\quad
 R^a=v_t+{\cal L}^av+f(t,X_{-},a,v,\bar Z,k^v). \tag{8}
\]
有限活动Itô给d barY=(v_t+L^av)dt+barZ dB+Σk^v dÑ。
若把Done费用抽到该backup外，或遗漏reset后的C/clock/P，R已不是原问题残差。

定义Δ=barY−Y、ΔZ=barZ−Z、ΔK=k^v−K。
沿同一条(y,z,k)连线平均偏导，得α、β以及
χ_r=∫_0^1ϑ_r(Y+sΔ,Z+sΔZ,K+sΔK)ds。
时间积分中全部使用predictable版本（Y/Δ取左极限），同一λ固定于该路径/动作。
\[
 d\Delta=(R-\alpha\Delta_- -\beta\cdot\Delta Z
                  -\sum_r\lambda_r\chi_r\Delta K_r)\,dt
       +\Delta Z\,dB+\sum_r\Delta K_r\,d\widetilde N_r. \tag{9}
\]
这是有限差值的平均偏导；不等于单个primal的参数伴随。

## 5. 正乘子、jump乘积与精确误差

取
\[
 d\Gamma=\Gamma_-\alpha\,dt+\Gamma_-\beta\,dB
               +\sum_r\Gamma_-\chi_r\,d\widetilde N_r,\qquad\Gamma_0=1. \tag{10}
\]
τ后系数置0。设M=exp(−∫αdt)Γ，则
\[
 M_t=\exp\!\left(\int_0^{t\wedge\tau}\beta dB
       -\tfrac12\int_0^{t\wedge\tau}\|\beta\|^2ds
       -\int_0^{t\wedge\tau}\sum_r\lambda_r\chi_r\,ds\right)
       \prod_{s\le t\wedge\tau:\,r\ {\rm jumps}}(1+\chi_{r,s}). \tag{11}
\]
1+χ≥δ保证严格正；仅bounded Lipschitz不足以保证比较，见回归B。
无同时mark是本简单乘积公式的前件，多个共同跳必须合成真实联合mark。

M是UI真鞅，而不只形式指数：对局部化的M²作Itô，
drift≤(B_z²+ΛH0²)M²，Gronwall给一致L2界，故可去局部化。
对M⁴同理，令C4=6B_z²+Λ(6H0²+4H0³+H0⁴)，再用Doob得
\[
 E\sup_{t\le T}\Gamma_t^4
 \le(4/3)^4\exp((4L+C4)T),\quad
 E_0\Gamma_\tau\le e^{LT},\quad E_0\Gamma_t\le e^{Lt}. \tag{12}
\]
第二项用Γτ≤e^{LT}Mτ与E0Mτ=1，不是把确定时刻界直接代入τ，
更不是e^{L E0τ}。P^a仍是物理law；M倾斜测度只是证明工具，不用于物理risk。

乘积中连续交叉项为Γ_-β·ΔZdt，jump交叉项为ΣΓ_-χ_rΔK_r dN_r。
补偿其drift，恰消去(9)的两个线性项，留下
\[
 d(\Gamma\Delta)=\Gamma_-Rdt+\Gamma_-(\Delta Z+\Delta_-\beta)dB
  +\sum_r\Gamma_-[(1+\chi_r)\Delta K_r+\chi_r\Delta_-]d\widetilde N_r. \tag{13}
\]
第3节矩、(12)、Cauchy–Schwarz使两类随机积分均L2：
jump项的平方可由常数倍Γ_-²(Σλ|ΔK|²+Λ|Δ_-|²)控制。
因此它们是真鞅，不漏可选停止的随机积分。

令ξ=v(τ,Xτ)−Gτ，包含终止jump后的真实状态，则
\[
 v(0,x)-J(a)=E_0^a\!\left[\Gamma_\tau\xi
                      -\int_0^\tau\Gamma_{t-}R_t\,dt\right]. \tag{14}
\]
边界正号、残差负号。若f依赖K而仍用纯连续Γ，(13)多出
未抵消的−ΓΣλχΔK drift，(14)通常错误，见回归A。
f_k=0时无需伪造jump乘子，但(7)/(8)及jump鞅仍存在。

## 6. 可行验证、近似界与model转移

J(a)=Y0^a；若所有真实可行a满足ξ≥0、R≤0，则v≥J(a)，
故v≥V*=ess sup_a J(a)。若真正可行a*同时ξ=0、R=0，则J(a*)=v=V*。
可用全局Hamiltonian sup构上界，但每个sup都包含完整非局部项和同一公共a；
不能把max移到mark求和里面，让动作提前读取未来mark。
selector还须满足SDE/BSDE良定、全路径预算、权限、目标及公共可测性。
共享θ不能任意statewise拼接；局部HJB最大化器可能只是松弛上界。

设对所有可行a有ξ≥−εB、R≤εH(t)，对候选hat a有ξ≤εB、
R≥−εP(t)，这些为统一非负确定界、时间函数可测可积，则
\[
 0\le V^*-J(\hat a)\le
 2e^{LT}\varepsilon_B+\int_0^Te^{Lt}(\varepsilon_H+\varepsilon_P)\,dt. \tag{15}
\]
证明：由(14)分别得V*≤v+e^{LT}εB+∫e^{Lt}εH、
J(hat a)≥v−e^{LT}εB−∫e^{Lt}εP，再相减。
若完整sup残差绝对值≤εH且真实全菜单动作gap≤δA，
可取εP=εH+δA，积分成为2εH+δA。
不把仅驻点、部分菜单或区间重叠当作δA=0。

若同初始公共条件、同一真实可行policy索引上，另有
ess sup_a |J_real(a)−J_model(a)|≤d0，则真实regret≤(15)+2d0，
分别对最优上确界和候选用一次该误差界即可。
λ、reset、费用与信息时序的误差必须进入这个统一界。
例如非局部项差可精确拆成Σ(λ−λhat)k+Σλhat(k−khat)；
若|k|≤K0、v在reset目标上有已证Lip常数Lv，其绝对值≤
K0Σ|λ−λhat|+LvΣλhat||R−Rhat||，driver与diffusion误差仍须另算。
没有jump边界正则性时，不能给不存在的Lv；应保留真实jump幅度/跨界概率。

本验证只对固定encoder/model/目标与可行类优化policy；
不证明对所有自然生成模型、encoder或权重的联合global optimum。
实际合法菜单不同，只能先明确共同可行类，不能删除真实候选后套2d0。

若所绑定canonical在Y∈[-4,0]内保持原Riccati driver，且G∈[-4,0]、
f(t,-4,0,0)=f(t,0,0,0)=0，可先作不改变区间内值的Lipschitz延拓；
常数−4和0满足比较，故原解留在该值域，延拓不改变它。
这要求真实终端费用/收益确实满足原域，不能为通过此条件截断或重写任务。
该canonical若无K依赖，χ=0；不把回归A/B的K线性driver并入生产。

## 7. 冻结law的参数路径VJP

以下是新独立梯度前件，不从第3节的bounded Lipschitz自动推出。
取同一注册参数族θ以及一个可微可行policy族，不直接对sup/argmax求导。
B/N路径先固定，τ是同一θ无关的有界canonical路径functional
（可为T或固定Done-mark停止）。b、σ、R、g、f和初值encoder须有C1导数；
可取在所用域/紧参数邻域内C1,1且一阶导数统一有界的充分范围，
并要求差商/切向量的S4、H4与weighted-K矩有统一可积支配。
策略分支与合法性在邻域保持；此处不是对量化或hard选择求经典导数。
若θ改变状态hit边界、菜单、hard reset规则或披露partition，另需边界项，
本节不许用“逐样本导数a.e.为0”抹掉移动边界质量。

在固定N路径上S=Xdot满足两次jump之间
\[
 dS=(b_xS+b_\theta)dt+(\sigma_xS+\sigma_\theta)dB,\qquad
 S_t=R_{r,x}S_{t-}+R_{r,\theta}\quad\text{at mark }r. \tag{16}
\]
初值S0是实际声明encoder的参数切向量接口。
控制aθ的显式导数并入这些总系数导数；非授权utility参数不在允许族内。
若physical λ也固定，线性化BSDE的非同质源为
h=f_xS+fθ，终值Gdot包括完整cost坐标导数，不能再减一次fee。

使用primal处f_y、f_z、f_k/λ构造Γpar（不是(9)的平均偏导Γ）。
同样乘积得到
\[
 \dot J=E_0[\Gamma^{par}_\tau\dot G_\tau
                 +\int_0^\tau\Gamma^{par}_{t-}h_tdt]. \tag{17}
\]
证明：线性化方程为
dYdot=−(f_yYdot+f_zZdot+Σf_krKdot_r+h)dt
       +Zdot dB+ΣKdot_r dÑ，
对ΓparYdot用(13)，drift为−Γpar h，终值为Gdot，取期望即得。
S已经包含初值encoder导数，不能在(17)外再加一次同样初值贡献。

这是连续模型扩展的梯度，非原Q24/RNE/f32离散程序的真实参数导数。
已有Head局部VJP只在真实assessor/model/law链提供正确cotangent后才能接此式。

## 8. 强度/law改变：不可遗漏的compensator源

允许λθ改变时，要求共同canonical公共路径、共同support与可比较physical laws。
在邻域内λθ/λ0及其倒数有统一界，λdot/λ0也有可积支配；
共同零强度处各λθ与λdot均为0。若创造新support，此score合同拒绝使用。
初始公开law不随θ变；若初始采样law变化，尚须其单独score项。
θ不改变τ的canonical定义；随机Done的分布可变，由likelihood处理，
但移动状态hit边界不能无声并入本前件。

三种乘子不可互换：Γ比较取两解间平均偏导；Γpar取单个primal偏导；
Lθ仅表达物理强度law的likelihood。前两者不是物理risk的重定义。
相对P0的物理likelihood为
\[
 L^\theta_\tau=
 \exp\!\left(\sum_r\int_0^\tau\log(\lambda_r^\theta/\lambda_r^0)dN_r
                  -\int_0^\tau(\lambda_r^\theta-\lambda_r^0)dt\right). \tag{18}
\]
共同零强度集合的两项按0贡献解释，不计算0/0。
有界比值/有限强度给真密度，证明同第5节的L2局部化。
它是纯jump密度，与B的连续鞅部分正交；改变measure后B仍为Brownian。
这些是模型law假设，不由任意非零digest或Head softmax证明。

把所有参数BSDE写回P0，同一方程的driver变为
fθ+ΣKθ(λθ−λ0)。在θ0求导，故(17)中的源必须改成
\[
 h=f_xS+f_\theta+\sum_r K_r\dot\lambda_r,\qquad
 \dot\lambda_r=\lambda_{r,x}S+\lambda_{r,\theta}
 \quad\text{（含已声明控制导数）}. \tag{19}
\]
fθ指固定(y,z,k)后的显式模型导数；若driver显式使用λ，
其对应导数属于fθ/ f_x，不能漏掉，也不能冒作补偿项的替代。
这是完整law变化的补偿源；不能只反传冻结样本上的terminal路径函数。
把差商代入公共measure方程，均值公式和第3节能量估计控制其误差，
在已声明支配/导数条件下收敛到线性化BSDE，再用第7节乘积证明。
费用变化已在Gdot、reset tangent及K中，保持一次语义。

score为
\[
 S_{\rm law}=\sum_r\int_0^\tau
       {\dot\lambda_r\over\lambda_r^0}\,d\widetilde N_r^0. \tag{20}
\]
f=0时dotJ=E[Gdot+G S_law]；martingale covariance给
E[G S_law]=E∫ΣK_r λdot_rdt，与(19)相同。
一般递归非线性f不能只用terminal G乘score：还需原driver/primal Γ加权。
在零support、不可微reset、参数依赖停止边界等处，应输出未覆盖/需新定理，
不把缺项当0梯度或用task posterior代替物理λ。

## 9. 与非局部PDE及离散cohort的接合核对

在Markov可微、固定域的强前件下，对PDE在固定x求参数偏导，
其非同质源包括：
\[
 b_\theta\cdot\nabla v+
 \tfrac12\operatorname{tr}((\sigma\sigma^\top)_\theta\nabla^2v)
 +f_z\cdot(\sigma_\theta^\top\nabla v)+f_\theta
 +\sum_r\{\lambda_{r,\theta}k_r^v
       +(\lambda_r+f_{k_r})\nabla v(t,R_r)\cdot R_{r,\theta}\}. \tag{21}
\]
(21)在reset目标/终端值具备所需导数的域使用；跨停止边界不得套用。
显式θ导数均固定x，若初始x=eθ(x0)还需加∇v(0,x)·x0dot。
此PDE口径和第7–8节的状态tangent口径相容，不能叠加而重复计费/计导数。
需要完整导数与共同边界数据，不以现有Head导数假造其余项。

短时间h内，公共mark概率为λ_rh+o(h)，生存质量为1−Σλ_rh+o(h)。
在同一公共决策前，概率切向满足总和0，law贡献为
Σdotp_r(V_r−V_pending)，一阶即hΣλdot_rK_r，与(19)一致。
固定有限公共树的T_E(n,s)=nF_E(s/n)及(a+b*y)law项给独立一致性对照，
不构成连续hazard与“只在tick披露”的过滤等价证明。
跨age复用同cohort仍不是新增独立样本，也不能按隐藏行各自max。

## 10. 四个独立解析回归设计，0执行

详细固定输入与期望式在SYMBOLIC_CASES.json。所有例子均为有限mark数学profile，
不是生产Riccati参数、硬件时长或自然输出law的实测。

A：遗漏jump Γ。一个first-Done、λ=1、T=1；Done终值0、timeout−1，
f=λK（Done后0），真实J=−e^{-2}。候选v恒−1，R=0、ξ=−1_Done。
正确Γ在pending为e^{-t}、Done时乘2，EΓτξ=−(1−e^{-2})。
纯连续Γ=1错误给−(1−e^{-1})。原J由pending ODE v_t−2v=0独立得到；
Γτξ的期望另由first-Done密度e^{-s}直接积分得到。
这个K依赖driver只用来暴露遗漏，不是修改现有canonical driver。

B：正乘子条件不可删。同一first-Done，但f=−2λK。
高终值G_hi=−1+1_Done逐路径≥G_lo=−1，
而J_hi=−e、J_lo=−1，顺序反转。pending ODE为v_t+v=0。
jump factor=−1违反1+χ>0，故这是明确应拒的输入。
不能因为driver线性、bounded Lipschitz就套本比较结论。

C：冻结路径导数漏law。λθ=θ、T=1、f=0、
Done0/timeout−1；Jθ=−e^{-θ}，Jθ'=e^{-θ}。
固定canonical样本的G没有显式θ导数；score与(19)均给正导数：
K_t=e^{-θ(1-t)}在pending，survival=e^{-θt}，
E∫K_tdt=e^{-θ}；也可直接对timeout概率求导。
基点θ=2，若用平均Done时间1/2替真实分布会给0而非−e^{-2}。
平均完成时长没有保留deadline前未完成的概率质量。

D：未来mark不是可用动作，随机fee只扣一次。
两个mark各强度λ/2，λ是总hazard；T=1、λ=1。
a∈{1,2}必须在jump前predictable；无其他Stop/早退动作。
Done gross匹配a时0、不匹配−1；费用依附公开mark：
mark1费用0、mark2费用1，绝不是依附所选action。
timeout gross−2且费用0；C只在Done的实际mark更新一次。
每个合法动作的条件Done净均值都是−1，故所有合法策略J=−1−e^{-1}。
非法a=未来mark得−1/2−3e^{-1}/2，高出(1−e^{-1})/2。
再在terminal已经扣C后扣一次fee，会把合法值改成−3/2−e^{-1}/2。
这些式子独立来自两mark的conditional mean及survival概率，
不让两个同源递推互相充当真值。
本例不声称同条件净均值的相关性在纯线性终端下必然改变价值。

## 11. 实现边界与一手来源

本稿没有实现生产jump solver/encoder梯度，也未给现有controller新增权限。
需要的真实接口仍是：公开mark与物理强度证据、完整reset/C/clock状态、
同law参数Jacobian/score、终值assessor VJP、同一预算/失败前缀承载。
Head的task probabilities不是上述任一项的替身。
未来数值参考必须先冻结输入、数值误差合同与预算；本包无可dispatch请求。
S4/H4、λ支持/比值界、实际公共过滤与稳定分支需由真实接线分别验证；
本文不把数学前件写成已经具备的生产能力。

一手背景：Royer (2006), “Backward stochastic differential equations with jumps
and related non-linear expectations”, Stochastic Processes and their Applications
116(10), 1358–1376, DOI 10.1016/j.spa.2006.02.009。
实际读到publisher摘要、§2.1、§2.2的条件/定理及首段证明；未声称全文读取。
它提供Brownian–jump BSDE与比较的既有文献背景。
本文(1)–(21)是在明确有限、有界profile下给出的自包含推导，不宣称新一般理论。
链接：https://www.sciencedirect.com/science/article/pii/S0304414906000251

Barles–Buckdahn–Pardoux (1997)的publisher页面打开失败，
仅搜索结果中的出版信息/摘要可见；没有用未读正文支撑本稿定理。
来源读取范围和失败状态另随包保留。原稿与数值资格均未改动。
