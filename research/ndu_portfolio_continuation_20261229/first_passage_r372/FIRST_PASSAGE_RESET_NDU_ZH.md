# 有限预算 first-passage/reset 与 NDU：最小闭合模型

状态：THEORY_AND_SOURCE_ONLY。该模型与原 Poisson interior 包独立。
本文给出真实连续路径首达、reset 后剩余时间核、有限预算递归值的构造，
以及可审阅的有限格点接口资格菜单。本文没有执行该菜单，也没有证明实际 HCSN 已满足这些前提。

## F0. 对象、时钟与状态

固定终止时间 T<∞、σ>0、reset 距离 r>0、可用 reset 次数 n∈{0,…,N}。
最小物理状态为 (t,x,a,n,mode)：t 是物理时间，x≥0 是距触发面的距离，
a≥0 是距最近一次 reset 的 age，n 是剩余事件预算；mode 为 active 或 terminal。
T−t 是剩余运行时间预算，与事件预算 n 不可互相代替。
活动段 dX=σdW，da=dt。可在 age<ℓ 的 refractory 段固定 X=r，仅令 age/时间增加；
本文解析公式先取 ℓ=0，有限源码另覆盖整数 hold ticks。

n=0 不强制在内部立即停止；它禁止下一次 reset，下一次触边成为 terminal。
任何时刻到达 T 都先终止。t<T、首次到达 x=0 时：
n≥1 则立即扣一次事件预算，将 (x,a,n) 置为 (r,0,n−1)，并支付独立 utility fee K_n(t,a)；
n=0 则按 guard terminal payoff H_0(t,a) 终止。
该定义保留 n=0 时的最后一个活动段，不与“预算为零立刻 STOP”的另一合同混用。

一般部署还可能需要连续资源预算 b：
db=−c_run dt，reset 时 b←b−k_reset，并在 b=0 或 b<k_reset 的触边定义独立终端。
本最小实现只给定有限 T 和 n，不伪装已经实现该额外资源轴。
运行费用 c 和事件费用 K 都保留在效用合同内；有限时间不意味着计算免费。

固定策略、固定 σ/r 作为本版前提。加入 encoder、action、law 参数、外部 latent 或多个 cell 时，
必须把影响未来的变量放入状态，并另证 Markov 性/充分 belief；一个距离 x 不能代替原 400 维状态。

## F1. 首达与吸收核：权威来源和本稿推导范围

设 τ_x=inf{s≥0:x+σW_s=0}，x>0。标准 Brownian 反射原理给
P(τ_x≤d)=2Φ(−x/(σ√d))，且
f_x(s)=x exp[−x²/(2σ²s)]/(σ√(2π)s^(3/2))，s>0。
另 E exp(−uτ_x)=exp(−x√(2u)/σ)，u>0。
来源是 MIT 6.265/15.070J 2013 Lecture 7，页 2–4；本轮已读取原 PDF，
并查看第 4 页图像核对首达密度及 Laplace 指数中的缩放。[S1]

令 g_d(v)=exp[−v²/(2σ²d)]/(σ√(2πd))。
由反射后的命中路径与从 −x 出发的路径一一对应，
在未命中情况下到 y>0 的密度为
k_d(x,y)=g_d(y−x)−g_d(y+x)≥0。
它的积分是 1−P(τ_x≤d)；加首达密度在 (0,d] 的积分恰为 1。
这是 killed kernel，不是无条件 normal endpoint 的截断/重新归一化。

条件在起点 x>0、终点 y>0 上，一步期间曾命中边界的概率是
g_d(y+x)/g_d(y−x)=exp[−2xy/(σ²d)]。
只看终点符号会漏掉命中后返回正半轴的路径。
本式由前两项 Gaussian 密度相除直接得到，不需要新增拟合。

## F2. 完整 reset renewal kernel

先忽略提前到达 T 的末步，取 d<T−t；终端与带 fee 的路径可增加停止时间/费用标记。
对任意有界测试 f，定义完整状态的真实线性转移 P_d^n。
n≥1 时其首达分解为

