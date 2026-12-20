# 连续时间 NDU 的尺度、局部算子与固定精确验算

状态：供 ROOT 审阅的理论稿。本文及随后准备的验算源码尚未执行；不改写已有 Δ=1 的离散实验、原结果、原预算或原策略类。唯一拟议计算是第 9 节的确定性有限菜单。原始多模态模型、LP、研究用 R 模块、随机源、encoder 与训练器均不在该菜单中。

下述缩放、稳定性、局部展开和确定性误差论证是本项目在明确假设下的推导，不作为文献中已经证明的 Hepta 结论。Merton 的论文提供连续时间消费与投资控制的背景；Duffie–Epstein 提供随机微分递归效用的背景；Sethi–Taksar 对 Merton 边界可行性的修正说明“形式上满足 HJB”不足以验证价值函数。文献只支持这些背景说明，不能替代本项目的模型、边界、比较原理或共享参数证明。[M1][D1][S1]

## 1. 两个必须先排除的时间细分退化

### 1.1 固定三次逆算子会改变细分后的问题

原 implicit profile 的确定性一层算子满足

\[
h(y)=\frac98y+\frac1{64}y^3,\qquad g=h^{-1}.
\]

固定终端值 c>0、零阶段收益，作 N 次完整递归。每层值均严格为正，且对 y≥0 有 h(y)≥9y/8，所以

\[
0<Y_0=g^{\circ N}(c)\le c(8/9)^N\longrightarrow0.
\]

这个衰减在没有任何随机性时已经出现。把同一物理时长拆成更多层而保留固定 h，会持续增加效用收缩；不能把它直接解释为同一连续模型的更细离散化。有限 dyadic 网格出现 lower=0 也不意味着有限 N 的精确值等于零。

### 1.2 固定 STOP 概率会把经过时间压向零

若每个长度 Δ 的机会以固定 p>0 停止，等待步数由几何变量控制。无论把停止放在步首还是步末，平均经过时间都不超过 Δ/p；有限时限截断也不增大这个上界。因此当 Δ→0 时平均停止时间趋于零。

使用有界停止强度 λ≥0 时应取

\[
p_\Delta=1-e^{-\lambda\Delta}
       =\lambda\Delta+O(\Delta^2).
\]

若要在 Δ=1 保留既有 STOP 概率 p∈(0,1)，应设 λ=−log(1−p)，而不是把 λ=p 当成精确标定。原 head 的 STOP minmass 若固定为 1/16，则它不能在所有小 Δ 同时满足 pΔ=O(Δ)。连续时间扩展必须把 hazard 与其他条件动作配额分开声明。这个扩展只在 Δ=1 与原动作概率相接，并不把已有固定 minmass 策略类的证明自动搬到所有 Δ。

另外，有限幅 token 或 reset 改变若每个 Δ 都发生一次，其强度会随 1/Δ 发散。必须给出跳跃率或真实扩散缩放；仅调整 STOP 不足以使整个 forward kernel 连续化。

## 2. 明确的一步归一化算子

设 δ,κ,α≥0，并定义

\[
h_\Delta(y)=(1+\delta\Delta)y+\kappa\Delta y^3,\quad
g_\Delta=h_\Delta^{-1},\quad
C_\alpha(X)=\mathbb EX-\alpha\operatorname{Var}(X).
\]

encoder 输出只有在对未来转移和奖励构成充分信息状态时才支持这里的 Markov/HJB 表达；否则必须扩充 history 或 belief state，不能由 encoder 的存在推出 Markov 性，本包也未验证真实 encoder 已满足这一条件。

令 \(P^a_{t,\Delta}\) 是给定动作 a 的同一条件 Markov 转移核，r(t,x,a) 是按单位时间计的阶段收益。本文使用

\[
(\mathcal T_\Delta v)(t,x)=
\sup_{a\in A(t,x)}
g_\Delta\!\left(
  \Delta r(t,x,a)+
  C_\alpha\bigl(v(t+\Delta,X_{t+\Delta})\mid X_t=x,a\bigr)
\right). \tag{1}
\]

固定策略时去掉 supremum，保留其指定的 a。阶段收益放在 C 外且按 Δ 计，从而本稿不会隐含引入随机阶段收益与 continuation 的额外协方差；若另选随机 stage reward，必须另外声明它在算子中的位置并推导相应展开。

