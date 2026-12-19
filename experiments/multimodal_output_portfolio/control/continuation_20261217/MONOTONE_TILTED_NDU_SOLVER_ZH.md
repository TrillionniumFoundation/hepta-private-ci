# 正权指数倾斜的单调离散 NDU 求值器

状态：可编程的条件方案与自导证明；没有新运行、模型、训练、采样、CDF 或 LP。
本页只补 NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md（SHA256 dfaf1bbdb15a598788ffb3601ca01d6c5a0b1fe3e8ba56a0ae79115d8bd38973）留下的离散正权接口。
新求值器不等于原 Euler/z 投影公式；必须标明 scheme 身份及一致性误差，不能改写已发布的旧结果。

## 1. 输入与适用的 driver

固定动作前充分信息态 s、真实合法动作 u 和已知时长 h>0。完整联合输入保留 (reward r, next state S', innovation W, cost, reset/terminal metadata) 的配对。
h 是所声明 SDE/valuation 的步长，不自动等于真实 wall、NFE 或收费资源单位。
记 X=r+C(S')，其中 C 是本次冻结 continuation；实际费用若已进 r，不再从 driver 重扣。
W 必须是相对于真实控制 filtration 的创新；下面 Gaussian 分支要求条件 W~N(0,hI)，不能把 first-passage 停时增量自动当成它。
先取 scalar driver g(s,u,y,z)，省略 s,u。假设 g(y,·) 在整个 R^d 上有限、闭、凸，并且统一 B-Lipschitz。
另要求 |g(y,z)-g(y',z)|<=L_y|y-y'|，以及对 y2>=y1 有 g(y2,z)-g(y1,z)<=mu(y2-y1)，且 kappa=1-h*mu>0。
这些是全局充分条件；若只在有限 y 域成立，下文所有根和插值须留在该域，并另给括根端点。
定义 Fenchel 对偶

\[
c(y,\beta)=\sup_z\{\beta\cdot z-g(y,z)\},\qquad
g(y,z)=\sup_{\|\beta\|\le B}\{\beta\cdot z-c(y,\beta)\}.
\tag{1}
\]

c 可以为正无穷，此分支被排除。统一 L_y 保证其有限有效 beta 域跨 y 不变，且有限值的 y-Lipschitz 常数不超过 L_y。
因 g(y,0) 有限，c(y,beta)>=-g(y,0)；g 的单侧斜率又给 -c(y2,beta)+c(y1,beta)<=mu(y2-y1)。
对仅非凸的 Lipschitz g，(1)一般给凸包替代而非原 g；没有已知误差就必须拒绝该分支。
beta 是固定 driver 的数值对偶变量，不是新增可免费选择的物理动作，也不是未来实现后才选的控制。

## 2. 正权算子、根存在性与比较

对真 Gaussian 创新，令

\[
L_\beta(W)=\exp(\beta\cdot W-\tfrac12h\|\beta\|^2),\quad
A_\beta(X)=E[L_\beta X],\quad E L_\beta=1.
\]
\[
M_X(y)=\sup_{\|\beta\|\le B}\{A_\beta(X)-h\,c(y,\beta)\},\qquad
F_X(y)=y-M_X(y),\qquad B_hX:\ F_X(y)=0.
\tag{2}
\]

取 X∈L2(P)，则 |A_beta|<=exp(hB²/2)||X||_2，M_X(y) 有限；某个有效 beta 的存在来自有限凸 g 的次梯度。
有限有效域的共同性与 L_y 界使 M 对 y 连续，而且 F_X(y2)-F_X(y1)>=kappa(y2-y1)。
若 y 域为整个实线，F(0) 有限与此强单调性使 F 两端异号，根存在且唯一。
有限 y 域则必须有 F(a)<=0<=F(b)；kappa>0 本身不替代根存在或域准入。

若 X<=X' 逐点成立，则 A_beta(X)<=A_beta(X')，从而 M_X<=M_X'，根满足 B_hX<=B_hX'。
若 ||X-X'||_infinity<=a，各 beta 的期望最多变 a，故

\[
|B_hX-B_hX'|\le a/\kappa.
\tag{3}
\]

这是正权而非 1+beta·W，因此不要求 Gaussian 各原子满足线性权 CFL。
固定有限 beta catalog、或把真 law 换成已声明的正概率行，仍有完全相同的根/比较证明；但它们与原目标的误差须另外计入。
唯一活动 beta 且可微时，原子敏感度为 q_i^beta/(1+h*c_y)>=0；并列时用比较证明，不伪称光滑单一分支。

## 3. 与原 Euler 的确切差，以及何时可称一致

保持同一 X、W、driver、对偶域。令 m=EX、z=h^(-1)E[XW]，原 Euler 根为 y_E=m+h g(y_E,z)。
令 sigma_X²=Var(X)，a_beta=h||beta||²。Gaussian 指数矩直接给

\[
E[(L_\beta-1-\beta\cdot W)^2]
=e^{a_\beta}-1-a_\beta,\qquad E[L_\beta-1-\beta\cdot W]=0.
\]

因此先对每个 beta 用中心化 X 的 Cauchy--Schwarz，再取 supremum，得到

\[
|B_hX-y_E|
\le \frac{\sigma_X\sqrt{e^{hB^2}-1-hB^2}}{\kappa}.
\tag{4}
\]

根误差除以 kappa 来自 F 的强单调性；未把不同 continuation 或不同 driver 的值混进该比较。
由 e^a-1-a<=a²e^a/2，若 sigma_X<=C_X sqrt(h)，则(4)<=C_X B² exp(hB²/2) h^(3/2)/(sqrt(2) kappa)。
只有 sigma_X=O(1) 时，界通常仅 O(h)，累计 O(1/h) 步不推出收敛。固定不平滑 decoder bank 不自动满足局部方差缩放。
有限经验行不能套用(4)的 Gaussian 恒等式。对中心化有限行，可直接用
sigma_X sqrt(sum_i p_i(L_i^beta-1-beta·W_i)^2)/kappa，L_i^beta=q_i^beta/p_i。
若行的 E W≠0，中心化展开另有 -m beta·E W，不能假设有限样本恰好平衡。

一个明确的连续一致性子类是：S'=x+b(x,u)h+sigma(x,u)W，r=h*l(x,u)，v 为时间/空间足够光滑、相关导数有统一界的测试函数。
Gaussian Taylor 或固定正 cubature（E xi=0、E xi xi^T=I、W=sqrt(h)xi，有相应高阶矩/余项界）给

\[
B_h[v(t+h,S')+h\ell]-v(t,x)
=h\{v_t+\mathcal L^u v+\ell+g(s,u,v,\sigma^\top\nabla v)\}
+O(h^{3/2}).
\tag{5}
\]

这里用全部 beta 的统一界及有效根域；也可要求 v 的时间二阶、空间三阶和所需混合导数全局有界，b、sigma、ell 有界。
要得到统一 C，g(s,u,v,sigma^T grad v)、mu/B/L_y、这些导数及局部方差/余项界须在相关 s,u 上统一；否则仅得到逐点一致性。
若真光滑价值满足该 PDE、终端误差 e_H，单步一致性余项<=C h^(3/2)，且 h*max(mu,0)<=1/2，则反向归纳给
全局误差<=exp(2 max(mu,0)T)(e_H+C T sqrt(h))。模型、quadrature 和数值误差还须另加。
此为光滑固定域条件结论，不宣称任意 Lipschitz 终端、硬 reset 边界或一般 canonical NDU 已得到收敛率。

## 4. 首个可以直接实现的子类

最小模式接受固定有限 J 的 driver

\[
g(y,z)=a y+d+\max_{1\le j\le J}(\beta_j\cdot z-c_j),\qquad 1-ha>0.
\]

这是 driver 的精确有限表示；例如单个 beta 的线性 z driver 已被覆盖。定义有限表示版离散算子，它没有数值对偶搜索，也不需要迭代解根：

\[
B_h^{J}X=\frac{\max_j\{A_{\beta_j}(X)-h c_j\}+h d}{1-ha}.
\tag{6}
\]

若实际 driver 不是该形式，必须提供有适用域的 representation/dual 误差；不能只拟合若干点就冒称等价。
有限表示版仍满足(3)，且因原 g 正好等于该有限 max，直接重做同一 Cauchy--Schwarz 证明即得(4)(5)。
但是 B_h^J 不必等于(2)的完整 Fenchel 算子：后者还允许有效域内的中间 beta，A_beta 对 beta 一般非线性。
两者可有相同连续 driver 而有限步值不同；必须绑定 scheme 身份。若以完整(2)为目标，有限 catalog 仍需 e_dual，不能据精确 driver 表示就填0。
纯解析例：g(z)=B|z|、X=-W²、W~N(0,h)。完整 beta∈[-B,B] 得值 -h；仅两个精确 facets beta=+/-B 得 -h-B²h²。
一般凸 g 可用(2)及有误差界的对偶最大化与括根迭代；有限 catalog 截断也必须单独有全局 inner gap。
若原 g 对 z 凹，可对 -g 使用 Fenchel 并改成 inf 的正权版本；本页不把这个变形当成任意非凸 driver 的解法。

输入有限行 p_i>=0、sum p_i=1，p_i=0 的原子可明确跳过。对每个 beta 计算

\[
t_i=\log p_i+\beta\cdot W_i,\quad
\operatorname{LSE}(t)=m+\log\sum_i e^{t_i-m},\quad m=\max_i t_i,\qquad
q_i^\beta=e^{t_i-\operatorname{LSE}(t)}.
\tag{7}
\]

然后 A_hat_beta=sum q_i^beta X_i。所有权重正且归一；它是该有限行的倾斜 law，不冒称真 Gaussian 条件积分已精确得到。
裁剪物理 tail 后直接归一化会改变 law；必须保留遗漏质量及倾斜后的分子/分母尾界。
在真 Gaussian 参照下，若 N=E[L_beta X]、D=E L_beta=1，求积有 |N_hat-N|<=e_N、|D_hat-1|<=e_D<1，
且 |X|<=M 是真实总体界，则

\[
|\widehat N/\widehat D-A_\beta|
\le(e_N+M e_D)/(1-e_D).
\tag{8}
\]

不能只验证未倾斜概率的质量就当作(8)。X 不有界时须另给统一 |A_beta| 界及相应求积/尾误差。
已声明为有限经验目标时无需假装 Gaussian；但只能证明该经验目标，不能由此省去真实 law 的校准。

~~~text
solve(s, u, h, row, C, driver_mode):
    admit source/target/state/mask/clock identities and complete paired row
    if completed: return declared_completed_terminal_value(row)
    if STOP:
        return declared_completion_operator(row, C)  # never divide by h=0
    require h>0, legal real budget/reserve, finite node/catalog caps
    X[i] = declared_net_reward[i] + C(next_state[i])
    if driver_mode == "polyhedral":
        require exact driver representation, kappa=1-h*a>0
        for fixed j=1..J:
            t[i] = log(p[i]) + dot(beta[j], W[i])
            logD = logsumexp(t)
            q[j,i] = exp(t[i]-logD)
            A[j] = bounded_error_sum(q[j,i]*X[i])
        y = (max_j(A[j]-h*c[j]) + h*d)/kappa
    elif driver_mode == "convex_root":
        compute the same A[j] once
        M(y) = max_j(A[j]-h*c(y,beta[j]))  # plus declared dual gap
        require a root bracket and kappa valid throughout it
        repeat at most I_max times:
            t = midpoint(bracket); F_interval = enclosure_of_true(t-M_X(t))
            # includes quadrature/cost errors and asymmetric dual gap
            if F_interval.hi < 0: move left endpoint to t
            elif F_interval.lo > 0: move right endpoint to t
            else: intersect bracket with t +/- supabs(F_interval)/kappa; stop
        return the resulting root interval, not an unqualified point
    elif driver_mode == "fixed_eta_entropic":
        require this exact target contract and eta>0
        center = a finite declared X reference
        t[i] = log(p[i])-eta*(X[i]-center)
        y = center-logsumexp(t)/eta
        q[i] = exp(t[i]-logsumexp(t))
    else: reject unsupported target
    return value interval, positive-weight bounds, source IDs and error ledger
~~~

所有 max、sum、exp、log 与根残差都需要实际的舍入误差界或外向区间；LSE 稳定性不等于真值包络。
正权也不保证求积/统计误差小；hB² 大时倾斜权重和(4)的界可能极差，必须实际给出 e_A，不能以单调性代替准确性。
underflow 的正质量不能无记录丢弃；可保留其质量/加权和上界，否则数值拒绝。不能将真实正 partition 当作0。
I_max、n、J 和输出大小必须事前有限；预计算工作 O(n J d)，通用 root 后续 O(I_max J)，不包含尚未实现的连续 beta 全局优化。

## 5. entropic 精确子类为何没有负权

对已证明是固定 eta>0、现金可加的条件 entropic 目标，直接定义

\[
B^\eta X=-\eta^{-1}\log E e^{-\eta X},\qquad
q_i^\eta=\frac{p_i e^{-\eta X_i}}{\sum_jp_j e^{-\eta X_j}}.
\tag{9}
\]

有限行且 X 有限时值存在，dB/dX_i=q_i^eta>=0 且权和1；一般 law 亦由保序与现金平移得 sup-norm 非扩张。
这对任意已声明联合 law 成立，无需 Gaussian、z 回归或 beta 截断。P 发生模型误差时仍须认证它，不能只检查数值 LSE。
在完整 Brownian filtration、bounded terminal X 的单段 BSDE 中，对正 martingale E_t exp(-eta X) 作 Ito 变换，
确得 driver g(z)=-eta||z||²/2。这个凹且非全局 Lipschitz 的子类可直接用(9)，不用强塞进第1节的有界凸对偶域。
(9)精确对应该 entropic 目标，不等于旧单步 Euler 的 EX-h eta||z||²/2；两者不可替换原实验 identity。
若有额外一般 g_y、state/time-dependent eta、跳跃/隐藏信息或不同 aggregator，先证明新变换；没有则不得选此模式。
计算 log partition 的误差<=e_log 时，值误差<=e_log/eta；对同一 law 的输入 X 误差，另用1-Lipschitz，不重复记入。

## 6. 接入误差账本、预算、reset 与实际策略

令 e_A 包含相对声明目标、在冻结 C 上的联合 law/求积/归一化/尾误差，e_c 是对偶代价误差，
e_dual 是完整对偶 supremum 与有限求解之间的价值单位 gap，e_fp 是其余算术误差，rho 是实际计算根残差。
对(2)的实现，一个可用接口是

\[
\epsilon_{\rm op}
=e_{\rm scheme}
+\frac{e_A+h e_c+e_{\rm dual}+e_{\rm fp}+\rho}{\kappa}.
\tag{10}
\]

e_scheme 是新 scheme 相对所声明连续/其它真实目标的值误差；若目标就是该离散 scheme，须明确身份后才可取0。
对精确有限表示版(6)，以该 scheme 为参照时 e_dual=0；相对连续目标的 e_scheme 仍不能省略。
各项必须统一覆盖真实可达状态/合法控制及根域；(4)只比较两个离散节点，不自动提供连续目标的 e_scheme。
将(10)接旧文的 E_k=L_k E_next+epsilon_op+b_k 与实际 actor 的 tau；不能把未实现的逐点 greedy 当成共享网络。
这里 L 与比较性属于所声明的真实参照算子，不能仅靠新倾斜 scheme 的性质替旧 Euler 背书。
若真参照仍是有负线性权的旧 Euler，旧反馈最优定理不适用；固定策略绝对评价也须另证该参照的绝对 Lipschitz 界。
若参照是另有比较/稳定证明的连续步算子，或明确声明的倾斜离散算子，才分别使用其真实 L 与一致性误差。
同一物理动作 lottery 应先形成完整联合行再用一般非线性 driver；不能任意把 B(sum p_a law_a) 换成 sum p_a B(law_a)。
现有线性 partition HIA 只能在其真实线性目标接口成立时使用；不自动成为通用凸 root 的 inner solver。

真实状态继续保留已付费用、budget、decoder reserve、cache/reset、时钟和必要 age；数值 beta 不是新增免费物理控制。
STOP 先按既有 completion 合同完成未出模态和收费；forced 未调用 policy 不虚构费用。完成吸收分支不进入 h>0 的投影方程。
每次 real policy/生成/solver 调用的实际资源仍按任务账本计；reserve 不等于再收一次效用费用。
随机 duration、first-passage reset、FINISH 大步、隐藏过去收益的风险加权状态，均须有各自宏步 law/算子和误差依据。
不能把它们的 W 自动改成 N(0,hI)，也不能把 reset 后实际耗费清零。有限 H 要共同成立或有 uniform 正成本/non-Zeno 与尾界。
已有数据若只有 (r,S') 而没有真实 innovation 配对，dual 模式必须拒绝；不能补造 W=0。已声明 entropic 目标可走无需 W 的(9)。
训练时须微分此 solver 自己的倾斜 normalizer、law 依赖与完整 implicit Jacobian；不可直接搬旧 Euler 或固定 clock 的 VJP。

首个实现可只接受有限 polyhedral 与 fixed-eta 两种精确声明模式，输出 value interval、权重、kappa、root residual、scheme/driver/row pins 及各误差项。
缺 representation、归一化/尾界、root 域或真实 law 误差的项保持 unknown/不接受。本文没有声称任意 Lipschitz driver 或自然任务已经闭合。
