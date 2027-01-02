# 有限 encoder 状态与递归 NDU：精确等价、误差和可执行接受条件

状态：SOURCE_ONLY 数学推导及接口规格。没有运行新模型、优化器、H、HIA 或旧资格菜单，也不改变已冻结的 32 次前向计划。本文没有证明当前神经 encoder 已满足下述条件。

## 0. 目标、来源和单位先固定

本文的节点风险算子是

\[
\Phi_{d,\beta}^{P}(Y)
=E_PY-\beta\{\sqrt{d+\operatorname{Var}_P Y}-\sqrt d\},
\quad d>0,\quad\beta\ge0.
\tag{0.1}
\]

全部需要比较的净 payoff 及其连接段共同位于 [-M,0]，M>0，并满足

\[
\beta M\le\sqrt d. \tag{0.2}
\]

这里 d 有 payoff 平方的单位；它不自动等于时间步长。本文使用 TV(P,Q)=sup_A|P(A)-Q(A)|；离散时等于半个 L1 距离。

已全文读取并随包保存两份本轮原稿：

- SINGLE_MODEL_COMPRESSION_V2.original.md，5675 B，SHA256 8573221eb4a1f4b82123a603743bc92ec53aef245b2ab866f264f108894100e8，使用 (0.1)。
- RISK_SCALE_UNIFICATION.original.md，6184 B，SHA256 ec97b338a9968bacb8c932acdbb4fedbbc7ef1bdad50c8070293e108c58d0706，使用风险项 beta_family*sqrt(d)*(sqrt(d+Var)-sqrt(d))。

第二种约定转成本文时应取 beta=beta_family*sqrt(d)；它的 beta_family*M<=1 才等价于 (0.2)。不能在 d 改变后沿用同名 beta 的数值。d=1 时两种写法相同，也不能据此识别一般时间尺度。

本文研究的是显式定义的有限历史递归目标：先对下一节点的 continuation/费用净值应用 Phi，再应用共同 g_t。一般总体终值目标 Phi(Y_pi) 不等于逐时嵌套 Phi，E_input[Phi(Y|input)] 也不等于总体 Phi(Y)。若采用已有总体 NDU 两参数表示，必须固定共同 eta/lambda 在初始输入期望之外，并对变换后的期望终值使用其自己的 Bellman 算子；状态须保留所需累计量。本文不能把一次 128 原子终值评价自动升级为一个多时刻递归目标。

精确状态充分性、TV 稳定性和 2E 型策略界均是自包含整理。这里要交付的接合是：包括随机费用、可执行动作、版本和时钟的同一算子前件，以及当前 encoder 不满足时能够明确拒绝的接口。

## 1. Phi 的两种稳定性：分别针对值和 law

### 1.1 同一概率空间上的值扰动

令 Y_s=Y+s(Z-Y)，两端及连接段均在 [-M,0]。记 mu_s=E Y_s、v_s=Var Y_s。对有界随机变量直接求导，

\[
\frac{d}{ds}\Phi(Y_s)
=E\!\left[
\left(1-\frac{\beta(Y_s-\mu_s)}{\sqrt{d+v_s}}\right)(Z-Y)
\right].
\tag{1.1}
\]

导数权重

\[
w_s=1-\frac{\beta(Y_s-\mu_s)}{\sqrt{d+v_s}}
\]

满足

\[
0\le1-\frac{\beta M}{\sqrt d}\le w_s,\qquad Ew_s=1.
\tag{1.2}
\]

因此 Phi 在该盒上保序，且

\[
|\Phi^P(Y)-\Phi^P(Z)|\le\|Y-Z\|_\infty.
\tag{1.3}
\]

证明是把 (1.1) 沿 s 积分。它不要求把 Y 或 Z 平移到盒外后再使用单调性，因而在 beta*M=sqrt(d) 的边界仍成立。边界只保证非严格保序；不能据局部非负改进推断初态严格改进。

同一公式还给不要求逐样本上界的变体：

