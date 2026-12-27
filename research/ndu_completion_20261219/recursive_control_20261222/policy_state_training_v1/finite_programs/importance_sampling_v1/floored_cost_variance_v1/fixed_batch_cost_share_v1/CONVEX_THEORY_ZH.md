# 固定批量训练采样：成本份额上的凸化与全局误差界

## 1. 需要求解的实际目标

[训练目标接合](../TRAINING_OBJECTIVE_ALIGNMENT_ZH.md) 对固定批量 n 推导了单步平滑下降效率下界：

\[
\frac{M_{\mathrm{grad}}^2}
 {2L_f C(q)[S(q)+(n-1)M_{\mathrm{grad}}]}.
\]

在该明确的训练更新、无偏性、条件独立性与步长选择前件下，所需采样问题为

\[
\min_{q\in\mathcal Q}\Gamma_D(q),\qquad
\Gamma_D(q)=C(q)[S(q)+D],
\quad C(q)=\sum_i c_iq_i,\quad S(q)=\sum_i A_i/q_i,
\quad D=(n-1)M_{\mathrm{grad}}\ge0.
\]

本文允许更一般的给定 D≥0。设分支数为 N，A_i≥0、c_i>0、l_i>0，
\(\Lambda=\sum_i l_i<1\)，且
\(\mathcal Q=\{q:q_i\ge l_i,\ \sum_iq_i=1\}\)。
所有量在本次抽样前固定。n 是训练批量，N 是分支数。

原成本乘方差定理的参数 M≥0。固定批量目标形式上对应 M=−D，
不能直接交给原参数合同下的求根器。本节给出独立的全局凸化。

## 2. 成本份额的可逆变换

定义

\[
t_i=\frac{c_iq_i}{C(q)},\qquad
d_i=\frac1{c_i},\qquad
H(t)=\sum_i d_it_i.
\]

则 \(\sum_i t_i=1\)、\(H(t)=1/C(q)\)，逆变换为

\[
q_i=\frac{d_it_i}{H(t)}.
\]

探索下限恰好变为线性不等式：

\[
\mathcal P=
\left\{t:\sum_i t_i=1,\quad t_i\ge l_ic_iH(t)\right\}.
\]

把不等式乘 d_i 后求和得到 \(H\ge\Lambda H\)，所以 H≥0。
若 H=0，则所有 t_i≥0、总和1、d_i>0 又给 H>0，矛盾。
因此 H>0，且所有 t_i>0，逆变换处处有定义。

这里 \(\mathcal P\) 为正坐标内的紧凸多面体。事实上，

\[
\frac{c_il_i}{c_{\max}}\le t_i,\qquad
\frac1{c_{\max}}\le H(t)\le\frac1{c_{\min}}.
\]

证明：q 的成本是 c_i 的凸组合，因而 \(C(q)\in[c_{\min},c_{\max}]\)。
正向映射满足全部不等式；反向映射满足 q 的下限和单位总量。
两映射互为逆。也可从下面的显式顶点描述直接得到紧性与正坐标下界。

令 \(B_i=A_ic_i\)。目标恰好成为

\[
\boxed{F_D(t)=\sum_i\frac{B_i}{t_i}+\frac{D}{H(t)}
        =\Gamma_D(q(t)).} \tag{1}
\]

这一步不近似、不改变探索下限，也不丢掉批量引入的均值平方项。

## 3. 全局凸性与唯一性

对正坐标 t，

\[
(\nabla F_D(t))_i=-\frac{B_i}{t_i^2}
                   -\frac{D\,d_i}{H(t)^2},
\]

\[
\boxed{\nabla^2F_D(t)
 =2\operatorname{diag}(B_i/t_i^3)
  +\frac{2D}{H(t)^3}dd^\top\succeq0.} \tag{2}
\]

因此 (1) 在 \(\mathcal P\) 上是可微凸优化问题，必有全局最优解。
任一满足凸一阶最优条件的可行点就是全局最优点。

如果所有 A_i>0，则 Hessian 正定，F_D 严格凸，全局最优 t 及其对应 q 唯一。
因为 \(t_i\le1\)，还可使用强凸常数

\[
\mu=2\min_i B_i>0.
\]

如果某些 A_i=0，保留凸性及以下误差界，但不预先承诺唯一性。
例如全部 A_i=D=0 时，每个可行点都最优；全部 A_i=0、D>0 时，
目标等于 D C(q)，相同最小成本的零贡献分支可以产生多个最优分布。

## 4. 线性最小化只需要 N 个显式顶点

令 \(R=1-\Lambda>0\)，原可行集顶点为

\[
q^{(j)}=l+Re_j,\qquad
C_j=\sum_i c_il_i+Rc_j,\qquad
t^{(j)}_i=\frac{c_iq^{(j)}_i}{C_j}.
\]

有精确恒等式

\[
\boxed{\mathcal P=\operatorname{conv}
              \{t^{(1)},\ldots,t^{(N)}\}.} \tag{3}
\]

证明：若 \(q=\sum_jw_jq^{(j)}\)，\(w_j\ge0,\sum_jw_j=1\)，则

\[
t(q)=\sum_j\frac{w_jC_j}{\sum_kw_kC_k}\,t^{(j)}.
\]

