# 固定正权 Gauss 配置的统一 Jacobian 逆界：独立复核

## 结论与范围

独立核对对象：父求解器 Git blob 50293bb0f14a134bb961617a7bedf84ccbce6df7，以及固定网格 adjoint 源 blob 0ea0857c2e2ff00e78c96fa4267826d798bf2bd5。以下是实数数学证明，没有新增科学执行或修改原协议。

结论成立：在明确的网格无关有界候选域中，足够大的 Bielecki 权重与足够细的网格给出残差 Jacobian 的一致逆界 4。该常数属于带时间权重及通道缩放的范数；普通未缩放节点 sup 范数中的界是 \(4e^{\lambda T}/\kappa\)，可能极其宽松。

该结果可以落实既有 sampling-based 梯度误差定理的统一逆界前提，但不能单独证明所有网格根存在并留在候选域，也不能取代 primal 与真实参数切向的求积一致性。

## 1. 域、插值和范数

固定有限 \(T>0\)、初始距离 \(x_0>0\)、reset 距离 \(x_r>0\)、扩散 \(\sigma>0\)、drift \(\mu\)、不应期 \(r>0\)、初始边界 \(b_0\)。这里的 \(\lambda>0\) 是时间权重，不是 stationary QVI 的特征根。

节点 \(0=t_0<\cdots<t_N=T\) 的最大间隔为 \(h\)。对 \(J,w\) 作分段线性插值，并精确积分
\[
 b_h(t)=b_0+\int_0^t w_h(s)\,ds.
\]
在同一个闭凸节点状态盒中，统一要求
\[
 |J_h(t)|\le M_J,\qquad |w_h(t)-\mu|\le M.
\]
节点区间限制由凸插值保留；\(J\) 可以有符号，证明使用绝对界。盒须处于 controller 的光滑域内，并与分母奇点留严格距离。要求其状态偏导在整个相关域中满足
\[
 |C_b|\le L_b,\qquad |C_J|\le L_J.
\]
这些常数均不随网格改变。

定义
\[
 E_J=\max_i e^{-\lambda t_i}|\delta J_i|,\quad
 E_w=\max_i e^{-\lambda t_i}|\delta w_i|,\quad
 \|\delta z\|_{\lambda,\kappa}=\max(E_J,\kappa E_w).
\]
线性插值给出
\[
 |\delta J_h(s)|\le e^{\lambda h}e^{\lambda s}E_J,\qquad
 |\delta w_h(s)|\le e^{\lambda h}e^{\lambda s}E_w,
\]
故
\[
 e^{-\lambda t}|\delta b_h(t)-\delta b_h(s)|
 \le e^{\lambda h}\frac{1-e^{-\lambda(t-s)}}{\lambda}E_w. \tag{1}
\]
每个变分只插值一次，所以这里只有一个 \(e^{\lambda h}\)。基态 \(|J_h|\le M_J\) 无需再乘插值因子。

固定点映射 \(\mathcal T_h\) 的 flux 分量为父求解器 history，初始 flux 为 0；速度分量为 \(C(t_n,b_h(t_n),J_n)\)。残差为 \(F_h=I-\mathcal T_h\)。初始控制式保留对 \(J_0\) 的导数；\(b_0\) 固定。

## 2. 正权求积的两个一致界

年龄变量 \(a=u^2\)。原时间/年龄 cuts 最大间隔不超过 \(h\)，因而 \(u\) cuts 最大间隔不超过 \(\sqrt h\)；额外 reset cuts 只细分区间。每段使用至少一阶的固定 Gauss–Legendre 规则：权重正、节点在段内，并精确积分常数和一次多项式。

对非负单调递减 \(f\)，求积不超过左端上和，故
\[
 Q_h(f)\le\int_0^U f(u)\,du+
 \delta_u[f(0)-f(U)]
 \le\int_0^\infty f(u)\,du+\sqrt h\,\mathrm{TV}(f). \tag{2}
\]
这不依赖高阶 Gauss 余项。