\[
|\Phi^P(Y)-\Phi^P(Z)|
\le\left(1+\frac{\beta M}{\sqrt d}\right)E_P|Y-Z|.
\tag{1.4}
\]

后文主定理采用较强、较简单的逐样本费用误差。若只有费用绝对误差的条件均值，必须按 (1.4) 增加系数，不能原样代入 (1.3)。只有费用均值接近而没有绝对误差或联合 law 控制，更不够。

Phi 对确定常数平移等变：Phi(Y+c)=Phi(Y)+c。这不表示随机费用可以换成其均值。

### 1.2 固定可测 payoff 函数上的 TV 扰动

对同一函数 y:E→[-M,0] 和两 law P,Q，令 tau=TV(P,Q)。有限振幅函数满足

\[
|E_P f-E_Q f|\le(\sup f-\inf f)\tau.
\tag{1.5}
\]

半 L1 约定下这里没有额外的 2。特别地，均值误差至多 M*tau。

为了控制方差，使用最小平方损失表示。取 c=E_Q y，因 c∈[-M,0]，

\[
\begin{aligned}
\operatorname{Var}_P y
&=\min_a E_P(y-a)^2\\
&\le E_P(y-c)^2\\
&\le E_Q(y-c)^2+M^2\tau
=\operatorname{Var}_Q y+M^2\tau.
\end{aligned}
\]

反向交换 P,Q，得到

\[
|\operatorname{Var}_P y-\operatorname{Var}_Q y|\le M^2\tau.
\tag{1.6}
\]

这是安全的一阶常数，不声称完整 Phi 的最佳 TV 常数。不能把方差的最大值 M²/4 误当成其关于 law 的 Lipschitz 常数 M²/4：从端点点质量移出 tau 质量时，方差是 M²*tau*(1-tau)，一阶系数为 M²。

平方根分母给

\[
|\sqrt{d+v_P}-\sqrt{d+v_Q}|
=\frac{|v_P-v_Q|}{\sqrt{d+v_P}+\sqrt{d+v_Q}}
\le\frac{|v_P-v_Q|}{2\sqrt d}.
\]

因此

\[
|\Phi_{d,\beta}^P(y)-\Phi_{d,\beta}^Q(y)|
\le K_d\tau,\qquad
K_d=M+\frac{\beta M^2}{2\sqrt d}.
\tag{1.7}
\]

(1.7) 本身不需要 (0.2)；(0.2) 用于 (1.3)、Bellman 保序及后续最优策略比较。满足 (0.2) 时 K_d<=3M/2。

有理实现不需要新求根：给定有理 s>0 且 s²<=d，可用 K_up=M+beta*M²/(2s)。单调性可以用精确平方比较 beta²*M²<=d 检查；不必把更保守的 beta*M<=s 当成必要条件。

## 2. 完整历史模型与实际比较的策略类

固定有限期限 t=0,...,T。H_t 是可观察完整历史的标准 Borel 空间；h 包括截至当前真正可用的观测和过去动作。A_t(h) 是非空有限合法动作菜单，动作标签来自一个固定有限集合。每个动作是完整执行合同，内部随机性包含在该动作的 law 中；未声明的额外动作随机混合不在本定理的策略类内。

另要求每个标签的合法性指标 h→1{a∈A_t(h)} 可测，所有 kernel、费用、终值和 g 可测。有限菜单本身不能替代这些可测性条件。

实际 kernel P_t(dh',dz|h,a) 给出下一历史和额外事件标记 z。费用 C_t(h,a,h',z) 可以随机、与结果相关。终值为 R_T(h)；有 STOP 时其直接净值为 R_t(h)，STOP 的额外费用应已进入这个净值。

对 continuation W，定义

\[
Q_t[W](h,a)
=g_t\!\left(\Phi^{P_t(\cdot|h,a)}_{d,\beta}
       (W(h')-C_t(h,a,h',z))\right).
\tag{2.1}
\]

