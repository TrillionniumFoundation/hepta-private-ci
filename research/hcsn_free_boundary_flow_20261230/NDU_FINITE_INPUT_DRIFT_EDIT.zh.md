# 固定有限输入与共享漂移权重的 NDU 扩展

2026-12-30。本文只作数学推导；科学求值、资格执行、前向计算、训练与 checkpoint 编辑均为 **0**。不修改已冻结的单输入定理、区间 oracle、八目标程序、协议或实验结果。

## 1. 本文补足的范围

本文将 [NDU_CONTINUOUS_DRIFT_EDIT.zh.md](NDU_CONTINUOUS_DRIFT_EDIT.zh.md) 的同一有界 canonical payoff 定理，扩展到**固定有限任务概率、输入相关的冻结确定漂移特征、共享权重**。所读原稿为 21,174 B，SHA256 `9b50e8d9e5d7b4f08542dd9927d1aeccf649e4cfd481bde650a2735c5458154a`。

记 \(\varphi(z)=(2\pi)^{-1/2}\exp(-z^2/2)\)。结论是：用加权 Gram 代替单输入 Gram，原稿的三个常数保持不变：

\[
L_F=\frac R2+\frac{\lambda R^2}{4\sqrt2},\qquad
B_F=\varphi(1)(2R+\lambda R^2)+\frac{\lambda R^4}{32},
\]

\[
B_U=\frac{B_F}{\kappa-\varepsilon}
 +\frac{\varepsilon L_F^2}{(\kappa-\varepsilon)^3},
\qquad \lambda\ge0,\quad\kappa>\varepsilon\ge0.
\tag{1}
\]

这里的方差是整个任务与路径联合分布的方差。不同输入对应不同漂移特征时，未条件化的 score 通常不是一个 Gaussian；证明必须保留输入条件，不能把单输入证明中的所有 Gaussian 变量直接替换为一个方差等于平均能量的 Gaussian。

这一扩展闭合了原稿明确保留的“输入相关确定特征”数学范围。它没有识别真实 speech/image checkpoint 的收益是否属于该换测度模型，也没有提供该 checkpoint 的新前向或增益证据。

## 2. 冻结输入、条件路径与联合目标

取有限输入集 \(\mathcal I=\{1,\ldots,n\}\)、固定概率 \(p_i\ge0\)、\(\sum_i p_i=1\)。概率为零的输入不影响任何目标或加权能量；以下可等价地只保留 \(p_i>0\) 的支持。

共同时间窗 \(T>0\) 和噪声尺度 \(\sigma>0\) 固定。给定输入 i，在同一个 canonical 路径空间 \(C_0([0,T])\) 上，

\[
X_t=\int_0^t\mu_{i,\theta}(s)\,ds+\sigma W_t^{i,\theta},
\qquad
\mu_{i,\theta}=\mu_{i,0}+\sum_{j=1}^{d}\theta_j\psi_{ij}.
\tag{2}
\]

每个 \(\mu_{i,0}\) 和 \(\psi_{ij}\) 均为冻结的确定 \(L^2[0,T]\) 函数；同一个 \(\theta\in\mathbb R^d\) 用于所有输入。允许冻结 encoder 根据输入 i 产生不同确定特征，但不允许特征在编辑时依赖 \(\theta\) 或随机路径状态。

对每个输入，冻结 Borel payoff \(Y_i=\mathcal Y_i(X)\)，在所有路径上满足同一个范围

\[
A\le Y_i\le B,\qquad R=B-A\ge0.
\tag{3}
\]

不同输入可以有不同的固定费用、目标、reset／不应期或读出泛函，但这些必须已包含在各自同一个 \(\mathcal Y_i\) 中，并在比较的全部编辑点保持不变。共同 A/B 必须覆盖这些差异。本文改变的是式(2)的确定漂移测度，不是在比较过程中重新定义收益。

记输入 i 的条件路径测度为 \(P_{i,\theta}\)，联合测度为

\[
Q_\theta(\{i\}\times d\omega)=p_iP_{i,\theta}(d\omega),
\qquad Y(i,\omega)=Y_i(\omega).
\tag{4}
\]

定义同一个联合目标

\[
m=E_{Q_\theta}Y,\qquad
v=E_{Q_\theta}(Y-m)^2,\qquad
F=m-\lambda(\sqrt{1+v}-1),
\]

\[
\mathcal H(U)=\kappa U+\varepsilon\log\cosh U=F.
\tag{5}
\]

共同有界性仍给 \(0\le v\le R^2/4\)。这里使用一个固定的共同 \(\lambda,\kappa,\varepsilon\)，并未把多个不同 profile 的效用根混为一个根。

