# 连续 NDU 的预算边界：显式连续性界与准确的比较类

状态：独立数学补充；没有运行新实验、生成样本或修改任何已冻结物理/训练源码。所处理的是 continuum_monotone_artifacts 中另行声明的时间缩放连续 profile，不是原 400 状态、固定 16 ticks、h=1 加权三次核的连续极限证明。

## 1. 结论与边界合同

在以下统一假设下，可以直接补出 B↓0 的连续性界，并证明闭域连续函数类中的比较原理。若要使用原文 Barles–Souganidis 步骤所需的上、下半连续比较，必须把 B=Bmax 的测试合同写清楚：仅“subsolution 在内点、supersolution 在闭域”这一宽泛表述允许 subsolution 在上边界人为上跳，不能给出任意闭域 USC/LSC 函数的比较。

本文给出两个明确结果：

1. 传统 state-constraint 表述下，连续闭域 sub/sup 函数满足比较；证明用只依赖预算的严格屏障，把最大点推回内点。
2. 若在严格向内的 Bmax 采用**闭域相对测试的同一障碍方程，sub 与 super 两项都要求成立**，则有有界 USC/LSC 比较。这个合同不指定新的 Bmax 收益；它指定所有动作都能从上边界立即向内执行时的方程测试方式。原离散备份若要用此结论，必须在该边界证明同一相对测试一致性，不能只写“state constraint”而跳过这一项。

两项结果都没有给神经参数优化、一般隐藏目标 posterior 或真实 Hepta 连续尺度补造结论。

## 2. 假设、过程与算子

取有限 T、紧周期空间 x∈𝕋^d、紧且与状态无关的动作集合 A。B∈[0,Bmax]，Bmax>0。一个 Brownian 驱动；σ 是 d 维列向量。所有 b、σ、c、r、k、α、ℓ 对 (t,x,B,a) 连续，对 (x,B) 统一 Lipschitz，且统一有界。设

\[
0<c_{\min}\le c\le c_{\max},\qquad r,k,\alpha\ge0,\qquad
|b|\le b_*,\ |\sigma|\le\sigma_*,\ |\ell|\le L,\ \alpha\le A_*.
\]

g 在闭域有界一致连续，|g|≤G；终端收益正是 g(T,x,B)，B=0 必须立即停止并获得 g(t,x,0)。因此角点收益一致。g 已包含一次性的停止/decoder 费用。另有运行费用时使用 ℓ，不能把同一费用重复计入两处。

这里 B=0 仍允许 Emit 是数学合同。若实际 decoder/Emit 需要硬资源，应先单独保留该停止资源，让 B 表示可用于继续推进的余额；g 中的效用费用仍按合同扣除。这不表示物理系统在全部资源余额为零时可以免费解码。

第 7 节使用离散障碍 g_h 时，G 同时取为 g 和该节全部保留的 g_h 的共同绝对上界：sup_h‖g_h‖∞≤G 且 ‖g‖∞≤G。障碍一致误差 eg(h)→0 允许在足够小 h 的族上选择这样的统一 G；若还保留其他较粗网格，则必须另行确认共同界。后文 M、K 的离散稳定估计均使用这一共同 G。

控制是合法可见过滤下的渐进可测过程。先固定该控制，状态满足

\[
dX_s=b(s,X_s,B_s,a_s)ds+\sigma(s,X_s,B_s,a_s)dW_s,\qquad
dB_s=-c(s,X_s,B_s,a_s)ds.
\]

停止时间不晚于 T 及首次 B=0。隐藏目标若未被观察，必须事先积分进一个合法状态/信念下的 g，不能让 a 或 g 的可用信息依赖未来揭示的真实标签。

对停止时间 τ，递归值定义为标量 BSDE

\[
Y_s=g(\tau,X_\tau,B_\tau)+
\int_s^\tau[-rY_v-kY_v^3-\alpha\tanh^2 Z_v-\ell]\,dv
-\int_s^\tau Z_v\,dW_v.
\tag{1}
\]

