# 最优边界的 Lambert W 表达、稳定区间与数值域

## 来源与范围

继承的 [stationary reset QVI 理论](../hcsn_audit_20261219/STATIONARY_RESET_QVI_THEORY_ZH.md) 式 (5) 已给出正 gap 的 Lambert W 主分支解，并排除了负分支。本文件将该已有解写成 [统一逆映射](QUASISTATIC_QVI_BOUNDARY_ZH.md) 的收益中心坐标，补全两 regime 接缝、稳定求根区间和数值条件。它不构成一个新的单元 QVI 解，也不增加一般耦合控制最优性的主张。原有 `qvi_boundary_layer.py` 与继承求根器保持原样。

## 1. 收益中心到边界的显式式子

固定物理参数，令
\[
\lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2}>0,
\quad q=e^{-\rho r}\in(0,1),\quad\epsilon=1-q>0,
\]
\[
c_\star=\mathcal C(H)=H+\frac\mu\rho+\frac1\lambda+
\frac{\rho K}{a\epsilon}.
\]
则
\[
\boxed{
B(c)=\begin{cases}
H-\dfrac{A+W_0(-qe^{-A})}{\lambda},
&c<c_\star,\quad A=q+\lambda\epsilon(c_\star-c),\\[1ex]
H+c-c_\star,&c\ge c_\star.
\end{cases}}
\]

证明：在正 gap 区域置 \(z=\lambda(H-b)>0\)、\(t=\lambda\epsilon(c_\star-c)>0\)。统一逆式化为
\[
t=\epsilon z+qF(z)=z+qe^{-z}-q,\qquad F(z)=z+e^{-z}-1.
\]
因此 \(z+qe^{-z}=A\)，即 \((z-A)e^{z-A}=-qe^{-A}\)，给出 Lambert 表达。立即循环 regime 中 \((H-b)_+=0\)，逆式为线性，给出第二分支。

## 2. 分支选择是模型约束

对 \(A>q\)、\(0<q<1\)，有 \(-qe^{-A}>-qe^{-q}>-e^{-1}\)。在接缝，\(W_0(-qe^{-q})=-q\)；对 \(t>0\)，主分支单调性给出 \(W_0(-qe^{-A})>-q\)，因而 \(z>t>0\)。

若改用 \(w=W_{-1}(-qe^{-A})<-1\)，由 \(w=z-A=-qe^{-z}\) 得 \(qe^{-z}>1\)，所以 \(z<\log q<0\)。该根违反正 gap 推导域；立即循环时 reset 后价值的 matching 方程已经改变，必须采用上面的线性分支。不能用换分支或裁剪负 gap 代替 regime 选择。

## 3. 前向条件数、接缝与高阶导数

