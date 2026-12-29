# NDU 控制、偏好与稳定性：条件化实数模型

## 0. 本片的模型与证据边界

本片研究有限支持、固定语义的实数表达式。它不修改 B2、原 native adapter、纯 pullback、编码器或 HIA；不调用任何候选函数。公式以负 CE、负风险 C0 为准。旧源码实际使用 eta=4；可见 critic 的 `soft_policy` 允许 inverse temperature `0<a<=4`，输入是其预测值 Qhat，不是事后硬表产生的真实 action Q。这一差别直接决定能否使用下文的共享 Q 定理。

前提必须在两套比较值及连接它们的共同域内成立，包括固定动作支持、真实条件事件 law、正 covariance、相同费用位置、每个 C0 的全盒导数门和有界状态/系数。两条实际样本或有限 FD 不建立这些全域前提。本片不提供完整 IEEE 舍入图导数，也不把 hard codec 变成可微函数。

为避免符号冲突：eta>0 是 utility 的风险逆温度；a>=0 是控制 softmax 的逆温度；tau>0 是新的、可选 KL 惩罚系数。tau 不属于旧目标，不能悄悄混入它。所有支持外的动作始终删除；零质量不是一个有限 logit，支持变更不能沿用固定支持导数。

## 1. 固定策略：单调与非扩张

令 pi 为固定有限概率向量，在其支持上 pi_i>0、sum pi_i=1。

\[
 C_\eta(\pi,Q)=-\eta^{-1}\log\sum_i\pi_i e^{-\eta Q_i},\qquad
 w_i=\frac{\pi_i e^{-\eta Q_i}}{\sum_j\pi_j e^{-\eta Q_j}}.
\]

其值导数为 w_i>0、sum w_i=1，因此在整个实值域上坐标单调，且

