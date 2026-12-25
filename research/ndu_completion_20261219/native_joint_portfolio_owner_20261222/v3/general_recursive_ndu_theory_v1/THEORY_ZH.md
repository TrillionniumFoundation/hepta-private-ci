# 一般递归 NDU：有限联合图的最优性与误差界

本文件是理论源：0 新模型、LP、Bellman、区间或数值试验。当前 Native V3 已核读代码是 entropic 特例；以下条件不能由“NDU”这个名称自动推出。
固定实码对象：ca4bf923d0be4ce3679f4a067134b1d0a81513c3 的 joint_entropic.rs、joint_portfolio.rs、modality_portfolio.rs；具体身份见 SOURCE_BINDINGS.json。

## 1. 对象、政策范围与递归目标的一致性

设 S 为完整可达有限状态集，T 为终端集，rank 严格沿每条可能转移下降；终端标量价值为 g_t。
无后继的常数动作可统一接入续值为 0 的已声明终端，并令该动作聚合器忽略此续值；等价无后继表示中，空和及误差包络里的后继空集最大值约定为 0。
这个空集约定仅用于 continuation 误差贡献，动作价值本身仍由常数聚合器定义。
每个非终端 s 有完整非空合法菜单 A(s)。每个动作 a 有固定条件联合律 P_{s,a}，须保留 reward 与 next_state 的相关性。
令局部聚合器为 \(\Phi_{s,a}^{P_{s,a}}(v)\)，v 是所有后继状态的 continuation 标量，reward、消费和其他局部输入含在该已声明对象中。
对政策 \(\pi\)，定义 \(V^\pi_t=g_t\)，\(V^\pi_s=\Phi_{s,\pi(s)}(V^\pi_{\operatorname{succ}(s)})\)。
这必须是原根目标的真实递归表示；不能用任意嵌套风险函数冒充本来非递归的终值 NDU、全局均值方差或另一目标。
状态必须包含使条件律、合法动作、历史依赖效用和资源约束充分的全部信息；encoder latent 或 digest 相同不证明条件 Markov 充分性。
预算、refinement 次数、paid-stop、剩余结构工作和外部完成条件须明确计入状态/合法菜单或相应可行性契约。
关键假设是政策可按节点拼接：每节点独立选合法动作所得的全部确定性政策均在声明的可行政策类内。
只允许共享参数网络、跨节点总期望资源约束或共同不可分约束时，此假设须另证，不能自动扩大政策类。
若允许动作间随机化，菜单须覆盖该控制，或另证 \(\Phi_{\mathrm{mix}\,\alpha}(v)\le\max_a\Phi_a(v)\)。
一般单调/Lipschitz 聚合器未必满足混合支配条件。连续 portfolio 权重也不等同于已完整枚举的有限菜单。

## 2. 有限后向归纳定理

假设所有局部值有限且在声明的有效域内，聚合器对 continuation 逐分量单调：
\[
v\le w\Longrightarrow\Phi_{s,a}(v)\le\Phi_{s,a}(w).
\]
在第 1 节的完整菜单、固定条件联合律、有限 DAG 和可拼接确定性政策类下，
\[
V^*_t=g_t,\qquad V^*_s=\max_{a\in A(s)}\Phi_{s,a}(V^*_{\operatorname{succ}(s)})
\]
给出每个状态同时达到的最优值；任取每节点一个真实 argmax，拼成的政策达到全部这些值。
证明：终端成立。后继若满足 \(V^\pi\le V^*\)，单调性给出
\(V^\pi_s\le\Phi_{s,\pi(s)}(V^*)\le V^*_s\)。拼接各节点 argmax 后，后向代入得等号。
证明只有有限次归纳，不需要折扣、极限迭代或收缩。
有限 DAG 即使在非单调时也使“逐节点递归方程”可唯一计算；其解却未必等于根最优政策值。
反例：根只有一个动作，\(\Phi(v)=-v\)；子节点可选 0 或 1。局部 max 取 1 后根值 -1；根最优反而选子值 0，根值 0。
因此“有后向递归”与“该递归解决原根优化”是两项证据。

## 3. 局部影响系数与有效域

