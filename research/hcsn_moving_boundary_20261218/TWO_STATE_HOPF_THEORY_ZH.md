# 两状态风险反馈的超临界 Hopf：连续稳定振荡的一个解析子模型

## 1. 构造与解释

闭式风险响应可以支持稳定振荡，但必须给出反馈符号、恢复时间尺度和三阶非退化条件。本说明分析一个明确的两状态模型；旧四状态模型的 subcritical Hopf 结果仍然保留，不能混同。

令 ell=sigma*sqrt(T)>0，z=x/ell。采用 [C1 风险理论](MOVING_BOUNDARY_C1_CHANNEL_THEORY.md) 中 flat、零相对漂移、q→0 的解析极限：

\[
P(x)=2[(1-z^2)\Phi(-z)+z\phi(z)]\quad(x>0),\qquad P(x)=1\quad(x\le0).
\]

P 在实轴为 C1，在正半轴解析、严格递减、取值 (0,1)。本节使用这个已知极限，不声称通用移动边界 q=0 数值接口已完成。定义

\[
\dot x=I-gx-\kappa P(x)+\eta w,\qquad \tau\dot w=P(x)-w,
\]

其中 g,tau,kappa,eta>0。即时项 -kappa*P 加深低裕度状态，eta*w 提供延迟恢复。w 是一阶低通状态，不是随机重置、分布密度或金融 equity 值。若 w(0) 在 [0,1]，该区间正向不变；有界 P 和正泄漏使状态不发生有限时间爆炸。

这里把解析风险用作响应函数。将 x 放入反馈后，P 不自动仍是原外生 Brownian 模型的精确首达概率。这是新的 ODE 子模型，不是对 He–Xiong 金融合约或内生随机边界的精确重写。

## 2. 固定工作点与线性条件

固定 x*>0，设 P*=P(x*)，s=-P'(x*)>0，沿单参数族

\[
I(\kappa)=g x_*-(\eta-\kappa)P_*,\qquad w_*=P_*.
\]

工作点保持不动。改变 kappa 时也按此式改变 I；本证明的横截性不等于固定 I 时的横截性。若 eta>kappa，平衡方程 I-gx+(eta-kappa)P(x)=0 严格递减，实轴只有一个平衡点。

线性化为

\[
A=\begin{pmatrix}-g+\kappa s&\eta\\-s/\tau&-1/\tau\end{pmatrix},
\quad \operatorname{tr}A=\kappa s-g-1/\tau,\quad
\det A=\{g+(\eta-\kappa)s\}/\tau.
\]

取

\[
\kappa_H=(g+1/\tau)/s,\qquad \eta>\kappa_H.
\]

则在临界点

\[
\omega^2=\{g+(\eta-\kappa_H)s\}/\tau>0,\qquad
d\,\operatorname{Re}\lambda/d\kappa=s/2>0.
\]

这只确定共轭特征值穿过虚轴，周期的稳定性还需要三阶计算。

## 3. 三阶系数与稳定周期

精确消去 w，得到

\[
\ddot x+A_0(x)\dot x+B_0(x)=0,\quad
A_0=g+1/\tau+\kappa P'(x),\quad
B_0=\{gx-I-(\eta-\kappa)P(x)\}/\tau.
\]

在临界点记 A1=kappa_H*P''、A2=kappa_H*P'''、B1=omega^2、
B2=-(eta-kappa_H)*P''/tau。全部导数在 x* 处取值。
设 u=x-x*，y=-dot(u)/omega，局部展开为

\[
\dot u=-\omega y,\quad
\dot y=\omega u-A_1uy+\frac{B_2}{2\omega}u^2-\frac{A_2}{2}u^2y
+\frac{B_3}{6\omega}u^3+O(|u|^4+|u|^3|y|).
\]

二次消元后的三阶径向系数，在该坐标及原时间归一化下为

\[
l_1=\frac{-A_2+A_1B_2/\omega^2}{16}
=-\frac{\kappa_H}{16}\left[P'''+
\frac{(\eta-\kappa_H)(P'')^2}{\tau\omega^2}\right].
\]

这个系数也可直接用局部多尺度展开核对。在临界点取

\[
u=R\cos\theta+R^2(U_0+U_2\cos2\theta+V_2\sin2\theta)+O(R^3),
\quad \theta=\omega t,
\]
\[
U_0=-B_2/(4\omega^2),\quad U_2=B_2/(12\omega^2),
\quad V_2=-A_1/(6\omega).
\]

三阶右侧的 sin(theta) 系数为
omega*(A2-A1*B2/omega^2)*R^3/8，
左侧慢幅项为 -2*omega*dot(R)*sin(theta)，给出同一 l1。
必须保留二次恢复力与非线性阻尼的交叉项。不同正常形约定可能给 l1 乘正数；决定分岔类型的是其符号。这里

\[
P'=-4z\Phi(-z)/\ell,\quad
P''=4[z\phi(z)-\Phi(-z)]/\ell^2,\quad
P'''=4(2-z^2)\phi(z)/\ell^3.
\]

**定理。** 若 0<x*/ell<sqrt(2) 且 eta>kappa_H，则 l1<0；沿上述参数族，kappa>kappa_H 的充分小邻域存在局部轨道稳定的周期解，平衡点失稳。周期趋于 2*pi/omega，振幅为 O(sqrt(kappa-kappa_H))。

证明：P'''>0，方括号第二项非负，因此 l1 严格负。结合正的横截性和正 omega^2，局部 Hopf 定理给出结论。周期可限制在 x>0 的解析邻域，不把接触处仅 C1 的函数当成 C3 使用。

## 4. 正参数例子与 HCSN 范围

取 ell=x*=g=tau=1，P*=2*phi(1)，s=4*Phi(-1)，kappa_H=2/s，
eta=kappa_H+1。则 I_H=1-P*>0、omega^2=1+s>0、
P'''(1)=4*phi(1)>0，故 l1<0。临界点附近足够小的正参数增量保持 I,kappa,eta 为正及 eta>kappa。这是解析参数构造，不是 ODE 数值实验或硬件性能记录。

该存在性结果说明即时正反馈和延迟负反馈可让解析风险产生稳定连续振荡。局部周期不自动跨越 x=0，不等于离散计数事件，也不证明稳定大幅度脉冲、爆发、全网络同步、泛化或效率优势。

网络可传递 x、P(x)、w 的连续消息，并通过 ODE 灵敏度训练有限维子模块；本说明未实现或资格验证该训练代码。若需要可计数发放，仍用 [日历时间再生模型](REFRACTORY_RENEWAL_CLOSURE.md) 明确 reset、释放队列和分布状态。若把反馈放回随机首达过程，需重新建立联合生成元与条件分布，不能沿用未经证明的静态闭合。

本推导已由独立审阅重新核对特征值、横截性和三阶系数，见 [审阅记录](audit/renewal_cusp_vjp_review/HOPF_THEORY_REVIEW_ZH.md)。结论仍为解析推导，未运行 ODE 数值实验。相同质量的端到端速度、峰值内存及实测能耗仍需真实任务检验。