P_d^n f(t,x,a)
 = ∫_0^∞ k_d(x,y) f(t+d,y,a+d,n)dy
   + ∫_0^d f_x(s) P_(d−s)^(n−1) f(t+s,r,0)ds.                 (F1)

n=0 时第二项改为 ∫_0^d f_x(s) f_terminal(t+s,0,a+s,0)ds；
已 terminal 状态保持停止时刻和记录，不再虚构 age 或预算增加。
若 fee 要作为输出 law 的一部分，reset 时向标记中增加该次 fee，
不能只在最终时刻记一个平均费用。

证明：以首次命中为分割事件，使用 Brownian 强 Markov 性。
未命中部分由 killed kernel 给出；命中 s 后从 reset 状态重新开始，
剩余演化长度必须是 d−s。归纳 n，所有核为正，质量为 1，
且事件次数及停止时间的联合分布也被保留。
式 (F1) 是线性 Markov law 的分解，不是把非线性递归 NDU 扁平化的公式。

在 refractory 状态 a<ℓ、x=r 时，先确定性推进 min(d,ℓ−a)；
如跨越 release，再从 (t+ℓ−a,r,ℓ,n) 推进剩余 d−(ℓ−a)。
因此在一个宏步末尾把所有 reset age 都写成 0 是错误的：
除非该次 reset 恰发生在宏步末，真实 age 是此后已走的时间。
源码中的 hold ticks 是一个明确的有限离散对应，不把它等同于现有 FIFO 的实际物理延迟。

## F3. 为什么有限 Poisson 强度不能代替触边核

固定 x>0 时，Gaussian 尾界给
P(τ_x≤d) ≤ sqrt(2/π) (σ√d/x) exp[−x²/(2σ²d)]。
它比任何 d 的正幂更小。
但 x_d=cσ√d，c>0 时，P(τ_(x_d)≤d)=2Φ(−c)>0 与 d 无关；
x=0 时命中发生于时间 0，概率为 1。

所以不存在一个在整个闭半空间有界的 λ，使首达概率一致为 λd+o(d)。
原 nonlocal/Poisson 定理的正有限 λ、O(d) jump mass 假设没有覆盖这个边界层。
端点符号法在 x_d=cσ√d 的漏检质量恰为 Φ(−c)，也不随步长消失。
这是确定的反例，不只是“可能需要更小步长”。

## F4. 非爆炸：可检验条件与反例

有限 n 合同中每次 reset 严格减 n；最多 N 次 reset，再多一次触边即终止。
每段连续 Brownian 路径在首达前存在；reset r>0 后没有同一时刻的再次命中。
有限 T 与有限事件递归因此给出完整路径。ℓ>0 是额外保护，不是本结论所必需。

若去掉事件预算但始终 reset 到同一个 r>0，首达间隔是独立同分布的 τ_r。
对任意 u>0 和 m≥1，
P(第 m 次命中≤T)
 ≤ exp(uT) exp[−(x+(m−1)r)√(2u)/σ] →0。
这是 Laplace 变换和 Markov 不等式的直接推论，给出非爆炸及可求和的事件数尾界。
不能用 Eτ_r<∞ 作理由：无漂移 Brownian 首达均值并不有限。

“每次 reset 距离都正”本身不够。
若 r_j>0 且 Σ_j r_j=R<∞，独立首达间隔和 S 的 Laplace 变换为
E exp(−uS)=exp(−R√(2u)/σ)；令 u↓0 可知 S<∞ 几乎必然。
因此 r_j=2^(−j) 可在有限随机时间内发生无限次事件。
这不违反单次首达的严格正性，却破坏没有预算/统一间隔的模型。
实际可学习 reset/hold 参数必须有独立非爆炸合同，不能用 visited trace 无爆炸作证明。

## F5. 即时 reset 的边界条件与 STOP 优先级

