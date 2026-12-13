# 冻结 HX 现金流后：外部成本如何产生可微的神经干预边界

这是 `hx_matched_reset_global_optimality.md` 的直接解析推论。只作证明，
未运行新实验，未改已冻结代码、样本或资格门。它解决一个具体的模型
接口问题：**原金融边界固定时，仍可通过独立控制成本得到非平凡、
可微的最优干预阈值**。金融 b 的重新定价与此处的神经阈值变化必须分开。

## 1. 模型合同

沿用主定理的严格保守域、原 log diffusion、正折现与正 payout。
现在把原金融边界记为 b_0，以免与移动的控制阈值混淆。始终冻结：

\[
x=\log(V/b_0),\quad
\mathcal L=D\partial_{xx}+\nu\partial_x,\quad
f(x)=f_{b_0}(x),\quad
R=\alpha b_0/m.
\]

x≤0 的源项继续明确为
\(f(x)=\delta b_0e^x+R-[(1-\pi)C+p]\)。
它在整个实线上连续、严格递增，并满足主定理的指数增长界。

物理 reset 点固定为 \(V_{\rm reset}=b_0e^a\)，其中 a>0；
等待时间 τ>0 固定。控制动作只有 active 状态下支付成本并进入
强制 waiting，没有免费永久退出/abandon 动作。特别是后面出现负的
干预续值时，不能添加一个免费退出选项后还沿用同一值函数。

令 s=e^{-rτ}，K_0=sE(a)>0 是主定理匹配成本。现在将 K 当作
**独立外部控制参数**，而不是随金融 b 重算的匹配成本。首先讨论：
对于每个固定 K，所有未来 episode 均使用这个同一 K。

控制阈值 c 用原 log 坐标表示：

\[
V_{\rm neural}(K)=b_0e^{c(K)}.
\]

变化的 c 不是金融债务价格内部的 b_0；d_{b_0} 和 f_{b_0} 不随 c
或 K 重新定价。

## 2. 固定 ODE 的 particular 解与候选族

将原 E 从 x≥0 延拓为整个实线上的 ODE 解 \(\mathcal E\)：

\[
D\mathcal E''+\nu\mathcal E'-r\mathcal E+f=0,
\qquad\mathcal E(0)=\mathcal E'(0)=0.                \tag{1}
\]

在 x≥0，\(\mathcal E=E\)；在 x<0，使用上述冻结源项延拓。这个
\(\mathcal E\) 是构造 particular solution 的数学函数，**不是**
将原停止侧零值强行当作一个满足继续运行 ODE 的解。它在负半线的
可能增长，不会作为最终停止区的 value 使用。

记

\[
H(x)=e^{-\gamma x}.
\]

对 c<a 定义

