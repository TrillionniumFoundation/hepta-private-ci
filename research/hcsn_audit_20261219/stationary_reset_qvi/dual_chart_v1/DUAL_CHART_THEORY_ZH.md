# 内生 QVI 双通道的解析逆、表达能力与权重可达性

## 1. 归一化双通道与可逆变量

沿用 [平稳重置 QVI](../../STATIONARY_RESET_QVI_THEORY_ZH.md)，取 \(a=\rho\)，在严格 active 区域定义

\[
s=x-b>0,\qquad z=\lambda s,\qquad F(z)=z+e^{-z}-1,
\]
\[
C(s,\lambda)=F(z)/\lambda,\qquad P(s,\lambda)=(1+z)e^{-z}.
\]

这里 \(C=U(x)-U(b)\) 是价值剩余；\(P\) 是选定的 \(C^1\) 平滑风险读出，不能改名为精确首次穿越概率。真正的折现首达变换为 \(e^{-z}\)。

若只允许 \(s\) 变化而固定 \(\lambda\)，像集是一维曲线，任意两个通道目标一般不可达。把两个输出分别当成两个独立自由度做权重编辑会产生错误目标。

允许 \(s,\lambda>0\) 两个局部变量时，
\[
C_s=1-e^{-z},\quad C_\lambda=\frac{1-P}{\lambda^2},
\quad P_s=-\lambda z e^{-z},\quad P_\lambda=-\frac{z^2e^{-z}}{\lambda}.
\]
因此
\[
\det D_{(s,\lambda)}(C,P)=-z e^{-z}C<0.
\]
映射从正象限一一对应到 \(\{C>0,\ 0<P<1\}\)，逆为
\[
\boxed{z=-1-W_{-1}(-P/e),\quad \lambda=F(z)/C,\quad s=z/\lambda.}
\]
\(W_{-1}\) 给出 \(z>0\)；主分支给出的 \(z\le0\) 不属于 active 域。解析特殊函数的数值实现仍需要数值算法，并非一次无成本代数运算。

## 2. 对数坐标的解析 VJP

用 \(u=\log s,v=\log\lambda\)，令
\[
A=s(1-e^{-z}),\quad B=(1-P)/\lambda,\quad D=z^2e^{-z}.
\]
正向 Jacobian 为
\[
J=\begin{pmatrix}A&B\\-D&-D\end{pmatrix},\quad A-B=C,\quad\det J=-DC.
\]
其逆为
\[
J^{-1}=\begin{pmatrix}1/C&B/(DC)\\-1/C&-A/(DC)\end{pmatrix}.
\]
上游伴随为 \(\bar y\) 时，正向 cell 的 VJP 为 \(J^\top\bar y\)，逆 target construction 的 VJP 为 \((J^{-1})^\top\bar u\)。无需对 Lambert-W 内部迭代轨迹求导；参数共享与跨样本累加由外层计算图处理。

可逆不等于数值良态：\(z\downarrow0\) 时 \(F(z)\sim z^2/2,D\sim z^2\)；\(z\to\infty\) 时 risk 饱和、\(D\to0\)，逆导数均会增大。有限实现冻结 \(0.01\le z\le20\) 子域，正向与逆向域门均严格；不会用 clipping 或额外容差扩域。端点的浮点舍入可显式拒绝，本轮 roundtrip 数值资格只覆盖预定的 21 个内部点。Taylor 级数稳定计算 \(F\) 和 \(1-P\)，没有用 clipping 改变通道。在阈值点 \(C=0,P=1\) 处不可逆，内部 Jacobian 不适用于该点。仅限制 z 仍不能给原通道逆 Jacobian 一个统一界：其中含 1/C。若要在数值子域中使用统一 raw-channel 逆界，还须将 C 限制在远离零的尺度范围；前向界则还需 C 的上界。

## 3. 每个局部坐标可由平稳 QVI 实现

