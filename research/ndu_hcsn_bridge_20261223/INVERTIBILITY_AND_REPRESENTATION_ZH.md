# 固定 phase 离散映射的可逆性与初值表示

本节分析已冻结的两层初值桥接。结论针对解析通道在实数算术下定义的 RK4 映射，给出实际 profile 满足的一组保守、可用有理数核对的充分条件。它补充已有离散状态界，不修改训练代码、参数或目标，也不作一般数值分析方法的首创声明。

## 1. 单个 RK4 步的全局充分条件

设向量场 $f$ 在有限维范数空间全局 $L$-Lipschitz，固定正步长 $h$。经典 RK4 写为 $\Phi_h(s)=s+g_h(s)$。令 $a=hL$，四级斜率对初值的 Lipschitz 常数依次不超过

$$
L,\quad L(1+a/2),\quad L(1+a/2+a^2/4),\quad L(1+a+a^2/2+a^3/4).
$$

代入 RK4 的 $1,2,2,1$ 加权和，得 $\operatorname{Lip}(g_h)\le\rho(a)=a+a^2/2+a^3/6+a^4/24$。若 $\rho(a)<1$，则

$$
(1-\rho)\|s-t\|\le\|\Phi_h(s)-\Phi_h(t)\|\le(1+\rho)\|s-t\|.
$$

因此映射单射。对任意目标 $y$，$s\mapsto y-g_h(s)$ 是全空间上的压缩，其唯一不动点满足 $\Phi_h(s)=y$，所以映射也满射，逆映射 Lipschitz 常数不超过 $(1-\rho)^{-1}$。若 $f$ 为 $C^1$，则 $\|Dg_h\|\le\rho<1$，Jacobian 处处可逆；逆函数定理与全局双射给出全局 $C^1$ 逆。

这个条件限制离散步长，不仅引用连续 ODE 的唯一性。它不要求向量场收缩，也不把状态有界误认为长期梯度良态。

## 2. 当前 profile 的解析通道界

单细胞向量场为

$$
f_u(x,v)=\begin{pmatrix}-d&-1\\\epsilon&-d\end{pmatrix}\binom{x}{v}
+\binom{u-c(x)-B p(x)}{0},\qquad d=\epsilon\gamma,\quad\gamma=1.
$$

取 $P=\operatorname{diag}(\epsilon,1)$ 的范数。线性部分经过 $P^{1/2}$ 相似变换后为 $-dI+\sqrt\epsilon J$，$J$ 反对称且 $J^TJ=I$，故其算子范数是 $\sqrt{d^2+\epsilon}$。非线性项的加权 Jacobian 只有左上元素 $-c'-Bp'$，因而可取

$$
L=\sqrt{d^2+\epsilon}+L_c+B L_p.
$$

这个上界与 held drive $u$ 无关；有限 affine 参数的变化不改变它。通道在端点之外常值延拓，以下界因此在整个实线上成立。

沿用原解析字段，令正负根为 $\lambda_+>0>\lambda_-$，Call 的两个正指数系数为 $a_C,b_C$，$\ell=H-b$。它们满足

$$
a_C+b_C=1,\qquad a_Ce^{\lambda_+\ell}+b_Ce^{\lambda_-\ell}=1.
$$

指数和凸，内部不超过端点值一，故 $0\le C_b'\le q/r$，$L_c\le q/(r C_b(H))$。原 Risk 字段 $p=M h(2-h)$ 满足 $0<M<1$、$0<h\le1$；正指数分解给出 $-h'\le(-\lambda_-)h$。于是 $|p'|\le2M(-\lambda_-)h(1-h)\le M(-\lambda_-)/2$。这些字段性质来自已发布 phase 理论，下面将它们用于离散桥接。

固定物理参数 $\mu=-1/2,D=1/32,r=1/2,q=1,b=-1/2,H=7/4$ 给出 $\lambda_\pm=8\pm4\sqrt5$，所以 $\lambda_+>16$、$9/10<-\lambda_-<1$。利用端点正项分别小于一，

