# 从已含真值的child区间到条件伴随种子误差

本附录给出可直接交实现的有限数学界，不执行任何solver/VJP，不声称已取得实际误差数值。只讨论固定本次policy、hard表、节点连接、精确p和归一化切向Dp的条件图；若真实primitive导数、概率或参数路径另有误差，必须单独计入。

## 1. q种子对child值的全域稳定界

固定p、h>0和β>0，令q(v)、q(w)分别为G+的最优概率。则

\[
\|q(v)-q(w)\|_1\le\beta\|v-w\|_\infty.             \tag{A1}
\]

该式不要求q支持固定；p零坐标固定为零并在其正支持上论证。β=0时q=p，左侧0。

**证明。** 令P(q)=hβ−h√(β²−D_p(q)/h)。在散度球内部，τ=√(β²−D/h)≤β，并有

\[
\nabla^2P(q)=\frac1\tau\operatorname{diag}(p_i^{-1})
 +\frac{rr^\top}{h\tau^3},\qquad r_i=q_i/p_i-1.
\]

因此P至少是1/β强凸，使用加权范数||x||²_{p^{-1}}=Σx_i²/p_i。两个最优点均严格在球内；在连接它们的线段积分此Hessian界。将两份最优变分不等式相加，得

\[
\beta^{-1}\|\Delta q\|_{p^{-1}}^2
 \le-\langle v-w,\Delta q\rangle
 \le\|v-w\|_\infty\|\Delta q\|_1
 \le\|v-w\|_\infty\|\Delta q\|_{p^{-1}},
\]

最后使用Σp=1的Cauchy–Schwarz。除以非零范数，或单独处理Δq=0，得到(A1)。证毕。非负约束的活跃边界不妨碍这两个变分不等式。

## 2. 本profile全支持盒内的law种子界

设v、w均在宽度M的同一闭区间内，||v−w||∞≤η，且两点及其连线处G+=G0。使用THEORY式(7)的未截断g代表，有

\[
\|g(v)-g(w)\|_\infty\le C_g\eta,
\qquad C_g=1+2\beta M+\frac{\beta M^3}{4h}.          \tag{A2}
\]

**证明。** 两均值之差≤η，所以中心化坐标差≤2η，而各中心化坐标绝对值≤M。将向量当作p上的随机变量，标准差均≤M/2，差向量的标准差≤η；故

\[
|\operatorname{Var}_p(v)-\operatorname{Var}_p(w)|
\le(\operatorname{sd}(v)+\operatorname{sd}(w))
       \operatorname{sd}(v-w)\le M\eta.
\]

令s_v=√(1+Var(v)/h)，则|s_v−s_w|≤Mη/(2h)，且s_v,s_w≥1。中心化平方差≤4Mη。因此

\[
\left|\frac{(v_i-\mu_v)^2}{s_v}
       -\frac{(w_i-\mu_w)^2}{s_w}\right|
\le4M\eta+\frac{M^3\eta}{2h}.
\]

代入g的定义即得(A2)。证毕。该常数是保守上界，不声称最佳。

本profile M=17/16。因此flow h=1/4、β=1/2时C_g=21809/8192，initial h0=1/2、β0=1/4时C_g=55089/32768；q界分别为η/2和η/4。它们只用已证合法值盒，不由观测到的两点斜率估计。

如果选取区间中的一个seed值w，且已知真正child值v∈[l,u]，可以取η=max_i max(|w_i−l_i|,|u_i−w_i|)。只有[l,u]本来合法含真值且与已证明盒相容时，此η才是数学误差界；仅有solver打印的“残差小”或两个近似点不能替代包含关系。

## 3. 固定方向的有限图传播

设在一个flow节点：p和Dp[d]精确；实际child导数D_i有已知界max|D_i|≤K；实现采用合法seed点w计算准确q_hat、g_hat，child导数近似满足|D_hat_i−D_i|≤E_i，child值误差≤η。则使用同一精确α有

\[
|D\widehat F-DF|
\le\alpha^{-1}\left[
\sum_i\widehat q_i E_i+\beta\eta K
       +C_g\eta\|Dp[d]\|_1\right].                \tag{A3}
\]

证明：在式(14)中加减q_hat·D，三角不等式和(A1)–(A2)直接给出。q_hat是概率，第一项≤max E_i。若q_hat/g_hat自身另有数值包络误差，应加其乘子误差，不能用(A3)默默忽略。

reset节点无折扣，故在真实reset total derivative已正确关联的前提下继承E_reset；origin/carry VJP近似误差须另外加入。Stop条件表导数为0；若声明full hard质量导数，则必须使用该质量接口自己的误差界。

初始节点使用相同(A3)，α=1、p=ν、Dp=Dν，同时使用q0加权的两根误差与直接law误差。这给出 finite-rank 的逆拓扑加和，不要求无限时域范数收缩。

## 4. 本附录没有自动资格化的量

本附录没有提供：K的实际统一值、真实q.step/ActiveStep/kernel/projection VJP误差、机器概率词对理想状态的误差、hard边界margin、策略切换梯度或world-model偏差。只有在上述输入界全部真实成立时，才能将(A3)累计结果作为THEORY式(23)中的ε_g的一部分。

当前双门式(24)可先独立实现：严格新U区间和旧paidJ完整原词验收不要求proposal拥有已核定的真梯度误差。这使代码能够诚实产生候选、接受或HOLD，同时把“全图真梯度资格”保留为明确的另一项工作。
