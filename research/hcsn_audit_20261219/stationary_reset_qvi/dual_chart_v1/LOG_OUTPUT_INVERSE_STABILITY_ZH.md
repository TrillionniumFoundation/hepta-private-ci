# QVI 双通道在 log 输出坐标中的全局稳定逆与权重预算

## 结论与范围

对归一化平稳 reset QVI 的严格 active 双通道，采用内部目标坐标
\[
 \Xi=(\xi,\eta)=(\log C,\operatorname{logit}P)
\]
后，到潜变量 \(U=(u,v)=(\log s,\log\lambda)\) 的解析逆在整个 \(\mathbb R^2\) 上为全局 3-Lipschitz，分别适用于向量 1、2、无穷范数。多 cell 的同一映射在 Frobenius 范数中仍使用常数 3，不附加 cell 数或样本数因子。

这是指定坐标和度量下的实数数学结论。它没有使 raw-channel 逆导数有界，没有覆盖阈值/不活跃状态，也没有使浮点 Lambert-W 实现自动稳定。它不证明终端标签可直接生成中间目标，不证明共享 encoder 可达，不证明替代 BP 的任务效果或训练速度。

本补充独立于 raw API 的 21 点资格。对应 raw 源审阅版本为 dual_chart.py Git blob ec41a5efd8c4f01eada42d07f91b693bcd06c7c6，source manifest SHA256 c3ddf297f3a16f7f3916e3387cfffd5a50d3374c1c61effdd99757cef0a057aa；该代码没有实现新的 log-output API。本说明没有运行新的科学面板。

## 1. 归一化模型与全局坐标

固定归一化 \(a/\rho=1\)，或先以已知正比例把物理 surplus 归一化。定义
\[
 s,\lambda>0,\quad z=\lambda s,\quad F(z)=z+e^{-z}-1,
 \qquad C=F(z)/\lambda,\quad P=(1+z)e^{-z}.
\]
\(P\) 是选定的平滑风险观测，不是精确首达概率；精确折现首达变换为 \(e^{-z}\)。若未归一化的 \(a/\rho\) 也作为第三个未知自由度，两个通道不能唯一辨识这三个未知量，本二维逆假设不成立。

因为
\[
 P'(z)=-ze^{-z}<0,\quad P(0+)=1,\quad P(+\infty)=0,
\]
每个 \(P\in(0,1)\) 有唯一 \(z>0\)。进而
\[
 z=-1-W_{-1}(-P/e),\quad \lambda=F(z)/C,\quad s=z/\lambda.
\]
所以 raw 映射把正象限一一光滑地映到 \(\{C>0,0<P<1\}\)。

取 \(C=e^\xi,\ P=(1+e^{-\eta})^{-1}\)。在实数意义下，任意有限
\((\xi,\eta)\in\mathbb R^2\) 对应唯一有限 \((u,v)\in\mathbb R^2\)。
记这张全局逆坐标图为 \(\mathcal I\)。

## 2. 三个无量纲比值的界

定义
\[
 D=z^2e^{-z},\quad A=s(1-e^{-z}),\quad B=(1-P)/\lambda,
\]
\[
 \alpha=A/C=\frac{z(1-e^{-z})}{F(z)},\quad
 \beta=B/C=\alpha-1,\quad
 \omega=\frac{P(1-P)}{D}=\frac{(1+z)(1-P)}{z^2}.
\]
\(\alpha,\beta,\omega\) 是辅助标量；保护子空间基另记为 \(Q\)。