g_t 在共同 Phi 像及比较所需连接段上非减、L_t-Lipschitz。它必须是实际与抽象系统共同的函数及同一坐标单位。若 g 还依赖 state/action，可在对应节点使用同一 g_{t,s,a}，并以 L_t 作统一上界。

所有相关 W-C、抽象净值及本证明中间替换后的净值都要在共同 [-M,0]。仅 terminal 在盒内不够；收费后可能越界。可以使用更紧的分时 continuation 盒和费用上界证明域保持，但不能在越界后擅自 clip 以维持定理。g 的值域也必须与下一层所用价值坐标兼容。

策略类首先明确为：所有合法、可测、非预见的历史选择器，并允许在下一观测历史处分支拼接。有限动作和可测 kernel/payoff 保证这里的逐节点最大值可以用固定标签顺序选取，递归所得策略可测。

在上述保序和可拼接前件下，

\[
V_T^*=R_T,\qquad
V_t^*(h)=\max_{a\in A_t(h)}Q_t[V_{t+1}^*](h,a).
\tag{2.2}
\]

有 STOP 时，右侧再与 R_t(h) 取 max。理由是：任何合法子策略的值不超过 V_{t+1}^*，保序给父节点上界；可以拼接已取得的最优子策略并选择一个达到 max 的动作，因而上界可以实现。

若实际类是同一共享 theta 决定所有历史动作的 NN 类，通常不具这种任意拼接能力。(2.2) 此时先是一个放松上界。只有证明所得选择器确实属于该共享参数类，或给出另外的可执行近似与误差，才能把它称为该类的已取得最优。编码成有限状态本身没有消除这个限制。

## 3. 精确有限状态定理

令 phi_t:H_t→S_t 为可测 encoder，S_t 有限。要求对所有拟比较策略可达的历史，以及每个合法动作：

1. 动作合同一致：A_t(h)=bar A_t(phi_t(h))。不仅动作名字相同，还包括效果、费用、预算转移、失败/STOP/reset 语义。
2. Terminal 和可用 STOP 因子化：R_t(h)=bar R_t(phi_t(h))。
3. 存在共同事件空间 E_t、下一状态读出 s'(e) 和抽象费用 bar C_t(s,a,e)。实际事件的可测投影 e(h',z) 满足 s'(e)=phi_{t+1}(h')，且 C_t(h,a,h',z)=bar C_t(s,a,e)。
4. 投影后的完整联合条件 law 恰为 bar P_t(de|s,a)，不再依赖同一 encoder 纤维中具体的 h。它包含下一状态与费用相关事件，不能只核下一状态边际。
5. 两系统的 beta、d、g、时钟、合法域和单位相同；第2节策略取得前件成立。

对任意抽象确定 Markov 策略 bar pi_t(s)，其 lift 是

\[
\pi_t(h)=\bar\pi_t(\phi_t(h)).
\]

该 lift 合法，且对每个历史

\[
V_t^{\pi}(h)=\bar V_t^{\bar\pi}(\phi_t(h)),\qquad
V_t^*(h)=\bar V_t^*(\phi_t(h)).
\tag{3.1}
\]

证明：terminal 一致。若下一层一致，则两系统净 payoff 的完整 law 相同，Phi 和 g 的结果相同。对固定策略得到第一式；对相同有限菜单取 max 得到第二式，并按固定标签顺序选择抽象最优动作。其 lift 属于实际允许类且取得值。

不需要、也不应声称任意历史依赖策略都可以一一改写成同一个有限状态 Markov 策略。一个历史策略可以在相同编码处故意选不同动作。精确定理说抽象最优策略的合法 lift 足以取得完整历史最优值，并使每个抽象策略的值准确对应。受限策略类须另验该 lift 是否属于它。

这些是充分条件，不是 encoder 最小性的必要条件：一些不同 law 可能碰巧给某个固定 payoff 或最优值相同，但这不构成对全部未来策略的充分性证明。

## 4. 近似条件核、费用和 terminal 的一步界

保留相同合法菜单、事件投影、共同 g 和策略取得前件，但不再要求 kernel/费用/terminal 完全相同。对全部可达 h,a，令 s=phi_t(h)，要求

\[
\begin{aligned}
&\operatorname{TV}(\widetilde P_t(\cdot|h,a),\bar P_t(\cdot|s,a))
       \le\tau_t,\quad 0\le\tau_t\le1,\\
&|C_t(h,a,h',z)-\bar C_t(s,a,e(h',z))|\le c_t
       \quad P_t(\cdot|h,a)\text{-a.s.},\\
&|R_T(h)-\bar R_T(\phi_T(h))|\le e_T.
\end{aligned}
\tag{4.1}
\]