对已证覆盖真值、近似值和所需比较线段的域 D_s，假设有非负影响系数：
\[
|\Phi_{s,a}(v)-\Phi_{s,a}(w)|\le\sum_{j\in\operatorname{succ}(s,a)}\ell_{s,a,j}|v_j-w_j|.
\]
同一 next_state 在多个联合原子出现时，影响须按状态聚合；不能漏掉相关原子。
也可使用较弱的 \(L_{s,a}\|v-w\|_\infty\) 界及统一上界 \(L\ge0\)，不要求 L<1。
域允许相关平移时，单调性与现金平移等变性 \(\Phi(v+c{\bf1})=\Phi(v)+c\) 通过
\(w-d{\bf1}\le v\le w+d{\bf1}\) 直接推出 L=1。
凸域可微时，全域导数包含 \(0\le\partial_j\Phi\le\ell_j\) 是充分依据；若干训练点的 Jacobian 不是全域证明。
正值域、分母远离 0、效用变换可逆等条件必须随值包络核验，不能默认成立。

## 4. 有限残差、模型/联合律误差与数值误差

令 \(\widehat\Phi\) 为实际近似对象，u 是完整同一张 continuation 表；须有全合法动作的一致界
\[
|\Phi_{s,a}(v)-\widehat\Phi_{s,a}(v)|\le\tau_{s,a}\le\tau_s,\qquad
|u_s-\max_a\widehat\Phi_{s,a}(u)|\le\varepsilon_s.
\]
\(\tau\) 可由已证联合律 modulus、模型误差、reward 近似、状态商近似和算术误差之和构成；未知项不能填 0。
有未检查动作时，\(\varepsilon\) 不能叫完整 Bellman 残差；FrozenContinuation 的存在/digest 也不提供数值界。
对非负局部误差 b 和终端误差 \(e_t=|u_t-g_t|\)，定义有限包络：
\[
B_t(b,e)=e_t,\qquad B_s(b,e)=b_s+\max_{a\in A(s)}\sum_j\ell_{s,a,j}B_j(b,e).
\]
则 \(|V^*_s-u_s|\le B_s(\varepsilon+\tau,e)\)。
证明：max 差不超过逐动作差的最大值；应用 \(\ell\) 界，得同一递归不等式，再按 rank 归纳。
若仅有 sup Lipschitz 常数，可改用较粗的 \(B_s=b_s+\max_a L_{s,a}\max_{j\in succ(s,a)}B_j\)。
若 s 到终端至多 D 步、统一误差 b、统一 L、终端误差至多 e，安全界为
\[
B_s\le\max_{0\le h\le D}\{L^h e+bG_h(L)\},\quad
G_h(L)=\sum_{k=0}^{h-1}L^k,\quad G_0(L)=0.
\]
有限和约定零次幂为 1；L=0、h=0 按原递归解释。
终端精确 e=0 时，\(B_s\le bG_D(L)\)；L=1 时为 \(e+Db\)。
L≠1 时 \(G_D(L)=(L^D-1)/(L-1)\)，边界仍以有限和为定义。
所有路径同长 D，或 L≥1 使两项随 h 不减时，才可直接写 \(L^D e+bG_D(L)\)。
0<L<1 且含短 STOP 路径时，将其终端误差乘最大深度的 \(L^D\) 会低估误差。
有限 D 不要求收缩；L=1 的误差随深度线性累计，不能写成无折扣无限期收缩。

## 5. 近似选策的全局损失

设实际固定合法政策 \(\pi\) 对同一 \(\widehat\Phi,u\) 满足
\[
0\le\max_a\widehat\Phi_{s,a}(u)-\widehat\Phi_{s,\pi(s)}(u)\le\zeta_s.
\]
比较阈值、候选截断和 selector 未达最大值的误差须进入 \(\zeta\)，不能只标记 greedy。
直接三角不等式给出 \(|u_s-\Phi_{s,\pi(s)}(u)|\le\varepsilon_s+\zeta_s+\tau_{s,\pi(s)}\)，故
\[
|V^\pi_s-u_s|\le B^\pi_s(\varepsilon+\zeta+\tau_\pi,e)
\le B_s(\varepsilon+\zeta+\tau,e).
\]
在最优性定理的政策类内，
\[
0\le V^*_s-V^\pi_s
\le B_s(\varepsilon+\tau,e)+B_s(\varepsilon+\tau+\zeta,e).
\]
终端精确且各项统一时为 \((2\varepsilon+2\tau+\zeta)G_D(L)\)；L=1 时只需 D 倍。
上述直接残差证明无需先把每状态 value error 再累计成额外 D 倍；这个上界也不是性能改进的下界。
必须实际产生并执行该政策；共享参数未实现这些节点动作时须另给实现误差，不能把参考表的误差界贴到模型上。