\[
A_c=\frac{\mathcal E'(c)}{\gamma H(c)},\qquad
U_c(x)=\mathcal E(x)+A_cH(x),                       \tag{2}
\]

\[
B_c=U_c(c)=\mathcal E(c)+\frac{\mathcal E'(c)}\gamma,
\qquad
\rho_c=1-s\frac{H(a)}{H(c)}
=1-se^{-\gamma(a-c)}>0.                            \tag{3}
\]

U_c 满足原继续运行 ODE、无正指数爆炸模态，且
\(U_c'(c)=0\)。如果令

\[
\boxed{
K(c)=sE(a)-\mathcal E(c)
-\frac{\mathcal E'(c)}\gamma
\left[1-se^{-\gamma(a-c)}\right],
}                                                 \tag{4}
\]

则其干预匹配条件恰为

\[
B_c=-K(c)+sU_c(a).                                 \tag{5}
\]

特别地 K(0)=K_0、A_0=B_0=0、U_0=E 在正半线成立。

## 3. 平移后的零矩给出真正的 obstacle gap

式 (2) 仅有 smooth fit 与 value matching 还不够。要证明最优性，
需要 \(U_c(x)\ge B_c\) 对所有 x>c 成立，而不能只检查原 E≥0。

令

\[
\mathcal H(x)=\mathcal E'(x)+\gamma\mathcal E(x).
\]

从 (1) 和正无穷处的 O(1+e^x) 增长，向后积分可得对每个有限 c：

\[
\mathcal H(c)
=\frac1D\int_0^\infty e^{-\eta z}f(c+z)\,dz.
\]

所以

\[
\boxed{
B_c=\frac1{D\gamma}\int_0^\infty e^{-\eta z}f(c+z)\,dz.
}                                                 \tag{6}
\]

这不是额外假定一个新的矩条件。因为 \(D\eta\gamma=r\)，由 (6)
直接得到

\[
\int_0^\infty e^{-\eta z}[f(c+z)-rB_c]\,dz=0.        \tag{7}
\]

定义 shifted source 与 obstacle gap

\[
\widetilde f_c(z)=f(c+z)-rB_c,\qquad
G_c(z)=U_c(c+z)-B_c,\quad z\ge0.
\]

\(\widetilde f_c\) 严格递增，具有指数增长界与零矩 (7)；G_c 的边界
值和一阶导数均为零，满足

\[
DG_c''+\nu G_c'-rG_c+\widetilde f_c=0.
\]

因此主定理的同一个 S 论证适用：

\[
\int_0^z e^{-\eta y}\widetilde f_c(y)\,dy<0
\quad(z>0),
\]

\[
\boxed{U_c(x)-B_c>0\ (x>c),\qquad f(c)-rB_c<0.}       \tag{8}
\]

在 x≤c，单调性还给出 \(f(x)-rB_c\le f(c)-rB_c<0\)。
这同时补齐 continuation gap 与整个干预区的 generator 不等式。

## 4. 成本与阈值的可逆性

定义

\[
Q(c)=\mathcal E''(c)+\gamma\mathcal E'(c)=\gamma B_c'.
\]

Q 连续。由 (6) 及严格正的 payout 项，可以直接保证 Q>0，不需要
数值猜测。具体地，冻结 debt 的延拓在整个实线上单调，所以对 h>0

\[
f(c+h+z)-f(c+z)\ge
\delta b_0e^{c+z}(e^h-1).
\]

代入 (6)、除 h 并取 h↓0：

\[
B_c'\ge
\frac{\delta b_0e^c}{D\gamma(\eta-1)}>0,
\qquad Q(c)>0.                                    \tag{9}
\]

对 (4) 求导，注意
\(\rho_c'=-\gamma s e^{-\gamma(a-c)}=-\gamma(1-\rho_c)\)，得

\[
\boxed{
K'(c)=-\frac{\rho_c}{\gamma}
[\mathcal E''(c)+\gamma\mathcal E'(c)]
=-\frac{\rho_c Q(c)}{\gamma}<0.
}                                                 \tag{10}
\]

在 c=0，

\[
Q(0)=E''(0+)=-f(0)/D>0.
\]

因 a>0、K(0)>0 与连续性，可取一个足够小的开区间 I 含 0，使其中
c<a、K(c)>0。逆函数定理给出 K_0 附近唯一的 C1 阈值 c(K)，并且

\[
\boxed{
\frac{dc}{dK}
=-\frac{\gamma}{\rho_c Q(c)},\qquad
\left.\frac{dc}{dK}\right|_{K_0}
=-\frac{\gamma}{\rho_0 E''(0+)}<0.
}                                                 \tag{11}
\]

更高成本把最优干预阈值下移。物理阈值的导数为

\[
\boxed{
\frac{dV_{\rm neural}}{dK}
=-\frac{\gamma b_0e^c}{\rho_c Q(c)},\qquad
\left.\frac{dV_{\rm neural}}{dK}\right|_{K_0}
=-\frac{\gamma b_0}{\rho_0E''(0+)}.
}                                                 \tag{12}
\]

此处只给出 K_0 附近的可用推论，不声称所有正外部成本都能由有限
c<a 表达。邻域大小也没有通过新数值实验指定。

## 5. 该局部族对所有允许策略全局最优

对 c∈I 与固定成本 K(c)，定义真正的 phase value

\[
\mathcal V_c(x)=
\begin{cases}
U_c(x),&x>c,\\
B_c,&x\le c,
\end{cases}
\qquad
\mathcal W_c(u)=e^{-ru}U_c(a).
\]

由 (8)、(5)，

\[
\max\{\mathcal L\mathcal V_c-r\mathcal V_c+f,\,
-K(c)+s\mathcal V_c(a)-\mathcal V_c\}=0.
\]

等待态满足
\((-\partial_u-r)\mathcal W_c=0\)、
\(\mathcal W_c(0)=U_c(a)\)、
\(-K(c)+\mathcal W_c(\tau)=B_c\)。

对于固定 c，\(\mathcal V_c\) 全局 C1、两侧 C2，并满足
\(|\mathcal V_c(x)|\le C_c(1+e^x)\)。其中负半线在 x≤c 已换成
常数 B_c；从未要求 particular 解 \(\mathcal E\) 在 x→−∞ 本身
满足这个 value 增长界。等待值有界。主定理同一条 release
强 Markov 界使 \(\mathbb E[e^{-rT}|Z_T|]\to0\) 对所有允许策略成立。
即使 B_c<0，也能去掉终端项。

于是验证恒等式变为

\[
\begin{aligned}
\mathcal V_c(x)-J^{K(c)}_\vartheta(x)
={}&\mathbb E_x\int_0^\infty
e^{-rt}\mathbf1_{\rm active,\,X_t<c}
[rB_c-f(X_t)]\,dt\\
&+\mathbb E_x\sum_{\zeta_n<\infty}e^{-r\zeta_n}
[\mathcal V_c(X_{\zeta_n-})-B_c]\ge0.
\end{aligned}                                                   \tag{13}
\]

在每个 active episode 首次进入 x≤c 时干预的策略使两项均为零。
故 \(\mathcal V_c\) 是**固定 K(c) 控制问题**的全局值，比较整个
非预知策略类，而不只是一族阈值策略。

对 c<0，(6) 与 B_0=0、B_c'>0 给出 B_c<0。这对应 K>K_0 的一侧。
因控制合同没有免费 abandon，负的最优值不构成矛盾。如果另加
免费永久停止收益 0，那么 \(\mathcal V_c\) 在这侧不能继续作为值，
必须重新求解含额外 obstacle 的问题。

## 6. 最优值对成本的导数恰为负的事件数

此处可以严格得到比“固定原策略的成本偏导”更强的结论，因为 f、
generator、reset 与 delay 确实全部固定，且已建立最优阈值的 C1 族。
直接对 (2) 求导：

\[
\frac{dA_c}{dc}=\frac{Q(c)}{\gamma H(c)},\qquad
\frac{dU_c(x)}{dc}=\frac{Q(c)H(x)}{\gamma H(c)}.
\]

与 (10) 相除，对固定 x>c：

\[
\boxed{
\frac{dU^*_K(x)}{dK}
=-\frac{H(x)}{H(c)-sH(a)}
=-\frac{e^{-\gamma(x-c)}}{1-se^{-\gamma(a-c)}}
=-N_c(x).
}                                                 \tag{14}
\]

右侧正是同一个阈值 c、reset a、delay τ 的折现累计干预数。
对 x<c，

\[
\frac{dB_c}{dK}=-\frac1{\rho_c},
\]

等于立即干预一次后所有未来事件的负折现数；x=c 时两侧导数连续。
因此可统一写成

\[
N_c(x)=\frac{e^{-\gamma(x-c)_+}}{\rho_c},
\qquad \frac{d\mathcal V_{c(K)}(x)}{dK}=-N_c(x).    \tag{15}
\]

这是本冻结模型内已证明的最优值总导数，不是对任意移动金融 b 或任意
时变网络自动成立的 envelope 宣言。它也没有把 N 改称 vanilla put。

## 7. 输入语义：固定未来成本与只改变当前 episode 不同

### 7.1 stationary 成本条件化

若平滑输入 u 给出 K(u)，且 K(u) 留在上述邻域内，则每个冻结输入
定义一个完整的 stationary cell：

\[
u\mapsto K(u)\mapsto c(K(u))
\mapsto\left(b_0e^{c(K(u))},\,x-c(K(u))\right).
\]

它有实际非零输入路径：

\[
\frac{dc}{du}=c_KK_u,\qquad
\frac{d(x-c)}{du}=-c_KK_u
\]

（这里 x 或物理 V 固定，b_0 也固定）。这给边界消息提供了可微的
控制变量，解决“只发送固定 b_0 时输入路径为零”的一个局部接口缺口。
它没有证明这种消息已足够表达任意神经状态或实现多模态训练收益。

### 7.2 当前 episode 成本与未来续值分别输入

式 (11) 的 \(\rho_c\) 因子来自**所有未来 episode 共用同一个 K**。
若只改变当前 episode 的成本，而等待结束后的续值 Q_{\rm next}
被另外固定，那么当前问题是带常数停止收益

\[
B_c=sQ_{\rm next}-K_{\rm current}
\]

的一次停止问题，不能使用 stationary 的 c_K。由 B_c'=Q(c)/γ，

\[
\boxed{
\left.\frac{\partial c}{\partial K_{\rm current}}\right|_{Q_{\rm next}}
=-\frac{\gamma}{Q(c)},\qquad
\frac{\partial c}{\partial Q_{\rm next}}
=\frac{s\gamma}{Q(c)}.
}                                                 \tag{16}
\]

当前 episode 的价值成本导数也只是
\(-e^{-\gamma(x-c)_+}\)，即本次事件的折现首达量，不是全未来事件数。
当 \(Q_{\rm next}=U_c(a)\) 随同一个 K 自洽变化时，将其链式导数加入
才恢复式 (11)、(14) 的 \(\rho_c\) 分母。

因此，若在网络中每个 episode 更新成本输入，必须明确后续续值怎样
传递或重新解算。这是一个可审计的局部接口，不是任意时变 feedback
下继续使用 stationary 闭式的许可。完全随时间变化的成本或未知未来
输入，还需要相应非定常控制/续值方程。

## 8. 与主证明及已有资格的边界

本推论使用同一保守回收域，所以不改变原七组 admissibility 的
五组充分、一组反证、一组未判定。没有声称新的广域成本数值稳定性，
没有把该 c(K) 实现或全链训练计入原已冻结资格。

该推论补齐了一个有严格前提的正向路径：固定金融 HX 的原现金流后，
外部控制成本能够产生真正可微、局部可逆、对所有允许策略最优的
神经干预边界。要把它变成可训练 cell，还需显式实现本合同的
particular 延拓、外部成本求逆与对应导数，并按实际输入语义资格验证。

