# 漂移跳变的时间平方根尖点与求积修正

本备忘独立核对 root 提出的局部展开及修正公式。模型保持已有
[calendar-time renewal](../REFRACTORY_RENEWAL_CLOSURE.md) 的确定性连续边界、
正扩散、正初始/reset margin、正固定不应期设定。以下结论不包含一般随机反馈边界，
也不把有限面板观察提升为全域二阶收敛定理。

## 1. 跳变后的局部通量

相对坐标上的漂移在 t_k 从 a_- 跳到 a_+，扩散率 sigma>0 保持不变。
假定跳变前的活动密度在吸收边界具有展开

\[
p_k(y)=cy+dy^2+O(y^3),\qquad y\downarrow0.
\]

旧段的 Fokker–Planck 方程为 p_t=-a_-p_y+(sigma²/2)p_yy。
因 p(t,0)=0，且 reset 源位于正距离 x_r，边界处的左侧兼容条件给
d=a_-c/sigma²。出界通量是 J_k=(sigma²/2)c。

新段局部首次触达密度为

\[
f(y,a_+,\sigma,h)=\frac{y}{\sigma\sqrt{2\pi h^3}}
\exp\!\left[-\frac{(y+a_+h)^2}{2\sigma^2h}\right].
\]

将旧密度对该密度积分，令 y=sigma*sqrt(h)*z，使用
integral z² exp(-z²/2) dz=sqrt(pi/2)、integral z³ exp(-z²/2) dz=2，得到

\[
J(t_k+h)=\frac{\sigma^2c}{2}
+\sqrt{\frac2\pi}\,\sigma(\sigma^2d-a_+c)\sqrt h+O(h)
=J_k+\beta_kJ_k\sqrt h+O(h),
\]

\[
\boxed{\beta_k=2\sqrt{2/\pi}\,(a_--a_+)/\sigma.}
\]

O(y³) 余项产生 O(h) 通量；离边界固定距离以外的旧质量因 Gaussian 因子
给指数小项。新段内在正 x_r 处注入的有界强度，对 h→0 的通量也为指数小量，
所以不会增加另一个 sqrt(h) 系数。该论证要求节点两侧的经典边界正则性与
有界注入；任意输入密度只有 p(0)=0 并不足以自动满足 d=a_-c/sigma²。

漂移增加时 beta<0，通量在右侧以负平方根项下降；漂移减少时符号相反。
初始 x_0>0 时 t=0 的通量为零且指数平坦，因此 beta_0=0。

## 2. 平方根的精确梯形误差

设步长 Delta>0，m 为非负整数。定义 E_m 为 integral_0^(m*Delta) sqrt(t)dt
减去该均匀网格复合梯形值，则 E_0=0，且

\[
E_m=\Delta^{3/2}\sum_{\ell=0}^{m-1}
\frac1{6(\sqrt\ell+\sqrt{\ell+1})^3}.
\]

单格证明：置 a=sqrt(l)、b=sqrt(l+1)，b²-a²=1，则
2(b³-a³)/3-(a+b)/2=(b-a)²/[6(a+b)]=1/[6(a+b)³]。
各项为正，因此 E_m>0（m>0）且随 m 增加。

首项为 1/6。对 l>=1，由 (a+b)²>=4ab，

\[
\frac1{6(a+b)^3}\le\frac1{24}\left(\frac1a-\frac1b\right).
\]

因此 m>=1 时有更强的上界

\[
E_m\le\Delta^{3/2}\left(\frac5{24}-\frac1{24\sqrt m}\right)
<\frac{\Delta^{3/2}}4.
\]

计算正项累加，不通过两个大的 integral/trapezoid 数值相减获得小误差。

## 3. Volterra 积分里的修正系数

不应期 r=d*Delta。记 R(s+r,t) 为在 s+r 释放、从正 reset margin 出发，
于 t 首次触达的密度。强度方程为

\[
J(t)=f_0(t)+\int_0^{t-r}J(s)R(s+r,t)ds.
\]

对固定 t_i，在内节点 t_j<t_i-r 附近，要求 R(s+r,t_i) 连续且局部 Lipschitz。
正 reset margin、正剩余期限和有限漂移跳变给出该正则性；释放时间跨越漂移节点
最多产生分段时间导数变化，不会自行产生同型 sqrt 尖点。
于是被积函数的右侧 leading sqrt 系数为
alpha_{j,i}=beta_j*J(t_j)*R(t_j+r,t_i)。

对被积函数减去每个 alpha_{j,i}*sqrt((s-t_j)_+) 后用复合梯形，再把这些
平方根的积分精确加回，代数上恰为

\[
J_i=f^0_i+\sum_{j=0}^{i-d-1}J_jR_{j+d,i}
\left[\Delta+\beta_jE_{i-d-j}\right].
\]

两个梯形端点的实际贡献为零：J_0=0，释放年龄为零时 R=0。
修正仍是严格下三角递推，因 d>=1，所有所需 J_j 均已算出。
这不是将整条强度近似为单个平方根函数；平方根只是显式消去的局部首项。

均值的同型修正为

\[
\mathbb E N_T\approx\operatorname{Trap}(J)
+\sum_{k=1}^{M-1}\beta_kJ_kE_{M-k},\qquad T=M\Delta.
\]

若保留完整余项正则性、所有节点对齐且有稳定性估计，可以进一步研究误差阶。
此处的 O(h) 局部展开本身不构成全局二阶证明；准二阶图形或几个精化比也不足以
补足该证明。正式面板只记录误差、精化变化和相对未修正方法的结果。

## 4. 正性与数值域

由 E_m<Delta^(3/2)/4，充分正权重条件为

\[
\max_k(-\beta_k,0)\sqrt\Delta<4.
\]

在该条件下，Volterra 权重和均值的内部权重均严格为正。由于 f0、R 非负，
J 也由递推保持非负，修正均值非负。端点的均值权重仍为 Delta/2。
这是正性的充分条件，不是必要条件；实现同时记录该条件并直接检查所有实际
使用的 Volterra/均值权重，出现负权重即拒绝，不截断或改动 beta。

检查 Volterra 最小权重不必保存整张权重矩阵。固定 j 后 E_m 单调，beta_j<0
时最小权重出现在最终 i=M；beta_j>=0 时权重至少为 Delta，而 j=0 给权重 Delta。
因此存在 reinjection 项时，最后一行已确定全局最小权重。无 reinjection 项时
单独检查均值权重，不能借空的 Volterra 求和忽略负的计数权重。

## 5. wrapper 的范围

新模块复用既有 transport 的首次触达 cohort 表及其质量域拒绝，不修改旧算法。
输出修正 J、均值以及明确标注的对照/权重诊断；不把旧强度计算出来的 active mass、
refractory mass 或 count identity 作为新强度的独立守恒证书。
旧 `renewal_vjp` 对旧离散映射的梯度不能直接当作此修正映射的梯度。
本次没有 Monte Carlo 重跑，也没有性能优势声明。

该思路属于显式消除局部奇异首项的求积修正，本备忘不作原创优先权声明。