## 3. 加权 Gram 与正确的条件 score

输入 i 的 Gram、共享方向的条件能量以及加权能量定义为

\[
(G_i)_{jk}=\int_0^T\psi_{ij}(t)\psi_{ik}(t)\,dt,
\qquad \overline G=\sum_i p_iG_i,
\]

\[
h_{i,\delta}=\sum_j\delta_j\psi_{ij},\qquad
e_i(\delta)=\frac{\delta^TG_i\delta}{\sigma^2},\qquad
\overline e(\delta)=\sum_i p_ie_i(\delta)
 =\frac{\delta^T\overline G\delta}{\sigma^2}.
\tag{6}
\]

物理漂移能量 \(E(\delta)=\delta^T\overline G\delta\) 是输入平均的完整日历 L2 能量，不是计算费用或硬件能耗。随机不应期不能未经证明从各 \(G_i\) 的积分中删去。

给定输入 i 和当前基点 \(\theta\)，令

\[
Z_{i,\delta}^{\theta}=\frac1\sigma\int_0^T
h_{i,\delta}(t)\,dW_t^{i,\theta},\qquad
c_i(\delta,\gamma)=\frac{\delta^TG_i\gamma}{\sigma^2}.
\tag{7}
\]

条件于 i，\(Z_{i,\delta}^{\theta}\) 是均值零、方差 \(e_i(\delta)\) 的 Gaussian，而且

\[
\frac{dP_{i,\theta+\delta}}{dP_{i,\theta}}
 =\exp\!\left(Z_{i,\delta}^{\theta}-\tfrac12e_i(\delta)\right),
\qquad
Z_{i,\delta}^{\theta+\eta\gamma}
 =Z_{i,\delta}^{\theta}-\eta c_i(\delta,\gamma).
\tag{8}
\]

固定的 \(p_i\) 没有额外 score 项。在任何有限维参数紧集上，各条件 Gaussian 指数的一、二阶导数有可积的指数乘多项式支配；输入数有限、收益有界，因此可逐条件微分后有限求和，得到 C2 性。所有下述界对每个 \(\theta\in\mathbb R^d\) 一致成立。

虽然联合 score \(Z_{I,\delta}\) 的方差是 \(\overline e\)，它通常是不同方差 Gaussian 的混合。二阶 score 的减项必须仍为**实际条件输入的** \(c_i(\delta,\gamma)\)，不能在被 Y 加权的期望内直接替换为其平均。

## 4. 联合均值的一阶和二阶界

完整导数为

\[
Dm[\delta]=\sum_i p_iE_{i,\theta}[Y_iZ_{i,\delta}],
\]

\[
D^2m[\delta,\gamma]=\sum_i p_iE_{i,\theta}
 [Y_i(Z_{i,\delta}Z_{i,\gamma}-c_i(\delta,\gamma))].
\tag{9}
\]

各条件 score 及二阶 score 的均值均为零，可将 \(Y_i\) 中心化为 \(Y_i-(A+B)/2\)。由 Cauchy–Schwarz，

\[
|Dm[\delta]|\le\frac R2\sum_i p_i\sqrt{e_i}
\le\frac R2\sqrt{\overline e}.
\tag{10}
\]

对标准正态 Z，有 \(E|Z^2-1|=4\varphi(1)\)。先条件于每个输入再相加，

\[
|D^2m[\delta,\delta]|
\le\sum_i p_i\frac R2\,4\varphi(1)e_i
=2R\varphi(1)\overline e.
\tag{11}
\]

\(e_i=0\) 的条件 score 恒为零，该项直接消失，不需要除以 \(e_i\)。这也避免了在退化特征方向上假设非退化 Gaussian。

## 5. 方差必须独立复制输入和路径

取两个独立的联合样本 \((I_1,X_1),(I_2,X_2)\sim Q_\theta\)。它们的输入标签也独立，概率为 \(p_ip_j\)；条件于标签之后，两条路径独立，即使标签相同也如此。令

\[
D=\frac{(Y_{I_1}(X_1)-Y_{I_2}(X_2))^2}{2},
\qquad 0\le D\le R^2/2,
\qquad v=E_{Q_\theta\otimes Q_\theta}D.
\tag{12}
\]

条件于 \((I_1,I_2)=(i,j)\)，定义

\[
S_{ij,\delta}=Z_{i,\delta}^{(1)}+Z_{j,\delta}^{(2)},
\qquad
q_{ij}(\delta)=e_i(\delta)+e_j(\delta),
\]

