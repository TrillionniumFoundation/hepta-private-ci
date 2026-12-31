# 固定有界 canonical payoff 的 NDU 连续漂移编辑

2026-12-30。本文只作数学推导；科学求值、资格执行、数据拟合、训练和 checkpoint 编辑均为 **0**。不改变已冻结的算子、协议或结果。

## 0. 结论与原目标身份

对同一个、与漂移参数无显式依赖的有界 canonical payoff，本文证明原 NDU 形式的全局一阶和二阶界，并由它构造最小漂移能量的线性响应提案及真实有限 NDU 增益的充分条件。核心常数为

\[
L_F=\frac R2+\frac{\lambda R^2}{4\sqrt2},\qquad
B_F=\varphi(1)(2R+\lambda R^2)+\frac{\lambda R^4}{32},
\]

\[
B_U=\frac{B_F}{\kappa-\varepsilon}
 +\frac{\varepsilon L_F^2}{(\kappa-\varepsilon)^3}.
\tag{1}
\]

这里 R 是 payoff 的固定取值范围宽度；这些常数的归一化是

\[
|DF_\mu[h]|\le\frac{L_F}{\sigma}\|h\|_2,
\quad
|D^2F_\mu[h,h]|\le\frac{B_F}{\sigma^2}\|h\|_2^2,
\quad
|D^2U_\mu[h,h]|\le\frac{B_U}{\sigma^2}\|h\|_2^2.
\tag{2}
\]

式(1)的候选常数经独立推导成立。它们是方便的统一上界，不声称为最优常数，也不证明 F 或 U 关于漂移权重全局凹。

本文继承 [CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md](CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md) 的固定确定性漂移特征及完整日历换测度合同，所读版本为 28,637 B，SHA256 `21def88c383830035b2de60189816d855fa1e78bef62a69d1bd1e1d2e81ba364`。新增部分是原 NDU 的均值—方差复合、双独立副本 Hessian，以及隐式效用和有限增益控制。

仓库原 speech 编辑目标的固定来源是 [WSP_SPEECH_EDIT_PROTOCOL.zh.md](WSP_SPEECH_EDIT_PROTOCOL.zh.md)，所读版本为 15,396 B，SHA256 `45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7`。该协议明确采用

\[
F=m-.1(\sqrt{1+v}-1),\qquad
1.02U+.005\log\cosh U=F.
\tag{3}
\]

本稿的风险系数 \(\lambda=.1\) 对应原 profile 的 `beta`，而原名为 `lambda_NDU=.005` 的参数对应本稿的 \(\varepsilon\)。不能因为两个地方都使用字母 lambda 就互换它们。

**式(3)的目标函数形式相同，不等于已识别同一个真实任务收益。** 现有 checkpoint 的图像／语音收益及其权重变化尚未在本文中识别为下述固定 canonical payoff 的确定漂移换测度。本文的 NDU 增益结论以该身份成立为前提，不把计数收益、合成目标或未知路径收益冒充已经绑定的原 checkpoint 目标。

## 1. 固定模型、payoff 与确定漂移特征

取固定 T>0、\(\sigma>0\)，canonical 路径空间 \(\Omega=C_0([0,T])\)，坐标过程记为 X。在 \(P_\mu\) 下，

\[
X_t=\int_0^t\mu(s)\,ds+\sigma W_t^\mu,
\qquad \mu\in L^2[0,T]\text{ 为确定函数}.
\tag{4}
\]

固定同一个 Borel payoff \(Y=\mathcal Y(X)\)，逐路径满足

\[
A\le Y\le B,\qquad R=B-A\ge0.
\tag{5}
\]

同一个 \(\mathcal Y\)、同一个 A/B 和相同噪声、时间窗、reset／不应期规则在所有编辑点保持不变。它可以是不光滑的路径泛函；不要求单条 spike 路径处处可微。关键是参数只改变确定漂移的测度，不同时改写 payoff 的定义。