取 δ=1/8、κ=1/64 时，h1 正好是原 h。rΔ 在本文明确指 Δr。α 不再额外乘 Δ：在下面的生成元假设下，continuation 的条件方差本身是 O(Δ)。若实际 kernel 的方差不是 O(Δ)，则下面的生成元推导不适用。

| 量 | 单位 |
|---|---|
| y、V、终端 Φ | utility |
| Δ、T | time |
| δ、λ | 1/time |
| κ | 1/(time·utility²) |
| α、entropic η | 1/utility |
| r | utility/time |
| Γ(V) | utility²/time |
| 动作概率与 portfolio 配额 | 无量纲 |

这张单位表是算子合同的一部分，不是对已有模型的实测尺度标定。

## 3. 在共同有界区间上的单调性与非扩张

设 X、Y 定义在同一个概率空间上，并且几乎处处都属于同一个闭区间 [a,b]。记 L=b−a，并要求

\[
2\alpha L\le1. \tag{2}
\]

令 D=Y−X、\(Z_s=X+sD\)，s∈[0,1]。Zs 仍在原来的 [a,b]，没有扩大区间。直接微分得到

\[
\frac{d}{ds}C_\alpha(Z_s)
=\mathbb E[(1-2\alpha(Z_s-\mathbb EZ_s))D].
\]

权重 \(w_s=1-2\alpha(Z_s-\mathbb EZ_s)\) 满足 w_s≥0、Ew_s=1。因此：

* 若 X≤Y，则导数非负，故 Cα(X)≤Cα(Y)。
* 对任意 X、Y，上式绝对值不超过 \(\|X-Y\|_\infty\)，积分得到
  \[
  |C_\alpha(X)-C_\alpha(Y)|\le\|X-Y\|_\infty.
  \]

这是沿同一共同区间内的直线路径直接证明的。不能用“先把 Y 平移到另一更大区间，再调用原区间的单调性”来绕过 (2)。本稿也不声称 mean–variance functional 在任意宽度的随机变量上全局单调。

由于

\[
h_\Delta'(y)=1+\delta\Delta+3\kappa\Delta y^2\ge1,
\]

hΔ 在整条实轴严格递增并 onto，gΔ 存在、递增、1-Lipschitz，且 gΔ(0)=0。于是 (1) 对使用同一转移核、同一阶段收益和同一动作集合的两个 continuation，在上述共同区间上非扩张。取 supremum 不增大共同的 supnorm 误差。

若动作集合本身依赖正在比较的 v，或者两次评估使用不同的 fitted kernel，则不能直接套用这一步比较。

## 4. 有界稳定区间与成本记账

假设终端 payoff \(|\Phi|\le G\)，阶段收益 \(|r|\le R\)，物理时限为 T。令

\[
M=G+TR,\qquad 4\alpha M\le1. \tag{3}
\]

以 \(M(t)=G+(T-t)R\) 作 backward envelope。若下一步 continuation 在 [−M(t+Δ),M(t+Δ)]，则用常数端点与第 3 节的单调性可知 Cα 仍落在该区间。加上 Δr 后落在 [−M(t),M(t)]。再由 |gΔ(z)|≤|z| 得到当前一步的同一界。倒推给出全程 [−M,M] 稳定。

这个结论是条件命题：必须先验证 (3) 及实际 payoff、reward 的边界。它不是现有任意 loss 数值自动满足的性质。

已有有限树的 Φ 若已扣除 action/depth 成本，就不能又在 r 中把同一成本扣一遍。两种一致的记账方式是：保留已有 net Φ 并令相同成本的 stage 项为零；或把 terminal Φ 改为 gross quality，再把对应成本只放入 r。二者转换需要单独模型合同，不能只更换符号后宣称旧数值不变。

## 5. 生成元与 PDE：扩散和跳跃分别写清

对固定 a，假设测试函数和转移核满足一致的一步展开，且余项对相关 t,x,a 均为 O(Δ²)：

\[
\begin{aligned}
\mathbb E[V(t+\Delta,X_{t+\Delta})]
 &=V+\Delta(V_t+\mathcal L^aV)+O(\Delta^2),\\
\operatorname{Var}(V(t+\Delta,X_{t+\Delta}))
 &=\Delta\Gamma^a(V)+O(\Delta^2),\\
\Gamma^a(V)&=\mathcal L^a(V^2)-2V\mathcal L^aV .
\end{aligned}
\]