各系数在当时状态/动作评价。令 V 为这些值的上确界。本文的边界估计对每一个固定控制/停止策略分别成立，所以也对上确界成立；不需要假定某个最优神经控制器存在。

取

\[
M=G+T(A_*+L),\qquad
F_*=r_*M+k_*M^3+A_*+L.
\tag{2}
\]

可先将 y 截断到 [-M,M]，得到全局 Lipschitz 的 BSDE 生成元；对 y 的单调性、确定性上下解与标量 BSDE 比较给出 |Y|≤M，故截断在解上不生效。对 z 有全局界 |∂_z(\alpha\tanh²z)|≤2A_*；因此这里没有把三次函数误当作全实线上的全局 Lipschitz 函数。取有界停止时间的方程等价于在 T 前用 1_{s≤τ} 截断生成元。

为写正向抛物形式，令 s=T−t、w(s,x,B)=V(T−s,x,B)，z=(x,B)。设

\[
\begin{aligned}
F(s,z,y,p,X)=\inf_{a\in A}\{&
-b\cdot p_x-\tfrac12\sigma^\top X_{xx}\sigma+c\,p_B\\
&+ry+ky^3+\alpha\tanh^2(\sigma^\top p_x)+\ell\}.
\end{aligned}
\tag{3}
\]

系数中的时间为 T−s。方程为

\[
\min\{w-\bar g,\ w_s+F(s,z,w,Dw,D^2w)\}=0.
\tag{4}
\]

F 对 y 单调不减、对 X 退化椭圆；预算方向没有扩散。特别注意 (3) 是 inf，不是把原最大化控制的问题误写成另一个 sup。

## 3. 零预算与终端边界的显式估计

### 命题 1：连续过程的零预算界

置 δ=min(T−t,B/cmin)。每条合法路径都有 τ−t≤δ，且 0≤Bτ≤B。若 ω_g 是 g 关于时间、周期距离与预算距离之和的连续模，则对任意 ε>0，

\[
|V(t,x,B)-g(t,x,0)|
\le
\omega_g(B+\delta+\varepsilon)
+2G\,\frac{2b_*^2\delta^2+2\sigma_*^2\delta}{\varepsilon^2}
+F_*\delta.
\tag{5}
\]

**证明。** 对 (1) 取条件期望，鞅积分均值为零，而积分生成元绝对值不超过 F*δ。对扩散在周期空间的一条提升路径，用 Cauchy–Schwarz 与 Itô 等距，

\[
E\,d_{\mathbb T^d}(X_\tau,x)^2
\le2b_*^2\delta^2+2\sigma_*^2\delta.
\]

在位移≤ε和>ε两事件分别使用连续模与 2G，再用 Markov 不等式。所得界对所有合法控制/停止策略统一成立，故取上确界仍成立。令 ε=δ^{1/4}（δ=0 直接按停止合同处理）即证明 B↓0 的一致连续性。这里 cmin>0 是关键：没有它，微小预算未必限制持续时间。

若 g 是 Lg-Lipschitz，可更直接写成

\[
|V(t,x,B)-g(t,x,0)|
\le L_g[B+(1+b_*)\delta+\sigma_*\sqrt\delta]+F_*\delta.
\tag{6}
\]

这不要求 σ 非退化，也不要求最优策略连续。

### 命题 2：终端时间界

置 δ=T−t。相同计算、|Bτ−B|≤cmaxδ 给出 Lipschitz 情况下

\[
|V(t,x,B)-g(T,x,B)|
\le L_g[(1+c_{\max}+b_*)\delta+\sigma_*\sqrt\delta]+F_*\delta.
\tag{7}
\]

BUC 情况用与 (5) 相同的连续模分割。由于终端与 B=0 使用同一个 g，两个界在角点没有相互冲突的数据。若另外给了不一致的终端 payoff，则不能引用这一结论。

## 4. 内点结构估计与连续闭域比较

在 |y|≤M0 的任意有界范围，(3) 满足标准 doubling-variable 结构估计。令两空间点距离为 d，p=n(z−z′)，矩阵 X,Y 满足抛物最大值引理的矩阵不等式，则

