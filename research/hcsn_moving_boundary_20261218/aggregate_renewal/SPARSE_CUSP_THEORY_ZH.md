# 固定宏折点的 cusp 校正聚合表示与伴随推导

本文在 [未修正聚合恒等式](THEORY_ZH.md) 上保留已经实现的平方根 cusp 权重，不用数值上“看起来为零”的系数决定状态结构。这里先给出数学构造；实现与新资格需另行冻结，本文没有运行数值实验。

## 1. 受限边界族和精确性范围

固定均匀时钟 t_n=nh、整数不应期 d>=1、空间网格 y 与权重 w。选固定宏节点

\[
0=s_0<s_1<\cdots<s_{K+1}=N,\qquad S=\{s_1,\ldots,s_K\}.
\]

宏参数 theta_l 是这些节点的边界高度。令 b=H theta 为各宏区间内的线性插值。真实算术中，a_n=mu-(b_{n+1}-b_n)/h 在每宏区间恒定，所以

\[
\beta_j=\frac{\gamma}{\sigma}(a_{j-1}-a_j),\qquad
\gamma=2\sqrt{2/\pi},\qquad \beta_j=0\quad(j\notin S).
\]

两端 beta_0=beta_N=0。S 是模型结构，不能取为当前浮点数组的 nonzero(beta)：某个宏折点当前两侧斜率相同仍需保留它的状态与导数。

结论是原 cusp 有限求积映射在该宏参数族上的实数算术恒等。它不是任意 N+1 个独立边界节点的同维替代，也不是对连续 renewal 方程新增的误差证明。已获资格的 cusp 仍定义时间误差基准。

在浮点实现中，先插值 b 再差分可能在宏区间内部产生 O(machine epsilon/h) 的微小漂移差，因此与“先算宏斜率再重复”不逐位相同。实现必须明确采用哪种有限运算图；与旧插值输入的比较要实际记录强度、计数、宏梯度差。不得把经验小阈值截断 beta 宣称为无误差稀疏化。

## 2. 原 cusp 递推

记 E_m 为平方根函数在 m 个网格间隔上的积分减梯形误差，E_0=0，其他 E_m>0。原已冻结算子为

\[
J_i=f_i^0+\sum_{j=0}^{i-d-1}
 [h+\beta_j E_{i-d-j}]J_jR_{j+d,i},\qquad J_0=0.
\]

R_{k,i} 是 t_k 释放的 reset 点源在 t_i 的首达密度，i>k；它与所有群共享日历时间上的核 K_n 和段末通量向量 f_n。校正计数为

\[
C=\sum_{i=0}^N c_iJ_i,\qquad
c_0=c_N=h/2,\qquad c_i=h+\beta_i E_{N-i}\ (0<i<N).
\]

以下 J 一律是这个已经校正的 J，不能在基密度里使用未修正 J。

## 3. 一个基密度加 K 个结构校正态

基密度 p_n 和未修正聚合相同地排除恰在 t_n 释放的原子，p_0=0。定义 e_n=hJ_{n-d}（n>=d，否则零）。设 k_j=j+d、A_j=beta_j J_j。

每个 j∈S 分配一个带符号的校正密度 z_n^j。在 n<=k_j 时 z_n^j=0；恰在 n=k_j 将点幅 A_j 注入，之后传播。对 n=0,...,N-1：

\[
J^{base}_{n+1}=(p_n\odot w)^Tf_n+e_nf_n(x_r)
 +\mathbf1_{n=0}f_n(x_0),
\]

\[
p_{n+1}^T=(p_n\odot w)^TK_n+e_n k_n(x_r)^T
 +\mathbf1_{n=0} k_n(x_0)^T.
\]

每个结构校正态的段末通量为

\[
q^j_{n+1}=\begin{cases}
0,&n<k_j,\\
A_j f_n(x_r),&n=k_j,\\
(z_n^j\odot w)^Tf_n,&n>k_j,
\end{cases}
\]

对应状态更新为

\[
(z_{n+1}^j)^T=\begin{cases}
0,&n<k_j,\\
A_j k_n(x_r)^T,&n=k_j,\\
(z_n^j\odot w)^TK_n,&n>k_j.
\end{cases}
\]