固定策略的真实递归值应满足，t<T：
V_n(t,0,a)=−K_n(t,a)+V_(n−1)(t,r,0)，n≥1；                  (F2)
V_0(t,0,a)=H_0(t,a)。
该边界没有经过正时钟 h_d，也没有额外 βd 风险费用。
即时确定性转移没有条件方差，且 h_0 是恒等。
把 h_d^(-1) 再施于 (F2)，等于添加本来没有发生的等待时间。

T 处先终止，V_n(T,x,a)=G_n(x,a)。
若要值在 terminal/reset 角点连续，还需
G_n(0,a)=−K_n(T,a)+G_(n−1)(r,0)，
G_0(0,a)=H_0(T,a)。
不满足时应保留角点优先级及边界层，不能声称全闭域连续 convergence。

本版在 guard 强制 reset/terminal，不能再无条件取 max(STOP,reset)。
如果允许 guard 上选择 STOP，真实边界变成相应最大值/策略边界，
而 STOP 可行性、费用和 terminal priority 都是新合同。
同样，随机 reset law 在零物理时长下的风险时钟不自动等于一个正的“事件 clock”；
固定正事件风险会定义另一个模型，必须另列。

## F6. 一个完整、有限预算的递归 NDU 值构造

本节取固定策略、ℓ=0。假设 G_n、H_0、K_n 有界且可测，
|G_n|,|H_0|≤M，|K_n|≤K，运行净奖励 l=r_run−c_run 满足 |l|≤R。
取 β≥0、rho_pref≥lambda_h≥0 固定，
g(v)=rho_pref v+lambda_h logcosh(v)，g(0)=0，
0≤g'(v)≤A=rho_pref+lambda_h。
风险 driver 为 β(sqrt(1+z²)−1)，不是令 δ 固定为 1 的终端风险。

对首达截断时间 θ=min(τ_x,T−t)，以 n 归纳定义随机终值：
若先到 T，用 G_n；若先触边且 n=0，用 H_0；
若先触边且 n≥1，用 −K_n+V_(n−1)(t+θ,r,0)。
在该活动段解标量 BSDE

Y_s = ξ + ∫_s^θ [l(t+v,X_v,a+v,n)
       −g(Y_v)−β(sqrt(1+Z_v²)−1)]dv − ∫_s^θ Z_v dW_v.      (F3)

定义 V_n(t,x,a)=Y_0。路径在 reset 后按下一预算层重复。
ξ 包含真实首达时刻的 continuation，既不使用预测平均 age，也不使用同一步末 reset 替代。

(F3) 的 driver 对 y 的 Lipschitz 常数为 A、对 z 为 β，
且 f(s,0,0) 有界；ξ 由预算归纳平方可积。
把 driver 乘 1_(s≤θ)，把 ξ 当 T−t 时刻终值，
则 θ 后 Y=ξ、Z=0；这是有限确定终点上的标准 Lipschitz BSDE。
这里只借用 Brownian 鞅表示/Itô 工具；[S2] 原作者文稿页 202 给出相同的迭代构造基础。

为明确存在性而非只命名定理，可在加权 L² 空间对输入 (y,z) 作如下映射：
条件期望 ξ+∫f(s,y_s,z_s)ds，再用鞅表示得到输出 (Y,Z)。
两个输入的差给出
E∫e^(cs)[(c/2)|ΔY|²+|ΔZ|²]ds ≤ (2/c)E∫e^(cs)|Δf|²ds
 ≤ (4L²/c)E∫e^(cs)(|Δy|²+|Δz|²)ds，
L=max(A,β)。取 c≥max(2,8L²)，映射在等价 L² 范数中严格收缩。
其唯一不动点由标准最大不等式亦在 S²×H² 中。
n=0 先解，然后依次到 N，故不存在循环定义。

比较性也可直接检查：线性化两个解的 driver 差为 a_sΔY+b_sΔZ+余项，
|a_s|≤A，|b_s|≤β。有限时间有界 b 给出真指数鞅，
乘正积分因子并取条件期望，终值/driver 顺序传到 Y。
与 Z=0 的确定上下障碍比较，归纳得到
|V_n(t,x,a)|≤M+nK+R(T−t)。                                 (F4)
因为 g 单调且 g(0)=0，正障碍的 driver 至多 R、负障碍的 driver 至少 −R。

