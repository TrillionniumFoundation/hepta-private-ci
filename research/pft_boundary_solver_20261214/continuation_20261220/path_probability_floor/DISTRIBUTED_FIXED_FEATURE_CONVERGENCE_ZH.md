# 固定特征、固定乘子的分布式梯度聚合：条件收敛结论

2026-12-20（America/New_York）。这是标准强凸收缩、光滑下降与有界扰动分析在当前读出问题上的具体组合；不主张一般理论优先权。本文只交付证明与实现条件，没有运行分布式优化或模型，也不将现有一次 Gram/回拉的物理实验当作异步多轮训练验证。

## 1. 对象与共同版本条件

固定全部 target prefix、父完整 logits Z、可写词表集合、target 顺序、保持矩阵 P、度量 Q、数值/实数表示及 lift F。精确数学中，F 满足 PF=0、F^T Q F=I，A=HF，并取全局保护后的目标行空间，使原可达输出都有同输出且能量不增的表示。若 F 只是任意子空间，以下结论只关于该明确子空间问题。令 V∈R^(r×K)、U=FV，完整路径 NLL 为 ell(AV)。在**一个固定 mu≥0 的内问题**上研究

\[
f(V)=\tfrac12\|V\|_F^2+\mu\,\ell(AV).
\tag{1}
\]

每个 CE 使用同一完整词表分母。冻结组可压成一个 log-mass，但可写概率不能再单独归一化。

分布式执行必须满足以下明确条件：

1. 所有参与者绑定同一父状态、H/Z/P/Q、F/A、目标、词表、行/列划分及当前 mu。更换 mu 是新内问题，不得混收旧 mu 的梯度。
2. 逻辑状态 V_n 有唯一版本；一次更新被应用一次。同步时所有贡献使用 V_n；异步时每条贡献明确属于某个完整旧状态 V_s。由多个版本拼出的 logits、softmax 或梯度不自动等于“某个旧状态的梯度”。
3. 汇总覆盖全部已定义贡献并使用正确权重。漏掉一个 owner 或将求和改为平均，须计为误差或改变目标，不能默认为无影响。
4. 若安装原参数块，所有 U_j=F_j V 必须来自同一版本；混装不同版本不能继承 PU=0 或当前概率结论。
5. 梯度计算、量化、聚合和更新舍入若非精确，均须进入下文的误差上界。仅记录 dtype 或一个实际残差不等于已证明误差界。

共同状态可以由协调器或正确实现的 collective 维护；本文不证明通信系统、节点身份、故障恢复或共识机制本身满足这些条件。

## 2. 全词表 Hessian 界与可聚合贡献

设 p_t 为完整分母中的 K 个可写概率。对方向 D，

\[
\nabla f(V)=V+\mu A^T(p-Y),\qquad
\nabla^2 f(V)[D]=D+\mu A^T
[p\odot AD-p\odot\operatorname{rowsum}(p\odot AD)].
\]

完整 softmax 协方差 diag(p_full)−p_full p_full^T 的第 i 行绝对值和为 2p_i(1−p_i)≤1/2；它 PSD，故谱范数≤1/2。可写主子矩阵也满足同一界。于是

\[
I\preceq\nabla^2 f(V)\preceq L I,\qquad
L=1+\tfrac{\mu}{2}\|A\|_2^2.
\tag{2}
\]

f 强制趋于无穷并且 1 强凸，故唯一极小点 V_star 存在；g=∇f 为 L-Lipschitz。

下面两种分解都可得到共同版本上的正确 g。

**按目标行分片。** 行集合 I_j 不交且覆盖全部 T 行，选择 omega_j≥0、sum omega_j=1，令

\[
g_j(V)=\omega_jV+\mu A_{I_j}^T(p_{I_j}-Y_{I_j}),\qquad
L_j=\omega_j+\tfrac{\mu}{2}\|A_{I_j}\|_2^2.
\tag{3}
\]

则 sum_j g_j=g，且每个 g_j 的 Lipschitz 常数不超过 L_j。二次项只计一次，未归一化路径 CE 仍求和。

**按物理参数列分片。** 已有正确全局保护 lift 的情况下，令 B_j=H_j F_j，sum_j B_j=A。同样可定义

\[
g_j(V)=\omega_jV+\mu B_j^T D(V),\quad
D(V)=\nabla_W\ell(W)\big|_{W=AV},
\quad
L_j=\omega_j+\tfrac{\mu}{2}\|B_j\|_2\|A\|_2.
\tag{4}
\]