\[
F(s,z',y,p,Y)-F(s,z,y,p,X)
\le C_{M_0}(nd^2+d).
\tag{8}
\]

具体地，漂移和费用率项贡献 O(nd²)；扩散项由统一 Lipschitz σ 给出 O(nd²)；r、k 的空间变化贡献 O((|y|+|y|³)d)。风险项满足

\[
|\alpha(z)\tanh^2(\sigma(z)^\top p_x)
-\alpha(z')\tanh^2(\sigma(z')^\top p_x)|
\le L_\alpha d+2A_*L_\sigma d|p_x|.
\]

因此它同样受 (8) 控制，不需要 tanh² 全局凸。紧动作集及统一常数让 inf 保持该估计。

### 命题 3：连续闭域比较

设 u、v 在 [0,T]×𝕋^d×[0,Bmax] 连续有界；u 是内点 subsolution，v 是内点 supersolution，且 v≥g。在 s=0 和 B=0，u≤v。则 u≤v 在整个闭域成立。上边界不需要指定新的 Dirichlet 数据；传统 state-constraint supersolution 条件当然可以同时保留。

**证明。** 固定 ε>0，在 B<Bmax 令

\[
u^\varepsilon=u-\frac{\varepsilon}{B_{\max}-B}.
\]

若 uε>g，则 u>g，subsolution 必须使用 continuation 不等式。预算没有扩散，且 c≥cmin、r,k≥0，因此对任意相应测试 jet，

\[
u^\varepsilon_s+F(s,z,u^\varepsilon,Du^\varepsilon,D^2u^\varepsilon)
\le-\frac{c_{\min}\varepsilon}{(B_{\max}-B)^2}
\le-\frac{c_{\min}\varepsilon}{B_{\max}^2}.
\tag{9}
\]

这一步的符号来自 u=uε+ε/(Bmax−B)：原 u 的预算导数增加正数 ε/(Bmax−B)²，使 F 至少增加 cmin 倍该数；y 的增加也不会降低 F。预算屏障的二阶导数不产生扩散项。

若 uε−v 有正值，Bmax 附近它趋于−∞；s=0、B=0 上则严格为负。为避开比较时间区间的右端，在任意待比较的 s0<S≤T 上再减 ζ/(S−s)，取足够小 ζ>0。对该严格 subsolution 与 v 作抛物 doubling variables，正最大点的 uε 值严格超过 g，所有接触点都在可使用 continuation 方程的位置。抛物最大值引理与 (8) 给出

\[
0< c_{\min}\varepsilon/B_{\max}^2
\le C_{M_0}(n d_n^2+d_n)\longrightarrow0,
\]

矛盾。这里使用的是标准性质 n d_n²→0；不是只用 d_n→0。依次让 ζ、ε趋零得到内点比较，闭域连续性给出 Bmax 及最后时间截面的比较。

实际上，该屏障论证也给出没有上边界点值结论的内点 USC/LSC 比较。它不能把任意半连续的边界延拓自动变成连续延拓。

## 5. 为什么宽泛 USC/LSC state constraint 不够

取一个动作，b=σ=r=k=α=ℓ=0、c=1、g=0。原时间的方程是

\[
\min\{u,-u_t+u_B\}=0.
\]

定义 v≡0，并令 u(t,B)=0 当 B<Bmax，u(t,Bmax)=T−t。u 是闭域有界 USC，满足终端和 B=0 数据，且是内点 subsolution。v 是闭域相对测试意义的 supersolution；在 Bmax 的下测试函数有预算导数≥0，所以 continuation 不等式成立。然而 t<T 时 u(t,Bmax)>v(t,Bmax)。

这个例子在严格正费用率、零预算强制停止、所有动作向内时仍成立。它不是实际价值函数，而是说明未约束的 USC 上边界点值可凭空增大。因此：

- 不能把命题 3 的连续函数类删成任意闭域 USC/LSC；
- 不能只引用 Soner 的连续 constrained solution 结论，就宣称所有半松弛极限已经比较；
- 可以选择并证明下一节的强闭域测试合同，或另证半松弛极限在 Bmax 的适当连续迹。两条路线都需要写出具体条件。

