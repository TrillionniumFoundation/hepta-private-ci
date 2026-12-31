# 固定 rank-two 存储流水线的统一舍入界与全域下界

版本：root 推导 V1，2026-12-30（America/New_York）。本文给出完整条件定理；独立审阅与数值实例化状态另行记录。

## 1. 对象与运算契约

固定已绑定的 binary64 向量 $a_0,a_1,v\in\mathbb R^d$、$w\in\mathbb R^m$，以及矩阵 $C,D$。所有输入浮点数均按其精确实数值解释。令

$$a(u)=a_0+u a_1,\qquad \kappa_j(u)=\max\{0,\max_i(6-C_{ij}-uD_{ij})\},$$
$$X(u)=a(u)w^\top+v\kappa(u)^\top,\quad h(u)=(u^{-1}-1)w,$$
$$F(u)=\|X(u)\|_F^2+\|h(u)\|_2^2,\qquad 0<u\le1.$$

选择的 body 行按转置 $X(u)^\top$ 加入父权重。记这些父行组成的矩阵为 $B$，对应父 head 子向量为 $b$。其余行与另外八项参数逐位保持。实际代码中的 $u$ 限于 $(0,1]$ 中的有限 binary64 数。

用 $R_{64}$、$R_{32}$ 表示逐元素、最近偶数舍入；不合并乘加。固定存储流水线是

$$\widehat a=R_{64}(a_0+R_{64}(ua_1)),\quad \widehat\kappa=R_{64}(\kappa(u)),$$
$$P_0=R_{64}(\widehat a w^\top),\quad P_1=R_{64}(v\widehat\kappa^\top),\quad T=R_{64}(P_0+P_1),$$
$$B_{\rm new}=R_{32}(R_{64}(B+T^\top)),$$
$$\widehat s=R_{64}(1/u),\quad \widehat g=R_{64}(\widehat s-1),\quad t=R_{64}(\widehat g w),\quad b_{\rm new}=R_{32}(R_{64}(b+t)).$$

令 $\widehat\Delta(u)=(B_{\rm new}-B,b_{\rm new}-b)$，差值和范数按最终存储字的精确实数值计算。只有每个中间运算与最终存储都有限的参数点属于可接受存储域 $\mathcal D$。溢出、非法输入和预算中止没有目标函数值。

上述顺序来自冻结的 `coefficient_model.candidate_factors`、`coefficient_model.scaled_head` 与 `packet._materialize`，定义一个固定的一维存储家族。

## 2. 包含次正规数的基本舍入界

定义 $\delta=2^{-53}$、$\eta=2^{-1075}$、$\epsilon=2^{-24}$、$\zeta=2^{-150}$。对任意有限结果，最近偶数舍入满足

$$|R_{64}(x)-x|\le\delta|x|+\eta,\qquad |R_{32}(x)-x|\le\epsilon|x|+\zeta.$$

正规区间使用相对误差界，次正规区间使用半个最小间距。对 $n$ 个分量，三角不等式给出

$$\|R_{64}(z)-z\|_2\le\delta\|z\|_2+\eta\sqrt n,$$

以及相应的 binary32 界。矩阵使用 Frobenius 范数并令 $n$ 为元素数。以下保留所有加性项。

## 3. 从已实现候选排除趋零区间

设 $W=\|w\|_2>0$，$B_h=\|b\|_2$。定义

$$A_h=(1-\epsilon)(1-\delta)^2,\quad G_0=(1-\delta)+(2-\delta)\eta,$$
$$P=(1-\epsilon)(1-\delta)^4W,$$
$$Q=A_hG_0W+[(1-\epsilon)\delta+\epsilon]B_h+[(1-\epsilon)(2-\delta)\eta+\zeta]\sqrt m.$$

**引理 1。** 对每个 $u\in\mathcal D$，

$$\|b_{\rm new}-b\|_2\ge P/u-Q.$$

**证明。** 因 $u\le1$，舍入的单调性与 $1$ 的精确表示保证 $\widehat s\ge1$、$\widehat g\ge0$。于是

$$\widehat g\ge(1-\delta)(\widehat s-1)-\eta\ge(1-\delta)^2/u-G_0.$$

再依次应用反三角不等式：

$$\|t\|_2\ge(1-\delta)\widehat gW-\eta\sqrt m,$$
$$\|R_{64}(b+t)-b\|_2\ge(1-\delta)\|t\|_2-\delta B_h-\eta\sqrt m,$$
$$\|b_{\rm new}-b\|_2\ge(1-\epsilon)\|R_{64}(b+t)-b\|_2-\epsilon B_h-\zeta\sqrt m.$$

代入即得结论。右侧允许为负。证毕。

固定一个已实现候选，其精确存储能量为 $U$，选择 $R\ge\sqrt U$。凡 $\|\widehat\Delta(u)\|_2^2\le U$，必有 $u\ge P/(R+Q)$。因此可用向外取整的量 $0<P_-\le P$、$Q_+\ge Q$、$R_+\ge\sqrt U$ 定义

$$u_0=\min\left\{1,\frac{P_-}{R_++Q_+}\right\}>0.$$

每个可能改进该候选的存储点均位于 $[u_0,1]$。若无法给出正的 $P_-$，本方法尚未取得有效截断，不能令 $u_0=0$ 后继续使用倒数界。

## 4. 统一 body 误差