\(f_1(u)=e^{-\lambda u^2}\) 和
\[
 f_2(u)=\frac{1-e^{-\lambda u^2}}{\lambda u^2}
       =\int_0^1e^{-v\lambda u^2}\,dv
\]
均从 1 单调降至 0，\(f_2(0)\) 按极限取 1。它们的半轴积分分别为
\(\sqrt\pi/(2\sqrt\lambda)\) 与 \(\sqrt\pi/\sqrt\lambda\)；后者也可由分部积分直接验证。因此
\[
 Q_h(f_1)\le\frac{\sqrt\pi}{2\sqrt\lambda}+\sqrt h,\qquad
 Q_h(f_2)\le\frac{\sqrt\pi}{\sqrt\lambda}+\sqrt h. \tag{3}
\]
一次多项式精确性另给出 \(Q_h(2u)=U^2\)。reset 时 \(U^2=t-r\le T\)。

## 3. History 的完整变分界

记 \(c=(\sigma\sqrt{2\pi})^{-1}\)，
\[
 g(a,d)=c\,d\,a^{-3/2}e^{-d^2/(2\sigma^2a)}.
\]
在 \(0<a\le T,\ |e|\le Ma\) 上定义
\[
 G_r=\sup|g(a,x_r-e)|,\quad
 C_r=\sup|\partial_dg(a,x_r-e)|,\quad
 C_0=\sup|\partial_dg(a,x_0-e)|.
\]
它们有限：在年龄趋零时，正 gap 和 \(|e|\le Ma\) 使 Gaussian 压过任何负幂；离开零后由紧性有界。正 gap 不能删除。

初始项为 \(g(t,x_0-b_h(t)+b_0+\mu t)\)。由式 (1)，其带权变分不超过
\[
 e^{\lambda h}(C_0/\lambda)E_w. \tag{4}
\]

共享 history 取 \(a=u^2,\ s=t-a,\ d=b_h(t)-b_h(s)-\mu a\)，被积式是
\[
 2c(d/a)e^{-d^2/(2\sigma^2a)}J_h(s).
\]
因为 \(|d|\le Ma\)，其 \(J\) 方向变分不超过
\(e^{\lambda h}2cM Q_h(f_1)E_J\)。
对 \(w\) 方向，使用
\[
 \sup_{v\in\mathbb R}|(1-v^2)e^{-v^2/2}|=1
\]
及式 (1)，得到
\(e^{\lambda h}2cM_JQ_h(f_2)E_w\)。
式 (3) 因而给出系数
\[
 e^{\lambda h}\left[cM\sqrt{\pi/\lambda}+2cM\sqrt h\right],
 \quad
 e^{\lambda h}\left[2cM_J\sqrt{\pi/\lambda}+2cM_J\sqrt h\right]. \tag{5}
\]

reset 必须在 \(s+r\) 处取出生边界：
\[
 s=t-r-a,\quad d_r=x_r-b_h(t)+b_h(s+r)+\mu a.
\]
其被积式为 \(2u\,g(a,d_r)J_h(s)\)。flux 变分得到
\(e^{-\lambda(r+a)}\)；丢掉其中的 \(e^{-\lambda a}\le1\)，用 \(Q_h(2u)\le T\)，上界为
\[
 e^{\lambda h}G_rT e^{-\lambda r}E_J. \tag{6}
\]
速度变分的边界积分区间为 \([s+r,t]\)，长度 \(a\)。用式 (1) 和 \(1-e^{-\lambda a}\le1\)，上界为
\[
 e^{\lambda h}(C_rM_JT/\lambda)E_w. \tag{7}
\]
这些是实际离散正权和的界；没有直接把连续积分估计当成离散和估计。

## 4. 选取权重、网格与逆界