记
\[
D(z)=\epsilon+q(1-e^{-z})=1-qe^{-z}.
\]
隐式微分给出
\[
B'(c)=\frac\epsilon{D(z)},\qquad\epsilon\le B'(c)\le1.
\]
当 \(c\uparrow c_\star\)，\(z\downarrow0\)，左导数趋于 1，与立即循环分支一致。因此 B 为 C¹。另一方面，
\[
B''(c)=\frac{\lambda q\epsilon^2e^{-z}}{D(z)^3},\quad
B''(c_\star^-)=\frac{\lambda q}{\epsilon},\quad B''(c_\star^+)=0.
\]
通常不具 C² 性。固定物理参数时，前向映射对 c 的绝对条件数始终不超过 1。随 \(\epsilon\to0\) 失去统一控制的是逆映射条件数 \(1\le\mathcal C'(b)\le1/\epsilon\)、高阶导数及某些物理参数方向；不能把 Lambert 表达式求值失准解释为前向条件数发散。

## 4. 单调求根的明确区间

令 \(g(z)=\epsilon z+qF(z)\)。在 \(z\ge0\) 上，\(g'(z)=\epsilon+q(1-e^{-z})>0\)。由 \(0\le F(z)\le z\) 及 \(z=t+q(1-e^{-z})\)，精确根满足
\[
\boxed{t\le z\le\min(t+q,t/\epsilon).}
\]

又因
\[
F(z)=\int_0^z(1-e^{-u})\,du\le z^2/2,
\]
令 \(\epsilon z_0+qz_0^2/2=t\)，得到避免二次根相减的式子
\[
z_0=\frac{2t}{\epsilon+\sqrt{\epsilon^2+2qt}}.
\]
因为 \(g(z_0)\le t\)，严格单调性给出全局下界 \(z_0\le z\)。故可改进为
\[
\boxed{\max(t,z_0)\le z\le\min(t+q,t/\epsilon).}
\]
这些区间指精确算术；若用于数值停止保证，还需处理浮点端点和函数求值误差。二次下界不是精确解。对任意非负候选 \(\widehat z\)，精确残差给出
\[
|\widehat z-z|\le |g(\widehat z)-t|/\epsilon,
\quad |\widehat b-b|\le |g(\widehat z)-t|/(\lambda\epsilon).
\]
仅凭计算出的浮点残差不能宣称已包含全域舍入误差。

## 5. 为什么直接闭式求值仍需数值准入

令 Lambert 参数 \(x=-qe^{-A}\)。其距分支点满足
\[
1+ex=1-e^{-h},\qquad
h=t-\log q-(1-q)=t+\epsilon^2/2+\epsilon^3/3+\cdots.
\]
当 t、epsilon 同时很小时，\(1+ex\sim t+\epsilon^2/2\)。若它接近机器精度，构造浮点 x 已可能丢失分支点距离。即使 W 求值本身可用，接缝处 \(A\to q\)、\(W_0(x)\to-q\)，二者相加也会损失 z 的相对精度。大 \(c_\star\) 下直接计算 \(c_\star-c\) 还有输入坐标的抵消。

q 趋于 1 单独并不导致该问题：固定 c 及其余正物理参数、令 r 趋于 0 时，
\[
t=\epsilon[1+\lambda(H-c+\mu/\rho)]+\lambda\rho K/a
\longrightarrow\lambda\rho K/a>0.
\]
仍需 t 同时靠近 0，Lambert 参数才靠近分支点。

稳定评价可使用 `epsilon = -expm1(-rho*r)`、`F(z) = z + expm1(-z)`，在小 z 区间进一步使用有误差控制的级数，并使用 `D = epsilon - q*expm1(-z)`。现有单调括区求根保留自己的数值域和停止诊断；不能静默丢弃虚部或把求根结果重新标成 Lambert 原始输出。

[SciPy 官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.lambertw.html) 明确说明近 −1/e 可能失准或不收敛，并说明其内部使用 Halley 迭代。数学上的特殊函数闭式不意味着零数值迭代，也不直接意味着更快；速度比较需要另行完成同等精度、完整成本实验。

## 6. 对网络耦合的影响

标量表达不会一般性地消除
\[
b_i=B_i(s_i+\sum_jW_{ij}b_j),\qquad\mathcal C(b)-Wb=s
\]
中的未知边界耦合。收缩条件、停止准则和隐式梯度仍须保留。DAG 可按拓扑顺序求值；若所有 cell 的解都位于立即循环 regime，则化为
\[
(I-W)b=H+s-c_\star,
\]
但求解后必须检查每个 \(b_i\ge H_i\)。这些特例也不构成一般非平稳网络的闭式最优控制解。

## 7. 数值开发核对

已在 `hepta_runtime_rog_cpu` 完成一次预声明的 120 点开发核对，覆盖 epsilon=1e−8 至 0.9、两 regime 与极大 margin。本地执行器中断发生在写入阶段，未运行；随后使用不可变提交的四份原文完成远程迁移，恢复后未本地重跑。

80 位物理输入 oracle 在全部 120 点完成，代回统一逆式的最大绝对残差约 9.72e−63。直接分段 SciPy 式返回 117 个有限实输出、3 个 NaN；采用预声明描述容限 1e−10 + 1e−12|b_oracle|，12 点超容限或非有限。现有 binary64 参考接受 104 点、拒绝 16 点，已接受点中有 7 点超同一容限。84 个物理正 gap 点的 W−1 均为负 gap。

三个 NaN 对应 SciPy 1.16.3、tol=1e−12 的合法实域参数，同参数高精度 W0 有限，不能解释为公式无实解。极小 epsilon 下的中心舍入又是另一种误差；本次保留了物理、已舍入系数和同 W 参数的三组 oracle。原样保存失败，不将求根结果混充直接 Lambert 输出。

这是公式开发与数值域核对，不是训练、性能比较或新资格。当前证据不足以用该直接式统一替换已有求根器；两个 binary64 路径的全域舍入误差也仍需单独处理。[逐项说明](evidence/LAMBERT_DEVELOPMENT_FINDINGS_ZH.md)、[完整原件](evidence/lambert_boundary_development_rog_v1.tar.gz)、[独立算术复核](evidence/LAMBERT_DEVELOPMENT_REVIEW.json)。