各端必须使用相同版本的全局 D(V)，不能各自对 B_j V 做 softmax。式 (4) 的局部映射不必分别是某个凸局部目标的梯度；下文只需要它们各自 Lipschitz 且和为 g。一般稠密 Q 的跨 owner 项须先正确进入 F/A，不可拆掉协方差交叉块。

记 L_sum=sum_j L_j。L_sum 是聚合误差分析的上界，可能比 L 松很多；这会直接影响陈旧更新的保守步长。

## 3. 同步精确与有界误差的收缩

选择固定步长 0<alpha≤1/L。精确梯度步映射 T(V)=V−alpha g(V) 的导数为 I−alpha Hessian；由 (2)，其谱在 [0,1−alpha]。沿两点间线段积分得到

\[
\|T(V)-T(W)\|_F\le q\|V-W\|_F,\qquad q=1-\alpha<1.
\tag{5}
\]

因此共同版本的精确聚合更新线性收敛。若实际更新为

\[
V_{n+1}=V_n-\alpha[g(V_n)+e_n],\qquad
\|e_n\|_F\le\epsilon_n,
\]

令 d_n=||V_n−V_star||，则

\[
d_n\le q^n d_0+
\alpha\sum_{s=0}^{n-1}q^{n-1-s}\epsilon_s.
\tag{6}
\]

证明只需应用 (5) 和三角不等式后递推。固定 epsilon_n≤epsilon 给 limsup d_n≤epsilon；epsilon_n→0 则 d_n→0。固定偏差一般留下非零误差下限，不能宣称精确收敛。更新向量本身的舍入若为 h_n，可并入梯度单位的误差 e_n−h_n/alpha。

还有一条更便于按残差控制的充分条件。若

\[
\|e_n\|\le\theta\|g(V_n)\|,\quad 0\le\theta<1,\qquad
0<\alpha\le\frac{1-\theta}{L(1+\theta)^2},
\]

则光滑下降引理给出

\[
f(V_{n+1})-f_\star
\le[1-\alpha(1-\theta)]\,[f(V_n)-f_\star].
\tag{7}
\]

证明：下降量至少 alpha(1−theta)||g||²−L alpha²(1+theta)²||g||²/2；按步长限制，它至少 alpha(1−theta)||g||²/2。1 强凸性给 ||g||²≥2(f−f_star)，得到 (7)。若有聚合梯度 g_hat 及已证明误差界 epsilon，可检验的充分资格是 epsilon≤theta||g_hat||/(1+theta)，因为 ||g||≥||g_hat||−epsilon。

## 4. 陈旧梯度：可检查误差与保守的有限延迟定理

考虑

\[
\widehat g_n=\sum_j g_j(V_{s_j(n)})+\xi_n,\qquad
V_{n+1}=V_n-\alpha\widehat g_n.
\tag{8}
\]

s_j(n) 属于一个完整共同状态，xi_n 包含非陈旧的计算/聚合/更新误差。局部 Lipschitz 性给出

\[
\|\widehat g_n-g(V_n)\|
\le\sum_j L_j\|V_{s_j(n)}-V_n\|+\|\xi_n\|
\le\sum_jL_j\sum_{t=s_j(n)}^{n-1}\|V_{t+1}-V_t\|+\|\xi_n\|.
\tag{9}
\]

若此可追踪上界满足第 3 节的绝对或相对误差资格，就继承对应结论。仅知道迟到几轮不能将误差设为零。

一个明确但非最优的充分条件为

\[
\max(0,n-\tau)\le s_j(n)\le n,\quad \|\xi_n\|\le\bar\epsilon,\quad
0<\alpha\le1/L,\quad \alpha\tau L_{\rm sum}^2<1.
\tag{10}
\]

tau 为固定非负整数。定义

\[
c=1-\alpha+\alpha^2\tau L_{\rm sum}^2<1,\quad
w=2\tau+1,\quad
R=\frac{(1+\alpha\tau L_{\rm sum})\bar\epsilon}
        {1-\alpha\tau L_{\rm sum}^2}.
\tag{11}
\]

启动时全部缓存属于 V_0，窗口中 n<0 的状态也约定为 V_0；令 D_0=||V_0−V_star||。恢复其它旧状态的任意历史需另计启动阶段，不直接套用本式。则