本文的 Γ 没有再除以 2。它是 instantaneous variance rate。这里要求实际 kernel 对 V 与 V² 的展开成立；光说“模型有噪声”不能代替这些假设。

在有界区间上，设 f(y)=δy+κy³，则
\(g_\Delta(z)=z-\Delta f(z)+O(\Delta^2)\) 一致成立。代入 (1)，得到形式上的一致性方程

\[
0=V_t+\sup_a
 \{\mathcal L^aV+r-\delta V-\kappa V^3-\alpha\Gamma^a(V)\}. \tag{4}
\]

这是本项目在已列假设下的局部推导。本文没有证明该具体项目的状态空间、边界、退化核、控制约束足以保证 PDE 解的存在、唯一性、比较原理或最优策略的验证定理。

对扩散
\[
\mathcal L^aV=b^a\cdot\nabla V+
 \tfrac12\operatorname{tr}(\sigma^a(\sigma^a)^\top D^2V),
\]
有 \(\Gamma^a(V)=\|(\sigma^a)^\top\nabla V\|^2\)。

若还存在具有 jump map γ 和强度测度 ν 的跳跃，在相应二阶积分可积条件下，

\[
\Gamma^a(V)=\|(\sigma^a)^\top\nabla V\|^2+
 \int [V(t,x+\gamma)-V(t,x)]^2\,\nu^a(dz). \tag{5}
\]

补偿项在 \(\mathcal L(V^2)-2V\mathcal LV\) 中抵消。有限幅 token、离散 reset、模态切换必须保留这样的 jump 项；没有小跳极限证明时，不得直接改称 Brownian noise。

### 有界停止 hazard

令一步以概率 pΔ 停止并取得状态确定的 payoff Gstop(t,x)，否则继续，并假设 λ 有界。条件混合的一阶均值和方差分别多出
\(\lambda(G_{\rm stop}-V)\Delta\) 与
\(\lambda(G_{\rm stop}-V)^2\Delta\)。
因此 (4) 的括号中再出现

\[
\lambda[(G_{\rm stop}-V)-\alpha(G_{\rm stop}-V)^2]. \tag{6}
\]

若停止收益本身随机，必须用对应的条件一、二阶 jump moment，不能把随机收益替成其均值后仍沿用 (6)。

自由停止是另一问题。相应形式应处理障碍 \(V\ge G_{\rm stop}\)，通常写成
\(\max\{G_{\rm stop}-V,\;V_t+\sup_a H^a(V)\}=0\)，还需边界与验证条件。不能在本稿“有界 λ、统一 O(Δ²)”假设内悄悄取 λ→∞ 并声称已证明自由停止的极限。

## 6. Entropic CE 的同限范围

定义 \(\mathrm{CE}_\eta(X)=-\eta^{-1}\log\mathbb E e^{-\eta X}\)。在上述光滑扩散条件下，一步局部展开给出
\(V+\Delta[V_t+\mathcal LV-\eta\Gamma(V)/2]+O(\Delta^2)\)。
因此 η=2α 时，其扩散风险项与 Cα 相同。这只是相应连续扩散极限的一阶匹配，不是两个有限步 functional 相等。

例如，强度 λ 的有限幅 jump d 产生的风险调整分别为

\[
\lambda(d-\alpha d^2)
\quad\hbox{和}\quad
\lambda(1-e^{-\eta d})/\eta.
\]

即使 η=2α，两者一般仍不同；有限 d 的三阶及更高项也以 O(Δ) 进入生成元。仅让时间步长趋于零不能删除这些有限幅跳跃项。

## 7. 条件收敛论证与共享网络边界

若某个足够光滑的候选解 v 已满足相应 PDE 和终端条件，且 (1) 在稳定域上的一步 defect 一致不超过 CΔ²，那么非扩张性给出

\[
e_n\le e_{n+1}+C\Delta^2,\qquad
e_0\le CT\Delta
\]

（T=NΔ）。这里的 C 是已假设的统一局部常数，不是由本项目当前数据自动取得。终端若有额外近似误差，还需加上该误差。此论证不构成一般非光滑 viscosity solution 的比较或收敛证明。

