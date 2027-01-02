# 确定性不应期与 Erlang phases：有限时弱误差及不可替代的读出

基线：`7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。本增量只研究有限指数 phases 替换确定不应期的误差；不替代 R19 精确确定年龄传播，不重写 multi_observation。

## 1. 已有成果与本次边界

R18 `STATEFUL_RESOLVENT_ZH.md` 已构造完整活动/物理年龄半群，证明 resolvent 随机观察时刻的时间误差；`SOURCE_MODEL_GREEN_WEAK_BOUNDS_ZH.md` 已讨论状态弱误差、尾部和预平滑。R19 `EXACT_TRANSIENT_KERNEL_ZH.md` 已有常数时钟的有限 Gaussian 和及原子年龄初态规则；固定基线 R19 目录只有理论/状态文件，没有运行源码或数值结果。

R5 `state_generator_20261230_r5/THEORY_ZH.md` 的活动首达计数级联保留确定 h 的平移，明确不是 Erlang 不应期。R12 `unified_cell_r12_20261031/native/NATIVE_ZH.md` 的有限模型则确有两段 Erlang 恢复态。它们不能因都用 CTMC 而继承彼此的物理延迟资格。multi_observation 研究同一隐藏态的多个离散通道，不是年龄传播或多 cell 共享预算。

| 对象 | 时间语义 |
|---|---|
| R18/R19 原过程 | 每次不应期严格持续 h |
| R18 resolvent 幂 | 随机化观察时刻，物理不应期仍确定 |
| m 个 rate m/h 指数 phases | 观察时刻固定，不应期变随机 |

## 2. 核心命题：有限活动模型的完整状态弱误差

固定有限活动集 S、reset 状态 a∈S。活动 i 以有限非负率 q_ij 跳至 j，以有限率 k_i≥0 触发事件并进入年龄0；年龄以物理速度1增长，到固定 h>0 返回 a。全部参数在本节固定。

状态空间为 S 与 [0,h] 的并，把年龄 h 与活动 a 粘合。记完整半群 P_t、生成元 A。连续函数的一个足够域类满足 f_R∈C¹[0,h]，f_R(h)=f_A(a)，f_R'(h)=(Af)_A(a)，其中
\[
(Af)_A(i)=\sum_{j\ne i}q_{ij}[f_A(j)-f_A(i)]+k_i[f_R(0)-f_A(i)],
\qquad (Af)_R=f_R'. \tag{1}
\]
逐段 Dynkin 公式验证此域；再要求 Af 满足同样条件便给 Dom(A²) 的足够域类。有限活动率及 h>0 保证非爆炸；连续年龄段与有限率跳变给出紧状态空间上的强连续 Markov 半群。这些条件不是任意终端读出的默认性质。

取整数 m≥1、δ=h/m。R_j（j=0,…,m−1）以率1/δ跳至 R_(j+1)，末相位跳至 a；其余活动率不变。记有限行生成矩阵 Q_m、S_m(t)=exp(tQ_m)，采样 Π_mf=(f_A, f_R(0),…,f_R((m−1)δ))，虚拟末节点 R_m=a。

Q_m 非对角元非负、行和0。对 ν≥max(−diag Q_m)>0，
\[
S_m(t)=e^{-\nu t}\sum_{r\ge0}\frac{(\nu t)^r}{r!}(I+Q_m/\nu)^r \tag{2}
\]
非负且保质量；ν=0 取恒等。这是精确实数性质，实际数值误差另计，不得末尾归一化掩盖失败。

**定理 1。** 对 f∈Dom(A²)，任意 T≥0，
\[
\boxed{\|S_m(T)\Pi_mf-\Pi_mP_Tf\|_\infty\le\frac{hT}{2m}\|A^2f\|_\infty.} \tag{3}
\]
范数覆盖全部活动初态和合法年龄节点；这不是对全部有界读出的统一算子范数界。

**证明。** 活动行缺陷为0；年龄行的唯一缺陷为
\[
[(Q_m\Pi_m-\Pi_mA)f]_{R_j}
=\frac1\delta\int_0^\delta(\delta-v)f_R''(j\delta+v)dv. \tag{4}
\]
末行也成立，因为 f_R(h)=f_A(a)。其模≤δ||f_R''||∞/2。域保持及 A²P_sf=P_sA²f 给 ||(P_sf)_R''||∞≤||A²f||∞。微分 s↦S_m(T−s)Π_mP_sf 得
\[
S_m(T)\Pi_mf-\Pi_mP_Tf
=\int_0^T S_m(T-s)(Q_m\Pi_m-\Pi_mA)P_sf\,ds. \tag{5}
\]
S_m 为收缩，故得(3)。没有假设连续与离散半群交换。证毕。

## 3. 非网格年龄与概率初态

z∈[jδ,(j+1)δ] 的质量以权重1−w、w送到相邻节点，w=(z−jδ)/δ；末节点为 a。记此正保质量投影 Γ_m，活动初态不变。线性插值余项使任意概率 μ 满足
\[
| (\Gamma_m\mu)S_m(T)\Pi_mf-\mu P_Tf |
\le\left(\frac{hT}{2m}+\frac{h^2}{8m^2}\mu(R)\right)\|A^2f\|_\infty. \tag{6}
\]
先用(3)，再对 P_Tf 的年龄读出使用局部误差 w(1−w)δ²||A²f||∞/2。节点初态的额外项为0。末格的一部分数值质量提前送到 a 是近似定义，不是实际提前释放；活动指示量不适用该界。清空年龄或每段重新从 R_0 开始不属于 Γ_m。

## 4. 与 R18 连续活动扩散的连接

R18 活动生成元为 (D∂xx−β∂x)/κ(x)，κ=s(1+ϑe^(−αx))，β,D,s,α,a,h>0、|ϑ|<1。只替换年龄边时，活动扩散仍连续，所得对象不是有限 CTMC；活动空间离散需要自己的误差证明。

相同结论可在以下明确合同下推广：u(s)=P_sf 在 s∈[0,T] 上具备逐段 Itô/Dynkin 所需的活动 C²、年龄 C² 正则性，满足后向方程及活动0→年龄0、年龄h→活动a的值匹配，且
\[
M_{2,T}=\sup_{0\le s\le T,\,0\le z\le h}|\partial_{zz}u_R(s,z)|<\infty. \tag{7}
\]
此时界为 δTM_(2,T)/2。对 phase 过程应用时间相关函数 Π_mu(T−t)：活动段后向方程恰好抵消，触界处的值匹配消除跳值，phase 跳变仅留下(4)。有限时间相位跳数可由 rate m/h 的 Poisson 计数控制；活动段定位后取极限，不隐藏无限 reset。

若已核对 f∈Dom(A²) 且上述 Dynkin 条件，则 M_(2,T)≤||A²f||∞，恢复(3)。Π_mf 未必属于近似扩散生成元的强域：活动0处的生成元迹会被差分替换。因此这里使用逐段 Dynkin，不误用“Π_mDom(A)包含于近似强域”。核心无附加 PDE 条件的定理是第2节有限活动模型；本节连续推广有明示条件，数值面板不代替这些条件或空间离散证明。

## 5. 可核验的非平凡读出

取活动读出0，年龄读出
\[
g(z)=64(z/h)^3(1-z/h)^3. \tag{8}
\]
它在两端的值、一阶及二阶导数都为0，满足第2节任意固定活动率的 Dom(A²) 条件，也符合 R18 所列足够边界匹配条件。令 w=z/h，g''=384w(1−w)(1−5w+5w²)/h²。临界点为1/2、(5±√15)/10，故 ||A²f||∞=24/h²。

节点初态的界为12T/(mh)，非网格正插值再加至多3/m²。这是事前推导的常数，不由面板误差拟合。

## 6. 强读出反例：质量守恒不等于物理状态正确

**A：出口时刻的 TV。** 原不应期出口时刻的律为 δ_h。m 段指数等待的和 H_m 为 Erlang，均值h、方差h²/m，有连续密度；集合{h}的概率分别为1和0，所以半总变差距离始终为1。

**B：同一固定时刻的活动质量。** 从年龄0开始，在 T=h 按退出后约定，原过程为活动a，活动概率1。phase 过程要在此刻活动，至少须完成第一次全部 phases，因此
\[
1-P(X_m(h)\text{ 活动})\ge P(H_m>h)
=\Gamma(m,m)/\Gamma(m)\longrightarrow1/2. \tag{9}
\]
Γ(m,m) 为上不完全 Gamma；极限由独立指数和的中心极限定理给出。提前释放后再次触界只能增大左边。活动指示在年龄h与活动a粘合点不连续，不属于(3)的域。

**C：直接网格嵌入的全状态 TV。** 从年龄0开始取 T=h/√2<h，原模型是年龄T的 Dirac。任何有限网格 jh/m 均不含T，近似支持与该原子不交，TV仍为1。

这些是全 m 的数学反例；数值面板只检查实现，不负责证明全局反例。另有硬预算差异：原模型 N_T≤1+floor(T/h)，正率 Erlang 循环链却对任意有限事件数都有在 T>0 完成的正概率。硬事件上限若属于任务合同，必须另加预算状态，不能从相同平均等待继承。

## 7. 参数切换与控制条件

设 h、a、活动状态空间及 phase 编号不变，仅活动率在有限预定段切换。第j段长度T_j、半群P_j和S_(m,j)；真实未来读出 g_j=P_(j+1)(T_(j+1))…P_L(T_L)f。

若逐段核对 g_j∈Dom(A_j²)，有序望远镜给
\[
\|S_{m,1}\cdots S_{m,L}\Pi_mf-\Pi_mP_1\cdots P_Lf\|_\infty
\le\sum_j\frac{hT_j}{2m}\|A_j^2g_j\|_\infty. \tag{10}
\]
每个近似前缀都是 Markov 收缩。不能把未来 g_j 换成原 f：不同生成元一般不交换，切换后端点导数匹配可能失效。即便 f 属于各原始域，也不足以推出 g_j 属于之前的域。

h、a 或边界变化时，先规定已有不应期的退出政策、是否保留进入时参数、phase 如何映射；否则不能用(10)。把 phase 速率随新操作时钟一起缩放还会改变物理不应期。

自适应控制和共享预算最优值不在此命题内。把误差传给 sup_policy 至少需要同一信息/动作/费用合同、可比较策略族及一致误差界；真实年龄反馈与仅观察 phase 编号不是天然同一策略族。固定策略一致性不推出一般 fully coupled FBSDE 优势。

## 8. 独立 oracle 与事前数值协议

取一个寿命 Exp(λ) 的活动状态，λ≥0；事件后等待确定h再返回。这是第2节的子模型，不声称其活动寿命等同 R18 Brownian 首达。fresh 活动初态的活动质量和年龄密度为
\[
A(t)=e^{-\lambda t}+\sum_{n\ge1:t>nh}e^{-\lambda(t-nh)}[\lambda(t-nh)]^n/n!, \tag{11}
\]
\[
r(t,z)=\sum_{n\ge1:t-z>(n-1)h}\lambda^n[t-z-(n-1)h]^{n-1}
 e^{-\lambda[t-z-(n-1)h]}/(n-1)!,\quad0\le z<h. \tag{12}
\]
它们直接来自 Gamma 活动等待卷积与确定平移。对(8)积分，展开 z^k=(T−v)^k 后只需有限不完全 Gamma 积分。以80位求值，不使用候选Q、矩阵指数或 phases。已有年龄先严格平移剩余时间；λ=0单列活动吸收。

另设 h=1、λ=m：完整 phase 链全速率相同，是长度m+1的有向 Poisson 环。其独立概率 oracle 为 P(X_t=j)=Σ_(r≡j mod m+1)e^(−mt)(mt)^r/r!，末尾正项使用明确几何上界。这检查候选指数传播，不是相同公式互相比较。

`PROTOCOL.json` 在执行前固定：3个模型、6个 phase 数、6个时刻、5个初态，540个平滑查询；12个环参照、18个释放反例、20项拒绝和1个零活动率控制。各层网格结果全部保留，不要求理论未保证的逐项误差单调。`RESULTS.json` 记录真实执行、源码/协议运行前后 SHA-256、完整行及成本。

面板全部通过：最大概率质量误差3.597122599785507e−14，最小概率0；独立环参照最大误差2.220446049250313e−16；确定延迟 oracle 的质量残差1.0542197943e−81。最大平滑误差从m=8的0.3026129536降到m=256的0.02127271019，不能把后者描述成已经达到高精度。释放指示反例的误差不趋于0。实际本地CPU 3.357316934秒、wall 3.012795400秒。

这些是普通浮点及高精度点值，非区间舍入资格。Poisson 尾界不包办数值舍入；没有GPU、HIA、传感器、生产owner或真实任务采用。有限面板不是全参数或全读出证明。

## 9. 接入决定与来源

R19 精确确定时刻核继续作为完整物理模型参考。有限 phase native 可作为自身合同的算子；若用来近似确定年龄，必须携带读出域、m/h/T、初始投影及活动空间误差账本。本文闭合一个具体弱误差命题和全 m 反例，不关闭完整多 cell 预算、非恒定时钟实现或全任务效果。

- [Hurtado, Kirosingh, J. Math. Biol. 79 (2019), 1831–1883](https://doi.org/10.1007/s00285-019-01412-w)，[作者预印本](https://arxiv.org/abs/1808.07571)：linear chain trick / phase-type 停留时间的已有归属；不认领 Erlang 链的新颖性。
- [Schnaubelt, Evolution Equations, 2026-03-19 作者讲义](https://iana.math.kit.edu/downloads/iana3/schnaubelt/Skripten/evgl-skript.pdf)：生成元域保持与变分公式；(3)的专门常数由本文给出。
- [Al-Mohy, Higham (2011)](https://eprints.maths.manchester.ac.uk/1591/1/alhi11.pdf)；[SciPy 1.17.0 expm_multiply](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.sparse.linalg.expm_multiply.html)：数值原语，不替代误差定理。
- [R18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/stateful_resolvent_20261231_r18/STATEFUL_RESOLVENT_ZH.md)；[R19 精确核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/stateful_linear_operator_20261231_r19/EXACT_TRANSIENT_KERNEL_ZH.md)。
- [R5 确定延迟级联](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/state_generator_20261230_r5/THEORY_ZH.md)；[R12 有限 phase native](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/unified_cell_r12_20261031/native/NATIVE_ZH.md)。