## 6. 联合律误差不由 continuation Lipschitz 自动控制

本文固定 \(\operatorname{TV}(P,Q)=\sup_A|P(A)-Q(A)|\)；共同离散原子上等于 \(\tfrac12\sum_j|p_j-q_j|\)。
必须另给有效 payoff 域上的 modulus：
\[
|\Phi^P_{s,a}(v)-\Phi^Q_{s,a}(v)|
\le\omega_{s,a}(\operatorname{TV}(P,Q);D_s).
\]
共同 reward/next_state 原子、支持变化处理和一致域是条件；两个边际的误差不能替代联合律误差。
一般 continuation 单调/Lipschitz 不推出概率律连续性。
反例 \(\Phi^P(v)=\tfrac12 E_P[r+v]+\tfrac12\operatorname{ess\,sup}_P(r+v)\) 单调、平移等变且 L=1。
取 \(P_\delta=(1-\delta)\delta_0+\delta\delta_1\)、Q=δ_0、v=0，则 TV=δ，而价值差为 \((1+\delta)/2\)，不趋于 0。
若另限完全相同正支持，ess-sup 项不随权重变；上述反例不能否定这类受限 modulus。
entropic 在共同有界 payoff span S、固定 η>0 时可取
\[
\omega(\delta;S)=\eta^{-1}\log\{1+\delta(e^{\eta S}-1)\}.
\]
证明：指数项位于 [m,M]，两矩差≤δ(M−m)，较小矩≥m，故矩比≤1+δ(M/m−1)。
此界不可未经证明迁移到一般 NDU。统计律误差界须明确覆盖全图的共同置信事件；训练均值门不是总体确定性结论。

## 7. 共享参数、随机化和资源可行性的三个边界

共享参数反例：根以各 1/2 概率到 x、y，采用期望聚合；共同 θ∈{0,1} 使 \(V_\theta(x)=\theta,V_\theta(y)=1-\theta\)。
逐节点包络在 x、y 均取 1，根值 1；任何可实现共同 θ 的根值只有 1/2。
所有聚合器仍单调且 L=1；差距来自不可拼接，不能靠更精确后向求解消除。
随机化反例仍用上一节的平均/ess-sup 聚合器：A 以 99/100 得 0、1/100 得 1，故值 101/200；B 恒得 3/5，故值 3/5。
各半混合的均值 61/200、ess-sup 为 1，值 261/400>3/5；纯动作菜单漏掉允许的更优随机化。
固定同 η 的 entropic 指数矩在混合下为凸组合，故其 CE 混合值≤两纯动作最大值；一般 NDU 必须独立验证。
跨分支总期望资源约束也会耦合节点选择。路径硬预算加入状态后可随路径核验；期望预算不能直接按同一规则处理。
若引入各分支预算分配作为控制，还须证明条件期望守恒、全局可行性和完备性；连续预算离散化另记误差。

## 8. 递归聚合器何时等于一个终端 CE

递归 NDU 的后向最优性定理不要求它等于静态终端 CE；若声称二者相同，必须额外给出表示定理。
设固定严格递增可逆效用 u，条件 CE 为 \(C_t^u(X)=u^{-1}(E[u(X)\mid{\cal F}_t])\)，期望和逆像都在有效域。
没有中间新增 reward 时，同一 u 满足 \(C_t^u(C_{t+1}^u(X))=C_t^u(X)\)：对两边作用 u，条件期望塔式法则立即给出等号。
不同节点的效用若只差正仿射变换，CE 也相同；任意改变参数或效用不能借用此证明。