递归偏好的时间一致性也不等于所有节点都可以独立选动作。固定的有限共享 W,b 约束跨节点、跨状态甚至跨模态相关，是非 rectangular 的策略族。对每个节点独立取 supremum 得到的是更大的控制类，不能直接称为该共享网络的全局最优值。

若生成器或 encoder 参数 θ 在整条 rollout 内必须固定，可把 θ 作为常状态 \(\dot\theta=0\)，对固定 θ 分析分配控制，再在初始层研究
\(\sup_\theta V^\theta(0,E_\theta({\rm input}))\)。
这保留了共享约束，但并没有解决外层非凸训练。对真实多模态质量、未知错误率或随机源的结论也不能由下面的确定性标量菜单推出。

## 8. 唯一确定性验算菜单的解析目标

固定

\[
T=2,\quad c=3/4,\quad\delta=1/8,\quad\kappa=1/64,\quad r=0,\quad
N\in\{2,4,8,16,32,64,128,256,512,1024\},\quad\Delta=2/N.
\]

两条 law 均完整执行 N 次递归：

1. fixed：每一步均使用原 h(y)=9y/8+y³/64；
2. scaled：每一步使用 hΔ(y)=(1+δΔ)y+κΔy³。

N=2 时 Δ=1，两条精确 law 相同。任何数值实现都必须保留这一对照。

