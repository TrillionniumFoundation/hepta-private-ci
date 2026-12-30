# R371 implicit-h 递归界：完整独立数学审阅

## 1. 全文身份与结论

全文审阅 V2 的234行：blob e5ae1357950e5bbeba262dc9a4b20abc8a1de4fc，14872 B，SHA256 499e049d7cca9e7e82eb3676e1fc24b736f03bb310a4e4b60a628c25dbd702a3。
发现 STOP 边界问题后，再全文审阅 V3 的244行：blob 995681015af54d622b16b7cd60c0759c302d1a29，17078 B，SHA256 de885df9d6b84f468eed408b5382b9ca4b7245c9afed59e59e78d0d65ba481fb。两件全文均正常 Git 读取并核验完整 bytes/SHA256。

V2 的通用 STOP 边界确有反例；V3 已在 identity-h、implicit-h、有限时域、机器误差和初态支持中修正。按本文明确的完整域、固定 profile、真实终端及残差前件，V3 未再发现阻断式公式错误。这里只接受条件解析推导，不接受未执行的模型、根求解器、连续 encoder 或全模态训练资格。

旧 V2 与本次发现记录保持不变，没有把新稿修正写回旧证据。本文未运行新模型、训练、采样、求根、bound 菜单、provider 或普通 ref 修改。

## 2. 逐式核对的核心

记 a=U-mu、s=q'/q、c=q''/q、g=U'、h=U''。归一化 E s=E c=0 给出：

