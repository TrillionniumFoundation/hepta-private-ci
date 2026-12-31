# R17：指数状态时钟的首达联合变换与解析瞬态入口

状态：以下为新推导，尚待独立审阅和新的数值资格。它连接R15五矩与完整首达变换，不改变任何已完成运行的来源、参数或结论。采用标准0F1/Bessel函数，不把特殊函数本身或经典Feynman–Kac原理认领为新理论。

## 1. 联合对象

操作时间下取
\[
dX_u=-\beta\,du+\sqrt{2D}\,dW_u,\qquad X_0=x>0,\quad
\tau=\inf\{u:X_u=0\},
\]
其中\(\beta,D,\alpha>0\)。令
\[
A_0=\tau,\qquad A_1=\int_0^\tau e^{-\alpha X_u}\,du,\qquad
U(p,r;x)=\mathbb E_x e^{-pA_0-rA_1}.
\]
在复域
\[
\operatorname{Re}p>0,\qquad \operatorname{Re}(p+r)>0
\tag{1}
\]
中，势\(p+r e^{-\alpha x}\)的实部有严格正下界。因\(0\le A_1\le A_0\)和\(\beta>0\)，(1)内变换有界，且随\(x\to\infty\)趋零。它解决
\[
D U_{xx}-\beta U_x-(p+r e^{-\alpha x})U=0,\quad U(0)=1,\quad U(\infty)=0.
\tag{2}
\]

定义主平方根和参数
\[
\gamma=\sqrt{\beta^2+4Dp},\quad \operatorname{Re}\gamma>0,\qquad
k=\frac{\beta-\gamma}{2D},\quad
b=1+\frac{\gamma}{D\alpha},\quad
A=\frac{r}{D\alpha^2}.
\tag{3}
\]
因\(\operatorname{Re}p>0\)，有\(\operatorname{Re}\gamma>\beta\)、\(\operatorname{Re}k<0\)、\(\operatorname{Re}b>1\)。