定义
\[
 A_h=e^{\lambda h}\left[cM\sqrt{\pi/\lambda}+2cM\sqrt h
                                  +G_rT e^{-\lambda r}\right],
\]
\[
 B_h=e^{\lambda h}\left[(C_0+C_rM_JT)/\lambda
                 +2cM_J\sqrt{\pi/\lambda}+2cM_J\sqrt h\right].
\]
以上各项给出
\[
 \|D\mathcal T_{h,J}\delta z\|_\lambda\le A_hE_J+B_hE_w.
\]
controller 的直接 \(J_n\) 项本来无需插值放大；使用稍宽但统一的界：
\[
 \|D\mathcal T_{h,w}\delta z\|_\lambda
 \le e^{\lambda h}\left[(L_b/\lambda)E_w+L_JE_J\right]. \tag{8}
\]

\(L_J=0\) 时取 \(\kappa=1\)；否则取
\(\kappa=\min(1,(4L_J)^{-1})\)。定义
\[
 A_0=cM\sqrt{\pi/\lambda}+G_rT e^{-\lambda r},\quad
 B_0=(C_0+C_rM_JT)/\lambda+2cM_J\sqrt{\pi/\lambda}.
\]
因 \(r>0\)，可选足够大的有限 \(\lambda\) 使
\[
 A_0+B_0/\kappa\le1/4,\qquad L_b/\lambda\le1/4.
\]
再要求
\[
 h\le\min\left\{\log(3/2)/\lambda,\,
                    [8c(M+M_J/\kappa)]^{-2}\right\}. \tag{9}
\]
若第二项分母为零，解释为该上限等于 \(+\infty\)。
共享核 mesh 项于是满足
\(2c\sqrt h(M+M_J/\kappa)\le1/4\)。
在 \(\max(E_J,\kappa E_w)\) 范数下，第一行至多
\((3/2)(1/4+1/4)=3/4\)，第二行至多
\((3/2)(L_b/\lambda+\kappa L_J)\le3/4\)。因此
\[
 \|D\mathcal T_h(z)\|_{\lambda,\kappa}\le3/4,
 \qquad
 \boxed{\|(D_zF_h(z))^{-1}\|_{\lambda,\kappa}\le4}. \tag{10}
\]
最后一步用 Neumann 级数，适用于整个指定状态盒中的每一点。

因为 \(\kappa\le1\)，
\[
 \|v\|_{\lambda,\kappa}\le\|v\|_\infty,\quad
 \|v\|_\infty\le\kappa^{-1}e^{\lambda T}\|v\|_{\lambda,\kappa}.
\]
故普通未缩放范数只有
\[
 \|(D_zF_h)^{-1}\|_\infty\le4e^{\lambda T}/\kappa. \tag{11}
\]
不能把这个理论充分界解释成实际网格条件数小或训练高效。

## 5. 已闭合与尚未闭合

在上述统一候选域和 mesh 条件中，离散 Jacobian 的一致可逆性已经由数学证明落实，不再只依赖两个 mesh 的数值观察。导数范数界与凸性还保证盒内若有两个根，则它们必相同；此唯一性不需要映射不变。

以下仍是独立任务：

1. 所有细网格根存在。如果要应用 Banach 不动点定理，仍须证明完整闭域映射不变，或使用另一种存在性论证。
2. 科学解及邻近参数解均处于同一个网格无关的候选盒。有限次输出正值或小 condition number 不能证明这一点。
3. 连续解与真实参数切向的正则性、primal 收敛，以及沿该切向的求积导数一致性。本证明不采用 \(C^0\) 全空间上不成立的插值算子范数收敛。
4. 既有 \(N=16,32\) 面板是否满足十分保守的式 (9)。这里没有计算或声称它们满足。
5. 浮点求根误差与失败处理。式 (10) 是实数解析界，不把数值 residual 直接变成零。
6. delay、cuts、diffusion 或 reset gap 也作为参数时新增的导数。当前资格仍只针对固定 cuts 下 offset 和两个 feedback gains。

这是针对 renewal history 的一般正权求积、Volterra 估计与残差逆界，不是 HCSN 独有的优化优势。将本界与 sampling-based 梯度扰动定理合用，仍必须逐条满足上面保留的条件。