scaled 的连续参考是正解 \(y'(s)=-f(y(s)), y(0)=c\) 在 s=T 的值。由 z=y⁻² 得

\[
V_0=
\left[(c^{-2}+\kappa/\delta)e^{2\delta T}-\kappa/\delta\right]^{-1/2},
\quad 2\delta T=1/2. \tag{7}
\]

### Implicit Euler 的方向与误差上界

所有精确轨道保持在 [0,c]。令 F=f(c)、L=f′(c)。对连续的一步轨道从 x 出发，记终点 z，则

\[
x-z=\int_0^\Delta f(y(s))ds\ge\Delta f(z).
\]

所以 z≤gΔ(x)：implicit Euler 高于连续解。并且

\[
0\le g_\Delta(x)-z
\le\int_0^\Delta[f(y(s))-f(z)]ds
\le LF\Delta^2/2.
\]

最后一个不等式使用 f 在 [0,c] 上的 L-Lipschitz 性及
\(|y(s)-z|\le F(\Delta-s)\)。
由 gΔ 非扩张逐步累计，

\[
0\le Y_0^{\rm scaled}(N)-V_0\le TLF\Delta/2. \tag{8}
\]

本菜单中
\[
F=411/4096,\quad L=155/1024,\quad
TLF\Delta/2=\frac{63705}{2097152\,N}.
\]

fixed 则另保留严格正的解析上界 \(c(8/9)^N\)。即使 Q64 lower 变成 0，也只报告包围区间与解析正性，不把网格分辨率耗尽称为精确值为零。

## 9. 固定整数包围算法及明确计数

### 两条 law 的 Q64 完整递归

令 Q=2^64，所有 propagated endpoints 都存为整数除以 Q。每个 interval inverse 做 64 轮同步二分：一条 bracket 处理 lower target，另一条处理 upper target。每轮对两个 target 各作一次精确整数比较；没有 float、容差、近似根库或提前退出。

对网格点 m/Q、target=t/Q，比较多项式：

\[
\begin{array}{ll}
\text{scaled:}&(32N+8)mQ^2+m^3
                \;\le\;32N\,tQ^2,\\
\text{fixed:}&72mQ^2+m^3
                \;\le\;64\,tQ^2 .
\end{array}
\]

初始 bracket 为 [0,Q]。target≤c<1，故右端始终是严格上界。每个 endpoint bracket 最终宽 1 个 Q64 网格单位，并核对两端整数不等式；由 g 的单调性组合成整步 lo/hi。后续即使 lower 已为 0，仍执行该 N 的全部步骤。

固定菜单总步数为 \(2\sum N=4092\)；endpoint roots 为 8184；paired bisection rounds 为 261888；scalar midpoint comparisons 为 523776。保存全部 4092 个 propagated step intervals，最后每个 N 另存解析 bound、reference difference enclosure 和结论门。不能把“4092 次 interval inverse”含糊写成只有 4092×64 个 scalar comparisons。

### reference 的 exp 与 Q96 包围

exp(1/2) 只使用固定 65 项 \(S_{64}=\sum_{k=0}^{64}(1/2)^k/k!\)。令 term65 为下一项，则

\[
S_{64}<e^{1/2}\le
S_{64}+\frac{\mathrm{term}_{65}}{1-(1/2)/66}.
\]

尾界来自后续项比值均不超过 1/132。所有量以整数或 Fraction 保存。

令 D=(137/72)e^(1/2)−1/8，并由上述 exp 区间得到 [Dlo,Dhi]。在 Qref=2^96 上作固定 96 轮整数二分。对 midpoint m，同时检查

\[
m^2 D_{\rm hi}\le Q_{\rm ref}^2,\qquad
m^2 D_{\rm lo}\ge Q_{\rm ref}^2
\]

（将正分母移到右侧，只比较整数）。前者证明 m/Qref 是 reference 的下界，后者证明它是上界。若两者都不能判定，则输出 unresolved reference bracket，不增加 Taylor 项数、不延长二分、不另换菜单。正常完成时 bracket 宽恰为 2⁻⁹⁶，并核最终端点不等式。这里是固定 96 轮、192 个 midpoint square comparisons。

最终以包围区间独立核对 N=2 两 law 一致、scaled 高于 reference、以及 (8) 的数值包围符合解析界。fixed 同时保留 grid interval 与解析上界及 finite-N 正性，不报告浮点下溢形成的“0”。任何失败或预算前缀均保留为未完成，不预填成功数值。

### 资源与范围

只有 ROOT 审核后的一次固定执行。纯标准库；0 模型、0 LP、0 研究 R 模块、0 随机。工作 CPU≤10s / wall≤20s；封装 CPU≤12s / wall≤24s；alarm25s；RLIMIT_CPU(15,16)；AS128MiB；单核、nice≥15；总产物≤2MiB。启动阶段不得重设 HOME、home 或 CODEX_HOME。准备阶段不执行、AST、compile 或 import 该验算源。

## 10. HIA 的具体用途与未闭合事项

HIA 可以把以下内容作为显式合同：时间与 utility 单位、Δ 和真实经过时间、drift/diffusion/jump kernel、hazard 与自由停止的区别、terminal 与 stage 成本归属、共享 θ 的生命周期、预算、Cα 的共同区间门、hΔ inverse 及其导数。

例如 utility inverse 对 target 的导数为
\[
\partial g_\Delta/\partial z
=1/(1+\delta\Delta+3\kappa\Delta y^2).
\]
它能作为自动微分合同的一部分；law 的权重梯度还必须区分归一化概率、组质量与条件 law，不能遗漏归一化及 group mass 的导数。

这些合同有助于检查实现是否改变了模型。语言本身不会提供真实 forward dynamics、不会证明 PDE 比较原理，也不会消除跨节点共享网络的非凸优化。当前菜单只检验确定性尺度处理和包围算法；不新增真实多模态质量、实际 entropy、训练改进或全局最优的证明。

## 背景来源

[M1] Robert C. Merton, *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3(4), 373–413 (1971). [DOI](https://doi.org/10.1016/0022-0531(71)90038-X)。原论文扫描：[SFU PDF](https://www.sfu.ca/~kkasa/Merton_71.pdf)。本文仅用作连续时间控制、预算与生成元的背景。

[D1] Darrell Duffie and Larry G. Epstein, *Stochastic Differential Utility*, Econometrica 60(2), 353–394 (1992). [DOI](https://doi.org/10.2307/2951600)。作者站点原论文：[BU PDF](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本文仅用作递归效用与相应假设的重要性背景，不将本项目的 Cα 或 cubic scaling 归为该论文定理。

[S1] Suresh P. Sethi and Michael Taksar, *A Note on Merton's “Optimum Consumption and Portfolio Rules in a Continuous-Time Model”*, Journal of Economic Theory 46(2), 395–401 (1988). [DOI](https://doi.org/10.1016/0022-0531(88)90138-X)。[出版社记录与摘要](https://www.sciencedirect.com/science/article/abs/pii/002205318890138X)。已检索到原出版社摘要；本轮全文 PDF 打开失败，未声称全文阅读。摘要明确讨论部分 HJB 解的可行性与零财富边界问题，本文只据此支持边界验证不可省略的背景说明。
