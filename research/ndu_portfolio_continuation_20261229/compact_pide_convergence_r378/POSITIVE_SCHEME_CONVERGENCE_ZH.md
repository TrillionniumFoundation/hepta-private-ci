# 正插值单调 NDU 跳扩散离散算子：存在、收敛和误差合同

状态：SOURCE_ONLY；没有运行本文的新离散族、风险求值、根求解或模型。本文接续 COMPACT_PIDE_COMPARISON_ZH.md 的 C1–C6；所有系数、状态、目标和 STOP 约定沿用该文。这里证明 stationary 周期紧致模型的完整值收敛，不把既有固定 tick 的 R377 实验改称 h→0 实验。

## S1. 精确空间网格及插值

令 h↓0，环面网格 Ω_h 有限且覆盖半径 ε_x(h)→0。I_h 将同一模式上的网格值延拓到环面，要求：

1. I_h W(x)=Σ_n ω_{h,n}(x)W(x_{h,n})，ω≥0、Σω=1，网格点上重现原值。
2. 只有距 x 不超过 L_I ε_x 的节点可有非零权重。
3. 在足够小的局部环面坐标中重现仿射函数；由此对 C² 函数 φ 有统一 |I_hφ−φ|≤C_φ ε_x²。
4. 权重给连续插值，例如周期一致的单纯形重心插值；范数不扩张和保常数逐式成立。
5. ε_x²/h→0。

仅有正权和局部性不自动给第3项。若实际插值只有 O(ε_x) 误差，须改用 ε_x/h→0 或真实误差/h→0 的合同。不能把跨周期接缝的普通坐标误当同一仿射图。

每个模式取有限非空 A_{i,h}⊂A_i，且 fill distance η_A(h)→0。全动作 A_i 固定紧致；有限网格上的动作最大值可精确枚举，不假设关于 allocation 的凹性。强制 STOP 模式不设置空集 max。

## S2. 真正的 h 族与阶段次序

固定有限 noise stencil (ν_l,ξ_l)，ν_l>0、Σν=1、Σνξ=0、Σνξξᵀ=I。取足够小 h 使 hΛ_max≤1/2。对网格状态 (i,x) 和动作 a：