mu'=E g+E[a s]；
v'=E[a²s]+2E[a g]；
mu''=E h+2E[g s]+E[U c]；
v''=E[a²c]+4E[a g s]+2E[a h]+2E[g²]-2(mu')²。

g=r'+gamma V'，h=r''+gamma V''。合并 h 项得到 E[(1-beta*a/psi)h]，保留了 continuation、law 与全部二阶交叉项。冻结 critic 的自动微分不能替代这些项。

component 的 mixture 恒等式 q''/q=E_tau[T_h+s_h²] 包含 posterior score covariance。互不共享的90维仿射 head、冻结全部状态/动作 features 下，S²=6c*、C=17c*/2 正确；gate 与两个 decoder 的六个 raw 坐标均已计入，不须再乘 latent 数量或除 q_min。

对跨度 W，v<=W²/4、E|a|<=W/2。令 A=E[a s]，则
E[g²]-(mu')²=Var(g)-2(Eg)A-A²，
故其绝对值至多 D²+DWS+W²S²/4。再用 |E[a g s]|<=WDS/2，得到 V3 的完整 K(D)：

WC/2+2DS+beta*CW²/8+2beta*WDS+beta*D²
+beta*W²S²/4+beta/(4delta)*(SW²/4+WD)²。

beta*D² 和2beta*WDS 没有遗漏；这里确实利用了方差分解及平均绝对偏差，而非把两平方分别粗估。D=0 的 fixed-payoff 退化也正确。

## 3. V2 的确切反例及 V3 修正

§1 的直接 STOP 返回 T_theta，不经过继续算子 F。取 h(u)=2u，即 alpha=1/2、eta=0，gamma=0，并令 beta=0，incumbent 立即 STOP。

- T_theta=theta，R1=1、S=C=0：真实 |V'|=1，V2 的 G=alpha*R1=1/2。
- T_theta=theta²，R2=2、S=C=0：真实 V''=2，V2 的 L=alpha*R2=1。

V3 §12的二阶反例写 L=1 时应显式采用这里的 beta=0。若保持 beta=1/8，并在 |theta|<=1/2 上取 R1=1，则旧式的 D=1、K(D)=1/8，给 L=17/16，仍严格小于真实2；因此同一问题也存在于非零风险偏好。可加一个恒零 continue 状态，使所有 continue law 正且归一；反例仍成立。因此这不是空集合约定导致的假问题。根 h=2u 严格单调且全实域存在，不能用根域条件排除此反例。

令直接终端的真实全段界为 G_stop、L_stop；若 STOP 自己包含 inverse/费用/质量模型，先沿真实终端链算出它们。设 tau=alpha*gamma<1。V3 正确使用

G=max(G_stop,alpha*(R1+A1)/(1-tau))；
D=R1+gamma*G；
L=max(L_stop,[alpha*(R2+K(D))+eta*(D+A1)²]/(1-tau))。

理由是 M<=max(a,b+tau*M) 蕴含 M<=max(a,b/(1-tau))。STOP 行对 continuation 的导数为零，不能因此删掉它对 theta 的直接导数。

identity-h 也用同样的 max 形式。V2 原先把 STOP 导数一并包在 R1/R2 中时，identity-h 的较大系数自动覆盖它们；alpha<1 后才暴露错误。V3 将两个来源分别命名更可靠。

有限预算的正确每层递推是
D_t=R1_t+gamma_t*G_(t+1)；
G_t=max(G_stop,t,alpha_t*(D_t+A1_t))；
L_t=max(L_stop,t,alpha_t*(R2_t+gamma_t*L_(t+1)+K_t(D_t))
                   +eta_t*(D_t+A1_t)²)。

层 H 使用真实终端 G_H、L_H；提前 STOP 的终端界不能以最末层的一条常数或一个零 continuation 代替。gamma_t=1 合法，且不得再人为加入折扣。V3 §5、§6、§11、§12 已完成这些修正。

## 4. 初态立即 STOP 与 encoder 分布

V3 §9 已明确 G、L 覆盖初态支持及全部可达状态，包括立即 STOP。有限分布的真实初态 credit 是
J'=E_rho V'+E_rho[(V-m0)s0]，
J''=E_rho V''+2E_rho[V's0]+E_rho[(V-m0)c0]。
因此界 G+WV*S0/2 与 L+2G*S0+WV*C0/2 正确，前提是 WV 覆盖全部初态价值而不只是继续动作的 U。

一个具体遗漏反例：两状态都立即 STOP，T_A(theta)=theta、T_B(theta)=0，rho_A=(1+theta)/2、rho_B=(1-theta)/2，|theta|<1/2。真实 J=(theta+theta²)/2、J''=1。若只看继续轨迹而把 G=L=0，则 rho''=0 还会给错误的二阶零界。V3 中 G_stop=1 与完整2E[V's0]项消除了这一错误。

rho 的机器误差仍须另计。初态有限分布不是连续确定性 encoder 的替代品；连续 E_theta(x) 需要完整空间梯度、Hessian、Jacobian 和混合项。建议实现符号区分 rho_init(theta) 与 h 中固定 rho_pref，避免把可训练初态分布误当固定偏好参数。

## 5. 机器端点、STOP 与真实残差

在固定 continuation U 下，十-slot raw 坐标给 ||partial q||_1<=1/2、|partial log q|<=1，故 kappa(W,beta)=W/4+beta*W²/8 正确。它是每步固定 U 的 law 误差；递归价值必须再传播，不能用该常数替代 continuation 导数。

继续分支每步误差 b=alpha*kappa*epsilon+zeta，STOP 的真实误差为 E_stop。对满足完整域合同的两端递归值，V3 正确给
E<=max(E_stop,b/(1-tau))。
有限 H 时 E_t=max(E_stop,t,alpha_t*kappa_t*epsilon_t+alpha_t*gamma_t*E_(t+1)+zeta_t)，从真实终端 E_H 开始。直接 STOP 不乘 alpha；若它自身有反演，先包含进 E_stop。

无限时域实际求解还需：实际值在共同盒内，并满足整个近似递归/固定点关系，或提供完整 Bellman residual。逐个 scalar inverse 的 zeta 不自动界定尚未收敛的 Bellman 迭代误差。可用真实递归残差以1-tau放大；不能只有一条根求解日志便宣布全值误差成立。有限 DAG 按真实子值及层序递推。

epsilon 须覆盖全部保留策略可达状态；最优值的机器 residual 还须覆盖全部被优化动作。六输入 endpoint 不能充当整个递归状态域的 uniform epsilon。额外浮点概率归一、风险开方、奖励/费用、预算、初态和 root implementation 误差仍需各自证书。

V3 的 machine 最优值比较以旧点 machine-policy gap 为准：
Delta J*_M >= B_pi,E - epsilon_pi,M - E_endpoint0 - E_endpoint1。
目标身份正确；不能用 ideal gap 替代 machine gap，除非再有转换误差。

## 6. 全策略域、STOP residual 与有限预算

固定策略导数只需该完整策略的全可达域。把 Bellman 最优值等同策略上确界或给全动作 residual，则共同值盒、根域、单调性、可行性和动作覆盖须对所有被优化动作成立。V3 §7与§12已明确此区分，应在实现中作为实际输入合同。

W 须控制共同闭值盒内的 U 线段，不能只看真解或 visited rollout。共同盒应为适用于比较路径的凸 product box，T_pi 或 T* 真正映回该盒。Vhat 也须在盒内，才能使用同一个 contraction 常数。

无限域 r*=||T*Vhat-Vhat||、r_pi=||T_piVhat-Vhat|| 必须包括 STOP 行。反例：gamma=0，STOP回报1、continue回报0，Vhat=0，incumbent选择continue。只测continue残差会错误给gap0，真实最优gap为1。完整T*残差为1，正确捕捉缺口。

有限预算不能机械用1/(1-tau)。分别递推 e_*,t<=r_*,t+tau_t*e_*,t+1、e_pi,t<=r_pi,t+tau_t*e_pi,t+1，终层用真实终端误差；旧点 gap 由 e_*,0+e_pi,0 控制。真正 greedy 时两个残差才相同。有限动作网格还需 delta_cover 才能接完整 portfolio 可行域。

固定状态须表达预算、时钟、已有输出和历史依赖。native 的400维计算状态不是“400个有限决策状态”的证明。连续 boundary、encoder 或移动后继坐标仍需空间导数和可达域合同。确定性 Markov 策略或有限菜单中的随机控制应写进策略类；不能在 conditional NDU 和先混合动作再NDU之间换合同。

## 7. 仍需的实现证据及修正范围

V3 条件定理不等于现成代码已满足前件。尚需真实完整图/状态域、共同不变值盒和 W、正根区间与 alpha/eta、完整真实 gradient 误差、实际64位参数差、全部端点误差及旧 policy gap。有限H的终止界必须来自真实预算/成本或策略定义，不能来自一次实验耗时。

若真正没有继续分支，固定-policy 的导数和误差可直接取真实 STOP/终端界，无须为没有执行的继续分支编造 root 或 contraction 证书。若目标包含必经 setup 反演，它仍属于真实链，不能以“立即STOP”省略。求全策略最优 gap 时，其他可选继续动作依然需要覆盖。

本批 native-head v1 SOURCE_ONLY 包 a96a81b8dbc8d072940fb431f822449d47b2c53b 的目标明确是 identity-h 的 mean-conditional 风险值。不能把其常数、梯度或未来有限运行自动晋级为 V3 implicit-h 递归资格。加入 F 后须使用 F' 的真实 gradient 链、F''曲率与 alpha/eta 的端点界，且保留真实 setup/费用层序。

本文不把新接线资格描述成项目首次训练；已有训练轮次的目标、质量及实际优化轨迹应按各自源与结果独立审计。当前只审这份新递归定理与反例修正，不据它声称自然媒体质量改善。

结论：V2 的 STOP bug 已在 V3 全文对应位置修正；在上述明确前件下，本次独立解析审阅没有发现新的阻断式常数/链式法则错误。现有缺口作为实现与实际资格条件保留，不虚构 PASS。
