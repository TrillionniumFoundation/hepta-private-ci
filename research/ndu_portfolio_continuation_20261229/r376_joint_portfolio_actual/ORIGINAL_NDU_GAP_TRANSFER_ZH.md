# 固定六例：单调扩展的终点 gap 何时也约束 original NDU

状态：SOURCE_ONLY，纯推导。此附注不修改外层 V2 科学源、owner、菜单或偏好参数；没有新增风险评价、平方根、优化更新、模型或 provider 调用。实际六例是否完成，仍以其正常运行原件为准。

## 1. 来源和问题边界

对应 Root 外层 V2 九件包 1bef117e6d1493a7deac94bfad6e0e05528515df（62549 B / SHA256 39743971d2360dd14c57a2b741f597b1f34eb05b13df485272e2eece0d5114c7）内 FIXED_PORTFOLIOS.json（2071 B / af17565f5234bf18d73d752e673142dfe2d03f94a80594c31d9f2639142d3176），portfolio_reference.py 与 portfolio_checks.py。各例是固定有限 joint law 和同情景 random_cost，没有从 marginal 唯一恢复 joint law，没有新训练。

对同一 p、beta>=0、delta>0，写
F0(Y)=E_pY-beta*delta*(sqrt(1+Var_p(Y)/delta)-1)，
Fbar(Y)=min_{q>=0, sum q=1} [E_qY+Psi(chi2(q||p))]，
其中 Psi 和可行 chi2 球与已证明的单调扩展完全相同。共同有限 portfolio 目标为
J0(alpha)=F0(Xalpha-c)-kappa*||alpha||²/2，
Jbar(alpha)=Fbar(Xalpha-c)-kappa*||alpha||²/2，
alpha 在同一 probability simplex。生成 p、X、c 固定；alpha 是同情景输出暴露权重，不是名义 p 或 adversarial q。

已有无约束/有约束对偶给 F0(Y)<=Fbar(Y)。若
qfree_i=p_i[1-beta*(Y_i-mu)/sqrt(1+v/delta)]>=0
对所有正 p_i 成立，则两者相等。

## 2. 终点转移定理

设同一可行 alpha_hat 有已证明上界
sup_alpha Jbar(alpha)-Jbar(alpha_hat)<=G。
若 alpha_hat 的 qfree 非负，则
sup_alpha J0(alpha)-J0(alpha_hat)<=G。

证明：对所有可行 alpha 有 J0(alpha)<=Jbar(alpha)，在 alpha_hat 两者相等。依次取上确界和相减即可。该证明不要求旧点的 qfree 非负，也不要求沿优化路径始终原目标相等。

更一般，令 D(alpha)=Jbar(alpha)-J0(alpha)>=0。无终点相等时仅能说 original gap<=G+D(alpha_hat)。D 不能未经计算当作 0。两个端点的真实 original 改善满足
J0(new)-J0(old)
=Jbar(new)-Jbar(old)-D(new)+D(old)。
因此若 new 点相等，任何已证严格 Jbar 改善都至少同量改善 original；不能从此断言每个中间更新都在优化原梯度。

本菜单的共同二次费用在两个目标中完全相同，故不影响这一比较。若另行在整个 J 上施加同一严格递增 H^{-1}，最优点排序保留；要将 gap 数值转成 H^{-1} 后的 gap，还需相关区间 H'>=m>0，才能给 G/m。该外层不是本菜单实际执行内容；若费用在 H 的另一侧，须重新按真实顺序定义目标。

## 3. P00、P01、P04、P05：全 simplex 原目标已经相同

P00 的 beta=0，F0=Fbar=均值。

P01、P04、P05 都为 p=(1/2,1/2)、beta=delta=1。任意有限两原子 payoff 可写 Y=(mu+d,mu-d)，v=d²，则
qfree=(1/2)[1-d/sqrt(1+d²), 1+d/sqrt(1+d²)]。
因为 |d|<sqrt(1+d²)，每个权重严格正。random_cost 的两种相反方向仍在 Y=Xalpha-c 内，不能从 risk 中抽掉；但不影响这条任意有限两原子证明。

所以这四例的整个 simplex 上 J0=Jbar；任何成功得到的 G 都已是同一 original 静态目标的全局 gap 上界，不需要额外 scalar root 或原目标重跑。