$$
C_b(H)=\frac q r\left[\ell-
\frac{a_C(e^{\lambda_+\ell}-1)}{\lambda_+}
-\frac{b_C(1-e^{\lambda_-\ell})}{-\lambda_-}\right]
>2\left(\frac94-\frac1{16}-\frac{10}9\right)=\frac{155}{72}.
$$

因此 $L_c<144/155$、$L_p<1/2$。实际 binary64 参数解释成精确实数后，满足 $\sqrt{d^2+\epsilon}<1/3$、$B<313/50$，所以

$$
L<\frac13+\frac{144}{155}+\frac{313}{100}<\frac{22}5.
$$

当前 $h=\mathrm{DT}/2<51/1000$，故 $hL<561/2500<9/40$，最终 $\rho(hL)<\rho(9/40)<13/50<1$。本目录的 check_invertible_profile.py 独立核对根区间、有理数比较和实际参数身份；不抽样轨迹，不读取训练/评价数组，也不拿高精度近似值代替外包界。

## 3. 从单细胞到实际两层时序

固定宏步的外部输入与 affine 参数后，同层细胞独立，其两个子步都是上述全局双射。宏步按层顺序更新：第零层由固定外部输入驱动；第一层以第零层的新端点构造 held drive。

给定完整宏步输出，先从第零层输出恢复其旧状态；第一层的 held drive 由已知的第零层新端点确定，再恢复第一层旧状态。因此完整宏步双射，其 Jacobian 为分块下三角，所有对角块可逆。固定输入序列与任意有限宏步数的复合仍可逆。

桥接保留两层全部 16 个最终状态坐标，再做非零比例仿射读出，因此这一步在实数模型中不额外丢失初始 16 维信息。只读取顶层、额外压缩、reset、丢弃历史或让状态相关策略选择不同映射，均须另行分析：各固定动作映射可逆，不保证切换后的总映射可逆。整体条件数还受层间耦合与时间复合影响，单细胞常数不能当作全网络长期常数。

## 4. 对训练结论的含义

可逆映射不能补回 encoder 已丢失的信息。若两个输入映成同一初态，随后用相同固定动力学和读出，便得到相同输出；加入与输入条件独立的私有随机数时，两者也仍有相同条件输出律。跨模态信息覆盖必须由输入表示及后续实际观测承担。

固定 phase 可以改变受限网络的归纳偏好、表示几何和优化难度，这些都是合理实验问题。可逆性本身不推出测试收益、训练加速、增加通用函数表达力或动力学参数可辨识。

记初值仿射映射 $E(h)=-0.2+0.1\operatorname{reshape}(h)$，phase 为 $\Phi_\psi$。若一个理想化 encoder 类对复合 $E^{-1}\Phi_{\psi_2}^{-1}\Phi_{\psi_1}E$ 封闭，且变换后初态仍在允许范围，就能把 $\psi_1$ 的终端表示改由 $\psi_2$ 与重新参数化的 encoder 表达。故终端输出未必唯一确定二者分工。当前固定宽度 tanh encoder 和有界初态并未证明这种封闭性，不能据此宣布实际三臂函数类相同。

训练仍按公开九组对照报告：固定与可训练 body 的区别、全部 encoder/head 更新、实际质量、完整工作量和墙钟均保留。有限差分资格验证执行导数；手写 adjoint 仍属于反向微分，不是免 BP 训练。

## 5. 数学对象与机器执行

以上是解析字段对应的实数 RK4 映射的全局性质。参考实现使用 binary64、消减误差处理和字段近似分支；有限精度舍入可以让不同机器状态得到同一结果。本文未证明机器映射逐位可逆，也未对所有输入建立舍入误差界。真实训练资格、有限差分、前后源身份、状态范围与费用核对仍是独立执行证据。

来源：[原 phase 理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_20261222/THEORY.md)、[原 sample-and-hold 语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_network_20261222/README.md)、[冻结桥接](bridge.py)、[离散状态界](DISCRETE_STATE_BOUND_ZH.md)。