\[
\begin{aligned}
 p_l^h&=(1-h\Lambda_i(x,a))\nu_l,&
 x_l'&=x+h b_i(x,a)+\sqrt h\,\sigma_i(x,a)\xi_l\pmod{\mathbb T^d},\\
 p_k^h&=h\lambda_{ik}(x,a),&
 (j_k,x_k')&=(j(i,k),R_{ik}(x,a)).
 \tag{S1}
\end{aligned}
\]

regular 分支保持 prefix／预算标签；jump 分支执行预先声明的整数 charge 和完整 reset。零 jump 概率删除支撑项而不是除以零。共同有限 noise 分支的正权下界不是整个 law 的正权下界；hλ 可以趋0。

令 γ_h=e^{−κh}、H_h(u)=(1+ρh)u+hλ_H logcosh u。形成完整同情景 payoffs：

\[
 Y_l=\gamma_h I_hW_i(x_l')-h c_i(x,a),\qquad
 Y_k=\gamma_h I_hW_{j_k}(R_{ik}(x,a))-C_{ik}(x,a).
 \tag{S2}
\]

**先插值每一个分支的 continuation，再对 noise／jump 分支 law 取风险。** 不把插值节点权重重新并入风险 law；这会改变有限 h 的方差和目标。随机费用保留在相应 Y_k，不能先减一个平均成本。

\[
 T_{h,i}^aW(x)
 =H_h^{-1}\left\{\bar F_{p^h,h}(Y)+h r_i(x,a)\right\},
 \qquad
 (T_hW)_i(x)=\max\{g_i(x),\max_{a\in A_{i,h}}T_{h,i}^aW(x)\}.
 \tag{S3}
\]

强制 STOP 行直接 (T_hW)_i=g_i。barF 的 β 固定；risk scale 为 h。H 的逆和 running reward 的位置不能交换。本族采用 exact coefficients、exact interpolation 和数学实数算子；机器／求解误差在 S9 独立计入。

## S3. 每个网格的唯一 fixed point

记 m_h=1+h(ρ−|λ_H|)。当 m_h>0，H_h 全实域严格递增，逆函数 Lipschitz 常数≤1/m_h。barF 全局单调、cash-equivariant、sup-norm 1-Lipschitz；正插值也保序且范数不扩张。因此

\[
 \|T_hW-T_hZ\|_\infty\le a_h\|W-Z\|_\infty,\qquad
 a_h=\gamma_h/m_h. \tag{S4}
\]

STOP max 不增加常数。由 ν=κ+ρ−|λ_H|>0，可选 h_0>0，使全部 0<h≤h_0 同时满足 m_h≥1/2、hΛ_max≤1/2 及

\[
 m_h-\gamma_h\ge\nu h/2>0. \tag{S5}
\]

例如 κ>0 时再要求 h≤ν/κ²，由 e^{−κh}≤1−κh+κ²h²/2 得 (S5)；κ=0 时直接成立。其他 h_0 约束仍须一并满足。

有限维完备空间上的收缩给唯一 V_h=T_hV_h。可从任何初值迭代逼近；未达到真实残差目标不能仅凭预设迭代次数宣布完成。这是 mathematical existence，不是任何现有算力预算的成功保证。

## S4. 共同有界性，包括每个 continuation 动作

定义

\[
 K=R_{\max}+c_{\max}+\Lambda_{\max}C_{\max}
 +\beta\left(\sqrt{1+h_0c_{\max}^2+\Lambda_{\max}C_{\max}^2}-1\right).
 \tag{S6}
\]

取 B≥max(G_max,2K/ν)。对常值 continuation −B，完整成本 C_h 满足

\[
 \mathbb EC_h\le h(c_{\max}+\Lambda_{\max}C_{\max}),\quad
 \operatorname{Var}(C_h)/h\le h_0c_{\max}^2+\Lambda_{\max}C_{\max}^2 .
\]

由 barF≥原 F0，

\[
 \bar F_{p^h,h}(-\gamma_h B-C_h)+hr_i
 \ge-\gamma_h B-hK\ge-m_hB\ge H_h(-B).
\]

最后一步用 H_h'≥m_h 和 H_h(0)=0。因此每个 T_h^a(−B)≥−B。上端由费用非负、r≤0、barF≤E、H_h(0)=0 得 T_h^a0≤0。正插值和单调性给每个 T_h^a 将 [−B,0] 映回这个盒，STOP 由 B≥G_max 接合。故 V_h∈[−B,0]。

若所有状态都允许立即 STOP，最优 max 算子的下界可以更容易地由 g 给出；(S6) 仍保留，因为它同时覆盖固定策略、强制 continuation、数值 backup 的完整共同盒。它没有把 O(1) 的罕见 jump fee 当成每个 tick 必付 O(1) 的费用。

## S5. 零强度边界与移动参数的一致性引理

半松弛证明会出现随 h 变化的状态、动作、远端值；不能只引用一个固定参数点的 Taylor 公式。所需引理如下。

设 h_n↓0，有限索引固定，λ_{n,k}→λ_k≥0，z_{n,l}→z_l，a_{n,l}→a_l，d_{n,k}→d_k，所有量共同有界，Σν_l z_{n,l}=0。基值 w_n 有界并收敛，payoffs 为

\[
 Y_{n,l}=w_n+\sqrt{h_n}z_{n,l}+h_na_{n,l}+o(h_n),\qquad
 Y_{n,k}=w_n+d_{n,k}+o(1), \tag{S7}
\]

余项逐分支统一。权重采用 (S1)。那么

\[
 \frac{\bar F_{p^{h_n},h_n}(Y_n)-w_n}{h_n}
 \longrightarrow\sum_l\nu_la_l+
 J\!\left(z^\circ,d;\lambda\right),\qquad
 |z^\circ|^2=\sum_l\nu_lz_l^2 . \tag{S8}
\]

J 对 z^\circ 只依赖其范数，任取实现该范数的向量即可；应用中 z^\circ=σᵀDφ。

**证明。** β=0 直接按概率求期望。β>0 时，用前稿有限 h 截顶恒等式，令 ε_n=Y_n−w_n、k_n=τ_n−w_n、A_n=E(k_n−ε_n)_+，得到

\[
 A_n\ge1/\beta,\qquad
 \beta^2 A_n^2=1+\operatorname{Var}(\min(\epsilon_n,k_n))/h_n.
\]

因 Var ε_n=O(h_n) 且一维截顶不增方差，A_n 有共同上界。又 E|ε_n|=O(sqrt h_n)、
A_n≤(k_n)_++E|ε_n| 和 A_n≥k_n−Eε_n，故 k_n 最终处于一个共同严格正紧区间。每个 bulk ε_{n,l}→0，所以全部 bulk 最终不截顶；这一结论使用有限支持的一致趋零，不能由单独方差界代替。

取 k_n 的任一收敛子列。展开 capped 均值和二阶矩，λ_{n,k} 即使趋0也只作有界乘子，得到

\[
 \beta^2k^2=1+\sum_l\nu_lz_l^2+\sum_k\lambda_k\min(d_k,k)^2.
\]

令 t=1/k，正根唯一。根唯一性使所有子列趋同，并给 (S8) 的值极限。这一证明不使用 1/min λ；共同正的 bulk 权重足以保留原阈值表示。对紧参数集、一致余项的 uniform 版本由反证选坏序列再取上述子列得到。证毕。

## S6. 半松弛极限：真实远跳值保留

定义上、下极限，所有模式分别取网格点：

\[
 \overline U_i(x)=\limsup_{\substack{h\downarrow0\\x_h\in\Omega_h,\ x_h\to x}}V_{h,i}(x_h),
 \quad
 \underline U_i(x)=\liminf_{\substack{h\downarrow0\\x_h\in\Omega_h,\ x_h\to x}}V_{h,i}(x_h).
 \tag{S9}
\]

它们有界，分别上／下半连续。正插值的局部性给一个后续反复使用的事实：若 x_h'→x'，则

\[
 \limsup I_hV_{h,j}(x_h')\le\overline U_j(x'),\qquad
 \liminf I_hV_{h,j}(x_h')\ge\underline U_j(x'). \tag{S10}
\]

因为所有参与节点都趋于 x'，凸组合不能超出该邻域的最大／最小值。这一步不要求 V_h 等度连续，也不把 interpolation weights 当作风险概率。

### S6a. 上极限是次解

令 φ∈C² 在 x_0 附近严格从上方接触 \bar U_i，取 φ(x_0)=\bar U_i(x_0)。通过局部闭球上的离散最大点，选 h_n、x_n→x_0，使

\[
 V_{h_n,i}(x_n)\to\bar U_i(x_0),\qquad
 c_n=V_{h_n,i}(x_n)-\phi(x_n)\to0,
\]

且该局部球内所有网格节点 V_{h_n,i}≤φ+c_n。严格性可由在测试函数上增加任意小四次项获得，不改变当前 jet。

若 \bar U_i(x_0)≤g_i(x_0)，次解不等式自动成立。否则大 n 的 fixed point 在 x_n 取 continuation；有限 A_{i,h_n} 中选一个实际最大动作 a_n，紧性给子列 a_n→a∈A_i。regular 位置及插值节点距 x_n 为 O(sqrt h_n)+O(ε_x)，最终均在接触球内。

将 regular continuation 换成 I_hφ+c_n，保留全部 jump continuation I_hV_{h,j}(R(x_n,a_n)) 原值。正插值和 barF/H 单调性给

\[
 V_{h_n,i}(x_n)\le T_{h_n,i}^{a_n}
    [\hbox{regular 测试值；jump 原值}](x_n). \tag{S11}
\]

有限个 jump 原值有界，取共同收敛子列为 w_k；由 (S10)，

\[
 w_k\le\bar U_{j(i,k)}(R_{ik}(x_0,a)).
\]

设 w_n^0=V_{h_n,i}(x_n)。regular 替换后的 payoff 展开为 (S7)，其中

\[
 z_{n,l}=D\phi(x_n)\cdot\sigma_i(x_n,a_n)\xi_l,
\]
\[
 a_{n,l}=b_i\cdot D\phi
 +\tfrac12\xi_l^\top\sigma_i^\top D^2\phi\,\sigma_i\xi_l
 -\kappa w_n^0-c_i+o(1).
\]

ε_x²/h→0 保证插值误差是 o(h)；c_n 的折现贡献通过 −κw_n^0 完整保留，没有将 γ_h c_n 当作 c_n。jump increment 趋于 w_k−\bar U_i(x_0)−C_ik。用 S5 及 H_h^{-1}(w+hA+o(h))=w+h(A−ρw−λ_Hlogcosh w)+o(h)，从 (S11) 得该组 w_k 下的 G≥0。J 对 d 单调，替换为更大的实际远端 \bar U_j(R) 仍有 G≥0。因此 sup_a G[\bar U]≥0，得到次解。

### S6b. 下极限是上解

取 φ 严格从下方接触 \underline U_i，并同样选离散局部最小点和 c_n→0。每个 V_h≥g，所以 \underline U_i≥g_i。

固定任意 a∈A_i。动作网格 fill distance→0，可选 a_n∈A_{i,h_n} 且 a_n→a；无需以真实最优动作的网格近似替代此全动作量词。由 fixed point，

\[
 V_{h_n,i}(x_n)\ge T_{h_n,i}^{a_n}V_{h_n}(x_n)
 \ge T_{h_n,i}^{a_n}
     [\hbox{regular 测试值；jump 原值}](x_n). \tag{S12}
\]

取有限个远端值的共同子列 w_k，(S10) 给 w_k≥\underline U_j(R(x_0,a))。相同展开使 w_k 下的 G≤0；J 单调意味着使用更小的实际远端 \underline U_j(R) 仍有 G≤0。a 任意，故 sup_a G[\underline U]≤0，完整上解成立。

强制 STOP 模式上 V_h=g_i(x_h)，g 连续使两个极限都等于 g_i。没有终端时间边界需要在这个 stationary 特例里额外传递。

## S7. 存在、唯一与统一收敛

由前文比较原理，\bar U≤\underline U；定义本身给反向不等式，故二者相等为连续 U。它是唯一有界连续粘性解。

在紧致空间、有限模式上，网格 V_h 统一收敛到 U：若不然，可取误差有固定正下界的 h_n、模式 i、网格点 x_n，紧性取 x_n→x；上或下半松弛定义与 U 连续矛盾。正插值局部性又给 I_hV_h 在整个环面统一收敛。

这段实际证明包含非局部部分 (S10)–(S12)，没有用“单调稳定一致”四个词跳过 reset 值。它不要求原 F0 全空间单调，也不要求 barF 与原 F0 在全部状态自动相等。

## S8. 稠密动作与可计算的固定 h 动作误差不同

S6 的极限论证只使用紧性、联合连续和 η_A→0，因此不要求一个全 continuation box 上已知的 action Lipschitz 常数。这足以定性收敛，但不能据此在某个固定 h 报一个有限全局动作 gap。

若还要给固定 h 的连续动作上界，定义 T_h^all 为相同网格／插值、但使用全部 A_i 的算子。必须提供明确的完整 backup 覆盖量

\[
 0\le (T_h^{\rm all}W)_i(x)-(T_hW)_i(x)\le e_{A,h}
 \tag{S13}
\]

覆盖所有模式／网格状态和所需 W；已知的全盒统一上界是一个充分取得方式。只有当前选择动作的导数、静态六例中的凹性 gap 或 sampled/visited 状态，不给 (S13)。

对同一 W，若 (S13) 已严格验证，后面的 residual 比较只需要这一 W 上的完整动作覆盖。不要把更强的全盒假设写成逻辑上唯一方式。

## S9. 数值误差与真实残差

设机器返回 W_h∈[−B,0]，理想 T_h 为 (S3)。令 \hat T_h 是实际 evaluator；要求独立误差界和残差：

\[
 \|W_h-\hat T_hW_h\|_\infty\le\eta_h,\qquad
 \|\hat T_hW_h-T_hW_h\|_\infty\le e_h.
 \tag{S14}
\]

所有状态及参与的动作 backup 都必须接合到同一 W_h 与 profile。若可用全盒误差界则代入；这里只比较同一 W_h，不把冻结点 critic 误差当整条训练路径误差。三角不等式与收缩直接给

\[
 \boxed{\|W_h-V_h\|_\infty
 \le\frac{\eta_h+e_h}{1-a_h}.} \tag{S15}
\]

因为 1−a_h=(m_h−γ_h)/m_h∼νh，\eta_h+e_h=o(h) 是保证该误差趋0的充分条件。固定机器精度、固定根宽或只证明 O(h) 的误差，都不能自动宣布收敛。

对某次 backup，若 payoff／插值输入误差≤e_Y，风险值误差≤e_R，running reward 误差≤e_r，且求根输出 v 满足真实 |H_h(v)−rhs|≤e_H，则其值误差至多

\[
 (e_Y+e_R+h e_r+e_H)/m_h. \tag{S16}
\]

其中 e_H 必须包含 H 的数值评价误差，不能仅是近似 libm 方程的残差。若已有 inverse 输出误差界，应直接计一次，不能与同源残差重复计。最终 max 和 STOP 只取相应最坏误差；STOP 的实际 g 误差也要计入。law／参数／随机费用的误差必须纳入 e_Y 或 e_R 的真实完整合同，不能省略它们的相关性。

**严格反例。** 一状态、g=−2、β任意、H_h=(1+h)u、γ=1、r=−1、成本0，有 T_h(v)=max{−2,(v−h)/(1+h)}，真 fixed point −1。若 evaluator 的 continuation 多加 h/4，则其 fixed point 为 −1+(1+h)/4；对小 h 仍在[−2,0]、残差为0，却不趋于−1。每步 O(h) 错误已经足以留下非零最终偏差。

## S10. 有光滑解时的误差率；没有光滑性时不冒填速率

若已另证解 U 每个模式上 C²，并可核一个统一局部余量 ω_loc(h)→0，则精确无插值算子有 hω_loc(h) 的局部误差。假设完整 generator 对动作的统一连续模给 ω_A(η_A)→0，则取样 U_h^*=U|Ω_h 有

\[
 \tau_h:=\|U_h^*-T_hU_h^*\|_\infty
 \le h\omega_{\rm loc}(h)+C_U\varepsilon_x^2
        +h\omega_A(\eta_A).
 \tag{S17}
\]

障碍不需 strict complementarity：当 U>g，sup G=0；当 U=g，STOP 给相同值、continuation 的 sup G≤0。统一局部余量在两种情况都控制 max 残差。强制 STOP 的取样行精确。

结合 (S15)，

\[
 \|W_h-U_h^*\|_\infty
 \le\frac{\eta_h+e_h+\tau_h}{1-a_h}. \tag{S18}
\]

这是带可核余量的 rate 合同；对一般仅连续的粘性解，S7 仍给收敛，但本稿没有证明 U 的 C² 正则性或任何统一代数速率。不能把一次 observed refinement ratio 当作 (S17) 的前件。

## S11. 网格策略损失及连续控制范围

固定有限网格、固定算子定义、矩形动作下，精确 V_h 的逐状态最大动作（含 STOP）给固定策略 π_h，其算子仍以 a_h 收缩且 T_h^{π_h}V_h=V_h，所以 V_h^{π_h}=V_h。任意合法 fixed policy 的值不超过 V_h；逐阶段拼接的有界递归策略也由单调性和收缩被此值控制。这是该有限递归算子的全局意义，不使用参数化神经策略的局部梯度来代替 max。

若实际合法策略 π 的 approximate greedy gap≤g_h，即

\[
 0\le\hat T_hW_h-\hat T_h^\pi W_h\le g_h
\]

逐坐标成立，且 \hat T_h^\pi 对同一 W_h 的误差也≤e_h，则

\[
 0\le V_h-V_h^\pi
 \le \frac{2\eta_h+2e_h+g_h}{1-a_h}\ \mathbf1. \tag{S19}
\]

证明分别用 (S15) 和 fixed-policy residual≤η_h+g_h+e_h，再相加。若目标是 T_h^all 且 (S13) 同一点完整覆盖已核，右端只额外加一次 e_{A,h}：

\[
 0\le V_h^{\rm all}-V_h^\pi
 \le \frac{2\eta_h+2e_h+g_h+e_{A,h}}{1-a_h}\ \mathbf1. \tag{S20}
\]

policy 必须是同一合法动作／STOP 行；费用、物理预算和全支撑不能随着被选择动作改变成另一个合同。

这些是网格递归值比较。S7 证明其值趋向唯一 PIDE 解；没有证明离散 argmax 策略本身收敛，也没有自动识别某个实际连续时间生成器的全策略值。后者还需要真实过程适定性、DPP、可测策略选择与目标／边界同一性。正插值先形成 payoff 的有限 h 算子也不能冒充“节点插值概率已并入原风险 law”的另一个模型。

## S12. 原件关系和零执行声明

风险原语、H_h 和局部 jump 展开来自冻结前稿，本文只添加明确的网格族、非局部半松弛论证及误差合同。固定 R377 horizon=2／delta=1／每次 continue 扣1预算的菜单保持原样，仍不属于 (S1) 的 h 族。

本文没有创建新的科学实际结果，没有使用点处二阶 jet 代替全域误差，没有通过重新训练补出 encoder 充分性；科学执行计数为0。已有 provider 回执、原源码和失败记录的状态不由本稿改变。