这给出最小真实 first-passage/reset 递归风险值的存在、唯一与确定值盒。
它不是任何特定神经网络的已训练 critic 误差证书。
可测 Markov 数据和 Brownian 强 Markov 性使起点值是当前完整状态的函数；
若 hidden input 改变未来 law，必须增加输入/belief 状态，不能仍用 (t,x,a,n)。

## F7. 内部方程、非线性 h 与边界识别的准确范围

在 V_n 足够光滑的开域，Itô 公式识别 (F3) 为
−∂t V_n−∂a V_n−(σ²/2)∂xx V_n−l
 +g(V_n)+β(sqrt(1+σ²(∂xV_n)²)−1)=0，x>0,t<T，              (F5)
配合 (F2) 和 terminal 数据。
一般 Lipschitz/有界数据不保证 C²，因此 (F5) 的经典推导是条件识别，
不是允许对实际 reset 程序处处求二阶导。

离散物理 clock d 的已审 profile 为
h_d(v)=v+d g(v)，
T_d U=h_d^(-1)(Ftilde_(P_d,β,d)[下一状态值及该步随机费用]+d l_fixed)。
随机运行费用必须并入完整下一 law；只有相对于该 law 已固定的费用才可在 Ftilde 外移。
在 F6 的连续模型中，费用在实际时间和实际 guard stage 上支付。
把多次 reset 的全路径费用、terminal payoff 一起丢进一个大时钟的 Ftilde，
通常不等于 (F3) 的递归效用，本文不作这种替换。

内部紧集 x≥ε>0 上，命中概率 τ_d=o(d^m) 对任意 m>0。
把 reset 与未 reset 路径耦合，仅在命中事件上改变有界 payoff（差≤B）。
任意同一 χ² 球中的概率密度对该事件的质量至多
τ_d+β sqrt[d τ_d(1−τ_d)]。
所以两个 Ftilde 值差至多 B 倍该量，是 o(d)。
这严格说明内部 generator 仍为 (F5)，不需要把触边事件假装成 δλ。

对于 x_d→0,d→0，若测试族满足 (F2)、terminal 角点兼容、统一有界连续，
则一步真实 reset payoff 收敛到该边界值：
未命中路径终点趋向 0；命中后从 r 开始的剩余步趋向 0，
额外事件概率由 r>0 的内部尾界趋零。两支通过 (F2) 接到同一值。
由 |Ftilde(Y)−EY|≤β√d sd(Y) 及 h_d→id，可得零阶 boundary consistency。
这里没有把 (T_dφ−φ)/d 在整个 x_d→0 边界层声明为内部 PDE 算子；
闭域离散 convergence 仍需合适的边界 viscosity/比较和一致误差证明。

## F8. 可检验解析例与源码资格的分工

连续 Brownian 的 F1–F4 是解析结论，未用 Monte Carlo、拟合或数值 Φ/exp 代替证明。
源码使用一个明确不同的有限对象：对称 ±1 格步，tick d=ε²/σ²，
每个 tick 结束检测首次到达 0，按预算及 terminal priority reset。
它的 first-passage law 可由组合公式精确检查：
P_x(τ=k) = (x/k) * C(k,(k−x)/2)/2^k（合法奇偶/范围，否则 0）；
P_x(S_h=y,τ>h)
 = [C(h,(h+y−x)/2)−C(h,(h+y+x)/2)]/2^h，y>0。              (F6)
第一式可由循环/ballot 计数，第二式由反射坏路径推得。
也可直接从第二式取 h=k−1,y=1，再乘最后向下步的 1/2：
令 j=(k−x)/2，分子 C(k−1,j)−C(k−1,j−1)=(x/k)C(k,j)，即第一式。
该有限格模型只在 tick 端点能触边；不是连续 Brownian bridge 漏检率已经为零的声明。