## 4. P03：固定联合读出域也在 original 相等域内

冻结数据：
p=(1/10,1/5,3/10,2/5)，beta=1/2，delta=1，
E_p X=(-13/10,-2,-19/10,-11/10)，E_p c=1/4。

令 d_i(alpha)=Y_i-E_pY。它在 simplex 上仿射，四行的四个顶点值完整如下：

| 原子 | alpha=e1 | e2 | e3 | e4 | 最大值 |
|---|---:|---:|---:|---:|---:|
| 0 | -33/20 | 41/20 | 19/20 | -17/20 | 41/20 |
| 1 | 3/20 | -3/20 | 7/4 | -41/20 | 7/4 |
| 2 | 29/20 | -37/20 | 1/20 | 1/4 | 29/20 |
| 3 | -3/4 | 19/20 | -23/20 | 21/20 | 21/20 |

因此所有 alpha、所有原子均有 |d_i|<=41/20。

对任一 0<p_i<1，由其余原子的加权均值为 -p_i*d_i/(1-p_i)，Cauchy 或条件方差非负给
v>=p_i*d_i²/(1-p_i)>=d_i²/9。
于是
beta²*d_i²-v <=(1/4-1/9)*d_i²
<=(5/36)*(41/20)²=1681/2880<1。
所以 beta²*d_i²<1+v。正 d_i 的 qfree 条件严格成立；负 d_i 自动成立。P03 的整个实际 affine readout simplex 都满足 F0=Fbar。

这个结论使用完整 joint p、X 和随机费用相关结构；并不是对任意四原子 Y 的全空间单调声明。名义概率下界的全空间条件在这里并未被偷偷假定。

## 5. P02：路径目标不同，但成功终点可严格转移

本例 p_i=1/4、X=-4I、c=0、beta=3、delta=1、kappa=1/8。所有 alpha 的 E_pY=-1。Fbar<=均值，且 ||alpha||²>=1/4，因此
Jbar(alpha)<=-1-1/64=-65/64。
alpha_star=(1/4,1/4,1/4,1/4) 时 Y 恒为 -1，达到上界。共同二次项给 kappa 强凹，所以已证 gap G 还给
||alpha-alpha_star||² <=2G/kappa=16G。

若这例实际达到冻结 G<=2^-20，则平方距离 <=2^-16。因为
d_i=-4*(alpha_i-1/4)，
有
beta²*d_i² <=9*16*||alpha-alpha_star||² <=9/4096<1。
因此成功终点的 qfree 全部严格正；更直接地 beta*|d_i|<=3/64，故其 density 至少 61/64。终点必满足 J0=Jbar，无需新增风险求解或 sqrt。定理 2 随即把同一个 G 转移为 original 全局 gap。

必须保留路径差异：冻结初点 alpha=e1 给 Y=(-4,0,0,0)、mu=-1、v=3，原无约束 qfree=(11/8,-1/8,-1/8,-1/8)。此处 original 与单调扩展确实不同。上述终点结论不把已发生的扩展梯度路径改写为原目标路径，也不声称 original 风险在所有任意 continuation 值上单调。

## 6. 对现有 once-run 与整体目标的含义

如果已冻结六例正常运行均达到其 global gap，六个终点都具有同样的 original 静态 portfolio gap 上界：P00/P01/P03/P04/P05 在整个固定可行域内相等；P02 由实际成功 gap 加强凹距离推到终点相等。该推论可从已保存的完全相同原件验证，不需要增加第七个案例、额外原目标求根或重新优化。

若任一例停在 GRID_STALL、VALUE_IMPROVEMENT_UNRESOLVED、UPDATE_BUDGET 或保存失败，本附注不将其改成成功。对于 P02，只有明确达到所用 gap 范围才适用上述终点条件；更大的实际 G 可另按原不等式检查，不回填未知值。

这里闭合的是有限固定 joint law、同情景输出权重、给定随机费用和共同二次项的静态问题。它不证明真实多模态生成 law 已校准、不代表 encoder/decoder 参数的全局最优、不补足真实硬件费用，也不解除 original 非单调风险下的动态 Bellman/policy 问题。后者仍需全动作共同有效域或明确采用单调扩展的新动态目标。