## 6. 可用于半松弛极限的明确加强

### 命题 4：强闭域上边界合同下的半连续比较

在正向时间 0≤s<S 上，令 u 有界 USC、v 有界 LSC，分别为 (4) 的 sub/sup，v≥g。在 B=0 与 s=0 满足相同的有序数据。对 B=Bmax，要求 (4) 的 sub/sup 不等式都对**闭域相对接触**成立；即测试函数可以在包含边界的状态集上接触，预算导数使用其光滑邻域延拓。则 u≤v 对全部 B∈[0,Bmax]、s<S 成立。

**证明。** 减去 ζ/(S−s) 将 u 严格化。正的 doubled 最大点不落在数据边界 B=0 或 s=0；它可以落在 Bmax。CIL 抛物最大值引理允许空间集合为局部紧集，产生的是相对于该集合的 jets，恰与这里的边界合同匹配。对两个 jets 都能使用同一 (3)；预算扩散为零，(8) 包括预算漂移项，故严格不等式与 n d_n²→0 矛盾。最后令 ζ↓0。所需局部时间 jet 上界在 continuation 区由有界 jet 集上的连续 F 给出。对 sub 函数，可在正接触值以下、仍高于邻近 g 的常数处作局部下截断：截断区时间上 jet 为零，未截断区使用 continuation 不等式；正间隙保证不改变用于比较的接触 jets。super 的 continuation 不等式本身始终成立。障碍通过正间隙 u>v≥g 排除。

该命题比较到任意正向时间 S 的左侧。若要把数值/价值报告同时包括原时间 t=0 的孤立端点，还须规定其为右侧时间迹，或建立相应单侧时间方程；不能另行赋一个任意 USC 时间端点值。连续价值函数及通常保留非终端时间步的方案使用连续时间迹即可。

此强合同为何适合本模型：在 Bmax，全部控制的预算速度是−c≤−cmin，且没有预算噪声；短时合法转移均向域内。从连续价值的 DPP 作相对测试时，sub 与 super 的 continuation 论证不需要一个域外动作。光滑情况下也能直接核对：上测试函数在上边界可多出非正预算导数，F 随该导数增加而不减，所以 sub 不等式保留；下测试则相反。这里没有宣称任意退化状态约束问题都与该强合同等价。

因此，若选定强闭域合同，并对实际单调备份证明相对边界一致性，命题 4 可以替代原草案中笼统的比较假设。若仍使用只要求内点 sub 的宽泛合同，本文只闭合命题 3 的连续类，半松弛极限的上边界迹仍是明确剩余项。

## 7. 离散零预算边界也需要匹配，而不只是连续值有极限

下面给出一个足够的离散合同，便于后续实现逐项核验。它不声称现有所有插值后端都已满足。

使用原文单调步长、时间步 h，以及正的保常数插值。预算网格上的每个继续备份，令其诱导的非负插值权重具有：

- 后继预算节点全在 [0,B]；
- 条件平均后继预算为 B−hc，c≥cmin；
- 物理 x 增量的条件均值为 hb，条件方差不超过 hσ*²+CΔx²；
- 只有 B≥hc 的动作可以继续，B=0 强制停止；终端/停止障碍误差≤eg(h)→0。

线性重心插值在相应规则网格上可满足这些条件，但必须对预算轴另外核对。插值链有时会留在同一预算节点，故不能说每条插值路径都有 τ≤B/cmin；正确的是由有限时域可选停止/望远镜求和得到

\[
E\tau_h\le B/c_{\min}.
\tag{10}
\]

这个插值链只是数值分析工具，不是允许实际执行器延长硬预算路径。

在原稳定界 |Vh|≤M 下，隐式根 y=Vh+hℓ 满足 |y|≤M+hL。故每步 continuation 值与其后继线性条件均值相差至多 hK，其中可统一取

\[
K=r_*(M+TL)+k_*(M+TL)^3+A_*+L.
\]

