# 任意折点 cusp 记忆的正指数表示

本稿研究每个细网格边界都可训练时的压缩路线。**只有推导，尚无实现、数值资格或加速结论。** 指数记忆不是新的一般方法；本稿的对象是本仓平方根求积修正及其完整参数链。

## 1. 精确积分与正求积

已有误差为

\[
E_m=h^{3/2}\sum_{l=0}^{m-1}\frac1{6(\sqrt l+\sqrt{l+1})^3},\qquad E_0=0.
\]

用分部积分得到sqrt(t)=(2sqrt(pi))^(-1) integral_0^infty (1-exp(-st))s^(-3/2)ds。在每个单位区间先取积分减端点平均，再求和，得到

\[
E_m/h^{3/2}=\int_0^\infty w(s)(1-e^{-ms})ds,
\quad w(s)=\frac{L(s)}{2\sqrt\pi s^{3/2}},
\quad L(s)=\tfrac12\coth(s/2)-1/s.
\]

每段指数项为e^(-ls)[(1+e^(-s))/2-(1-e^(-s))/s]，括号由凸性非负；除以1-e^(-s)即L(s)，Tonelli交换成立。

0<L(s)<1/2，且[NIST DLMF 4.36.3](https://dlmf.nist.gov/4.36.E3)的coth部分分式展开给L(s)=2s sum_(k>=1)1/(s²+4pi²k²)<=s/12。因此w可积，c=integral w>0有限，E_m递增到h^(3/2)c。

固定s_l>0、omega_l>0、r_l=exp(-s_l)，定义

\[
\widehat E_m=h^{3/2}\sum_{l=1}^L\omega_l(1-r_l^m).
\]

此序列非负单调且Ehat_0=0。节点权重属于固定数值profile，不依赖边界、mu、sigma。截断到[a,b]时有

\[
\int_0^a w(s)(1-e^{-ms})ds
\le\min\{\sqrt a/(12\sqrt\pi),\ ma^{3/2}/(36\sqrt\pi)\},
\]

\[
\int_b^\infty w(s)(1-e^{-ms})ds\le1/(2\sqrt{\pi b}).
\]

给定有限N和epsilon_E>0，取m<=N并乘h^(3/2)控制E的尾部，再对紧区间上有限多个连续函数用正求积，存在有限L使max|Ehat_m-E_m|<=epsilon_E。这里只证明存在性，不保证小L、对数复杂度或速度收益。小s的L公式有相消，大s的exp可能溢出，稳定实现仍须验证。

## 2. L+1个状态实现近似权重

本节密度方程的向量w是空间求积权重，与上一节积分权重函数w(s)不同。

原Volterra系数为[h+beta_j E_(i-j-d)]J_j R_(j+d,i)。令Omega=sum omega_l，事件j在k=j+d释放的通道幅度为

\[
A_{0,j}=(h+h^{3/2}\Omega\beta_j)J_j,
\quad A_{l,j}=-h^{3/2}\omega_l\beta_jJ_j.
\]

0号使用原核K_n和flux f_n；l号每段的核、flux均乘r_l。不可达释放为零，0号r_0=1且仅n=0加入初始x0点源，其余状态初始为零：

\[
(p^l_{n+1})^T=r_l[(p^l_n\odot w)^TK_n+A_{l,n-d}k_n(x_r)^T],
\]

\[
q^l_{n+1}=r_l[(p^l_n\odot w)^Tf_n+A_{l,n-d}f_n(x_r)].
\]

J_(n+1)=sum_l q^l_(n+1)，所有释放幅度都用此已修正J。事件j在i的合计系数恰为

\[
h+h^{3/2}\beta_j[\Omega-\sum_l\omega_lr_l^{i-j-d}]
=h+\beta_j\widehat E_{i-j-d}.
\]

除Ehat外没有再加近似。计数取chat_0=chat_N=h/2，内部chat_i=h+beta_i Ehat_(N-i)。各状态可有符号，不能逐通道当概率密度；整体权重须满足严格正内点并控制相消。

稠密时间O((L+1)NM²)、完整反向历史O((L+1)NM)、核工作区O(M²)。L大时可能无收益。固定宏折点方案是受限参数族上的精确表示；本稿对任意细边界采用近似，不能混称。

## 3. 完整释放伴随

损失uᵀJ+eta C对应初值lambda=u+eta chat、bar_beta_i=eta J_i Ehat_(N-i)（内部点）。每通道的flux和下一密度上游都乘r_l，物理核偏导保持相同因子。设释放点幅伴随为bar_A_(l,j)，则

\[
\lambda_j\mathrel{+}=(h+h^{3/2}\Omega\beta_j)\bar A_{0,j}
-h^{3/2}\beta_j\sum_l\omega_l\bar A_{l,j},
\]

\[
\bar\beta_j\mathrel{+}=h^{3/2}J_j[\Omega\bar A_{0,j}
-\sum_l\omega_l\bar A_{l,j}].
\]

beta=0也不能删除结构反向路径。再施加beta=(gamma/sigma)(a_prev-a_next)的边界、sigma链。s_l、omega_l、h、不应期固定；改为可训练量须补导数及误差目标。

## 4. 条件前向与梯度误差界

同一核表上的原/近似Volterra矩阵为T/That，非零元仅在i-j>=d+1。G=floor(N/(d+1))给T^(G+1)=That^(G+1)=0。记S=sum_(k=0)^G T^k，Shat同理，有J=S f0、Jhat=Shat f0及精确恒等

\[
\delta J=\widehat S(\widehat T-T)J.
\]

令rho=max_i sum_(j<i-d)|R_(j+d,i)|，B=max|beta_j|。若max|DeltaE_m|<=epsilon_E，则

\[
\|\delta J\|_\infty\le
\left(\sum_{k=0}^G\|\widehat T\|_\infty^k\right)
B\rho\epsilon_E\|J\|_\infty.
\]

这是带问题规模的条件界，不是统一精度保证。计数有

\[
|\widehat C-C|\le\|\widehat c\|_1\|\delta J\|_\infty
+NB\epsilon_E\|J\|_\infty.
\]

N代替内部节点数N-1只是保守界。若B>0且B epsilon_E小于原所有实际权重的最小值，对应近似权重仍正；B=0另行处理。运行时仍须直接检查权重和浮点域。

对物理坐标theta，E和Ehat固定，令D=partial_theta J、Dhat同理。初始f0相同，精确有

\[
\delta D=\widehat S[(\partial_\theta\widehat T-\partial_\theta T)J
+(\partial_\theta\widehat T)\delta J+(\widehat T-T)D].
\]

Delta T_theta含(beta_theta DeltaE)R及beta DeltaE R_theta。因此值系数拟合精度不会自动证明全梯度精度；还需核/系数导数的规模和完整原cusp VJP对照。

## 5. 固定有限指数数目不能覆盖无限群龄

s映到r=exp(-s)后，w(s)ds成为(0,1)上有连续正密度的有限正测度nu。尾序列c-E_m/h^(3/2)=integral r^m nu(dr)。任意非零多项式p满足integral p(r)^2 nu(dr)>0，所以任意阶Hankel矩阵都严格正定。

固定L项指数和的Hankel秩至多L，与上面的任意阶正定性矛盾。因此不受限群龄下不存在固定有限L的精确指数表示。这只排除有限指数/有限维线性时不变记忆表示，不是所有算法不可压缩的证明。

有限窗口可以用足够多节点匹配矩，但L可能随N增长，不能由此推断渐近加速。后续应先冻结误差目标、节点构造和资格面板，再评价实际节点数与网络预算。本稿没有新增实验。