最后合成

\[
J_{n+1}=J^{base}_{n+1}
 +\sum_{j\in S:k_j\le n}E_{n+1-k_j}q^j_{n+1}.
\]

A_j 在激活时只使用已算出的 J_j，因为 k_j=j+d>j。不存在当前 J 与自身的代数环。

**证明。** 线性传播给出 q_i^j=A_jR_{k_j,i}。基态的同一归纳给出 J_i^{base}=f_i^0+h sum_{j=0}^{i-d-1}J_jR_{j+d,i}，这里允许任意已经得到的 J 序列。加上 K 个校正通量，正好恢复原式。再按 i 归纳，唯一的因果序列 J 和最终 C 均相同。若 k_j>=N，该结构态对窗口内 J 无贡献，可以省略它的密度存储，但 beta_j 对计数的直接作用仍需保留。

## 4. 伴随：零幅状态也有非零导数

令 L=u^T J+eta C。初始化

\[
\lambda_i=u_i+\eta c_i,\qquad
\bar\beta_j=\eta J_jE_{N-j}\quad(j\in S),
\]

所有终态密度伴随为零，因为当前接口只输出 J 与 C。从 n=N-1 逆序处理：基态的伴随完全使用未修正聚合公式，当前段的上游 s=lambda_{n+1}，释放伴随回传 lambda_{n-d}+=h bar_e_n。

对已激活的校正态 j，令

\[
s_j=\lambda_{n+1}E_{n+1-k_j},\qquad v_j=\bar z_{n+1}^j.
\]

当 n>k_j：

\[
\bar z_n^j=w\odot(s_j f_n+K_nv_j).
\]

其 a_n 和 sigma 贡献是

\[
g_\xi^{j,n}=s_j(z_n^j\odot w)^T\partial_\xi f_n
 +(z_n^j\odot w)^T(\partial_\xi K_n)v_j.
\]

当 n=k_j，点幅和距离的伴随为

\[
\bar A_j=s_j f_n(x_r)+k_n(x_r)^Tv_j,\qquad
\lambda_j\mathrel{+}=\beta_j\bar A_j,\qquad
\bar\beta_j\mathrel{+}=J_j\bar A_j,
\]

\[
\bar x_r\mathrel{+}=A_j[s_j\partial_x f_n(x_r)
 +(\partial_xk_n(x_r))^Tv_j],
\]

且 a_n、sigma 的点源贡献为 A_j[s_j partial_xi f_n(x_r)+(partial_xi k_n(x_r))^T v_j]。n<k_j 时没有校正态链。

即使 beta_j=0，导致 A_j=0 且该态所有前向值为零，bar_A_j 通常仍非零，所以 bar_beta_j=J_j bar_A_j 必须计算。这正是按当前 beta 非零点动态删状态会出错的地方。允许跳过某些为零的数值乘法，但不允许删除这个结构方向的反向路径。

收集核通量的 g_a 后，对每 j∈S 加入 beta 的链：

\[
\bar a_{j-1}\mathrel{+}=\gamma\bar\beta_j/\sigma,
\qquad \bar a_j\mathrel{-}=\gamma\bar\beta_j/\sigma,
\qquad \bar\sigma\mathrel{-}=\beta_j\bar\beta_j/\sigma.
\]

再传到宏参数。宏区间 l 的持续时间 Delta_l=(s_{l+1}-s_l)h，区间内 a=mu-(theta_{l+1}-theta_l)/Delta_l，所以令 G_l=sum_{n=s_l}^{s_{l+1}-1}bar_a_n：

\[
\bar\theta_l\mathrel{+}=G_l/\Delta_l,
\quad\bar\theta_{l+1}\mathrel{-}=G_l/\Delta_l,
\quad\bar\mu=\sum_n\bar a_n.
\]

这与先构造全部边界梯度再乘 H^T 在实数算术中一致。beta 的直接 mu 链抵消。x0 仍是独立于边界的相对 margin，若外部改用绝对初始值，需在外部显式接 x0=A0-b0 的链。

## 5. 空间、时间和数值域