沿任一选定策略望远镜求和后，累积偏差≤K Eτh；动作上确界可通过紧集连续最大值或 ε 最优策略传递该界。若 g 为 Lg-Lipschitz，置 δ=B/cmin，则

\[
|V_h(t,x,B)-g(t,x,0)|
\le e_g(h)+L_g\!\left[B+(1+b_*)\delta+
\sqrt{(\sigma_*^2+C\Delta x^2/h)\delta}\right]+K\delta.
\tag{11}
\]

BUC 情况对随机时间与位移再用连续模和 Markov 分割：对 ε>0，可用
ωg(B+2ε)+2G[δ/ε+C′δ/ε²]+Kδ+eg；只要 Δx²/h 一致有界，C′可统一选择。于是 h→0、B→0 给出同一零预算数据。Δx²/h→0 已比这个边界估计所需条件更强。

预算插值的一致性还需要其对光滑函数的误差=o(h)，例如正规线性插值满足 ΔB²/h→0。Bmax 附近 h 足够小时全部固定 A 动作可执行；若后继点/插值始终在域内，对闭域相对光滑测试函数应用同一 Taylor 展开，就可核验命题 4 所需的强边界一致性。任何状态依赖动作删减、负插值权重、预算透支后再裁剪、额外停止手续费，都需要重新检查；不能从内部一致性自动推出这些边界合同。

## 8. 已闭合与仍需实现的部分

本补充闭合了 cmin>0 情况下连续值在零预算/终端的显式连续性界、连续闭域比较，以及明确加强的上边界相对测试合同下的 USC/LSC 比较。它还给出可验证的离散零预算充分条件和一个反例，说明为什么不能把边界函数类省略。

后续要真正使用连续收敛结论，仍须逐项绑定：实际时间缩放系数；匹配 p 的创新；固定 A 或合法动作集的一致逼近；正插值与预算条件；强上边界/时间迹合同；每步数值误差 o(h)；可见目标条件律。当前 400 状态、重置、first-passage 与固定 tick 转移没有因本证明自动满足这些条件。有限物理研究继续按原 profile 执行。

## 9. 主要原始文献与归属

1. Crandall, Ishii and Lions (1992), *User’s Guide to Viscosity Solutions of Second Order Partial Differential Equations*, Bulletin AMS 27, 1–67，DOI [10.1090/S0273-0979-1992-00266-5](https://doi.org/10.1090/S0273-0979-1992-00266-5)，[原文](https://www.math.stonybrook.edu/~blaine/UsersGuide.pdf)。本文使用其抛物最大值引理 Theorem 8.3 和比较结构；该文 §7.C 的连续 state-constraint 比较不能不经说明扩成任意半连续边界延拓。
2. Soner (1986), *Optimal Control with State-Space Constraint I*, SIAM J. Control Optim. 24, 552–561，DOI [10.1137/0324032](https://doi.org/10.1137/0324032)，[作者原文](https://soner.princeton.edu/sites/g/files/toruqf4216/files/soner/files/2-soner-siam-86-i.pdf)。其定义和主要结果明确采用 BUC 类；该文的确定性一阶结论不是本扩散/三次生成元的直接替代证明。
3. El Karoui, Peng and Quenez (1997), *Backward Stochastic Differential Equations in Finance*, Mathematical Finance 7, 1–71，DOI [10.1111/1467-9965.00022](https://doi.org/10.1111/1467-9965.00022)，[原文副本](https://idengyf.github.io/teaching/KPQ.pdf)。使用其标量 Lipschitz BSDE 存在、比较和线性化工具；三次项的截断与本预算边界估计在本文明确推导。
4. Barles and Souganidis (1991)，DOI [10.3233/ASY-1991-4305](https://doi.org/10.3233/ASY-1991-4305)，[原文](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)。单调、稳定、一致加上正确边界比较的收敛框架属于该文；本文没有将该通用原理声明为新发现。

没有做新的数值检验；上述均为声明假设下的实数数学结果，不是完整 IEEE 浮点误差证书。