\[
 |C_\eta(\pi,Q)-C_\eta(\pi,Q')|\le\|Q-Q'\|_\infty.
\]

证明可用梯度积分；也可直接用 `Q-d*1 <= Q' <= Q+d*1`、单调性和精确平移恒等式 `C(pi,Q+c*1)=C(pi,Q)+c`。这个界不是小扰动近似。min Q<=C<=max Q，常值输入原样返回。

若使用未归一的保存 log mass ell，则 `Craw=-LSE(ell-eta Q)/eta`，并有

\[
 C^{raw}=C_\eta(\operatorname{softmax}(\ell),Q)-\eta^{-1}\operatorname{LSE}(\ell).
\]

固定 ell 时对 Q 仍单调、1-Lipschitz，但常值、绝对值和跨层偏移不相同。若 ell 随参数变化，mass offset 的导数也不能丢。保存的 binary64 log-policy 不能仅凭名字被当成严格归一实数 law。以下 normalized-policy 公式要么来自真实 log-softmax 表达式，要么依赖独立的归一模型合同。

## 2. 一般随值策略：完整链式项

用未归一 logits z 表示 pi=softmax(z)，定义

\[
 H(Q,z)=\frac{\operatorname{LSE}(z)-\operatorname{LSE}(z-\eta Q)}\eta.
\]

记 pi=softmax(z)、w=softmax(z-eta Q)，有

\[
 \partial_Q H=w,\qquad \partial_z H=(\pi-w)/\eta.
\]

当 z=z(Q) 时：

\[
 \nabla_Q H=w+J_z(Q)^\top(\pi-w)/\eta.\tag{1}
\]

第一项不能替代完整导数。固定策略定理也不能直接套到第二项不为零的情形。一般局部单调性的充要条件是式(1)每个坐标非负；要得到全域结论，须在共同凸域内逐点成立。

若 `||J_z||_(infinity->infinity)<=K` 在共同域一致成立，则

\[
 \|\nabla_Q H\|_1\le1+K\|\pi-w\|_1/\eta\le1+2K/\eta.\tag{2}
\]

这只给 Lipschitz 上界，不给单调性。对独立扰动还可直接积分得到

\[
 |H(Q,z)-H(Q',z')|\le\|Q-Q'\|_\infty+2\|z-z'\|_\infty/\eta.
\]

若参数 theta 同时改变真实 Q 和预测 Qhat，且 z=b+a Qhat、a/b 固定，则完整训练梯度是

\[
 \nabla_\theta H=J_Q^\top w+(a/\eta)J_{\widehat Q}^\top(\pi-w).
\]

若 a 或 b 也学习，应再保留对应 logits 链。a 的 bar 为 `(pi-w) dot Qhat / eta`；outside current fee 的 bar 为 -1。只有真实表达式中确实冻结的变量才可不反传。

特别地，`||Qhat-Q||_infinity` 很小并不约束 `J_Qhat`。例如在 q0>0 附近取 Q=(q,0)、Qhat=(q-epsilon*sin(k*(q-q0)),0)、a=eta：在 q0 处两值恰相同，但共享第一坐标导数变成 `pi_0-epsilon*k*(pi_0-1/2)`，k 足够大便为负。值拟合误差小不能替代梯度/策略稳定性证明；此例是连续解析构造，未声称真实有限 critic 拥有该正弦结构。

## 3. 共享同一真实 Q：精确温度边界

进一步明确假设 `z_i=b_i+a Q_i`，b 与 Q 无关，a>=0 固定，设 r=a/eta。式(1)化为

\[
 g_i=\frac{\partial H}{\partial Q_i}=r\pi_i+(1-r)w_i,\qquad\sum_i g_i=1.\tag{3}
\]

### 3.1 全域充分且对 n>=2 为必要的范围

若 0<=a<=eta，式(3)是两概率向量的凸组合，故在全部 Q 上单调、1-Lipschitz。对应正控制温度 T=1/a 时是 `T>=1/eta`；a=0 为固定 prior 极限。这个结论适用于任意固定 b。

若 a>eta 且 n>=2，不存在对所有无界 Q 的全局单调性保证。两动作取一低一高，差值增大时低值坐标的 pi 比 w 更快趋于零，因此 `r*pi_low-(r-1)*w_low<0`。n=1 是平凡例外。这是针对同一 Q、固定 b 的精确边界；不能扩为任意网络或任意 logits 参数化的必要条件。

### 3.2 a=eta 的特例是 smoothmax

均匀 b（其共同常数可约去）时：

\[
 C_\eta(\operatorname{softmax}(\eta Q),Q)
 =\eta^{-1}\operatorname{LSE}(\eta Q)-\eta^{-1}\log n,
 \quad \nabla_Q C=\pi.
\]

一般固定 b 则为 `[LSE(b+eta Q)-LSE(b)]/eta`，仍是加权 smoothmax。这里的风险倾向发生在“同一个 Q 又用于产生策略”的复合函数中，不能将它称为一般风险规避 portfolio 优化器，更不能称为 Merton 问题的已解最优策略。若实际 critic Qhat 与真实 Q 不同，此消去不成立。

### 3.3 有限共同盒中的更宽充分条件

若 osc(Q)<=R，且 r>1，由

\[
 w_i/\pi_i=\frac{e^{-\eta Q_i}}{\sum_j\pi_j e^{-\eta Q_j}}
 \le e^{\eta R}
\]

可得充分单调门 `(r-1)*exp(eta R)<=r`。它须覆盖全比较盒与所有中间点，不是只检查两次返回。

可用完全有理的更保守门 `a*R<=1`。因为此时 x=eta R<=1/r<1，且由幂级数逐项比较 `exp(x)<=1/(1-x)`，故 `(r-1)*exp(x)<=r`。此门不调用 F64 exp；边界允许导数为零。未满足有理门不等于已证明反例。

没有单调证书时仍有全局保守界

\[
 \|g\|_1\le r+(r-1)=2r-1.\tag{4}
\]

这不是最优常数。当前实际 P06 的 a=8,eta=4,Q=(0,1/2) 返回 q0 bar≈-0.0832305，证实不能把固定策略非扩张推广到该耦合。新片另给可纯有理验的解析实例：Q=(0,log(4)/4)、a=8,eta=4，pi=(1,16)/17、w=(1,4)/5，g=(-7,92)/85，L1 范数99/85。这个点的概率关系由指数恒等式给出，无需重复原 P06。

## 4. C0 与有限时域的组合条件

固定当前条件、事件 law、increments 和系数，实数 C0 定义为

\[
 F(y)=(1+\rho)y+\kappa y^3=\mu-A\tanh^2 Z,
 \quad D=1+\rho+3\kappa y^2.
\]

rho>=rho_min>=0、kappa>=0 保证唯一实根和 D>=1+rho_min。对于任意固定有限正 law p_i 和实 increments x_i，令 C=Var_p x>0，则

\[
 Z=\frac{\sum_i p_i(x_i-\bar x)v_i}{C},\quad
 \partial_{v_i} y=\frac{p_i[1-A R'(Z)(x_i-\bar x)/C]}{D},
 \quad R(z)=\tanh^2z.
\]

所以 child partial 总和精确为 1/D；但非负性另需括号在共同盒中非负。一个较强充分门是 `Amax * [4/(3*sqrt(3))] * max|x_i-xbar|/C <= 1`；已有更细 whole-box 证书也可用。本片没有假设 C 恰为 1，也没有用旧诊断 passed 代替新域准入。

在该门下，C0 对 children 单调且 Lipschitz 常数不超过 lambda=1/(1+rho_min)。rho_min=1/20 给 lambda=20/21，是声明实数模型的保守常数；真实 binary64 系数/边界的解释及 raw/machine 两侧误差仍须按其独立合同验证。

若每条继续的 macrostep 路径至少经过一个这样的 C0，再以固定策略 CE 或固定动作集合 max 合并，continuation operator 的常数仍为 lambda。满足第3节单调温度门的共享 Q 控制也成立。一般 a>eta 的保守常数则为 `L=lambda*(2a/eta-1)`；当 `lambda=20/21` 时 `a/eta<41/40` 足以保持 L<1，但不据此恢复单调性。对一般 z(Q) 可用 `lambda*(1+2K/eta)`。

若直接 Stop 值是当前状态的固定终端函数 g，不含未知下一层 V，那么 `max(g,continuation(V))` 保持该 continuation 常数；若费用、Stop 或策略集合自身随 V 改变，还需其独立链界。不能把“有16 ticks”当成16次 lambda 收缩，也不能给无 C0 的路径或提前 Emit 凭空增加折扣。

同一有向有限时域图若两算子的局部一致误差为 epsilon_t、共同 Lipschitz 上界为 L_t，则

\[
 E_t\le\epsilon_t+L_tE_{t+1},\qquad
 E_0\le\sum_{t=0}^{H-1}\Bigl(\prod_{j=0}^{t-1}L_j\Bigr)\epsilon_t
 +\Bigl(\prod_{j=0}^{H-1}L_j\Bigr)E_H.
\]

具体地，在共同域把 `T_t(V)-Ttilde_t(Vtilde)` 拆为 `T_t(V)-T_t(Vtilde)` 与 `T_t(Vtilde)-Ttilde_t(Vtilde)`，分别用 L_t 和 epsilon_t；倒向迭代即得上式，空乘积为1。不能只验证第一个算子的实际取点，便假设第二项在任意后续值上都受同一 epsilon_t 控制。

一致 L<1 时化为 `epsilon*(1-L^H)/(1-L)+L^H*E_H`。Stop 分支可保留更精确的 `max(stop_error,continue_error+lambda*Echild)`。有限 H 即使 L>=1 仍有有限界，但不是无限时域收敛保证。epsilon 必须来自实际共同域误差证书，不能以未观测 B2 Qhat/epsilon 或训练拟合平均值填入。值误差不自动给梯度误差。

## 5. 真正带 KL 的策略优化与 softmax 规则不同

考虑一个明确的新问题，不替换旧目标：

\[
 J(\pi;Q)=C_\eta(\pi,Q)-\tau D_{KL}(\pi\Vert\pi_0),
 \quad \pi_0>0,\quad\tau>0.
\]

令 s_i=exp(-eta Q_i)>0、S=sum pi_i*s_i。有限 Q 下最大值存在。KL 的零概率单侧导数保证正 tau 时最优点在全正 prior 的支持内。内点一阶条件是

\[
 -\frac{s_i}{\eta S}-\tau[\log(\pi_i/\pi_{0i})+1]+\lambda=0,
 \qquad
 \pi_i\propto\pi_{0i}\exp\{-s_i/(\eta\tau S)\}.\tag{5}
\]

S 又由 pi 决定。式(5)不是 `pi proportional pi0*exp(a*Q)`。例如 uniform prior、三个等距不同 Q：若 pi=softmax(eta Q)，相邻 log density ratio 差相等，但 s 的相邻差不等，无法对同一个正 tau 满足式(5)。取 `Q=(0,log2/eta,log4/eta)`，s=(1,1/2,1/4)、pi=(1,2,4)/7、S=3/7，则要求的两个相邻 log-ratio 差分别是 `7/(6*eta*tau)` 与 `7/(12*eta*tau)`，相差一倍。不能把这个控制规则当作已经求解 KL-CE 最优策略。

对比之下，`sup_pi E_pi Q - tau*KL(pi||pi0)` 才给 Gibbs/softmax(Q/tau)。它是不同目标；eta->0 的风险中性极限可趋向该问题，不说明 eta=4 时相同。

### 5.1 KKT 不自动保证全局最大

负 CE 对 pi 是凸函数，减去 KL 后未必凹。在 sum v_i=0 的切空间上，Hessian 二次型为

\[
 v^\top\nabla^2Jv=\frac{(s\cdot v)^2}{\eta S^2}
 -\tau\sum_i v_i^2/\pi_i.
\]

加权 Cauchy 及 `sum v=0` 给最优比 `Var_pi(s)`，因此局部切空间严格负定的阈值（非平凡支持）是

\[
 \tau>\frac{\operatorname{Var}_\pi(s)}{\eta S^2}.
\]

等号只给半负定，不能称严格负定。对固定 s∈[m,M]，

\[
 \frac{\operatorname{Var}(s)}{S^2}
 \le\frac{(M-S)(S-m)}{S^2}
 \le\frac{(M-m)^2}{4mM}.
\]

第二个最大值在 `S=2mM/(m+M)` 取得。因此

\[
 \tau>\frac{(M-m)^2}{4\eta mM}
 =\frac{\sinh^2(\eta\operatorname{osc}Q/2)}\eta
\]

是整个 simplex 上严格凹的充分门；此时驻点唯一且为全局最优。它不是必要的统一参数门，不能借未验证的 Q 范围声称已满足。

若 `mu=tau-(M-m)^2/(4*eta*m*M)>0`，Hessian 在切空间不大于 `-mu*||v||_2^2`。对一个可行内点 p，若其切空间一阶残差有真实上界 r，则最优 gap<=r^2/(2mu)。这可为未来有界内层求解提供可核停止门；普通 F64 residual 还需要相应实数外包，不能直接冒充该前提。

### 5.2 最优值本身的稳定性

固定可行策略集合 Pi、固定 prior/预算/penalty且与 Q 无关时，

\[
 V(Q)=\sup_{\pi\in\Pi}\{C_\eta(\pi,Q)-\mathrm{penalty}(\pi)\}
\]

即便对 pi 非凹，也因每个分支单调1-Lipschitz而保持单调1-Lipschitz。这是“真正最优化值”的性质，不是“插入任意随 Q 策略后所得值”的性质。唯一光滑最优点下，完整目标的 envelope 导数为 tilted w；多个最优点只可用相应 Danskin 方向导数/凸包，不能指定某个光滑全导数。

若改为约束 `KL<=B`，它是另一个明确问题；固定 B 的可行集仍给上述值稳定性。惩罚 tau 只有在正确的 primal/dual 条件和互补松弛下才对应预算，不能一般假设非凹问题无对偶间隙。有限模型的一阶条件不是连续资产、动态约束或 Merton 控制问题的解。

## 6. 学习 utility 系数为什么会改变偏好目标

在固定 mean/Z、当前 fee 仍位于 inverse 外时：

\[
 \partial_\rho y=-y/D,\quad
 \partial_\kappa y=-y^3/D,\quad
 \partial_A y=-\tanh^2Z/D,\quad
 \partial_c(y-c)=-1.
\]

正根处减少 rho/kappa 可在输出完全相同时提高值；负根处增加它们可把损失压向零。Z!=0 时减少 A 总会提高值。因此若直接把自报 utility 最大化作为这些系数的训练目标，可能只是降低风险厌恶/折扣或重新压缩损失，不能称为同一偏好下硬质量提升。

原纯 P01 的精确常值例为 root=1/4、rho=3/32、kappa=1/32、risk=0，D=563/512，因此 rho bar=-128/563、kappa bar=-8/563。保持原输出 mean=561/2048，单独降低 rho 就使唯一新根增加，完全不需更好的输出。此处只是保存例子的解析后果，不启动第二次资格。

即使学习 eta 也类似：固定 pi 时

\[
 \partial_\eta C=-D_{KL}(w\Vert\pi)/\eta^2\le0.
\]

直接通过降低 eta 提高自评分也是改变风险偏好。若 a 学习而同一真实 Q 固定，则 `partial_a H=(E_pi Q-E_w Q)/eta>=0`，控制更贪心可提高该复合值，但仍不等于求解式(5)或改善原硬输出。

原 B2 utility 不是处处同一常数：八个可见 feature 经冻结 affine/sigmoid 映射产生 rho/kappa/A。**冻结这套映射参数不意味着把它的状态导数 detach**。当前状态变化仍会通过原 psi 进入目标，正确反传必须保留该路径；已有 `StatePullback.full_state` 已含这条路径，不可再把 coefficient diagnostics 加一次。若另设固定 anchor 的 detached utility，必须声明新的代理目标。

两套系数及根满足共同 `|y|<=Y`、rho>=rho_min、kappa>=0，且 mean/Z 相同时，由任一方方程在另一根处的差和逆函数斜率得到

\[
 |y-y'|\le\frac{Y|\Delta\rho|+Y^3|\Delta\kappa|+|\Delta A|}{1+\rho_{min}}.
\]

mean/Z 也变时可加 `|Delta mean|+Amax*|Delta R|`，而 `|Delta R|<=|Delta Z|` 是保守全局界；fee 差另加在原位置。这个局部 utility 漂移可作为有限时域 epsilon 的一部分，仍须验证共同盒和所有其他差项。单独知道它不能认证整个生成网络误差。

## 7. 可用训练选择与下一资格

建议按现有目标优先使用：冻结 utility 映射、eta、价格规则和支持合同，训练控制/生成参数；保留真实 Q 与预测 Qhat 的所有链，并在真实完整硬输出/费用/NDU 上验收。这不承诺梯度上升必然提高 hard score。

若需要 Bellman 式稳定性，可采用两层更新：内层冻结策略函数 theta，使每个固定状态的策略不依赖本次未知 continuation value，评价该固定策略；外层再更新 theta。内层必须满足 C0共同盒和真实误差门，外层梯度、学习率、全局优化仍各需条件。该选择不要求把原 utility 的状态链截断。

若明确希望 value-dependent rule，选择 `0<=a<=eta` 且真实共享 Q，或给全域 Jacobian/有限盒温度证书。实际 Qhat 不等于 Q 时只可用一般双路径界。若选择新 KL-CE 目标，则冻结其 prior/tau或预算，求真正内层最优并证明 gap；不能用旧 softmax 函数冒充求解器。

偏好学习应单独有外部校准/偏好数据、明确锚点与约束，产生新版本 utility，再在同一保存输出上同时报告旧/新分数。不要只提高自身新分数便宣称旧目标改进。

本包小型代码只处理有来源前提的精确概率/系数/误差，不计算 exp/log，不重新求根。未来固定案例用指数恒等式构造有理概率，包括单调边界、一个负 partial、KL KKT 不一致与两侧曲率、三层误差递推和原常值系数 bars。SOURCE_ONLY 状态与未执行案例清单单独保存；它不是完整训练、native 或物理资格。