\[
\|V_n-V_\star\|
\le R+c^{\lfloor n/w\rfloor}\max(D_0-R,0).
\tag{12}
\]

bar_epsilon=0 时得到每 w 轮一组的线性收敛；固定非零误差只保证半径 R。误差界趋零时也得到精确收敛。该步长可能很保守，不声称最优异步速率。

**证明。** 令 M_n=max_{n−2tau≤t≤n}||V_t−V_star||。因 sum_j g_j(V_star)=0，前 tau 次更新满足 ||g_hat_t||≤L_sum M_n+bar_epsilon。由 (9) 和每步增量 alpha g_hat，

\[
\|\widehat g_n-g(V_n)\|
\le\alpha\tau L_{\rm sum}^2M_n+
(1+\alpha\tau L_{\rm sum})\bar\epsilon.
\]

再用 (5)，

\[
d_{n+1}\le(1-\alpha)d_n+
\alpha^2\tau L_{\rm sum}^2 M_n+
\alpha(1+\alpha\tau L_{\rm sum})\bar\epsilon.
\tag{13}
\]

无扰动时 d_{n+1}≤c M_n。每 w 次更新，旧窗口全部离开，窗口最大值至多乘 c。一般情形利用 R=cR+alpha(1+alpha tau L_sum)bar_epsilon，对 (d_n−R)_+ 作同样递推即得 (12)。趋零误差从任意晚时刻取尾部误差上界，再令其趋零即可。证毕。

实际 F64 若没有 xi 的可靠界，(10) 是待验证条件。无限迟到或缺失 owner 不满足此定理。

## 5. 原空间停止与固定 mu 的范围

有可靠聚合误差上界 epsilon 时，

\[
\|V-V_\star\|\le\|g(V)\|\le\|\widehat g\|+\epsilon,\qquad
f(V)-f_\star\le\tfrac12(\|\widehat g\|+\epsilon)^2.
\tag{14}
\]

前者由强单调性与 Cauchy–Schwarz 得到；后者由强凸二次下界取最小值得到。它们只证明固定 mu 内最优性。即使 g=0，仍可能 ell(AV)>a，a=−log rho；也可能 mu[ell(AV)−a]不为零。原始概率、互补性和 gap 仍须独立验收。

必须回拉后重算原 U、HU、PU、Q 能量与完整词表梯度。数值 lift 的舍入/截断、owner 版本错配、F32 写回不由约化 g 很小自动控制。reduced、完整 numerical-N grouped、原坐标驻点字段必须分开。

对任意 mu≥0、zeta，Q=C C^T、D=∇ell(HU)，原空间下界为

\[
B=E(U)+\mu[\ell(HU)-a]+\langle\zeta,PU\rangle
-\tfrac12\|C^{-1}[QU+\mu H^TD+P^T\zeta]\|_F^2
\le E^\star_{\rm equality}.
\tag{15}
\]

若允许 ||PU||_infinity≤epsilon_P，下界再减 epsilon_P||zeta||_1。候选满足全部原始约束时，其能量才是上界。普通 F64 gap 仍为数值诊断，本文未交付区间舍入证明。

变换 mu 时应开启新内问题版本，重新确定 L/L_j 并区分旧贡献；V 可以 warm start，但旧驻点结论不能沿用。当前 V2 使用 Newton-PCG；(5)–(13) 分析的是明示的梯度聚合算法，没有证明异步 Newton-PCG 收敛。

## 6. 多用户各自的完整轨迹约束与向量对偶

物理列分片与用户行分片是两个不同对象：

| 划分 | 每个参与者持有什么 | 必须共享/协调什么 |
|---|---|---|
| 当前两物理 owner 的参数列划分 | 同一设计的不同 H_j/P_j 参数列 | 全局保护投影、同一个目标与参数版本；属于模型并行 |
| 多用户/轨迹的行划分 | 不同 H_i/Z_i/target prefix 与各自完整序列目标 | 同一个 U，全部保护要求的全局共同空间，各用户原始概率限制 |

各用户若有 P_i，需要在全局 P=[P_1;...;P_J] 的共同保护空间里确定 F。分别求局部 ker(P_i) 再平均更新不保证全部保持。当前物理 case_03 的共享 33 行目标设计不能自动成为“每个用户有自己的轨迹”的实测证据。