\[
\operatorname{Cov}(S_{ij,\delta},S_{ij,\gamma})
=c_i(\delta,\gamma)+c_j(\delta,\gamma).
\tag{13}
\]

它是条件 Gaussian，方差为 \(q_{ij}\)。故

\[
Dv[\delta]=\sum_{i,j}p_ip_jE_{i,j}[D S_{ij,\delta}],
\]

\[
D^2v[\delta,\gamma]=\sum_{i,j}p_ip_jE_{i,j}
 \left[D\left(S_{ij,\delta}S_{ij,\gamma}
 -c_i(\delta,\gamma)-c_j(\delta,\gamma)\right)\right].
\tag{14}
\]

把 D 中心化为 \(D-R^2/4\)。利用
\(\sum_{i,j}p_ip_jq_{ij}=2\overline e\)，得到

\[
|Dv[\delta]|\le\frac{R^2}{4}
 \sum_{i,j}p_ip_j\sqrt{q_{ij}}
\le\frac{R^2}{4}\sqrt{2\overline e}
=\frac{R^2}{2\sqrt2}\sqrt{\overline e},
\]

\[
|D^2v[\delta,\delta]|
\le\frac{R^2}{4}\,4\varphi(1)
 \sum_{i,j}p_ip_jq_{ij}
=2R^2\varphi(1)\overline e.
\tag{15}
\]

因此原单输入方差常数不增加。这个结论来自条件 Gaussian 的精确中心二阶绝对矩和概率平均，不要求所有输入具有相同 \(G_i\)。

若强行给两个副本使用同一个输入标签，所得仅为 \(\sum_i p_i\operatorname{Var}(Y_i\mid i)\)，遗漏

\[
v=\sum_i p_i\operatorname{Var}(Y_i\mid i)
 +\sum_i p_i(m_i-m)^2,
\qquad m_i=E_{i,\theta}Y_i.
\tag{16}
\]

例如两个等概率任务各自恒定取 A、B 时，各条件方差为零，而联合方差为 \(R^2/4\)。这是代数上的区别，不涉及任何新数值实验。独立抽取整个联合样本、保留任务间方差，是原联合 NDU 目标身份的一部分。

## 6. NDU 常数保持不变

式(10)、(11)、(15)与单输入界形式相同，只需将单输入能量替换为 \(\overline e\)。完整链式法则是

\[
DF= Dm-\frac{\lambda}{2\sqrt{1+v}}Dv,
\]

\[
D^2F=D^2m-\frac{\lambda}{2\sqrt{1+v}}D^2v
 +\frac{\lambda}{4(1+v)^{3/2}}Dv\otimes Dv.
\tag{17}
\]

由 \(v\ge0\)，最后一个正外积项也受控，恰得式(1)的 \(L_F,B_F\)：

\[
|DF_\theta[\delta]|\le L_F\sqrt{\overline e(\delta)},
\qquad
|D^2F_\theta[\delta,\delta]|\le B_F\overline e(\delta).
\tag{18}
\]

\(\mathcal H'(u)=\kappa+\varepsilon\tanh u\in[\kappa-\varepsilon,\kappa+\varepsilon]\)，且 \(0\le\mathcal H''(u)\le\varepsilon\)。所以 \(\mathcal H\) 有唯一全局光滑逆。写 \(s=\mathcal H'(U)\)，有

\[
DU=DF/s,\qquad
D^2U=D^2F/s-\mathcal H''(U)\,DF\otimes DF/s^3.
\tag{19}
\]

这给出

\[
|DU_\theta[\delta]|\le\frac{L_F}{\kappa-\varepsilon}
 \sqrt{\overline e(\delta)},\qquad
|D^2U_\theta[\delta,\delta]|\le B_U\overline e(\delta).
\tag{20}
\]

等价地，在有限维权重空间中，

\[
-\frac{B_F}{\sigma^2}\overline G
\preceq\nabla^2F(\theta)
\preceq\frac{B_F}{\sigma^2}\overline G,
\qquad
-\frac{B_U}{\sigma^2}\overline G
\preceq\nabla^2U(\theta)
\preceq\frac{B_U}{\sigma^2}\overline G.
\tag{21}
\]

这些是全局双侧 Hessian 界，不是全局凹性。\(R=0\) 时整个联合收益为同一个常数，所有漂移梯度与 Hessian 均为零；\(R>0\) 也不保证梯度非零。

## 7. 加权 Gram 的退化方向与联合可辨识性

每个 \(G_i\) 半正定，故

\[
\ker\overline G=\bigcap_{i:p_i>0}\ker G_i.
\tag{22}
\]