反过来，若 \(t=\sum_jv_jt^{(j)}\)，则其逆映射是原顶点的凸组合，
权重为 \((v_j/C_j)/\sum_k(v_k/C_k)\)。故两边相等。

给定任意向量 g，线性最小化恰为

\[
\min_{u\in\mathcal P}g^\top u=\min_j g^\top t^{(j)}
 =\min_j\frac{N_0+Rc_jg_j}{C_0+Rc_j},
\quad N_0=\sum_i g_ic_il_i,\quad C_0=\sum_i c_il_i.
\]

计算 N_0、C_0 后，只需 N 次比较。相同最小值可按最小下标确定性选取。
因此这里不需要再调用一个通用线性规划器。

## 5. 任意可行候选的严格全局误差界

对当前可行 t，令 g=∇F_D(t)，选择上述线性最小化顶点 s，定义

\[
G(t)=g^\top(t-s)\ge0.
\]

凸一阶不等式立即给出

\[
\boxed{0\le F_D(t)-F_D(t^*)\le G(t),\qquad
\max\{0,F_D(t)-G(t)\}\le F_D(t^*)\le F_D(t).} \tag{4}
\]

证明：\(F_D(t^*)\ge F_D(t)+g^\top(t^*-t)\)，并且
\(g^\top t^*\ge g^\top s\)。非负下界来自 A_i,D≥0。

有理输入和有理候选下，F_D、g、各顶点分数与 G 都能用精确有理数计算。
这里没有依赖浮点梯度的正负号，也不需要先知道最优点。

若所有 A_i>0，还得到

\[
\|t-t^*\|_2\le\sqrt{2G(t)/\mu}.
\]

该距离界属于成本份额空间；不能未经逆变换误差分析直接称为 q 的同一距离界。

## 6. 一个有界、可中断的求解方法

采用凸组合更新

\[
t_{k+1}=(1-\gamma_k)t_k+\gamma_ks_k,\qquad
\gamma_k=2/(k+2),
\]

其中 s_k 是第4节的精确线性最小化顶点。每次更新都留在原可行集内。
在实际迭代前先评估当前候选及 (4)；若 G 不大于预设绝对误差，立即返回。
预算用完时，保留最后一个已完整评估的可行候选、原始目标上下界和完整执行前缀。

令 \(\tau_i=c_il_i/c_{\max}\)。整个可行集上的一个显式平滑常数是

\[
\overline L=
2\max_i\frac{B_i}{\tau_i^3}
+2D c_{\max}^3\sum_i c_i^{-2}.
\]

由 Hessian 表达式与 \(\operatorname{diam}(\mathcal P)^2\le2\)，
标准二次上界直接给出

\[
\delta_{k+1}\le(1-\gamma_k)\delta_k+\overline L\gamma_k^2,
\quad \delta_k=F_D(t_k)-F_D(t^*).
\]

第一次 \(\gamma_0=1\) 给 \(\delta_1\le\overline L\)。
归纳得 \(k\ge1\) 时 \(\delta_k\le4\overline L/(k+2)\)：
代入递推后用 \((k+1)(k+3)\le(k+2)^2\) 即可。
实际返回仍优先使用直接算出的 G；这一通用上界可能很保守。

不必把逐次凸组合的分母机械连乘。
第 K 次更新后，

\[
t_K=
\frac{\sum_{j=0}^{K-1}(j+1)s_j}{K(K+1)/2}.
\]

可按 N 个顶点累计整数计数，计数总和是 K(K+1)/2。
顶点本身固定，分母增长不来自每次重复乘入 k+2。
实现仍须显式限制分支数、迭代次数、整数位宽、有理运算和 GCD 工作量；
超限只能返回保留的界与预算耗尽状态。

## 7. 具有非零批量项的精确例子

取

\[
A=(1,7),\quad c=(1,4),\quad l=(1/10,1/10),\quad D=4.
\]

候选 \(q=(1/2,1/2)\) 给 \(C=5/2,\ S=16,\ \Gamma_D=50\)，
映射为 \(t=(1/5,4/5)\)、H=2/5、B=(1,28)。
第3节公式得到 \(\nabla F_D(t)=(-50,-50)\)。
所有可行点坐标和为1，故 G=0；此点是全局唯一最优点。

它也能符合固定批量训练量：令 n=2、p=(1/2,1/2)，第一分支贡献恒为2，
第二分支贡献等概率取 \(2+\sqrt{24}\) 或 \(2-\sqrt{24}\)。
两分支均值均为2，二阶矩分别为4、28，故 A=(1,7)、M_grad=4、D=4。
这是解析分布构造，不是假称已经做过随机训练实验。

## 8. 接入位置

本节关闭固定批量采样准则在 M<0 形式下无法直接使用旧求根合同的数学缺口。
实现可将其作为独立的 cost-share convex 路线，输入显式 D≥0；
原成本乘方差路线继续使用原 M≥0 合同。

采样方案作用于一次已定义的全局 NDU 梯度贡献估计。
它不替代 encoder 的状态充分性、递归价值/风险梯度、decoder 语义质量或完整训练轨迹验证。
可证明的局部准则与实际模型收益仍通过实际训练更新和相同预算下的比较接合。