固定 H^T H、H^T Y 通常不足以表示所有 V 处的 softmax 梯度或 Hessian。一个明确例子是：二分类、同一 target、父 logits 均零、只写 target；三行特征分别取 (0,1,2)，或 (1−1/sqrt(3),1−1/sqrt(3),1+2/sqrt(3))。两组 sum h=3、sum h²=5，故 H^T Y、H^T H 相同，但四阶矩分别为 17 和 17+8/sqrt(3)。sum log(1+exp(−h v)) 在零处的四阶导数为 −sum h⁴/8，因此两个完整 CE 函数不同。需要共同 V 上的梯度/HVP，或足以恢复每行几何与概率的更丰富设计。

固定 log-odds 边界 HU=R_target 后求平方残差，是已有另一条明确的线性/二次研究路线；不能把其固定统计量充分性转移给非线性 CE。若选择构造包含全部用户行的 target Gram，N=sum_i T_i 时会有 N×N 及跨用户块，存储/通信可能按 N² 增长。保留行数据、迭代聚合梯度可避免该完整 Gram，但仍有每轮通信及全局保护成本。

用户 i 的完整路径限制应写为

\[
L_i(V)\le a_i=-\log\rho_i,\qquad
L_i=\sum_{t=1}^{T_i}{\rm CE}_{it}.
\tag{16}
\]

sum_i L_i≤sum_i a_i 或平均 CE 预算一般允许一个用户超标而由别人补偿，不能替代 (16)。若人为选更强总预算，必须明说其保守性。两条轨迹在同一真实 prefix 要求不同下一 token，且各自 rho_i>1/2，则不可行：每条整路径概率不超过其该步条件概率，而两个不同 token 的概率和不能大于 1。此时不能假定严格可行 anchor 存在。

### 6.1 光滑对偶与内解敏感度

取 mu∈R_+^J，定义

\[
d(\mu)=\min_V\left\{\tfrac12\|V\|^2+
\sum_i\mu_i[L_i(V)-a_i]\right\},
\quad
b_i=\sqrt{2T_i}\|A_i\|_2,\quad B^2=\sum_i b_i^2.
\tag{17}
\]

每行 p−onehot 范数≤sqrt(2)，故 ||∇L_i||≤b_i，且 L_i 为 b_i-Lipschitz。每个内问题仍至少 1 强凸，唯一解记 V(mu)。

由 mu 内目标的强单调性，在 V(nu) 处有

\[
\|V(\mu)-V(\nu)\|
\le\left\|\sum_i(\mu_i-\nu_i)\nabla L_i(V(\nu))\right\|
\le B\|\mu-\nu\|.
\]

唯一内解与 Danskin 定理给出 ∇d(mu)_i=L_i(V(mu))−a_i，于是

\[
\|\nabla d(\mu)-\nabla d(\nu)\|\le B^2\|\mu-\nu\|.
\tag{18}
\]

这些结论在非负乘子域成立，不要求各内目标具有统一的上 Hessian 界；1 强凸的下界已足够。B=0 时所有限制不随 V 变化，应直接检查常数限制，下文的 1/B² 步长只用于 B>0。

### 6.2 有根据的乘子紧集

若有**已证明**严格可行的 V_bar，所有 a_i−L_i(V_bar)≥sigma>0，E_bar=||V_bar||²/2，则 Slater 条件给强对偶和最优乘子。任意 mu≥0 满足

\[
d(\mu)\le E_{\rm bar}-\sigma\|\mu\|_1.
\]

由于 d_star=E_star≥0，每个最优乘子都满足

\[
\|\mu_\star\|_1\le R_\mu:=E_{\rm bar}/\sigma.
\tag{19}
\]

所以投影到 C={mu≥0,||mu||_1≤R_mu} 不排除最优解。若没有严格可行 anchor，就没有这个紧集理由；任意拍定乘子上限只能是搜索预算。普通 F64 观测到的 slack 不自动是 sigma 的严格下界。

### 6.3 内层误差传到外层

若返回 V_hat 的真实内目标梯度范数≤eta，则强凸性给 ||V_hat−V(mu)||≤eta，因此

\[
\|(L_i(V_{\rm hat})-a_i)_i-\nabla d(\mu)\|\le B\eta.
\tag{20}
\]

另有损失评估误差 delta 时，总外层梯度误差上界为 B eta+delta。若内梯度本身只近似计算，其误差也必须加到 eta。