设 $A_0=\|a_0\|_2$、$A_1=\|a_1\|_2$、$V=\|v\|_2$、$B_b=\|B\|_F$、$A=A_0+A_1$。每个 $\kappa_j$ 是凸函数，所以对 $u\in[u_0,1]$，

$$0\le\kappa_j(u)\le k_j:=\max\{\kappa_j(u_0),\kappa_j(1)\},\qquad K=\|k\|_2.$$

定义非负上界

$$E_a=\delta A_0+(2\delta+\delta^2)A_1+(2+\delta)\eta\sqrt d,$$
$$E_k=\delta K+\eta\sqrt m,\qquad M=AW+VK,$$
$$E_P=E_aW+VE_k+\delta[(A+E_a)W+V(K+E_k)]+2\eta\sqrt{dm},$$
$$E_T=(1+\delta)E_P+\delta M+\eta\sqrt{dm},$$
$$E_R=(1+\delta)E_T+\delta(B_b+M)+\eta\sqrt{dm},$$
$$E_B=(1+\epsilon)E_R+\epsilon(B_b+M)+\zeta\sqrt{dm}.$$

**引理 2。** 对每个 $u\in\mathcal D\cap[u_0,1]$，

$$\|(B_{\rm new}-B)-X(u)^\top\|_F\le E_B.$$

**证明。** 对乘 $u$ 与加 $a_0$ 的两次舍入分别使用第 2 节的界，得 $\|\widehat a-a(u)\|\le E_a$；对精确最大值到 binary64 的一次舍入，得 $\|\widehat\kappa-\kappa\|\le E_k$。由 $\|xy^\top\|_F=\|x\|\|y\|$，两个外积的输入误差之和至多 $E_aW+VE_k$。分别舍入两个外积再加入 $\delta[(A+E_a)W+V(K+E_k)]+2\eta\sqrt{dm}$，得 $E_P$。理想外积和的范数至多 $M$。两项相加、加父权重、转为 binary32 三步依次得到 $E_T,E_R,E_B$。转置保持 Frobenius 范数。证毕。

## 5. 统一 head 误差

令 $S=1/u_0$，并定义

$$E_g=(2\delta+\delta^2)S+(2+\delta)\eta,$$
$$E_t=E_gW+\delta[(S-1+E_g)W]+\eta\sqrt m,$$
$$E_r=(1+\delta)E_t+\delta[B_h+(S-1)W]+\eta\sqrt m,$$
$$E_H=(1+\epsilon)E_r+\epsilon[B_h+(S-1)W]+\zeta\sqrt m.$$

**引理 3。** 对每个 $u\in\mathcal D\cap[u_0,1]$，

$$\|(b_{\rm new}-b)-h(u)\|_2\le E_H.$$

**证明。** $1/u\le S$。倒数舍入误差至多 $\delta S+\eta$；减 $1$ 再舍入后误差至多 $(2\delta+\delta^2)S-\delta+(2+\delta)\eta\le E_g$。与 $w$ 相乘、加父 head、转为 binary32 的三步分别给出 $E_t,E_r,E_H$。证毕。

两块参数在欧氏范数中拼接，故统一误差为

$$\|\widehat\Delta(u)-(X(u)^\top,h(u))\|_2\le E:=\sqrt{E_B^2+E_H^2}.$$

此处没有假设 $a_0,a_1,v$ 正交，也没有删除 body 内部交叉项。

## 6. 连接理想全域下界

**定理 4。** 设 $L\ge0$ 满足 $F(u)\ge L$ 对所有实数 $0<u\le1$ 成立。对第 3 节的候选 $U$ 与统一误差上界 $E_+\ge E$，令

$$L_{\rm store}=\min\left\{U,\left[\max\{0,\sqrt L-E_+\}\right]^2\right\}.$$

则

$$L_{\rm store}\le\inf_{u\in\mathcal D}\|\widehat\Delta(u)\|_2^2\le U.$$

**证明。** 能量大于 $U$ 的存储点自动不小于 $L_{\rm store}$。其余点由引理 1 位于 $[u_0,1]$；引理 2、3 与反三角不等式给出存储范数至少为 $\max\{0,\sqrt{F(u)}-E_+\}\ge\max\{0,\sqrt L-E_+\}$。分两类即得下界。上界由固定候选属于 $\mathcal D$ 给出。证毕。

若输出、保护集和版本条件定义了 $\mathcal D$ 的子集，且固定候选在其中，则相同上下界也适用于该子集。候选距该家族最佳能量的差至多 $U-L_{\rm store}$。单点精确舍入误差不能替代统一 $E_+$。

## 7. 数值实例化要求

1. 绑定原十字段、原 $C,D$、固定系数、候选 $u$ 与最终存储字。候选 $U$ 以 exact dyadic 算术计算。
2. 使用严格平方根区间：下界方向用于 $P_-$ 与 $\sqrt L$，上界方向用于 $R_+,Q_+$ 和误差常数。显示小数不能代替向外取整的精确端点。
3. 在精确有理数 $u_0$ 与 $1$ 两端求所有 $\kappa_j$；不调用优化器、不构造新候选、不做模型 forward。
4. 公式实现经独立有理数及小规模控制后，只读实际绑定数组一次；记录失败、运算上界和完整进程成本。
5. 实际输出检查单独保留。本定理评价权重更新能量，不从理想 margin 自动推出存储后或原生图上的概率。

不同基、更新方向、存储顺序以及所有可能 F32 权重组成的集合属于不同优化问题。本定理将当前固定理想家族的全域下界转为当前固定舍入流水线的全域界。