用标准定义
\[
H(b,z)={}_0F_1(;b;z)=\sum_{n=0}^{\infty}\frac{z^n}{n!(b)_n}.
\tag{4}
\]
该定义、整个z平面的收敛性和标准微分方程分别见
[NIST DLMF 16.2](https://dlmf.nist.gov/16.2)、
[16.8](https://dlmf.nist.gov/16.8)。本文后续给出本问题的直接代入与边界唯一性证明。

## 2. 解析解及非零分母

令\(v(x)=e^{kx}H(b,Ae^{-\alpha x})\)，则(1)内
\[
\boxed{\quad U(p,r;x)=e^{kx}
       \frac{H(b,Ae^{-\alpha x})}{H(b,A)}.\quad}
\tag{5}
\]

**方程。** 写\(v=\sum_{n\ge0}c_n e^{(k-n\alpha)x}\)，其中
\(c_n=A^n/[n!(b)_n]\)。常数项由\(Dk^2-\beta k-p=0\)消失；第n项满足
\[
D(k-n\alpha)^2-\beta(k-n\alpha)-p
 =D\alpha^2 n(n+b-1),
\]
及\(D\alpha^2n(n+b-1)c_n=r c_{n-1}\)。因此(2)逐项成立。紧集上一致绝对收敛保证两次x微分可交换。\(v(x)\sim e^{kx}\)保证无穷边界。

**分母非零。** 设某\(x_*\ge0\)满足\(v(x_*)=0\)。以
\(w(x)=e^{-\beta x/D}\)把(2)写为
\((Dwv')'=(p+r e^{-\alpha x})wv\)，在\([x_*,R]\)乘\(\overline v\)积分再令\(R\to\infty\)，边界项由\(\operatorname{Re}\gamma>0\)消失。取实部得
\[
-D\int_{x_*}^{\infty}w|v'|^2dx
 =\int_{x_*}^{\infty}\operatorname{Re}(p+r e^{-\alpha x})w|v|^2dx.
\]
左非正、右严格正除非\(v\equiv0\)，而\(v\sim e^{kx}\)排除零解。故分母及任意有限x处的分子都不为零。相同能量论证给出衰减解的唯一性，再以有限区间停时及上边界极限识别为期望(5)。

非零性是精确数学结论；有限精度计算仍须实际包围分母并给出正的模下界，不能据此跳过数值除法门。

## 3. 物理状态时钟及Bessel表达

取\(\kappa(x)=s(1+\vartheta e^{-\alpha x})\)，\(s>0,|\vartheta|<1\)。物理活动等待为
\(T_\vartheta=s(A_0+\vartheta A_1)\)。令\(p=qs,r=qs\vartheta\)，则\(\operatorname{Re}q>0\)满足(1)，
\[
L_\vartheta(q;x)=\mathbb E_xe^{-qT_\vartheta}
=e^{k(q)x}\frac{H(b(q),A(q)e^{-\alpha x})}{H(b(q),A(q))}.
\tag{6}
\]
\(\vartheta=0\)时连续退化为
\[
L_0(q;x)=\exp\!\left[
 \frac{\beta-\sqrt{\beta^2+4Dsq}}{2D}\,x\right].
\]
这里没有在零形状处除以\(\vartheta\)。

对实\(q>0,\vartheta>0\)，令\(\nu=b-1\)、
\(z_0=2\sqrt{A}\)，由[NIST DLMF 10.39.9](https://dlmf.nist.gov/10.39#E9)得到
\[
L_\vartheta(q;x)=e^{\beta x/(2D)}
 \frac{I_\nu(z_0e^{-\alpha x/2})}{I_\nu(z_0)}.
\]
对\(\vartheta<0\)令\(z_0=2\sqrt{-A}\)，相同式中的\(I_\nu\)换成\(J_\nu\)，由
[DLMF 10.2.2](https://dlmf.nist.gov/10.2#E2)的级数得到。统一0F1形式对正负形状和零形状使用同一公式，适合减少分支及避免单独处理Bessel幂因子的支割。


## 4. 五矩是同一联合算子的导数

在原点附近 \(|p|+|r|<\beta^2/(4D)\) 时，\(\tau\) 的指数矩及 \(0\le A_1\le\tau\) 给出解析延拓。取 \(\log U(0,0;x)=0\) 的局部分支，则
\[
m_i=-\partial_i\log U(0,0;x),\qquad
V_{ij}=\partial_i\partial_j\log U(0,0;x),\qquad i,j\in\{p,r\}.
\tag{7}
\]
这由矩母函数的微分得到，二阶量是协方差而非未经中心化的二阶矩。

记 \(z=e^{-\alpha x}\)、\(B=\beta+D\alpha\)。从(4)直接得
\[
H(b,0)=1,\quad H_z(b,0)=1/b,\quad
(\log H)_{zz}(b,0)=-1/[b^2(b+1)],\quad
(\log H)_{bz}(b,0)=-1/b^2.
\]
又有 \(k_p=-1/\gamma,\ k_{pp}=2D/\gamma^3,\ b_p=2/(\alpha\gamma)\)。代入(5)得到
\[
\boxed{
\begin{aligned}
m_0(x)&=x/\beta,&
m_1(x)&=\frac{1-z}{\alpha B},\\
V_{00}(x)&=\frac{2Dx}{\beta^3},&
V_{01}(x)&=\frac{2D(1-z)}{\alpha\beta B^2},&
V_{11}(x)&=\frac{D(1-z^2)}{\alpha B^2(\beta+2D\alpha)}.
\end{aligned}}
\tag{8}
\]
这与R15常漂移五矩一致。等式(8)是由完整变换解析求导得到的恒等式；有限差分或数值拟合没有进入推导。物理等待满足
\[
\mathbb E T_\vartheta=s(m_0+\vartheta m_1),\qquad
\operatorname{Var}(T_\vartheta)
=s^2(V_{00}+2\vartheta V_{01}+\vartheta^2V_{11}).
\tag{9}
\]
因此(6)同时含有长期率/Fano编辑所需的五矩和瞬态首达所需的全部拉普拉斯信息。R15原资格只验证了其原五矩任务，本节不把尚未执行的新变换计算追认成旧运行结果。

## 5. 可微边界和形状通道

由绝对收敛级数逐项求导，
\[
H_z(b,z)=H(b+1,z)/b,\qquad
H_b(b,z)=-\sum_{n=1}^\infty
 \frac{z^n}{n!(b)_n}\sum_{j=0}^{n-1}\frac1{b+j}.
\tag{10}
\]
令 \(z_x=Ae^{-\alpha x}\)，在(1)内有
\[
\partial_x L=L\left[k-\alpha z_x\frac{H_z(b,z_x)}{H(b,z_x)}\right],
\tag{11}
\]
以及
\[
\partial_\vartheta L
=L\,\frac{sq}{D\alpha^2}
 \left[e^{-\alpha x}\frac{H_z(b,z_x)}{H(b,z_x)}
       -\frac{H_z(b,A)}{H(b,A)}\right].
\tag{12}
\]
(12)在 \(\vartheta=0\) 仍成立，值为
\(L_0 sq(e^{-\alpha x}-1)/(D\alpha^2b)\)；不存在除以零形状的步骤。

对scale求导，令 \(\gamma=\sqrt{\beta^2+4Dsq}\)，
\(k_s=-q/\gamma,\ b_s=2q/(\alpha\gamma),\
A_s=q\vartheta/(D\alpha^2)\)。则
\[
\begin{aligned}
\partial_s\log L={}&-\frac{qx}{\gamma}
+\frac{2q}{\alpha\gamma}
 \left[\frac{H_b(b,z_x)}{H(b,z_x)}-\frac{H_b(b,A)}{H(b,A)}\right]\\
&+\frac{q\vartheta}{D\alpha^2}
 \left[e^{-\alpha x}\frac{H_z(b,z_x)}{H(b,z_x)}
                  -\frac{H_z(b,A)}{H(b,A)}\right].
\end{aligned}
\tag{13}
\]
活动等待满足 \(\partial_sL=(q/s)\partial_qL\)。后续固定物理不应期 \(h\) 不随 \(s\) 缩放，故整个reset计数过程不能由这一等式整体缩放。

若状态坐标定义为 \(x=\log(V/V_b)\)，在 \(V,\beta,D,\alpha,s,\vartheta\) 固定时
\[
\partial_{V_b}L=-\partial_x L/V_b.
\tag{14}
\]
当漂移、扩散或reset位置也依赖边界时，还需加入各自链式项。式(11)–(14)给出可用于自动微分接口的解析导数，不需要脉冲阶跃的替代梯度；其数值实现仍须分别取得资格。

## 6. 不应期、reset与有限时间计数

首个活动等待从 \(x_0>0\) 出发；每次触界发放一个事件，之后经历固定**物理时间** \(h>0\)，再独立重置到 \(a>0\)。布朗增量独立，参数和重置法则在本段固定。第n个事件时刻为
\[
S_n=T_\vartheta(x_0)+\sum_{j=1}^{n-1}[h+T_\vartheta^{(j)}(a)].
\]
令 \(J\) 为事件计数测度的期望，则
\[
\boxed{\quad
\widehat J(q)=
\frac{L_\vartheta(q;x_0)}
 {1-e^{-qh}L_\vartheta(q;a)},\qquad
\int_0^\infty e^{-qt}\mathbb E N(t)\,dt=\widehat J(q)/q.
\quad}
\tag{15}
\]
理由是独立等待的变换相乘，再对n求几何级数。当 \(\operatorname{Re}q=\sigma>0\) 时，
\[
|e^{-qh}L_\vartheta(q;a)|
\le e^{-\sigma h}L_\vartheta(\sigma;a)<1,
\quad
|1-e^{-qh}L_\vartheta(q;a)|
\ge1-e^{-\sigma h}L_\vartheta(\sigma;a)
\ge1-e^{-\sigma h}>0.
\tag{16}
\]
(16)给出了reset组合的显式稳定分母门，且不依赖仅在若干点观察到非零。

对每个固定 \(t\ge0\)，至多 \(1+\lfloor t/h\rfloor\) 项可能非零，
\[
\begin{aligned}
\mathbb E N(t)&=\sum_{n=1}^{1+\lfloor t/h\rfloor}\Pr(S_n\le t),\\
\mathbb E[N(t)^2]&=\sum_{n=1}^{1+\lfloor t/h\rfloor}(2n-1)\Pr(S_n\le t),\\
\int_0^\infty e^{-qt}\Pr(S_n\le t)\,dt
 &=e^{-(n-1)qh}L_\vartheta(q;x_0)L_\vartheta(q;a)^{n-1}/q.
\end{aligned}
\tag{17}
\]
这些恒等式也提供不依赖随机路径的瞬态二阶矩入口；反演误差、正性和实际浮点资格仍是下一项工作，尚无新的瞬态运行结果。

令 \(\mu_\vartheta=m_0(a)+\vartheta m_1(a)\)、
\(v_\vartheta=V_{00}(a)+2\vartheta V_{01}(a)+\vartheta^2V_{11}(a)\)。
有限二阶矩再生更新理论给出
\[
r_\infty=(h+s\mu_\vartheta)^{-1},\qquad
F_\infty=\frac{s^2v_\vartheta}{(h+s\mu_\vartheta)^2}.
\tag{18}
\]
这正是R15 rate/Fano编辑的对象。初次等待的不同分布不改变上述长期量。
若首个等待另有独立二点物理延迟 \(0,d\)，其中 \(d\ge0\)、\(0\le w\le1\)，概率为 \(1-w,w\)，只需在(15)、(17)的首个 \(L\) 上乘 \((1-w)+we^{-qd}\)。

(15)是精确拉普拉斯空间算子，有限选取若干q并不自动构成精确的有限维流式状态闭包；网络层间连续边界通信还须处理输入改变时的状态携带和历史信息。

## 7. 金融内域的精确尾部Robin条件

上述完整闭式解适用于常漂移。若金融映射的漂移在 \(0<x<L\) 为已固定的非线性 \(b_{\rm fin}(x)\)，在 \(x\ge L\) 等于 \(-\beta\)，而时钟仍为 \(s(1+\vartheta e^{-\alpha x})\)，则只在外域使用同一规范衰减解 \(v\)。内域方程可接精确边界
\[
u'(L)+R_q(L)u(L)=0,\qquad
\boxed{\ R_q(L)=-k+
 \alpha z_L\frac{H_z(b,z_L)}{H(b,z_L)},\quad
 z_L=Ae^{-\alpha L}.\ }
\tag{19}
\]
这保留了尾部非恒定时钟；直接把尾部时钟设成常数会改变原问题。\(v(L)\ne0\)由第2节证明保证。

对实 \(q>0\)，尾部时钟满足
\[
s(1-|\vartheta|e^{-\alpha L})
\le\kappa(x)\le
s(1+|\vartheta|e^{-\alpha L}),\quad x\ge L.
\]
令
\[
r_\pm(q,L)=
\frac{\sqrt{\beta^2+
 4Dqs(1\pm|\vartheta|e^{-\alpha L})}-\beta}{2D}.
\]
则
\[
0<r_-(q,L)\le R_q(L)\le r_+(q,L).
\tag{20}
\]
证明：从 \(L+y\) 到 \(L\) 的尾部等待与两种常时钟等待逐路径比较，故规范化变换被 \(e^{-r_+y}\) 和 \(e^{-r_-y}\) 夹住；在 \(y=0\) 从右求导即得(20)。这同时提供实轴实现的独立尾部范围检查。

金融内域的解还需新的求解器和反演误差资格；R15五矩资格、R14参数Taylor场和本边界公式分别是不同组成部分，必须在同一实际模型和来源下组合验证。

## 8. 可计算的级数余项

设复参数落在固定紧集 \(\operatorname{Re}b\ge b_*>0,\ |z|\le Z_*\)。取
\[
a_n=\frac{Z_*^n}{n!(b_*)_n},\qquad
\rho_N=\frac{Z_*}{(N+2)(b_*+N+1)}<1.
\]
因 \(|(b)_n|\ge(b_*)_n\)，且后续项比值递减，
\[
\left|H(b,z)-\sum_{n=0}^N\frac{z^n}{n!(b)_n}\right|
\le\frac{a_{N+1}}{1-\rho_N}.
\tag{21}
\]
\(H_z\)可用(10)的移参公式，结合 \(b+1\) 的同类余项与 \(|1/b|\le1/b_*\) 包围，无需除以z。对b导数，
\[
\left|\operatorname{tail}_N H_b\right|
\le\frac{a_{N+1}}{b_*}
 \left[\frac{N+1}{1-\rho_N}
              +\frac{\rho_N}{(1-\rho_N)^2}\right].
\tag{22}
\]
证明使用 \(|\sum_{j=0}^{n-1}(b+j)^{-1}|\le n/b_*\)，再求带n因子的几何尾和。上述界同时证明紧集上的逐项参数微分合法。

实际资格必须把(21)–(22)与每一步实际舍入、平方根/指数外包围、两个H值的非零模下界及最终比值误差相加。对复Bromwich频率，精确分母不为零仍允许数值条件数很大；范围、精度及截断规则须在运行前固定。普通特殊函数库的一次点值不是这个误差账本。

## 9. 接入范围与下一项具体工作

该推导给出三项可实现对象：单神经元的联合首达变换(5)，含物理reset的再生读出(15)，以及金融非线性内域的精确外域条件(19)。五矩编辑、瞬态读出与边界解析导数由同一个联合对象连接。

在 theta-theory 接口中，底层碰撞或环境参数应记为 \(\theta_{\rm env}\)，本节的 \(\vartheta\) 只表示时钟函数的可编辑形状。要从机械模型导出此神经元族，须额外证明 \(\theta_{\rm env}\mapsto(\beta,D,\alpha,s,\vartheta)\) 以及实际观察滤过、时间变换和费用的一致性；该映射不能由符号相似替代。

下一资格先固定实q、正负及零形状的有限面板，验证完整级数余项、实际存储值、边界值、导数、常时钟退化及(20)。完整复频率反演与随输入变化的状态延续应分别有自己的合同和实验；不能只延长一个计算来代替这些推导。全模态语义泛化、全网编辑和相对Transformer或SNN的资源优势须由匹配任务与真实端到端资源比较取得。

本文是源推导，尚无新数值执行。它与所有已保留失败、UNKNOWN和既有实际结果并存，不修改旧实验状态。

## 10. 更新二阶读出及解析编辑导数

记 \(a_q=e^{-qh}L_\vartheta(q;a)\)、\(B_q=1-a_q\)、\(L_f=L_\vartheta(q;x_0)\)。对(17)求和，得到
\[
\int_0^\infty e^{-qt}\mathbb E[N(t)^2]\,dt
 =\frac{L_f(1+a_q)}{qB_q^2}.
\tag{23}
\]
这里使用 \(\sum_{n\ge1}(2n-1)a^{n-1}=(1+a)/(1-a)^2\)。方差的时间函数需在反演后减去 \((\mathbb EN(t))^2\)；把均值的拉普拉斯变换直接平方并相减会得到另一对象。

对共同影响首个与重置等待的参数 \(\xi\in\{s,\vartheta\}\)，
\[
\partial_\xi\widehat J
 =\frac{(\partial_\xi L_f)B_q+
 L_f e^{-qh}\partial_\xi L_\vartheta(q;a)}{B_q^2}.
\tag{24}
\]
固定其余参数而只改变物理不应期时，
\[
\partial_h\widehat J=-\frac{qL_fa_q}{B_q^2}.
\tag{25}
\]
式(16)给这些导数同一分母下界。代码中的更新二阶矩和编辑导数采用(23)–(25)，均尚待独立数值资格。