每步有至多 K+1 个密度行共享一个 M×M 核，稠密算术量 O((K+1)NM²)，完整反向保存 O((K+1)NM)，局部核/partials 工作区 O(M²)。K固定且远小于N时，可避免原所有 cohort 的 O(N²M²) 时间和 O(N²M) 反向存储；K随N线性增长时该优势消失。并行的行矩阵运算可能改变常数，实际速度必须另测。

这是完整窗口表示，不是已经实现的跨窗序列化或常量内存反向。没有支持可训练宏节点位置、时钟、不应期或二阶导数。也没有引入近似 sum-of-exponentials 来压缩 E_m。

z^j 可以为负，是数值校正态，不是概率分布。不能对它直接套用非负概率质量解释。严格正的实际校正权重保证原式的非负 J；组合实现还需检查有限性、输出非负性与取消误差，并规定自己的局部空间求积门。原逐 cohort 的接受域、mass diagnostics 和未修正 active_mass 不自动继承。

权重门可以利用 E_m 单调：若 beta_j<0，最危险的是该 j 在当前固定窗口的最大群龄；beta_j>=0 则 h+beta_jE_m>=h。固定 profile 和严格正权重内点才适用上述普通导数，不对拒绝决策求导。

## 6. 实现前的最低资格

1. 在相同宏参数点，分别比较旧 cusp 的 J、C、宏梯度 H^T grad_b 及 x0/xr/mu/sigma 梯度；报告两种浮点构图产生的差。
2. 所有宏参数和物理参数分别有限差分，覆盖有重置、无重置、平直 beta=0、有正负 beta、首次可达重置和小 N。
3. 显式确认平直 beta=0 时校正边界链不被删除，无重置时直接计数 beta 链仍存在。
4. 保留实际权重负值拒绝、固定结构索引与预算拒绝、终态/配置导数范围；现有 cusp 精度资格不能自动作为新实现资格。
5. 正确性通过后，再做随机顺序、单线程、包含输入构造成本的成对性能比较。不得把数组公式称为进程 RSS，也不得把单算子时间称为全网训练优势。

本稿没有新增实测速度或资格通过声明；它把 cusp 精度修正与稀疏边界参数化放到同一个明确的可实现数学表示中。


## 7. 可选实现：保留归一化的结构 cohort

带符号态也可写成 z_n^j=A_j rho_n^j，其中 rho_n^j 是从 t_{k_j} 的单位 reset 原子出发、只受既定日历核影响的非负密度。这个定义在 A_j=0 时仍成立：rho 独立计算而不是除以 A_j。所有结构 j 都保留，不能因为 A_j=0 而跳过其 rho。

该实现的校正通量为 A_j E_{i-k_j} R_{k_j,i}；base 仍使用已经校正的 J。好处是每个额外状态都可使用非负局部空间求积检查，不需要把带符号 z 当概率。它仍不自动恢复旧所有 cohort 的完整累计误差门。

反向可令 alpha_j=0。逆序每段、每个活跃 j 先累加 alpha_j+=lambda_{n+1} E_{n+1-k_j} R_{k_j,n+1}，并对该归一化 cohort 通量施加 s_j=lambda_{n+1} E_{n+1-k_j} A_j 的上游；rho 的 kernel/点源伴随按普通单 cohort 处理。到 n=k_j 完成当前通量与点源的贡献后，执行 lambda_j+=beta_j alpha_j、bar_beta_j+=J_j alpha_j。因为此后逆序步骤早于释放，alpha_j 已收集所有未来 J 对 A_j 的依赖，且 lambda_j 尚待处理，顺序正确。

归一化点源对 xr/a/sigma 的局部导数不再额外乘 A_j：A_j 已包含在 s_j 及从未来传回的 rho 状态伴随中。若再乘一次会重复。直接 count 的 beta 上游仍从第 4 节初始化；sigma 的 beta 链和宏参数映射不变。该形式在平直 beta=0 时所有 rho 伴随可以为零，但 alpha_j 仍由未乘 A_j 的 R 通量得到非零值，保留关键的 beta 方向导数。

两种实现有同样的渐近时间和磁带大小。归一化版本对每个结构 cohort 保存局部诊断的成本为 O(KNM)，不改变主密集核算术的 O((K+1)NM²)。应在代码冻结前选定一种形式，并让协议明确它的实际存储、求积门和舍入图。