证明只需注意：\(\delta^T\overline G\delta=0\) 是一组非负项的加权和为零，因此所有正概率输入的 \(\|h_{i,\delta}\|_2^2\) 均为零。反向包含显然成立。

对 \(z\in\ker\overline G\)，每个受支持输入的确定漂移在 L2 意义下完全不变，因而整个联合测度、F 和 U 沿 \(\theta+tz\) 恒定。真实梯度均垂直于该核。不同输入可以提供互补的特征方向，使若干单独奇异的 \(G_i\) 合成正定的 \(\overline G\)。这只是漂移特征映射的联合可辨识性，不证明某个标量 NDU 读出足以识别全部权重。

近似梯度若在已知零能量方向上出现非零分量，不能据此声称存在零能量真实增益；必须将该分量视为误差或身份不一致。概率为零的输入也不能为原目标增加能量约束或增益证据，除非另行规定保护任务。

## 8. 有限编辑、最小平均能量与实际盒

记真实基点梯度 \(g_F=\nabla F(\theta)\)，以及

\[
c_F=\frac{B_F}{2\sigma^2},\qquad
c_U=\frac{B_U}{2\sigma^2}.
\]

\[
|F(\theta+\delta)-F(\theta)-g_F^T\delta|
\le c_F\,\delta^T\overline G\delta.
\tag{23}
\]

U 也有用 \(g_U,c_U\) 替换后的同一式。它来自沿整条编辑线段积分式(21)，不要求前向路径可微，也不把局部 Hessian 的一次观测当成全线段界。

若 \(\overline G\) 正定、\(g_F\ne0\)，对指定正线性响应 \(\Delta_{\rm lin}>0\)，

\[
\min_{\delta:g_F^T\delta=\Delta_{\rm lin}}
 \delta^T\overline G\delta
\quad\Longrightarrow\quad
\delta_*=
 \frac{\Delta_{\rm lin}\overline G^{-1}g_F}
 {D_F},
\quad
D_F=g_F^T\overline G^{-1}g_F>0,
\]

\[
E_* =\Delta_{\rm lin}^2/D_F.
\tag{24}
\]

解唯一。若 \(\overline G\) 半正定，真实 \(g_F\) 位于其值域；\(g_F\ne0\) 时将逆替换为 Moore–Penrose 伪逆仍得一个最优代表，全部无盒最优解可再加 \(\ker\overline G\) 的向量。若 \(g_F=0\)，非零线性响应不可行；这不排除非线性高阶收益变化。

若存在 \(0<\eta<1\) 使 \(c_FE_*\le\eta\Delta_{\rm lin}\)，则真正的有限增益满足

\[
\Delta F\ge(1-\eta)\Delta_{\rm lin}>0,
\qquad
\Delta U\ge
 \frac{(1-\eta)\Delta_{\rm lin}}{\kappa+\varepsilon}>0.
\tag{25}
\]

共同 H 的严格单调性给出第二式；分母是 \(\kappa+\varepsilon\)，不能倒置成更小的下导数界。

实际参数盒和保护约束必须同时满足。若是二维正定 \(\overline G\)，[BOX_CONSTRAINED_DRIFT_EDIT.zh.md](BOX_CONSTRAINED_DRIFT_EDIT.zh.md) 的直线交段思想仍适用：

\[
\delta_0=\Delta_{\rm lin}\overline G^{-1}g_F/D_F,
\qquad z=(-g_{F,2},g_{F,1}),
\]

\[
\delta(t)=\delta_0+tz,\qquad
E(\delta(t))=\Delta_{\rm lin}^2/D_F
 +t^2z^T\overline Gz.
\tag{26}
\]

将 t 限制在该直线与增量盒的交段，投影 0 得唯一盒约束解。这里必须使用实际 \(\overline G\)；不能在输入特征已经改变后，仍无依据地使用旧 \(T\begin{pmatrix}1&1/2\\1/2&1/3\end{pmatrix}\) 的特定逆系数。盒内最优能量也不能继续用无盒的 \(E_*\) 代替。

半正定情形不能照搬唯一性：可能存在不同的合法参数代表具有同一物理漂移和能量，某个伪逆代表不在盒内也不证明其整个核等价类与盒不相交。若增加精确线性保护 \(C\delta=0\)，可在该子空间上重新构造约化 Gram 与梯度；不能忽略保护约束后沿用无约束最优解。

式(25)保证的是**联合目标**增益。它不保证每个输入的收益都改善，不保证零概率输入，也不保证新输入分布上的泛化。额外的逐输入保护需要单独的数学条件与实际检验。