**引理 1：\(1<\alpha<2,\ 0<\beta<1\)。**
由 \(F'(z)=1-e^{-z}>0,\ F(0)=0\)，有 \(F(z)>0\)。又
\[
 zF'(z)-F(z)=1-P>0,
\]
所以 \(\alpha>1\)。令 \(H(z)=2F(z)-zF'(z)\)，则
\[
 H(0)=0,\qquad H'(z)=F'(z)-zF''(z)=1-P>0.
\]
所以 \(2F-zF'>0\)，即 \(\alpha<2\)，其余结论随之成立。

**引理 2：\(0<\omega<1\)。**
因为
\[
 1-P=\int_0^z t e^{-t}\,dt
 =z^2\int_0^1q e^{-zq}\,dq,
\]
有 \(\omega=(1+z)\int_0^1q e^{-zq}\,dq\)。对 \(q\in[0,1]\)，
\[
 0\le(1+z)q e^{-zq}
 \le\frac{(1+z)q}{1+zq}\le1.
\]
第一步非平凡不等式使用 \(e^{zq}\ge1+zq\)，最后一步等价于 \(q\le1\)。
当 \(z>0\) 时有正测度集合上的严格不等式，故积分小于 1。

## 3. 全局 3-Lipschitz 逆定理

raw 通道对 \((u,v)\) 的 Jacobian 为
\[
 J_{\rm raw}=\begin{pmatrix}A&B\\-D&-D\end{pmatrix},
 \quad A-B=C,\quad\det J_{\rm raw}=-DC<0,
\]
\[
 J_{\rm raw}^{-1}
 =\begin{pmatrix}1/C&B/(DC)\\-1/C&-A/(DC)\end{pmatrix}.
\]
从 \((\xi,\eta)\) 到 raw 通道的导数是
\(\operatorname{diag}(C,P(1-P))\)，所以
\[
 \boxed{D\mathcal I=
 \begin{pmatrix}1&\beta\omega\\-1&-\alpha\omega\end{pmatrix}.} \tag{1}
\]
不需要对特殊函数内部的迭代轨迹求导。

两行的绝对和分别小于 2 和 3；两列绝对和分别等于 2 和
\((\alpha+\beta)\omega=(2\alpha-1)\omega<3\)。因此
\[
 \|D\mathcal I\|_\infty\le3,\quad
 \|D\mathcal I\|_1\le3,\quad
 \|D\mathcal I\|_2
 \le\sqrt{\|D\mathcal I\|_1\|D\mathcal I\|_\infty}\le3. \tag{2}
\]
这里的 3 是充分界，不声称最优。

定义域是整个凸集 \(\mathbb R^2\)。沿任意两点 \(\Xi_0,\Xi_1\) 之间的直线积分式 (1)，对 \(p\in\{1,2,\infty\}\) 得到
\[
 \boxed{\|\mathcal I(\Xi_1)-\mathcal I(\Xi_0)\|_p
       \le3\|\Xi_1-\Xi_0\|_p.} \tag{3}
\]
这是有限目标改动的全局结论，不仅是一阶局部导数界。逆坐标 VJP 的 Euclidean 范数同样不超过 3。

该结论不能换成 raw 度量。在 raw 坐标中 \(1/C\) 可发散，而且
\[
 \left|\partial v/\partial P\right|
 =\alpha(z)e^z/z^2\ge e^z/z^2.
\]
式 (3) 改变了误差度量；raw 通道中已经丢失的信息不会被重新恢复。它也没有证明全域 forward 映射具有统一 Lipschitz 常数。

## 4. 多 cell 与 Frobenius 界

有 \(m\) 个二维 cell、\(n\) 个样本。将成对的 log 输出坐标堆叠为
\(\Xi\in\mathbb R^{2m\times n}\)，逐对应用 \(\mathcal I\)，得到潜变量矩阵
\(Z=\mathcal I_{\rm batch}(\Xi)\)。设
\[
 \delta\Xi=\Xi^\star-\Xi,\qquad R_Z=Z^\star-Z.
\]
逐 cell 使用式 (3) 的 Euclidean 界后平方求和，得到
\[
 \boxed{\|R_Z\|_F\le3\|\delta\Xi\|_F.} \tag{4}
\]
没有 \(\sqrt m\) 或 \(\sqrt n\) 因子。等价地，全 Jacobian 是这些
\(2\times2\) block 的直和，其 Euclidean 算子范数取各 block 的最大值。
若其他共享/耦合物理参数也成为未知量，必须另行建立可辨识模型，不能不加条件地使用独立 block 论证。

## 5. 共享 encoder、保护子空间与权重预算

令此次校准特征为固定矩阵 \(X\in\mathbb R^{d\times n}\)，潜变量为
\(Z=AX\)。若同时修改上游特征，以下固定 \(X\) 的线性等式就需要重新建立。

保护基 \(Q\in\mathbb R^{d\times k}\) 满足 \(Q^\top Q=I\)。定义
\[
 P_\perp=I-QQ^\top,\qquad S=P_\perp X,\qquad K_X=S^\dagger.
\]
要求
\[
 \Delta AX=R_Z,\qquad\Delta AQ=0.
\]
其充要条件为
\[
 \boxed{R_Z=R_ZK_XS.} \tag{5}
\]
必要性：保护约束给出 \(\Delta A=\Delta AP_\perp\)，所以
\(R_Z=\Delta AS\)，并有 \(R_ZK_XS=R_Z\)。
充分性：\(S\) 的列空间包含于 \(Q^\perp\)，从其薄 SVD 可得
\(K_XQ=0,\ K_XP_\perp=K_X\)。当式 (5) 成立，取
\(\Delta A=R_ZK_X\) 就同时满足精确目标和保护约束。
\(S\) 满列秩时式 (5) 自动成立；一般有限批次不保证满列秩。

给定固定预算因子 \(L\in\mathbb R^{d\times h}\)，乘积范数不等式与式 (4) 给出
\[
 \|\Delta AL\|_F=\|R_ZK_XL\|_F
 \le\|R_Z\|_F\|K_XL\|_2
 \le3\|\delta\Xi\|_F\|K_XL\|_2.
\]
因此有有限更新预算
\[
 \boxed{\|\Delta AL\|_F
 \le3\|\delta\Xi\|_F\|K_XL\|_2.} \tag{6}
\]
这里必须满足式 (5)。各个 cell 的输出目标都可逆，不代表一份共享权重可以同时实现它们；病态的 \(S\) 也可能使 \(\|K_XL\|_2\) 很大。

### 累计预算与回溯

对 anchor \(A_{\rm ref}\)，记
\(d_0=\|(A-A_{\rm ref})L\|_F\)。则
\[
 \|(A+\Delta A-A_{\rm ref})L\|_F
 \le d_0+3\|\delta\Xi\|_F\|K_XL\|_2. \tag{7}
\]
当 \(d_0<\rho_A,\ \|K_XL\|_2>0\) 时，
\[
 \|\delta\Xi\|_F\le
 \frac{\rho_A-d_0}{3\|K_XL\|_2}
\]
是留在累计预算球中的充分条件。若 \(K_XL=0\)，这种更新不消耗该预算。当前已在预算边界时，式 (7) 可能只给出零步；这不证明实际预算球中不存在其他切向可行方向。

若当前点与实际提议端点均在预算球内，则
\(A_\alpha=A+\alpha\Delta A,\ 0\le\alpha\le1\)
由凸性保持预算，保护约束也在线性插值中保持。训练样本潜变量沿
\(Z_\alpha=Z+\alpha R_Z\) 走直线。通常
\[
 Z+\alpha R_Z\ne
 \mathcal I_{\rm batch}(\Xi+\alpha\delta\Xi).
\]
不能把线性的权重/潜变量回溯，与线性的 log 输出目标路径混为一条路径。margin/CE 和真实任务损失应在实际使用的路径上计算。

raw chart 的支持域为
\[
 \log z_{\min}\le u+v\le\log z_{\max},
\]
是潜变量中的凸 slab。若端点在指定的严格内部 slab 中，整条线性潜变量路径也留在其中；另设逐坐标有限 box 时也同理。实数支持域保持不能代替浮点 endpoint guard，更不能据此允许 clipping。

### 可选二阶矩解释

若预算解释为 fresh 输入能量，必须条件于产生本次更新的训练信息
\(\mathcal D\)，固定 \(\Delta A,K_X,\delta\Xi,L\)，并明确
\[
 \Sigma_{\mathcal D}=\mathbb E[xx^\top\mid\mathcal D]\preceq LL^\top.
\]
此时
\[
 \mathbb E[\|\Delta Ax\|_2^2\mid\mathcal D]
 \le\|\Delta AL\|_F^2
 \le9\|\delta\Xi\|_F^2\|K_XL\|_2^2.
\]
这是二阶矩，不自动等于协方差。仅在 fresh 分布与训练独立且固定时，才可换成预先给定的固定二阶矩。此结果仍是扰动预算，不是泛化保证。

## 6. 阈值、浮点与任务层面仍需解决的问题

1. **阈值不属于这张图。** \(s\downarrow0\) 时，raw pair 趋于 \((0,1)\)，而 \(\xi\to-\infty,\eta\to+\infty\)。在 \(s\le0\) 的 C1 延拓中，所有 inactive 状态具有相同双通道值，不能唯一反解。式 (3) 没有给出跨阈值的有限坐标逆。
2. **输出语义保持明确。** log-call/logit-risk 可以作为内部目标构造或编辑度量，不能把这些发散坐标冒充原来的 C1 物理读出，更不能把平滑 \(P\) 改称真实首达概率。
3. **浮点实现另需资格。** 把很大的 \(\eta\) 先转成 sigmoid，可能将 \(P\) 舍入为 1，再把 Lambert-W 推到分支点；很大的 \(\xi\) 可能使 \(e^\xi\) 溢出。实数 Jacobian 界不阻止这些运算失败。需要在 log 域稳定计算 \(F\)、\(1-P\) 与逆坐标，保留严格拒绝门，之后独立冻结资格。当前 raw API 的内部点验证不能充当该新实现的验证。
4. **目标生成与共享可达性不自动闭合。** 式 (6) 假定已经给出有意义的内部目标，并满足式 (5)。它没有从终端语义标签自动生成中间目标；实际 latent、权重、保护约束、margin/CE 或任务损失、旧任务保持和 heldout 门仍须检验。
5. **模型族与同一动态系统不同。** 逐点物理实现可随坐标改变 drift、reward centre 和 reset level。每点分别属于某个平稳最优 reset 模型，并不把输入相关参数网络变成一个时变问题的已证全局最优策略。
6. **没有训练加速结论。** 此定理约束一种内部逆的敏感度，并提供可审计的有限权重预算。它没有比较特殊函数、共享可达性投影、任务优化的总成本，也不抹去现有真实任务结果中的不利比较。
7. **一般数学工具不等于模型独有优势。** 保护子空间可达性、矩阵范数预算和回溯凸性是通用方法；这里的常数 3 来自本双通道在指定 log 输出坐标下的具体代数结构。不宣称可逆网络、目标传播或 impulse control 的文献首创。

上述证明已由另一研究代理独立核对：两个辅助引理、行/列范数界、全局定义域的凸性、block 范数及可达时的权重预算均一致。该独立数学复核不增加任何科学执行次数。