若另有固定概率的任务索引或外部随机变量，可在固定乘积空间上使用 \(P_\mu\otimes\nu\) 与同一个有界 payoff；两个副本须独立复制整个输入对。这里保持共同的确定漂移合同及固定的 \(\nu\)。依任务索引变化的漂移编辑、改变混合概率或状态相关特征，不能不经重新分析就继续使用本文这个单一 Gram。

定义

\[
m(\mu)=E_\mu Y,\qquad
v(\mu)=E_\mu[(Y-m)^2],
\]

\[
F(\mu)=m-\lambda(\sqrt{1+v}-1),\qquad
\mathcal H(U)=\kappa U+\varepsilon\log\cosh U=F,
\tag{6}
\]

其中 \(\lambda\ge0\)、\(\kappa>\varepsilon\ge0\) 固定。这里是原来的 \(\sqrt{1+v}-1\)，不是未正则化的标准差 \(\sqrt v\)；后者在 v=0 附近不能直接继承以下界。

由中心点 \(c=(A+B)/2\) 可得

\[
0\le v=E(Y-c)^2-(m-c)^2\le R^2/4.
\tag{7}
\]

令冻结确定特征 \(\psi_j\in L^2[0,T]\)，

\[
\mu_\theta=\mu_0+\Psi\theta,
\qquad \Psi\theta=\sum_{j=1}^p\theta_j\psi_j,
\qquad G_{ij}=\int_0^T\psi_i\psi_j.
\tag{8}
\]

特征不能在当前编辑中随参数或随机神经元状态变化。能量 \(\delta^TG\delta=\|\Psi\delta\|_2^2\) 指完整日历上的漂移 L2 能量，不是计算资源或硬件能耗。随机不应期窗口不能未经新证明就从确定 Gram 积分中删去。

## 2. 换测度、score 与有限维光滑性

对确定方向 h、k，定义

\[
Z_h^\mu=\frac1\sigma\int_0^T h(t)\,dW_t^\mu,
\qquad e_h=\frac{\|h\|_2^2}{\sigma^2},
\qquad c_{h,k}=\frac{\langle h,k\rangle_2}{\sigma^2}.
\tag{9}
\]

有限换测度为

\[
\frac{dP_{\mu+h}}{dP_\mu}
=\exp(Z_h^\mu-e_h/2).
\tag{10}
\]

在任意有限维确定方向空间和紧参数集上，Gaussian 指数密度的一、二阶导数受可积的指数乘多项式支配。Y 有界，后文的双副本 payoff 也有界，因此可以微分期望，得到有限维 C2 性。下述所有全局界均在固定 payoff 合同下对任意确定 \(\mu\in L^2\) 成立。

score 本身随基点变化：

\[
Z_h^{\mu+\eta k}=Z_h^\mu-\eta c_{h,k}.
\tag{11}
\]

因此

\[
Dm[h]=E_\mu[YZ_h],
\qquad
D^2m[h,k]=E_\mu[Y(Z_hZ_k-c_{h,k})].
\tag{12}
\]

Hessian 的减项不能省略。令 \(\varphi(z)=(2\pi)^{-1/2}e^{-z^2/2}\)。标准正态 Z 满足

\[
E|Z^2-1|=4\varphi(1).
\tag{13}
\]

利用 score 及二阶 score 的均值为零，把 Y 换为 \(Y-(A+B)/2\)，于是

\[
|Dm[h]|\le\frac R2\sqrt{e_h},\qquad
|D^2m[h,h]|\le2R\varphi(1)e_h.
\tag{14}
\]

第一个界使用 Cauchy–Schwarz，第二个界使用式(13)。它们不需要 Y 本身非负。

## 3. 双独立副本给出方差的全局导数界

在 \(P_\mu\otimes P_\mu\) 上取两个独立副本 \(Y_1,Y_2\)，定义

\[
D(Y_1,Y_2)=\frac{(Y_1-Y_2)^2}{2},
\qquad 0\le D\le R^2/2,
\qquad v=E_{\mu\otimes\mu}D.
\tag{15}
\]

这个 D 是固定的两路径泛函，不包含一个需要随基点重新定义的 m。两个副本必须独立、来自同一个当前测度；不能用任意相关副本后仍沿用式(15)。