独立实现一为逐 tick 转移的概率字典；实现二为 (F6) 加首达 renewal，
保留事件次数、elapsed、剩余 ticks、age、guard/horizon terminal、首次命中时刻。
全原子字典相等比仅比较边缘质量更强，仍不构成实际 HCSN 同义证明。

预冻结 36 案例：12 无 reset 首达、12 reset/hold renewal、
4 边界优先级、2 精确 NDU/即时边界接合、6 合同拒绝。
计划 124 个谓词检查，0 root/sqrt/exp、0训练/native/provider；
24 项涉及新的有限格核计算，须由 Root 审阅后正常执行，本次没有运行。

## F9. 精确 NDU 接合例

ε=1/4、σ=1、tick d=1/16。起点格距 1、reset 距离 2、quota=1，
本 tick 后仍有时间。向下支在 tick 末命中并 reset，age=0、quota=0；
向上支到相同格位置 2，但 age=1、quota=1。
两个状态的 x 相同，完整状态和未来 law 不同；压成只有 x 会丢失语义。

固定 payoff 为发生 reset 时 3/8，否则 0，各概率 1/2，β=1。
q=(17/40,23/40)，χ²=9/400，κ=4/5，t=23/16，
q_i=p_i κ(t−Y_i)，κ²+χ²/d=β²。
其 penalty=1/80、value=11/64。所有等式仅用有理数核验，
不调用概率根求解器；payoff 是固定接口标签，不冒充生成质量。

若从 x=0 开始，即时 reset 本身直接给同一后继 payoff 3/8；
无物理 tick 消耗、age=0、quota−1。若误套 h_(1/16)(v)=(17/16)v，
会得到 6/17≠3/8。若该 reset fee=1/8，则正确即时值为 1/4，
并非免费事件。这也是本菜单第二个精确边界接合的检查。

## F10. 尚未由最小模型闭合的真实接口

1. 原 HCSN 的移动边界/有限体积 rate、40 active×8 age、escape、多个 cell 同时事件，
   必须给完整状态 law 与 tie/update 顺序；不能拿本一维模型替代 400 维 forward。
2. 物理 age、remaining age、FIFO tick 和真实 dt 的对应需要已知时钟；
   8 格 FIFO 不是本稿凭名字自动接受的 ℓ。
3. input encoder 的所有初值、参数化 σ/reset/boundary、费用和预算都要进 actor credit；
   首达时间不处处可微，点 AD 或一点二阶 jet 不能成为整段 Hessian 证书。
4. 多输出 joint law 的共享 latent/控制需保留同场景依赖；
   独立边缘首达率不唯一决定 portfolio covariance。
5. 连续空间正核的有限求积/截断、tail 余量、terminal compatibility 和随机预算边界
   需要统一误差；本源码的有理格步不等于连续 Gaussian 积分资格。
6. 全控制/STOP 策略上确界、可测选择、未知 critic 和非局部边界 viscosity 比较
   不由本固定策略值构造自动完成。
7. r_j→0 的反例要求真实学习更新有非爆炸保护；仅在少数 trace 未爆炸不能替代。
8. 所有实数公式与机器/libm、实际神经训练、provider 资格分别计数。

## 原始来源

[S1] David Gamarnik，MIT 6.265/15.070J，Lecture 7，2013-09-25，页 2–4。
https://ocw.mit.edu/courses/15-070j-advanced-stochastic-processes-fall-2013/aca1518a09539a09ddd37428ab0d0268_MIT15_070JF13_Lec7.pdf
仅引用反射原理、首达密度、Laplace 变换；reset/NDU 合同及推论为本文明确推导。

[S2] É. Pardoux、S. Peng，Backward Stochastic Differential Equations and Quasilinear
Parabolic Partial Differential Equations，原作者托管稿，页 202 的迭代构造。
https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/papeng2.pdf
早期原论文 DOI:10.1016/0167-6911(90)90082-6，1990，Systems & Control Letters 14,55–61。
本轮读取作者稿页 201–202 图像；出版商页面只展示摘要，不声称读到收费全文。
F6 的停止时间、有限预算归纳和具体 driver 是本稿单列论证，不归因于原文。