tilde P 是实际事件的投影 law；费用误差在同一实际事件上比较。抽象费用不是另取一个独立随机样本。所有相关实际及抽象净 payoff、特别是用抽象 continuation 替换真实 continuation 后的净 payoff，都须满足共同盒前件。

若

\[
\sup_{h'}|W(h')-\bar W(\phi_{t+1}(h'))|\le E_{t+1},
\]

先在实际概率空间内把 W-C 替换为 bar W-bar C。点态差至多 E_{t+1}+c_t，用 (1.3)。然后固定同一个抽象净 payoff 函数，才把投影 law tilde P 换成 bar P，用 (1.7)。最后使用 g_t 的 Lipschitz 界：

\[
|Q_t[W](h,a)-\bar Q_t[\bar W](s,a)|
\le L_t\{E_{t+1}+c_t+K_d\tau_t\}.
\tag{4.2}
\]

这个顺序避免把两个未指定耦合的随机费用直接相减。TV 是整个对应事件 law 的误差，不是只比较 encoder 向量的欧氏距离，也不是只比较一次终值的均值和方差。

若费用仅满足 E|C-bar C|<=c_t，则先在相同实际费用 C 下替换 continuation，再在已替换的 continuation 下替换费用；这些中间净值也须在共同盒内。把 (4.2) 中的 c_t 改成 (1+beta*M/sqrt(d))*c_t，continuation 项仍是 E_{t+1}。若只有 E C 与 E bar C 接近，没有此绝对误差/联合 law 控制，则 (4.2) 没有依据。

### 可明确扩展的三项误差

1. 若实际和抽象节点函数不同，而在共同输入域 sup|g_t-bar g_t|<=a_t^g，则 (4.2) 右侧另加 a_t^g。只有 Lipschitz 常数相同不能代替这项函数误差。
2. 若净值包含共同事件中的非负乘子 gamma，0<=gamma<=Gamma_t，continuation 误差变为 Gamma_t*E_{t+1}。若 gamma 本身还近似，|gamma-bar gamma|<=q_t 且 |bar W|<=B_{t+1}，另加 B_{t+1}q_t。gamma 与费用/后继的相关性仍在联合 kernel 中。
3. 若有 STOP，其直接净值误差单独记 e_t^stop；不能给本来没有 H/g 变换的 STOP 额外套一次 L_t。

这些扩展只有在费用单位、动作效果、时间和合法域保持同一时才成立。改变 d、beta、物理推进合同或目标后，需要另行校准，不由一个 L_t 自动吸收。

## 5. 后退误差：完整的积和式

无中途 STOP 的基本模型取

\[
E_T=e_T,\qquad
E_t=L_tE_{t+1}+b_t,\qquad
b_t=L_t(c_t+K_d\tau_t).
\tag{5.1}
\]

所有界均非负。令 P_{t,k}=prod_{j=t}^{k-1}L_j，空乘积 P_{t,t}=1。展开为

\[
E_t=P_{t,T}e_T+
\sum_{k=t}^{T-1}P_{t,k}L_k(c_k+K_d\tau_k).
\tag{5.2}
\]

第 k 步局部输入误差乘的是 prod_{j=t}^{k}L_j；不能漏掉本步 L_k，也不能对已经处于根价值单位的误差重复乘它。

当 L_t=L、c_t+K_d*tau_t<=eta 时，(5.2) 给

\[
E_t\le L^{T-t}e_T+
\begin{cases}
L\eta(1-L^{T-t})/(1-L),&L\ne1,\\
(T-t)\eta,&L=1.
\end{cases}
\tag{5.3}
\]

对 L>1，上式比值的分子分母同时为负，结果仍非负。不能无条件声称误差只线性随时长增长。例如 beta=0、费用0、g(x)=max(-M,Lx)、L>1，真实 terminal 为 -epsilon、抽象 terminal 为0，epsilon<=M/L^(T-t) 时根误差就是 L^(T-t)*epsilon。该 g 非减且 L-Lipschitz，例子完全处于共同盒内。

若同时有 STOP，则安全递推是

\[
E_T=e_T,\qquad
E_t=\max\{e_t^{stop},\,b_t+L_tE_{t+1}\}.
\tag{5.4}
\]

STOP 不可用的节点不含该项。若每层均可 STOP，把 e_T 视作强制 terminal 误差，则

\[
E_t=\max_{k=t,\ldots,T}
\left\{P_{t,k}e_k^{stop}
       +\sum_{j=t}^{k-1}P_{t,j}b_j\right\}.
\tag{5.5}
\]

这是 (5.4) 的展开，不是把所有 STOP 误差相加。状态相关停止权限使用同样的节点递推；全局统一界取所有可能路径的上界即可。

带 gamma 的版本只把乘子改成 A_t=L_t*Gamma_t，并把其余项放入 b_t。若另有 g 误差 a_t^g，b_t 中在 g 输出单位加 a_t^g。积和公式把 L_j 换成 A_j。只有另外证明全部价值本身也处于同一宽度 M 的盒时，才可将最终差界裁到 min(M,E_t)；不能仅从净 payoff 的盒直接推断任意 g 的值域。

## 6. 最优值等价的近似版本与 lifted 策略 regret

在第2节 Bellman 取得前件下，max 对相同动作菜单的逐动作误差是 1-Lipschitz。由 (4.2) 后退归纳，

\[
\sup_h|V_t^*(h)-\bar V_t^*(\phi_t(h))|\le E_t.
\tag{6.1}
\]

对任何一个固定抽象 Markov 策略 bar pi 及其合法 lift，使用同样递推：

\[
\sup_h|V_t^{lift(\bar\pi)}(h)
             -\bar V_t^{\bar\pi}(\phi_t(h))|\le E_t.
\tag{6.2}
\]

因此抽象最优策略的 lift 满足

\[
0\le V_t^*(h)-V_t^{lift(\bar\pi^*)}(h)\le2E_t.
\tag{6.3}
\]

若交付的是可执行 bar pi，而非抽象精确最优策略，且对该起点已证明

\[
0\le\bar V_t^*(s)-\bar V_t^{\bar\pi}(s)
\le\epsilon_{opt,t}(s),
\]

则

\[
V_t^*(h)-V_t^{lift(\bar\pi)}(h)
\le2E_t+\epsilon_{opt,t}(\phi_t(h)).
\tag{6.4}
\]

证明只是在真实最优、抽象最优、抽象该策略、真实该策略四个值之间插入两项绝对误差。epsilon_opt 是同一抽象目标、同一时点的全程可执行策略差，已经处于该时点的价值单位；它不是训练 loss、参数距离、某个后继节点误差或未支付开销的局部 margin。

例如只知道在每层相对于抽象 V* 的动作差不超过 zeta_t，则该策略在抽象模型中的差需先按 D_T=0、D_t<=zeta_t+L_t D_{t+1} 传播。不能把单个 zeta 直接当成根 epsilon_opt。STOP、gamma 和 g 误差分别照前文的实际算子处理。

常数2在一般模型近似中不能随意删去。单层两动作、M=1、g=id、零费用、确定 terminal：真实 a=0、b=-2epsilon；抽象 a=b=-epsilon，0<epsilon<=1/2。所有 terminal 误差恰为 epsilon；若固定 tie 选择 b，lifted regret=2epsilon。此例不依赖风险强度，因为每个动作的 payoff 确定。

若结果只在一个同时有效的校准事件上满足 (4.1)，以上结论在该事件上逐条成立。数据自适应选择 encoder、动作模型、参数版本或 policy 必须已经被该事件的统一域与失败预算覆盖。不能先挑到效果好的 encoder，再把另一个固定 encoder 的概率界无调整地贴上去。

对同一初始输入 law 平均条件值时，可以积分上述点态界。更换初始 law、只控制平均抽象 gap，或改为总体终值 Phi，必须单独处理对应分布和目标，不能把同一个 2E 当成跨目标接口。

## 7. 两个完整的小反例

以下均取 M=d=1、beta=1/2、g=id，满足全部风险单调性条件。错误来自 encoder 或合法动作语义，而不是数值求根。

### 反例 A：同一编码内隐藏的可观察历史

期限 T=1，起点有两种已经观察到的历史 h0、h1，但 encoder 都输出 s。两历史的合法动作均为 {a,b}，费用0。terminal 取确定值：

| 历史 | 动作 a 的 terminal | 动作 b 的 terminal | 真实最优 |
| --- | ---: | ---: | --- |
| h0 | 0 | -1 | a，值0 |
| h1 | -1 | -1/2 | b，值-1/2 |

下一 terminal 编码保留这三个不同 terminal，因而不是 terminal codec 失真；缺失的是当前历史对条件转移的影响。由于确定 payoff 的 Phi 等于本身，同一 s 不可能同时有抽象最优值0和-1/2。

任何只依赖 s 的确定策略若选 a，在 h1 的 regret 为1/2；若选 b，在 h0 的 regret 为1。即使允许一个共同随机化 q=P(a)，Phi 不超过均值，所以两处 regret 分别至少1-q与q/2，不能同时为0。保存正确参数版本、使用同一输出 head 或给编码再加一个哈希，都不能恢复已经丢掉的历史位。

### 反例 B：遗漏预算导致 action mask 不一致

期限 T=1，两历史仅剩余预算不同：hRich 的预算为1/4，hPoor 的预算为0；encoder 丢掉预算并都输出 s。STOP 合法、直接净值为-1/2。RUN 要支付1/4，终值0，因此它的净 payoff 为-1/4；仅在预算至少1/4时合法。

真实最优值分别为 -1/4 和 -1/2。用合法动作并集 {STOP,RUN} 作抽象菜单，会在 hPoor 选择不可执行 RUN；用交集 {STOP} 可保可行，却在 hRich 损失1/4。对双方共同的 STOP，kernel、费用和 terminal 误差都可以为0，仍无法从这些零误差推出最优等价。

因此动作合法性不是 TV 或费用误差的一个可省略字段。若采用保守子菜单，必须另给被删动作的最优优势上界，并将其作为本步额外误差传播。没有该界时，安全回退只说明动作可执行，不说明它接近原最优。

### 随机费用相关性的一条附加核对

为明确第3节联合 law 的必要性，取 continuation V∈{-1/2,0} 和 C∈{0,1/2}，二者边际都公平。第一种联合 law 是 (V,C)=(-1/2,0),(0,1/2)，净值恒-1/2；第二种是 (-1/2,1/2),(0,0)，净值为-1或0。均值费用、continuation 边际和净均值完全相同，但两种 Phi 分别为 -1/2 与 -sqrt(5)/4。只校准两个边际或均值费用会遗漏严格正的风险差 (sqrt(5)-2)/4。

## 8. 真实运行状态中不能省略的量

### 8.1 时间、推进和 reset

有限时域的 t 一般必须进入状态。输入 read cursor、生成 tick、累计实际 elapsed time 和风险尺度 d 是不同变量；除非已经证明作用相同，不能互相替代。若运行时限、动作价格、可用信息或转移规律随时间改变，相同 latent 向量并不是相同控制状态。允许可变推进长度的动作须把该长度及实际效果写入 kernel/时钟合同。

若 reset 的次数有限，剩余次数 n 是状态的一部分；reset 将 n 变成 n-1，n=0 时该动作不合法。若 reset 可以不消耗控制步而循环，本有限时域递推不覆盖这种循环；需另外的无环、最短正时长或总次数条件。机器失败后的重试也不能在未记账、未推进身份的情况下当作同一原动作。

### 8.2 版本和在线参数更新

相同 latent 数值在不同 encoder/checkpoint/decoder/normalization 版本下可以对应不同 law。版本标识能够帮助区分状态，但其存在本身不证明 kernel 因子化。执行中若共享参数可以更新，未来转移还依赖当前参数、优化器状态、训练数据选择、随机数状态及更新规则；缺这些状态时，冻结参数下的等价定理不能沿用。

一种可核的边界是：每个 episode 内参数和调用图冻结，参数更新只能在明确关闭后进入新 epoch；状态与 law 合同绑定该 epoch。连续变化的参数集合、belief 或时间不能仅通过写入一个 ID 就变成有限状态空间。若使用有限 catalog，必须明确每个版本的范围及其统一误差；若量化连续量，量化误差也需要 kernel/terminal/费用桥。

### 8.3 预算、随机费用和未决效果

剩余预算、已支付费用、预留但未结算费用和结果 UNKNOWN 的尝试应按实际语义区分。漏掉它们既可能改变合法动作，也可能改变终值与风险。将未知账单用零值 anchor 参与某个估计，不等于实际已付成本为零；未决费用需要区间或明确不能接受的状态。

新增 encoder、观察、selector、验证或 HIA 调用的费用不因最后 fallback 到旧动作而消失。真实改进比较必须在两边包含所有实际增量费用；共同费用只有作为两边同一实际量且处在相同算子位置时才能抵消。相同区间、相同期望或相同价格名称不能证明这项同一性。费用到 payoff 的换算、支付时点以及随机费用与结果的相关性均属合同。

### 8.4 belief 与学习

在已知受控隐状态转移和观测模型中，历史的条件 belief 连同时间、预算等变量可以是充分状态，但要证明 Bayesian 更新确实闭合，并使 reward/费用/合法动作因子化。未知模型参数还在学习时，belief 一般必须覆盖参数与隐状态的联合后验；仅保存一步预测均值或固定 kernel 的若干矩可能遗漏信息获取价值。

belief 通常是连续分布对象，不自动落在有限 S_t。有限 encoder 是额外压缩，需满足本定理精确因子化或近似条件。也不能从两个编码向量距离小推出 TV 小：不同位置的两个 Dirac law 的 TV 恒为1，不论这两个位置在欧氏距离下多么接近。若采用 Wasserstein 等较弱距离，必须另外证明所用 continuation/payoff 家族的 Lipschitz 性并重新推导稳定性。

已保存的完整一、二阶联合矩可以精确求某个预先声明的仿射 payoff 家族的 Phi；这不等于对任意未来 Bellman continuation 的条件 law 充分。动态策略、预算筛选或非线性 decoder 可能使未来值脱离该家族，届时需扩大状态/函数类或保留新误差。

## 9. state codec 与 HIA 的可拒绝接法

### 9.1 字节层与语义层分别绑定

state codec 的第一层是可逆、版本化的表示：规范地编码所声明状态字段，明确数值精度、合法域、枚举和失败状态，并可检查 decode(encode(s))=s。字段至少要覆盖本次控制合同真正需要的时间、预算/未决费用、reset 余量、模型版本、输入 memory/cursor、快状态、观测历史摘要及 belief。这里的“至少”取决于实际因子化证明，不是宣称机械加齐字段即已充分。

完整身份 hash、签名、来源和账本字段可由 verifier 使用，但不能自动加入 actor 输入；actor 的可观察白名单须单独声明，不能泄露未来 target 或只有验收器才有的信息。序列化可逆、哈希相等或 HIA 机器码对整数函数正确，都没有证明 encoder 的统计充分性。

语义层应分别携带以下可核内容：

- 实际和抽象完整动作合同、可达域及合法菜单同一性。
- 联合事件投影、后继状态/费用相关性和 uniform TV 上界来源。
- terminal/STOP 误差与费用的同事件逐样本误差，或所声明的 L1 变体。
- 共同 beta、d、g、完整净值盒、数值算子误差、时间和 payoff 单位。
- 策略类的拼接前件、抽象选择器的可执行 lift，以及 epsilon_opt 的真实来源与单位。

这些字段未知时，接口应保留 UNKNOWN 或拒绝相应语义接受，不能把未知 tau、费用或 epsilon_opt 设成0。有限算术资格仅检验这些输入前件给定时的计算，不替真实模型补齐前件。

### 9.2 有理上界与动作接受

可以只用 exact rational 做一次有限后退计算：检查 M,d>0、beta>=0、beta²*M²<=d，以及提供的 s>0、s²<=d；使用 K_up=M+beta*M²/(2s)，再按 (5.1) 或 (5.4) 递推。这里 s 是已校验的下界，不冒充 sqrt(d) 的实际机器值。所有乘加需保留向外方向；若接口有整数位数/操作/内存限制，超界就保留前缀并拒绝，不把截断数当完整结果。

若同一起点两个可执行策略的抽象差已有严格下界 Delta_bar_lower，真实值差至少为

\[
\Delta_{real}\ge\Delta_{bar,lower}-E_{new}-E_{old}.
\tag{9.1}
\]

其中每个 E 都必须适用于各自策略完整 law、费用与版本，且两策略比较同一真实目标。公共统一 E 时使用 2E。只有该净下界严格正才给严格改进；重叠区间不能判定负结论，也不能判定严格改进。

若下游 HIA 门的两个有理输入 G、E 都处于同一 pre-H 单位，G 是收益下界、E 是全部额外误差/费用上界，可向下取 floor(SG)、向上取 ceil(SE)。整数差严格正是 G-E>0 的充分条件；舍入可能造成 false negative。必须另外满足原整数 ABI/溢出/符号/费用合同。本文的 (5.1) 已在 g 输出单位，不能直接伪装成 pre-H 输入。

特别地，g=H^{-1} 时，若两个根及连接段共同在 H 的单调域且 0<m_H<=H'<=M_H，则 L_t=1/m_H。严格正 pre-H 差 r 对应 post-H 改善至少 r/M_H；负差的保守运输不能也除以 M_H。仅有 g 非减和上 Lipschitz 界时，g 可以在一段上常值，故正 pre-g 差未必给严格正 post-g 改善。

对 H(u)=a*u+b*logcosh(u)，a>|b| 给全局斜率界 a-|b|<=H'<=a+|b|。这里 a,b 必须按实际源字节和数值系数定义；既有浮点 80 步逆求解仍需自己的数值误差桥，不能把理想 H 的斜率当作该机器实现无误差的证明。

## 10. 当前真实系统仍缺什么

本轮保存 checkpoint/输出字节、来源 pin、确切曲线和冻结组合权重，是模型与有限数据的身份事实；它们没有证明所有未来历史上的 kernel 因子化或 uniform TV。已准备的双分支 32 次前向也不因通过 codec 或来源检查而自动成为有限状态控制学习证明。本文不改变该冻结计划，也不添加新的模型调用。

最小后续应先固定一个真实有限期限控制合同：明确每个动作的实际输入读/生成推进、STOP/reset、费用、预算转移和 actor 信息。对冻结版本逐一给 terminal 数值桥、联合后继/费用误差和域保持；若只拥有有限样本，应附带覆盖适应性、未决样本与版本选择的统一概率事件。最后再计算 E、核可执行策略类和 epsilon_opt，并把严格净优势交给单位一致的整数门。

缺少这些语义证据时，能交付的是条件误差界、反例和拒绝条件；不能宣称当前 embedding 已 Markov、完整 NDU 最优、全局训练收敛，或把一次有限保存数据验算算作这些命题的实际通过。