## 9. 严格包含、实际写入与原目标绑定

若已知真实 \(g_{F,j}\in I_j\)，实际写入后解码得到 \(\delta_{\rm app}\)，令

\[
I_{\rm lin}\supseteq\sum_j\delta_{{\rm app},j}I_j,
\qquad
\overline E\ge\delta_{\rm app}^T\overline G\delta_{\rm app}\ge0,
\qquad \overline c_F\ge c_F.
\]

\[
L_{\rm gain}=\inf I_{\rm lin}-\overline c_F\overline E>0
\quad\Longrightarrow\quad
\Delta U\ge L_{\rm gain}/(\kappa+\varepsilon)>0.
\tag{27}
\]

对指定线性响应的有限误差，也仍有

\[
|\Delta F-\Delta_{\rm lin}|
\le \max|I_{\rm lin}-\Delta_{\rm lin}|
 +\overline c_F\overline E.
\tag{28}
\]

这些条件只使用实际存储增量；不假定 Q32 或 binary64 舍入后仍满足名义等式。盒、精确保护和父参数身份必须按实际增量另验。零实际增量不构成非零收益。固定格点也不能从连续小步定理推出任意小的非零可接受步。

构造原梯度包含时，可从每个输入的同一条件一、二阶原始矩开始。写 \(s_i=E_{i,\theta}Y_i^2\)，则

\[
m=\sum_i p_im_i,\qquad
v=\sum_i p_is_i-m^2,
\]

\[
\nabla m=\sum_i p_i\nabla m_i,\qquad
\nabla v=\sum_i p_i\nabla s_i-2m\nabla m,
\qquad
g_F=\nabla m-\frac{\lambda\nabla v}{2\sqrt{1+v}}.
\tag{29}
\]

所需的是这些真实量的有效包含界以及同一 \(p_i\) 和 \(\overline G\)。知道共同范围 A/B 和曲率常数，不会自动产生各输入的解析梯度。区间 v 可与真实数学范围 \([0,R^2/4]\) 相交；若交集为空，必须报告不一致，不能把错误包含静默改成合法值。

有限任务原子不等于有限数值样本已经精确求出条件路径期望。浮点 quad 的误差估计、高精度交叉相符、有限样本统计或固定旧网格梯度，都不能自动充当式(27)—(29)的确定性包含。若另有近似特征或 Gram 误差，须补入相应的严格漂移或能量误差；本文未用“冻结 encoder”一词替代这些身份检查。

## 10. 仓库系数与仍未完成的真实任务映射

原稿所绑定的 NDU profile 仍是风险系数 \(\lambda=.1\)、\(\kappa=1.02\)、\(\varepsilon=.005\)。按标称十进制设计值作为精确有理数解释，式(1)保持

\[
L_F=\frac R2+\frac{R^2}{40\sqrt2},\qquad
B_F=\varphi(1)(2R+R^2/10)+R^4/320,
\]

\[
B_U=\frac{200}{203}B_F+\frac{40000}{203^3}L_F^2,
\qquad \Delta F>0\Longrightarrow
\frac{40}{41}\Delta F\le\Delta U\le\frac{200}{203}\Delta F.
\tag{30}
\]

实际程序若使用 binary64 系数，应绑定其精确位型对应的有理值并控制原运算舍入；不能把设计十进制分数替换进去后仍声称输入身份不变。本稿没有执行系数求值或根求解。

这一定理允许固定的有限 speech/image 任务索引在数学上共享漂移权重，并允许输入相关、事先冻结的确定特征。然而，现有 checkpoint 中一个随权重改变的确定重建收益 \(Y_i(\theta)\)，并不会仅因列出了任务概率就变成固定 canonical \(Y_i\) 的漂移换测度。实际原收益、条件路径模型、固定 encoder 输出与 \(\psi_{ij}\) 的对应仍须明确建立。

特别地，任务权重随参数变化会产生概率 score；特征随参数变化会产生额外漂移导数；随机状态相关特征不再具有本文的确定 Gaussian score；收益显式依赖参数会产生额外 payoff 导数。改变噪声、费用、reset 或目标定义也不在当前合同内。不能把这些变化仅吸收到平均 Gram 后忽略。

因此，有限输入定理支持的是：在全部身份成立、原均值与联合方差梯度已有有效包含、实际增量满足盒与保护时，构造共享权重的有限原 NDU 增益条件。它不证明任意真实 checkpoint 的这些前提已经满足，也不将合成计数收益换成原任务收益。本稿未新增实际模型前向、权重编辑、性能比较或泛化结论。