令 \(S_h=Z_h^{(1)}+Z_h^{(2)}\)。则

\[
ES_h=0,\qquad ES_hS_k=2c_{h,k},\qquad
\operatorname{Var}(S_h)=2e_h.
\tag{16}
\]

两副本共同漂移修改的密度为 \(\exp(S_h-e_h)\)，故

\[
Dv[h]=E[D S_h],\qquad
D^2v[h,k]=E[D(S_hS_k-2c_{h,k})].
\tag{17}
\]

双副本 score 的协方差与 Hessian 减项均有因子 2。式(7)中的 \(v\le R^2/4\) 不能被误用成路径上 \(D\le R^2/4\)；D 的正确路径上界是 \(R^2/2\)。

把 D 中心化为 \(D-R^2/4\)，得到

\[
\boxed{|Dv[h]|\le\frac{R^2}{2\sqrt2}\sqrt{e_h}.}
\tag{18}
\]

对 h=h，写 \(S_h=\sqrt{2e_h}Z\)，由式(13)

\[
\boxed{|D^2v[h,h]|
\le\frac{R^2}{4}\,(2e_h)\,4\varphi(1)
=2R^2\varphi(1)e_h.}
\tag{19}
\]

h=0 时两式直接成立。整个推导避免了对 \(E[Y^2]-m^2\) 的两个较大项分别作粗界后失去平移不变性；常数只依赖范围宽度 R。

## 4. 原 F 的完整链式法则与常数

对式(6)直接微分：

\[
DF[h]=Dm[h]-\frac{\lambda}{2\sqrt{1+v}}Dv[h],
\]

\[
D^2F[h,k]=D^2m[h,k]
-\frac{\lambda}{2\sqrt{1+v}}D^2v[h,k]
+\frac{\lambda}{4(1+v)^{3/2}}Dv[h]Dv[k].
\tag{20}
\]

最后一个外积项带正号。由 v>=0 及式(14)/(18)/(19)，

\[
|DF[h]|\le
\left(\frac R2+\frac{\lambda R^2}{4\sqrt2}\right)\sqrt{e_h},
\]

\[
|D^2F[h,h]|\le
\left[
2R\varphi(1)+\lambda R^2\varphi(1)
+\frac\lambda4\left(\frac{R^2}{2\sqrt2}\right)^2
\right]e_h
=B_Fe_h.
\tag{21}
\]

这证明式(1)中 LF、BF。这里不是对一个前向误差上界求导，而是先写完整导数，再逐项估计。特别地，关于固定收益向量的某种凹性，不能不经证明地转移为关于 Gaussian 漂移权重的凹性。

## 5. 隐式 U 的存在、梯度和 Hessian

\[
\mathcal H'(u)=\kappa+\varepsilon\tanh u
\in[\kappa-\varepsilon,\kappa+\varepsilon],
\qquad
\mathcal H''(u)=\varepsilon\operatorname{sech}^2u\in[0,\varepsilon].
\tag{22}
\]

因为 \(\kappa-\varepsilon>0\)，\(\mathcal H\) 严格递增且从 \(\mathbb R\) 映满 \(\mathbb R\)，存在唯一全局光滑逆。一般有界 payoff 的根不必在旧特定任务的 `[-4,0]` 区间内；该旧数值根区间不能被当作本定理的普遍假设。

