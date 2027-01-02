# C2c：完整有限联合 law 的 Dirichlet-mixture 置信集合与精确实数极值

本增量推广 C2b 的二原子 likelihood mixture；不改写已经冻结的 C2/C2b 科学源码。
“精确”指下述有限维实数优化的解法，不表示 F64 结果具有有向舍入保证。
观察仍是同一原子中的 (reward, successor)，不能用两个边际代替。

## 1. 固定统计对象与 anytime 保证

预先声明 M 个 row。每个 row 有固定、完整的 K 个联合原子；真实概率 q 可在其中一些原子上为零。
每次 row 选择只能依赖结果产生之前的信息，条件于完整过去和所选 row 的下一原子 law 必须仍等于该 row 的固定 q。
这个条件允许自适应访问，不要求 row 之间独立。条件 kernel、状态语义、评分或支持改变后，不能继续套用旧 law。
在已覆盖、语义不变的有限状态中重选初态并不必然改变 kernel；相应例外见前一目录的训练准入附录。

每个 row 在数据之前固定 Dirichlet prior beta=(beta_1,...,beta_K)，每个 beta_i>0。
实现默认 beta_i=.5，也接受固定的正向量。不能看到零计数后删除原子或重设 prior。
设前 n 次访问的计数为 N_i，sum N_i=n，定义多元 Beta 函数

\[
B(\beta)=\frac{\prod_i\Gamma(\beta_i)}{\Gamma(\sum_i\beta_i)},\qquad
E_n(q)=\frac{B(N+\beta)}{B(\beta)}\prod_i q_i^{-N_i}.
\]

0 次计数对应的因子约定为 1；正计数配 q_i=0 时 E 为无穷。

**命题 C2c-1。** 对真实 q，E 在可预测 row 访问过程中是初值为 1 的非负超鞅；q 位于 simplex 内部时是鞅。
因此以概率至少 1-alpha，全部 row 和全部已达到的访问次数同时满足

\[
q_j\in\mathcal C_{j,n}=\{q\in\Delta_{K_j}:\log E_{j,n}(q)\le\log(M/\alpha)\}.
\]

**证明。** 对固定替代 law u，每次访问该 row 时，似然比增量为 u(X)/q(X)。
在真实 q 支持上，其条件期望为 sum_{i:q_i>0}u_i<=1；q 内点时为 1。
未访问该 row 时增量为 1。对预定 Dirichlet prior 积分，Tonelli 定理保持非负超鞅性质，积分恰为上式。
Ville 不等式给一个 row 的任意时刻越界概率至多 alpha/M；再对 M 个 row 求并集。证毕。