给定 \(s,\lambda>0\)、状态 \(x\)、正 reset gap \(d\)、正 \(\sigma,\rho,r,K\)，取
\[
a=\rho,\quad \mu=\frac{\sigma^2\lambda}{2}-\frac{\rho}{\lambda},
\quad b=x-s,\quad H=b+d,\quad q=e^{-\rho r},\quad y=\lambda d,
\]
\[
\chi=y+qe^{-y},\qquad
c=H+\frac{\mu}{\rho}+\frac{\rho K}{a(1-q)}
-\frac{\chi-1}{\lambda(1-q)}.
\]
参数满足特征根与内生边界方程，且 \(b<H\)。所以每个内部双通道坐标可以成为该平稳最优重置模型在某个状态的读出。

这是模型族的表示构造，会随目标改变 drift、reward centre 和 reset level。若参数由每个输入动态生成，得到的是局部平稳算子基；还需要独立推导，才能把时间相关系统解释成同一个全局最优控制问题。

## 4. 与 ReLU 表达能力的直接联系

把值剩余在 \(s\le0\) 延拓为零，记为 \(\phi_\lambda(s)\)。对所有实数 \(s\)，
\[
0\le s_+-\phi_\lambda(s)\le1/\lambda,\qquad0\le\phi'_\lambda(s)\le1.
\]
active 区域差值恰为 \((1-e^{-\lambda s})/\lambda\)，inactive 区域两者同为零。故它一致逼近 ReLU，且每个有限 \(\lambda\) 为 \(C^1\)。

固定 ReLU 网络逐层替换为这些激活，若第 \(\ell\) 层权重诱导 sup 范数为 \(M_\ell\)，则
\[
e_\ell\le M_\ell e_{\ell-1}+1/\lambda_\ell,\quad e_0=0,\qquad
e_L\le\sum_{k=1}^{L}\frac{1}{\lambda_k}\prod_{j=k+1}^{L}M_j.
\]
若最后一层为线性 readout，再乘其权重范数。这是任意指定有限 ReLU 网络的显式替换误差界，未比较参数效率、样本复杂度或优化速度。该结论属于全实线延拓后的理论激活 φλ；当前 forward API 仅接收 s>0 的对数坐标且限制 z，并未实现全实线激活。不能把此 API 的内部点资格解释成已验证全部负 margin、阈值或 λ→∞ 的 ReLU 替换极限。

active 曲率 \(\phi''_\lambda=\lambda e^{-\lambda s}\) 最大为 \(\lambda\)，risk 状态导数上界为 \(\lambda/e\)。增大 \(\lambda\) 获取尖锐阈值也会增大局部曲率/梯度尺度。

## 5. 解析逆与共享 encoder 权重可达性

令 \(Z=AX\) 的每列包含对数潜变量。给定内部通道目标 \(Y^\star\)，由解析逆得到 \(Z^\star\)，令 \(R=Z^\star-AX\)。若保护 \(Q\) 且 \(Q^\top Q=I\)，要求
\[
\Delta AX=R,\quad\Delta AQ=0.
\]
置 \(P_\perp=I-QQ^\top,S=P_\perp X,K=S^\dagger\)。存在此更新的充要条件为
\[
\boxed{R=RKS}.
\]
条件成立时 \(\Delta A=RK\) 给出精确更新和保护约束；额外零空间自由度可用于其他限制。条件不成立时，即使各样本的通道目标均可逆，也不能由这一份共享 encoder 权重同时实现。

累计预算 \(\|(A+\Delta A-A_{\rm ref})L\|_F\le\rho_A\)、真实任务损失、旧任务保持与留出质量仍须检查。解析逆消除一种局部 inverse-target 数值求解，不等于整体 BP 已被替代。冻结的一例可达与一例不可达残差用于验证代数，不是任务成绩或提速基准。

## 6. 冻结资格

21 个预定 \((z,\lambda)\) 点、两个方向、两个固定步长，分别为84组正向和84组逆向有限差分；另核对 Jacobian 互逆、行列式、21个物理 QVI 实现、9个拒绝域、可达与不可达 encoder 目标。首次科学执行前冻结源码、参数和阈值，原数组与失败均保留；base 在 inverse 前保存，每个 physical 点计算后立即落盘，科学门失败以非零状态退出，run 中异常保存 failure.json 和原 traceback。

Lambert-W 分支定义见 [SciPy 官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.lambertw.html)。以上映射、导数、替换误差和可达性论证在本文给出；浮点检查支撑实现，不代替实数证明。