令 \(s=\mathcal H'(U)>0\)，则

\[
DU[h]=\frac{DF[h]}s,
\]

\[
D^2U[h,k]=\frac{D^2F[h,k]}s
-\frac{\mathcal H''(U)}{s^3}DF[h]DF[k].
\tag{23}
\]

隐式变换的第二项是负的 rank-one 项。用于双侧绝对值控制时，

\[
|DU[h]|\le L_U\sqrt{e_h},\qquad
L_U=\frac{L_F}{\kappa-\varepsilon},
\]

\[
\boxed{|D^2U[h,h]|\le
\left[\frac{B_F}{\kappa-\varepsilon}
+\frac{\varepsilon L_F^2}{(\kappa-\varepsilon)^3}\right]e_h.}
\tag{24}
\]

因此 BU 正确。若只求二阶上界，负项可保留而得到更紧的单侧估计；本文为统一有限响应控制使用式(24)。\(\mathcal H^{-1}\) 凹且递增，不意味着未知凹性的 F 与它复合后必然凹。

## 6. 全局有限修改余项与 NDU 真增益

定义

\[
c_F=\frac{B_F}{2\sigma^2},\qquad
c_U=\frac{B_U}{2\sigma^2},\qquad
\mathcal E(\delta)=\delta^TG\delta.
\tag{25}
\]

沿整条编辑线段应用 Taylor 积分余项，因式(2)对基漂移统一成立，

\[
|F(\theta+\delta)-F(\theta)-g_F^T\delta|
\le c_F\mathcal E(\delta),\qquad g_F=\nabla_\theta F,
\]

\[
|U(\theta+\delta)-U(\theta)-g_U^T\delta|
\le c_U\mathcal E(\delta),\qquad g_U=g_F/s.
\tag{26}
\]

因有限维 Hessian 对称，等价的矩阵序界为

\[
-\frac{B_F}{\sigma^2}G\preceq\nabla^2F\preceq\frac{B_F}{\sigma^2}G,
\qquad
-\frac{B_U}{\sigma^2}G\preceq\nabla^2U\preceq\frac{B_U}{\sigma^2}G.
\tag{27}
\]

这不是正的曲率下界。若 \(\Delta F=F(\theta+\delta)-F(\theta)>0\)，由式(22)对两个真实根之间积分，

\[
\boxed{\frac{\Delta F}{\kappa+\varepsilon}
\le\Delta U\le
\frac{\Delta F}{\kappa-\varepsilon}.}
\tag{28}
\]

因此真正的正 F 增益就是同一 NDU 的正 U 增益，并有定量下界。**正增益的下界使用 \(\kappa+\varepsilon\)**，不能错误地使用较小的分母。若只为判定增益，用式(28)不必先求一个近似 U 根；基点 payoff、m/v 及梯度的计算并未因此消失。

## 7. 指定响应的最小漂移能量编辑

先设 G 正定且 \(g_F\ne0\)，记

\[
D_F=g_F^TG^{-1}g_F>0.
\tag{29}
\]

给定目标线性 F 增益 d>0，约束 \(g_F^T\delta=d\) 下最小化 \(\mathcal E(\delta)\)。Cauchy–Schwarz 给出 \(d^2\le D_F\mathcal E(\delta)\)，等号方向唯一，故

\[
\boxed{\delta_F^*=\frac{dG^{-1}g_F}{D_F},\qquad
\mathcal E(\delta_F^*)=\frac{d^2}{D_F}.}
\tag{30}
\]

于是

\[
\Delta F\ge d-c_Fd^2/D_F.
\tag{31}
\]

当提案可行、\(c_F>0\)，且取 \(0<\eta<1\)、

\[
0<d\le\eta D_F/c_F,
\]

\[
\boxed{\Delta U\ge\frac{(1-\eta)d}{\kappa+\varepsilon}>0.}
\tag{32}
\]

这是有限修改后的真实同目标 NDU 增益，不只是线性化评分变大。它没有声称精确实现指定的非线性目标，也不是总体训练成本的最小化。

若直接指定线性 U 响应 \(d_U\)，则

\[
D_U=g_U^TG^{-1}g_U=D_F/s^2,
\quad
\delta_U^*=\frac{d_U G^{-1}g_U}{D_U},
\quad
|\Delta U-d_U|\le c_Ud_U^2/D_U.
\tag{33}
\]

两种精确方向相同，只差尺度；\(d=s d_U\) 时两个提案一致。直接 U 方案需要正确的 s 或其严格误差控制，F 方案的正增益判定不需要它。

R=0 时 Y 恒定，所有漂移梯度均为零，不能产生非零增益。即使 R>0，也不保证 \(g_F\ne0\)：payoff 可与驱动无关，或者均值和风险切向抵消。不能从先前计数 \(M_a<0\) 自动推出一般 NDU 的 \(F_a\ne0\)。当 \(g_F=0,d>0\) 时线性约束无解；这不排除更高阶的非线性变化。现有统一常数只给 \(D_F\le L_F^2/\sigma^2\)，没有统一正下界。

## 8. 盒约束、保护方向和实际应用增量

设当前参数在闭盒 \([\ell,u]\) 内。对已选非零方向 \(\delta_F^*\)，可行射线步长上限为

\[
\alpha_{\rm box}=\min\left\{
\min_{\delta_j^*>0}\frac{u_j-\theta_j}{\delta_j^*},
\min_{\delta_j^*<0}\frac{\ell_j-\theta_j}{\delta_j^*}\right\},
\tag{34}
\]

空集合的最小值取正无穷。若 \(\alpha_{\rm box}>0\)，取

\[
0<\alpha\le
\min\{1,\alpha_{\rm box},\eta D_F/(c_Fd)\}
\tag{35}
\]

便保持整条线段在盒内，并给

\[
\Delta U\ge\frac{(1-\eta)\alpha d}{\kappa+\varepsilon}>0.
\tag{36}
\]

盒内点且梯度非零时存在足够小的正步；盒边界处可能 \(\alpha_{\rm box}=0\)，不能保证选定方向可用。逐坐标裁剪或量化会改变响应、能量及保护条件，必须以实际应用增量重新核对。

若需精确保持固定线性对象 Cθ，取 Z 的列为 ker C 的基，设

\[
H=Z^TGZ,\quad g_Z=Z^Tg_F,\quad
D_C=g_Z^TH^{-1}g_Z.
\]

\[
\delta_C^*=\frac{d ZH^{-1}g_Z}{D_C},\qquad
C\delta_C^*=0,\quad
\mathcal E(\delta_C^*)=d^2/D_C,
\tag{37}
\]

条件是保护子空间非零且 DC>0。式(31)/(32)以及沿该保护方向使用的式(34)—(36)，以 DC 替换 DF 后成立。直接 U 目标也须先在同一保护子空间中形成梯度与逆 Gram，不能仅换分母而保留原来的无约束向量。若 DC=0，则保护后的线性正响应不可达。

G 奇异时，精确梯度消去 ker G，可在可辨识商空间用 Moore–Penrose 逆；系数零空间仍需与盒及保护条件共同处理。数值梯度在 ker G 的不一致分量不能被解释成零能量收益。把某个非线性旧能力的当前梯度放入 C，只给一阶保护，不给有限编辑后的精确保持。

## 9. 严格计算误差、实际写入与正增益门

假设在同一真实基点，已得到分量包含界 \(g_{F,j}\in I_j\)，并有 \(\overline c_F\ge c_F\)。对从实际存储或应用接口解码出的 \(\delta_{\rm app}\)，用向外算术得到

\[
I_{\rm lin}\supseteq\sum_j\delta_{{\rm app},j}I_j,
\qquad
\overline E\ge\delta_{\rm app}^TG\delta_{\rm app}\ge0.
\]

\[
\boxed{L_{\rm gain}=\inf I_{\rm lin}-\overline c_F\overline E>0
\quad\Longrightarrow\quad
\Delta U\ge\frac{L_{\rm gain}}{\kappa+\varepsilon}>0.}
\tag{38}
\]

此门使用实际增量，不依赖名义提案仍精确满足线性等式，也不要求把中点梯度当成真梯度。若用中点 \(\widehat g\) 和严格半宽 \(e_j\)，可改写为

\[
L_{\rm gain}=\widehat g^T\delta_{\rm app}
-\sum_j e_j|\delta_{{\rm app},j}|
-\overline c_F\overline E.
\tag{39}
\]

实际接受编辑还须同时核对 \(\theta+\delta_{\rm app}\in[\ell,u]\)、所声称的精确保护 \(C\delta_{\rm app}=0\) 及同一输入／目标身份。一个正的增益下界本身不证明这些接口约束已经满足。

若目标是相对真实基点的 F 响应 d>0，也可直接界

\[
E_{\rm target}=\max|I_{\rm lin}-d|+\overline c_F\overline E.
\quad E_{\rm target}\le\eta d<d
\ \Longrightarrow\
\Delta U\ge(1-\eta)d/(\kappa+\varepsilon)>0.
\tag{40}
\]

相对增益中同一个真实基值代数消去，不需要另加基值近似误差。若指定的是独立绝对 U 目标 \(U_\star\)，则不同：设 \(|U-\widehat U|\le e_0\)、\(|g_{U,j}-\widehat g_{U,j}|\le e_j^U\)，必须使用

\[
|U(\theta+\delta_{\rm app})-U_\star|
\le |\widehat U+\widehat g_U^T\delta_{\rm app}-U_\star|
+e_0+\sum_j e_j^U|\delta_{{\rm app},j}|
+\overline c_U\overline E.
\tag{41}
\]

只有右端严格小于 \(\max(0,|\widehat U-U_\star|-e_0)\)，才能据此判定真实目标误差严格下降。此处隐式根的数值残差并非自动是 root 包含界；需要正确根区间、单调性及向外求值等独立依据。

梯度包含界本身也要守住原目标。若 m、v、各自切向已有严格包含，可对

\[
g_{F,j}=m_j-\lambda v_j/(2\sqrt{1+v})
\tag{42}
\]

作向外区间计算。v 的已知范围是 \([0,R^2/4]\)，与数值包含区间相交是利用真数学范围，不能把不一致的空交集隐藏为一个合法值。不能把计数梯度直接当成一般 payoff 的均值／方差梯度。

若只有近似 Gram，已知严格 \(\|G-\widetilde G\|_2\le e_G\) 时可用

\[
\overline E\ge\delta^T\widetilde G\delta+e_G\|\delta\|_2^2
\tag{43}
\]

并对右端计算向外控制。若实际确定漂移另有 L2 偏差 \(\|h_{\rm actual}-\Psi\delta_{\rm app}\|_2\le e_h\)，但 payoff 与其他合同仍相同，可在 F 增益下界中再减去 \(L_Fe_h/\sigma\)。改变噪声、reset、任务定义或费用后，不能只补这一个漂移误差项。

浮点 quad 的误差估计、两套高精度数值相符、有限验证样本或一次任务通过，都不自动提供式(38)—(43)要求的严格包含。带失败概率的统计区间也不能被无条件改称确定性包含界。零实际增量只给零增益，不能作为非零编辑成功。

## 10. 仓库固定系数的精确代入

把式(3)的标称十进制系数按数学设计值解释为精确实数时，

\[
\lambda=\frac1{10},\quad \kappa=\frac{51}{50},\quad
\varepsilon=\frac1{200},\quad
\kappa-\varepsilon=\frac{203}{200},\quad
\kappa+\varepsilon=\frac{41}{40}.
\]

\[
L_F=\frac R2+\frac{R^2}{40\sqrt2},\qquad
B_F=\varphi(1)\left(2R+\frac{R^2}{10}\right)+\frac{R^4}{320},
\]

\[
\boxed{B_U=\frac{200}{203}B_F+
\frac{40000}{203^3}L_F^2.}
\tag{44}
\]

对正 F 增益，

\[
\frac{40}{41}\Delta F\le\Delta U\le\frac{200}{203}\Delta F.
\tag{45}
\]

这些是符号和有理代入，没有执行数值求值。\(\lambda=\varepsilon=0,\kappa=1\) 时退化到纯均值读出；若 \(Y=N_T\in[0,K]\)，式(25)恰给旧 WSP 的 \(c_F=K\varphi(1)/\sigma^2\)，是常数因子的一个独立一致性检查。

绑定实际程序时，标称十进制值和存储的 binary64 位型不能混同。若原冻结 profile 使用 binary64 系数，应还原其精确二进制有理值，并另外控制原运算的舍入；不能以本节的十进制设计分数替换实际输入后仍声称位型身份相同。一般式(1)—(43)可以使用实际正参数及其有效包含界，本节的设计值代入不是对原浮点程序的逐位保证。

## 11. 可接现有逐事件 oracle 的受限计数收益

固定同一个 canonical reset 计数 \(N_T\in[0,K]\)，并明确另行选择

\[
Y=\alpha_Y+\beta_Y N_T/K,
\quad
A=\min(\alpha_Y,\alpha_Y+\beta_Y),\quad
B=\max(\alpha_Y,\alpha_Y+\beta_Y),\quad R=|\beta_Y|.
\tag{46}
\]

这里 \(\alpha_Y,\beta_Y\) 是本节固定的 payoff 缩放常数，不是原 profile 的风险系数 `beta`。若 \(\beta_Y=0\)，收益恒定，没有非零 NDU 漂移梯度。

记 \(p_n=P(N_T\ge n)\)，逐路径的有限和恒等式给出

\[
M=E N_T=\sum_{n=1}^Kp_n,\qquad
S_2=E[N_T^2]=\sum_{n=1}^K(2n-1)p_n,
\]

\[
m=\alpha_Y+\frac{\beta_Y}{K}M,\qquad
v=\frac{\beta_Y^2}{K^2}(S_2-M^2).
\tag{47}
\]

在 b=0、固定同距 reset 的模型中，\(p_n\) 正是已审的累计首达项 \(F(nx,a,\sigma,T-(n-1)r)\)。对确定参数方向 j，

\[
M_j=\sum_np_{n,j},\qquad
S_{2,j}=\sum_n(2n-1)p_{n,j},
\]

\[
m_j=\frac{\beta_Y}{K}M_j,\qquad
v_j=\frac{\beta_Y^2}{K^2}(S_{2,j}-2M M_j).
\tag{48}
\]

现有固定 x=1/2、sigma=3/4、T=2、r=1/4 的 interval oracle 已在源码接口中提供八项累计 F/Fa/Fb。因此，在数学上这些逐项包含值足以经式(47)/(48)/(42)构造这种固定计数收益的 NDU F 梯度，再接式(38)。对于 b 方向必须使用累计 Fb，不能用终点密度导数或恒漂移 a 导数代替。

这是一条收益身份明确的受限接口；\(\alpha_Y=0,\beta_Y=K\) 时恢复原始计数 payoff。它不是把原多模态收益换成 spike 数后仍宣称原任务 NDU 提高。本文没有修改已冻结 interval/oracle 源码，也没有实际求出式(47)/(48)、运行 NDU 根求解或应用编辑。

## 12. 应用于真实 checkpoint 前仍须闭合的身份

原仓库的固定 speech 收益为有效 mask 下的 \(-1/4-\mathrm{MSE}/2\)，image 收益为 \(-1/4-\mathrm{MSE}\)，128 个原子及其概率、成本/profile、输入顺序和 generation 均已另行绑定。本文没有证明该权重编辑可以表示为固定 \(\mathcal Y\) 下的确定漂移测度修改。

若真实工程中的收益写成 \(Y_\theta\)，而不是固定 Y，则在相应导数存在且允许与期望交换时，对参数方向 δ 的微分还包含显式收益导数，例如

\[
D_\theta m[\delta]
=E_{\mu_\theta}[Y_\theta Z_{\Psi\delta}]
+E_{\mu_\theta}[D_\theta Y_\theta[\delta]],
\tag{49}
\]

并在 Hessian 中出现进一步交叉及二阶项。仅知道 \(Y_\theta\) 有界不足以控制这些额外导数，不能套用当前常数。改变任务概率、归一化、费用、continuation 定义或随机特征，也需要重新核对同一目标与换测度合同。

因此，若要声明某个真实 checkpoint 的原 NDU 增益，至少必须绑定：同一个实际 payoff 与取值范围、同一个完整概率/费用 profile、参数到确定漂移特征的映射、保持不变的噪声与 reset 规则、原 m/v 梯度的严格包含，以及实际存储增量与能量/盒/保护条件。若没有这些身份，结论仍是条件性的数学方法，而非该 checkpoint 的已实现收益。

本稿使用导数构造有限提案；在特定模型有解析导数时，提案可以不调用 BP 或梯度下降。这不等于无导数学习，也不消除获取 payoff、梯度、严格误差界、保护约束和实际执行证据的成本。本文没有进行训练、推广到任意神经网络、验证泛化、宣称知识注入或给出训练速度优势。