使用精确欧氏投影与固定 0<beta≤1/B²，
mu_(n+1)=Proj_C(mu_n+beta[∇d(mu_n)+e_n])。
令 D_C=diam(C)≤2R_mu、epsilon_n≥||e_n||，并取 bar_mu_N 为 mu_1,...,mu_N 的平均，则

\[
d_\star-d(\bar\mu_N)
\le\frac{\|\mu_0-\mu_\star\|^2}{2\beta N}
+\frac{D_C}{N}\sum_{n=0}^{N-1}\epsilon_n.
\tag{21}
\]

证明：对凸光滑 −d 使用投影最优性及下降引理，单步目标差至多
[||mu_n−mu_star||²−||mu_(n+1)−mu_star||²]/(2beta)+D_C epsilon_n；
求和并用 d 的凹性即得。误差可求和时仍为 O(1/N)；误差趋零时平均对偶目标收敛。固定误差只给非零上界。它不保证乘子唯一，也不保证每个原始模型点逐用户可行。

原空间多乘子下界仍为 (15) 的同一个强凸论证，只将 mu(L−a) 换为 sum_i mu_i(L_i−a_i)，驻点残差中的 mu H^T D 换为 sum_i mu_i H_i^T D_i；保留 <zeta,PU>。实际停止必须逐条检查 (16)、全局保护与这个原始问题的 gap。只有内问题收敛或对偶值变好，都不等于全部用户轨迹已完成。

## 7. 两用户独立局部最优后平均的严格反例

这是行分片反例。两个用户各有一个二分类 CE，唯一可写参数 v，mu=2。定义

\[
f_1(v)=\tfrac14v^2+2\log(1+e^{b_1-v}),\quad b_1=1-\log3,
\]
\[
f_2(v)=\tfrac14v^2+2\log(1+e^{b_2-v}),\quad b_2=2.
\]

全局目标 f=f_1+f_2 的二次项恰为 v²/2，没有重复 J 次。每个局部目标严格凸；直接代导数可知各自唯一最优为 v_1=1、v_2=2。平均参数为 v_bar=3/2。令 t=e^(1/2)>1，则

\[
f'(3/2)
=\frac32-2\left(\frac1{1+3t}+\frac{t}{1+t}\right)
=-\frac{(3t-1)(t-1)}{2(1+4t+3t^2)}<0.
\tag{22}
\]

因此平均值不是全局驻点，更不是全局最优。此例有合法固定读出实现：原 H 的两行为 (1,0)、(1,1)，P=(0,1)，Q=I，更新 U=(v,0)。父 target head 为 (−b_1,b_1−b_2)，冻结竞争者 head 为零，故两行恰有上述 CE。不是靠不一致的父 logits 制造的反例。

共同版本上正确聚合梯度符合前述定理；独立局部训练后平均权重需要另外的目标与误差分析。对参数列分片，局部保护零空间还可能删掉全局跨块抵消方向，已有全局 Gram 文档给出了另一个两 owner 反例。

## 8. 证据范围与实际实施距离

本文所用保护 lift、块度量和全局/局部投影差别，承接已发布的 [BLOCK_METRIC_PATH_PROBABILITY_GRAM_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9f32cca03f5e3aea141f96a92d5126ff4806a7/research/pft_boundary_solver_20261214/continuation_20261220/path_probability_floor/BLOCK_METRIC_PATH_PROBABILITY_GRAM_ZH.md)。Hessian 公式与独立审阅的 V2 helper SHA256 4c87485836b7639d0b24a218e398afd980c055f6228021e2955931e4ae6fde5e 一致；这里没有修改该源码或原 .95 协议。

证明同时列出了需要实际执行验证的条件：共同版本和完整贡献、全局保护、计算/聚合误差预算、实际延迟、每条原始轨迹、原空间停止及安装结果。有限时延的保守步长可能增加很多迭代；逐轮梯度通信也有成本。收敛结论不单独给出并行速度收益。

当前两物理参数 owner 的一次共享设计 Gram/回拉记录，没有验证不同用户轨迹、上述异步多轮更新或向量乘子外循环。本文件没有读取真实数组、没有执行数值或模型实验、没有放宽已有接受门。全网络表示学习、可变 backbone、一般非线性随机 FBSDE 参数场和全局训练成本仍在本文范围之外。