有累计 reward 时，“同一个 u”本身仍不够。一个可核的充分条件是对允许的平移 r 存在
\[
u(r+x)=a(r)u(x)+b(r),\qquad a(r)>0.
\]
要求 r 对下一步充分历史可测，future payoff 的条件律确由所声明 next_state 表示，并且相应效用矩可积。
于是对下一步条件信息，
\(u(r+C^u(Z))=a(r)E[u(Z)\mid{\cal F}_{t+1}]+b(r)=E[u(r+Z)\mid{\cal F}_{t+1}]\)。
再取当前条件期望、作用 \(u^{-1}\)，可把一个嵌套层展开；有限归纳得到累计回报的终端 CE。
线性期望与固定 η 的负指数效用 \(u(x)=-e^{-\eta x}\) 满足此充分条件；不在这里声称所有一般 NDU 都有此形式。
reward 若与后续隐藏信息相关、却未被 next_state 充分表示，上式使用的条件律不成立；只保存两个边际也不能修复。

明确反例：u(x)=log x，根先得确定 reward 1，未来 Z 等概率为 1 或 4。
子节点 CE 为 2，逐期“reward 加 continuation”递归值为 3；终端总回报 CE 却为 \(\sqrt{10}>3\)。
全值都正、图有限、每个 CE 单调；失败只来自不能把中间加法与该 CE 互换。
因此前文关于一般 \(\Phi\) 的 \(\ell,L,\tau,\varepsilon,\zeta,G_D\) 误差界首先约束所声明的递归目标。
若原业务目标是另一终端 CE，还要一个独立的表示误差 \(\chi_s\) 或严格等价证明；不能把递归残差误差当成这项目标差异。
若对全部可行政策有 \(|J_s(\pi)-V^\pi_s|\le\chi_s\)，递归最优政策的 J-regret 再增加至多 \(2\chi_s\)：
\(\sup_\pi J_s(\pi)-J_s(\hat\pi)\le 2\chi_s+[V^*_s-V_s^{\hat\pi}]\)。
没有统一政策范围的 \(\chi\)，某一条已执行路径上的吻合不足以建立优化目标等价。

## 9. Native V3 事实与下一接口义务

已核读 E 的 FrozenJointEntropicTargetV1::new 保存 finite f64 continuation；continuation_value 只读查值。
evaluate_joint_entropic 与 evaluate_joint_entropic_controlled_v1 计算固定 target 的 entropic 联合律值；没有证明该 target 是 V*。
已核读 H 的 JointPortfolioHost::decide 及 O 的 Session::choose 管理合法动作、版本、refinement 和 paid-stop；这些不提供一般 Φ、状态充分性或共享参数实现依据。
O::choose 采用 candidate.value > best.value + 1e-12 的比较；阈值连同算术误差计入局部 ζ，不能当成精确 argmax。
固定同 η、实际联合 Markov 律和相应条件递归下，指数塔式条件期望使 entropic 嵌套值等于总回报的 CE。
节点各自改变 η 定义的是另一嵌套目标，不能自动声称等于同一个静态总回报 CE；代码没有的 γ 不应引入事实描述。

可执行验证接口至少要绑定以下对象，任何未知字段明确 unavailable：
criterion 的真实递归表示；状态充分性与历史信息；完整动作/随机化/可行政策类；条件联合律和支持；rank/terminal/预算及 paid-stop 完成；
聚合器定义与不变有效域；单调性；全域 \(\ell\) 或 L；联合律 modulus；模型、状态商、算术误差；完整残差 ε；实际 selector ζ；
政策实现/共享 θ 拟合证据；真实 backend 与资源收据。INTERFACE_CONTRACT.json 只规定这些义务，不伪装已有实现。
HIA 可作为这些图、联合律、资源和值表及证明义务的类型/接口载体；编译器与运行时可以核 rank、完整菜单身份、预算/终端结构。
语言和 digest 本身不能证明单调性、encoder 信息充分性、backend 来源或共享参数可实现性；这里不声称当前 HIA 已实现一般递归 NDU 验证接口。