n=0 时集合是完整 simplex，不能伪造一个经验中心。当前数值接口显式拒绝空 row，由调用者选择声明的 full-simplex/fallback。
先验混合与 Ville 是经典统计构造，相关一手资料为 [Howard 等，Annals of Statistics 2021](https://doi.org/10.1214/20-AOS1991)。
本增量不声称创造了 confidence sequence，也不声称该 prior 达到最优的 log log n 速率。

## 2. 与 reverse-KL 球的等价关系

n>=1 时，p_i=N_i/n 是经验 law，不能换成平滑 posterior 均值。
令 ell=log B(N+beta)-log B(beta)，则

\[
\log E_n(q)=n\,D(p\Vert q)+\log E_n(p),\qquad
r_n=\frac{\log(M/\alpha)-\ell+\sum_{N_i>0}N_i\log(N_i/n)}{n}.
\]

因此 C={q in simplex:D(p||q)<=r_n}。
混合 likelihood 不超过最大 likelihood，故 log E_n(p)<=0，半径在实数算术中非负。
KL 的方向是经验 p 到候选 q；零计数坐标在约束求和中贡献零，但其候选质量可以为正。
在它们之间分配质量会减少 seen 总质量，所以不代表未见原子免费获得质量。
K=1 时 simplex 只有一点，公式和极值均退化正确。

该事件控制整个 law，因此同时涵盖所有有限 continuation v 和全部相应 payoff r_i+v(s'_i)，包括同数据拟合的 v。
这不允许改写实际条件 kernel 后继续复用旧计数，也不解决未知自然输出完整支持问题。

## 3. 线性矩的完整 KKT 解

给定 p、r>=0、有限 y，考虑

\[
\max_{q\in\Delta_K}\sum_iq_i y_i
\quad\text{subject to }D(p\Vert q)\le r.
\]

记 S={i:p_i>0}、U 为未见坐标，m=max_{i in S}y_i，u=max_{i in U}y_i；U 为空时 u=-infinity。
有限 KL 要求所有 seen q_i>0。

r=0 时只能 q=p。r>0 时，小量均匀混合可给严格可行点，因此可以使用凸优化的 KKT 充分性。
若所有 seen payoff 都等于全局最大值，p 已最优，不必打满 KL；这正是可能出现的 lambda=0 退化情形。
其他情形中 lambda>0，KL 约束活跃，stationarity 给

\[
q_i=\frac{\lambda p_i}{\nu-y_i}\ (i\in S),\quad
\nu>m,\quad\nu\ge u;
\qquad q_i>0\ (i\in U)\Longrightarrow y_i=\nu.
\]

这是必要的 unseen 对偶约束。忽略它会产生不合法的最优解，尤其是零次观察的高指数矩坏原子。

定义

\[
A(\nu)=\sum_{i\in S}\frac{p_i}{\nu-y_i},\quad
B(\nu)=\sum_{i\in S}p_i\log(\nu-y_i),\quad H(\nu)=B(\nu)+\log A(\nu).
\]

### 3.1 seen payoff 非恒定

归一化 seen-only 解为 q_i=p_i/[(nu-y_i)A(nu)]，其 KL 恰为 H(nu)。
记 A2=sum p_i/(nu-y_i)^2，则

\[
H'(\nu)=A(\nu)-A2(\nu)/A(\nu)
=-\operatorname{Var}_p[(\nu-y)^{-1}]/A(\nu)<0.
\]

H 在 nu 从 m 的右侧到无穷时从无穷严格降到 0。
因此 r>0 有唯一 seen-only root nu0>m。

- 若无 unseen，或 nu0>=u，则 q_seen 归一化、q_unseen=0，lambda=1/A(nu0)。
- 仅当 u>m 且 r>H(u) 时，unseen 最大原子激活。此时 nu=u，令

\[
t=\exp[H(u)-r],\quad
q_i=t\frac{p_i/(u-y_i)}{A(u)}\ (i\in S),\qquad
\sum_{i\in U}q_i=1-t.
\]

将剩余质量放在任一个 y_i=u 的 unseen 原子即可。
该解的 KL 为 r，lambda=exp(B(u)-r)，满足全部 KKT 条件，因而全局最优。
r=H(u) 时 t=1，两分支连续；u=m 且 seen 非恒定时，任意有限 r 都不会给 unseen 正质量。

### 3.2 seen payoff 恒定为 c

若 u<=c，直接返回 p，最优值为 c。包括所有 payoff 恒定、unseen 与 seen 并列最大、以及单点完整支持。
若 u>c，给定 seen 总质量 t 时，KL 至少为 -log t，等号在 q_seen=t p 时成立。
所以 t=exp(-r)，余量 1-t 给最大 unseen 原子。这也是 H(u)=0 的边界公式。
多个 unseen 并列最大时，最优质量分配不唯一；实现确定地选择其中一个。

最小线性矩由对 -y 求最大值再取负获得，因而相同边界处理同时覆盖上下方向。

### 3.3 独立手算的转支锚点

p=(1/2,1/2,0)、y=(0,1,2) 时，r*=log(3/(2 sqrt(2)))。
r<=r* 时 q_2=0，q_1=(1+sqrt(1-exp(-2r)))/2；这里下标从零开始。
r>r* 时 t=exp(r*-r)，q=(t/3,2t/3,1-t)，最优值为 2-4t/3。
测试包含 r* 左右各 1e-8 与等号，不以通用优化器的状态码替代这个解析锚点。

## 4. Entropic 上下值与稳定数值实现

固定 eta>0，x_i=r_i+v(s'_i)。最小 CE 等价于最大 exp(-eta*x) 的线性矩，最大 CE 等价于最小该矩。
因此上节算法直接给出整个 confidence set 上的实数精确上下值。
eta=0 或 eta<0 不属于此接口；常数 payoff 对任何 law 的 CE 都等于该常数。

对偶求根采用 log d，其中 d=nu-max_seen y，而不是先形成 nu 再相减。
令 Delta_i=max_seen y-y_i，用 logaddexp(log d,log Delta_i) 计算 log 分母。
大 d 时用等价的 log1p(Delta_i/d) 去掉公有 log d，降低抵消误差。
用对数权重重建 q；t 接近 1 时，以 -expm1(log t) 计算 unseen 剩余质量。
若 seen 正质量下溢或实际 KL 残差超过数值门限，明确拒绝，不能返回违反有限 KL 的点质量。

线性 payoff 先相对 max-seen 平移并缩放，而非相对全局最小值平移；后者可能在巨大 unseen 值面前抹去 seen 内部差异。
小 risk span 使用 expm1；较大 span 使用 exp，避免把不同小正指数矩都舍入成 expm1 的 -1。
当前指数矩 profile 拒绝 eta*(max x-min x)>700 的范围，并拒绝非恒定 payoff 的 subnormal risk span 或 subnormal/归零的概率加权指数增量。
后一个拒绝修复了独立审阅发现的反例：eta=最小正 subnormal、p=(.5,.5)、x=(0,1) 时，先乘概率后除 eta 会错误返回 0。
仅检查 risk span 还不够：极小概率会使加权矩下溢，即使 risk span 已是 normal。
测试另含概率 1e-16、payoff 5e15、eta 为最小 subnormal 的反例。当前实现拒绝这些输入，不静默替换成风险中性目标。

小对偶差异的 KL 用中心化 log-denominator 的 expm1 余项计算，避免两个大对数相减。
当中心化幅度小于 .01 时，代码使用 exp(t)-1-t 的八阶多项式；实数单项截断余量至多 exp(.01)*.01^9/9!，约 2.8e-24。
该截断量没有与中心化、求根和浮点舍入误差合成为总体效用误差界，不能把多项式计算说成机器精确值。
实现还限制整数计数 n<=2^52、检查概率归一化与有限数值。
这些数值域检查与回归测试不是有向舍入证明。机器结果不能自动写为原生总体误差保证。

## 5. 独立 oracle 的资格与保留失败

测试直接把 simplex、reverse-KL 约束和线性目标交给 SciPy 的通用受约束优化器，未把本算法的对偶根作为 oracle 初值。
为避免 seen q 接近零处的不必要奇异，加入 KL 本来蕴含的坐标下界

\[
q_i\ge\exp\{[\sum_jp_j\log p_j-r]/p_i\},\qquad p_i>0.
\]

SLSQP 的 success 状态并不充分：初轮实际出现了可行但明显次优的结果。
oracle_first_failure.json 保留首个 8 原子实例；oracle_followup_failure.json 保留后续另一实例。
测试未放宽 4e-7 的值误差要求，而是加入独立 trust-constr 内点法及精确约束 Hessian，并保留全部求解器状态、可行性、barrier 参数与目标值。
进一步用二原子 Beta 根、三原子解析转支和常数/单点边界交叉验证。

## 6. 实验与不能据此关闭的部分

预先固定种子 721010/721011。覆盖诊断为 256 条序列、每条 4096 次访问，四个 row 的完整支持大小为 2/3/4/5；
row 由已观察质量和 25% 探索选出，真实 law 含稀有事件与零概率坐标。
alpha=.05 是每条序列全部 row 与时刻的预算；有限模拟失败数照实保留。

多原子风险比较固定 K=3/4/5、四个样本数、三个坏概率和每条件 64 次 multinomial 计数重复。
经验策略、旧 TV 原语与 Dirichlet 策略共用同批计数；报告真实 outcome law 下的 root CE、conditional regret 与置信集合 misses。
计数是充分统计量模拟，不是实际生成数百万个自然输出。
固定 prior 的完整 law 集可能仍很保守，统计性能不要求优于所有 baseline。

本工作不处理未知/连续自然支持、未声明状态、静默 drift、选择性保留结果或改写后的模型 law。
只在完整固定支持与固定条件 kernel 的 profile 内，才可沿用前一目录的全 continuation、多步上下界和 actor 准入推论。
