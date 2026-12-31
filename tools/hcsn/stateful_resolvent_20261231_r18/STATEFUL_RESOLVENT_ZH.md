# R18：由首达解析解构造守恒状态算子、物理不应期与分段输入传播

状态：新的完整推导，等待独立审阅与数值资格。R17固定实轴资格和本文件分别记账。本文件没有运行新模型，没有更改旧实验或UNKNOWN状态。

本节解决一个具体结构问题：首达变换只描述下一事件的等待，连续神经元还需要携带“尚未触界的状态”和“不应期已经经过多久”。下面用R17同一规范解构造完整状态的resolvent核，再得到保持非负与质量的时间传播入口。

## 1. 固定动力学及完整状态

固定 \(\lambda=(\beta,D,\alpha,s,\vartheta,a,h)\)，其中
\(\beta,D,\alpha,s,a,h>0\)、\(|\vartheta|<1\)。
活动状态 \(x>0\) 的物理时间生成元为
\[
\mathcal A_\lambda f(x)=
\frac{D f''(x)-\beta f'(x)}{\kappa(x)},\qquad
\kappa(x)=s(1+\vartheta e^{-\alpha x}).
\tag{1}
\]
因为 \(s(1-|\vartheta|)\le\kappa\le s(1+|\vartheta|)\)，时间变换严格递增、无退化。活动扩散首次到0时发放事件并进入不应期；不应期年龄 \(z\in[0,h)\) 以物理速度1增长，到h后重置至活动位置a。

每个完整周期至少含h物理时间，所以有限区间内不存在无限次reset。该构造直接给出保守的强Markov过程。状态由活动坐标或不应期年龄组成，不能把正在不应期的质量塞回活动分布而仍声称同一过程。

对密度初态，记活动密度p、不应期年龄密度r及期望事件通量J。在足以使下列导数和迹存在的正则性条件下，
\[
\begin{aligned}
\partial_t p
 &=D\partial_{xx}(p/\kappa)+\beta\partial_x(p/\kappa)
   +r(t,h^-)\delta_a, &&x>0,\\
p(t,0)&=0,\qquad
J(t)=D\,\partial_x(p/\kappa)(t,0^+),\\
\partial_t r+\partial_z r&=0, &&0<z<h,\\
r(t,0)&=J(t).
\end{aligned}
\tag{2}
\]
一般初态允许Dirac质量，应使用测度/弱形式，不能要求初始即有光滑密度。假设无穷端通量消失，则
\[
\frac{d}{dt}\int_0^\infty p\,dx=-J+r(t,h^-),\qquad
\frac{d}{dt}\int_0^h r\,dz=J-r(t,h^-).
\tag{3}
\]
因此两部分总质量守恒。若初始不应期为空，\(r(t,h^-)=1_{\{t\ge h\}}J(t-h)\)；已有不应期时必须把初始年龄分布带入，不能只存过去一个瞬时J。

这些是同一随机过程的分布动力学。单条路径的事件仍是计数过程；连续的层间读出可以取期望通量、窗口事件测度或分布泛函。其可微性需要正则性与正确状态携带，不由把变量改名为连续边界自动获得。

## 1.1 强连续空间与生成元域

取状态空间E为半线 \([0,\infty)\) 与有限边 \([0,h]\) 的商图：
有限边的0端与活动0端粘合，h端与活动位置a粘合。边内部仍有活动/不应期标记；在粘合点按上述触界与reset规则继续。该图上的过程路径连续，有限边的h端不会产生图距离上的瞬间跳跃。以 \(C_0(E)\) 为无穷远消失的连续函数、sup范数为范数。

这里的过程确实给出该空间上的强连续正收缩半群。活动SDE系数在半线上有界、局部Lipschitz且扩散一致非退化；定位后可耦合同一布朗运动下邻近起点的路径。非退化一维扩散在0的边界正则性使首次到0时间在邻近起点下依概率连续，包括从右趋于0。每个有限时间内只有有限次reset，故逐段延续此耦合；在转入不应期和退出到a处，商图上的连续读出避免了坐标标签的不连续。由有界收敛得到 \(P_t f\) 的空间连续性。起点趋无穷时，活动系数有界使有限时间进入任意固定紧集的概率趋零，因此 \(P_tC_0(E)\subset C_0(E)\)。

在紧集上，同样的有界系数估计、有限边的速度1及图上连续粘合，给出小时间位移依概率一致趋零；结合f在紧集上的一致连续性及无穷远尾控制，得到 \(\|P_tf-f\|_\infty\to0\)。这说明(18)–(21)采用的是明确的强连续空间，而不是把整个有界可测函数空间默认为强连续。

一个足够的光滑域类由活动 \(f_{\mathrm A}\in C^2\)、年龄 \(f_{\mathrm R}\in C^1\) 给出，要求函数及其生成元读出在图上属于 \(C_0(E)\)，并满足
\[
f_{\mathrm A}(0)=f_{\mathrm R}(0),\quad
f_{\mathrm R}(h)=f_{\mathrm A}(a),\quad
(\mathcal A_\lambda f_{\mathrm A})(0)=f_{\mathrm R}'(0),\quad
f_{\mathrm R}'(h)=(\mathcal A_\lambda f_{\mathrm A})(a).
\]
活动函数在a两侧具有同一C²延拓。分段Itô/Dynkin公式中边界值项由前两项匹配消失，后两项保证生成元读出连续；故该类包含于生成元域，生成元分别为 \(\mathcal A_\lambda f_{\mathrm A}\) 和 \(f_{\mathrm R}'\)。再次要求生成元读出属于同一足够域类，可用于检验 \(\operatorname{Dom}(\mathscr A^2)\)。这里给出足够域类，不声称它已经是最大域的完整刻画。

## 2. 从一个衰减解构造完整killed resolvent

先在0杀死活动扩散，不做reset。取实 \(q>0\)，记
\[
\gamma=\sqrt{\beta^2+4Dsq},\quad
k=\frac{\beta-\gamma}{2D},\quad
b=1+\frac{\gamma}{D\alpha},\quad A=\frac{sq\vartheta}{D\alpha^2}.
\]
使用R17已推导的规范衰减解
\[
v_q(x)=e^{kx}{}_0F_1(;b;Ae^{-\alpha x}),\qquad
L_q(x)=v_q(x)/v_q(0).
\tag{4}
\]
对实q，v在无穷端渐近于正的 \(e^{kx}\)，R17的非零性证明排除任何有限零点，故 \(v_q(x)>0\)。

定义左端Dirichlet解
\[
u_q(x)=v_q(x)\int_0^x
           \frac{e^{\beta t/D}}{v_q(t)^2}\,dt.
\tag{5}
\]
它满足同一齐次方程 \(D u''-\beta u'-q\kappa u=0\)，且
\[
u_q(0)=0,\qquad
u_q'(x)v_q(x)-u_q(x)v_q'(x)=e^{\beta x/D}.
\tag{6}
\]
式(5)只含一个正的一维积分，不需要在 \(1-\gamma/(D\alpha)\) 为非正整数时改用有极点的第二套超几何参数。积分本身仍有数值费用，必须单独控制。

令
\[
G_q(x,y)=
\frac{u_q(\min(x,y))v_q(\max(x,y))}
     {D e^{\beta y/D}},\qquad
K_q(x,y)=\kappa(y)G_q(x,y).
\tag{7}
\]
则killed物理时间resolvent为
\[
(\mathcal R_q^{\,0}f)(x)
=\mathbb E_x\int_0^{T_0} e^{-qt}f(X_t)\,dt
=\int_0^\infty K_q(x,y)f(y)\,dy.
\tag{8}
\]

**证明。** 对 \(x\ne y\)，G满足齐次方程；在x=y连续且由(6)
\[
\partial_xG_q(y^+,y)-\partial_xG_q(y^-,y)=-1/D.
\]
所以分布意义下
\((q\kappa-D\partial_{xx}+\beta\partial_x)G_q(\cdot,y)=\delta_y\)。
乘以 \(\kappa(y)f(y)\) 并积分，得到
\((q-\mathcal A_\lambda)\mathcal R_q^{\,0}f=f\)，左端值为0。先对紧支撑连续f在有限区间应用停止公式，再让右边界趋无穷，可识别为(8)；对有界非负f用单调逼近推广，最后处理有界有号f。由于(7)非负，\(\|\mathcal R_q^{\,0}\|_{\infty\to\infty}\le1/q\)。

**物理时钟因子必须在正确位置。** G是算子 \(q\kappa-D\partial_{xx}+\beta\partial_x\) 的Green核，K才是对物理时间和Lebesgue目标坐标的resolvent密度。漏掉 \(\kappa(y)\) 会改变占据时间与通量。

## 3. 边界通量与首达变换是同一核的两个读出

由(5)得 \(u_q'(0)=1/v_q(0)\)。于是对 \(x>0\)，
\[
D\,\partial_y\left[\frac{K_q(x,y)}{\kappa(y)}\right]_{y=0^+}
 =\frac{v_q(x)}{v_q(0)}=L_q(x).
\tag{9}
\]
左边正是(2)中吸收边界物理通量的拉普拉斯变换。完整状态核与R17首达通道由(9)连接，不是另建一个与事件通道无关的传播模型。

对恒等读出1，
\[
\int_0^\infty K_q(x,y)\,dy
 =\mathbb E_x\int_0^{T_0}e^{-qt}dt
 =\frac{1-L_q(x)}q.
\tag{10}
\]
这为整个半线核的质量提供独立恒等式。数值实现可以用(10)核验积分和尾截断，但不能只把近似核归一化就掩去其局部误差。

## 4. 含物理不应期和reset的完整resolvent

令
\[
d_q=e^{-qh},\qquad B_q=1-d_qL_q(a)>0.
\]
从活动状态x出发，完整过程在活动区的resolvent密度为
\[
\boxed{\ \mathscr K_q(x,y)=
 K_q(x,y)+\frac{L_q(x)d_q}{B_q}K_q(a,y).\ }
\tag{11}
\]
在不应期区的年龄resolvent密度为
\[
\boxed{\ \mathscr H_q(x,z)=
 \frac{L_q(x)e^{-qz}}{B_q},\qquad 0\le z<h.\ }
\tag{12}
\]
证明是对第一次首达后、每个独立再生周期的占据时间求和。首个活动段贡献K；第一次reset前乘 \(L_q(x)d_q\)，后续周期比为 \(d_qL_q(a)\)。不应期年龄z的首次贡献为 \(L_q(x)e^{-qz}\)，后续使用同一比。

因此对有界活动读出f及不应期读出g，
\[
(\mathscr R_q(f,g))(\mathrm A,x)
=\mathcal R_q^{\,0}f(x)
+\frac{L_q(x)}{B_q}
 \left[\int_0^h e^{-qz}g(z)dz+d_q\mathcal R_q^{\,0}f(a)\right].
\tag{13}
\]
从已经经过年龄 \(z_0<h\) 的不应期开始时，
\[
(\mathscr R_q(f,g))(\mathrm R,z_0)
=\int_{z_0}^h e^{-q(z-z_0)}g(z)dz
 +e^{-q(h-z_0)}(\mathscr R_q(f,g))(\mathrm A,a).
\tag{14}
\]
式(14)保留了“剩余不应期”，所以可以正确接续输入段或上一窗口的状态。

由(10)逐项代入，
\[
\int_0^\infty \mathscr K_q(x,y)dy+
\int_0^h\mathscr H_q(x,z)dz=\frac1q.
\tag{15}
\]
(14)也有相同质量。故 \(q\mathscr R_q\) 是正的Markov算子：保持常数1及非负，sup范数不增加。其对测度的对偶保持概率质量，总变差范数不增加。

无穷几何和的分母下界仍为R17的
\(B_q\ge1-e^{-qh}>0\)。这个下界保证固定q,h下的数学组合稳定；当q h很小时，数值费用和相对条件数仍须如实控制。

## 5. 用实轴resolvent传播物理时间

设 \(\mathscr P_t\) 为上述完整过程的Markov半群，\(\mathscr A\)为其生成元。取 \(n\ge1,t>0,q=n/t\)，定义
\[
\mathscr T_{t,n}=(q\mathscr R_q)^n
=\left(I-\frac tn\mathscr A\right)^{-n}.
\tag{16}
\]
由于每个因子都是Markov算子，任意有限n的传播已经保持正性和总质量，不必先做带正负权重的复频率反演。

这是经典隐式Euler/resolvent指数公式的应用，而非新的半群近似定理。来源可核对Roland Schnaubelt, *Evolution Equations*, §3.3, Corollary 3.24–3.25；作者公开稿见
[Karlsruhe Institute of Technology](https://iana.math.kit.edu/downloads/iana3/schnaubelt/Skripten/evgl-skript.pdf)。
本文件的工作是把同一HCSN的活动核、reset与真实物理不应期放入该公式，并明确其实际误差与状态接口。

令 \(E_1,\ldots,E_n\) 独立且各服从rate q的指数分布。由
\(q\mathscr R_q f=\mathbb E\mathscr P_{E_1}f\)及半群性，
\[
\mathscr T_{t,n}f=\mathbb E\mathscr P_{S_n}f,\qquad
S_n=\sum_{j=1}^nE_j,\quad
\mathbb ES_n=t,\quad\operatorname{Var}S_n=t^2/n.
\tag{17}
\]
此随机表示仅用于证明；实际计算可以直接应用解析核，未要求生成随机路径。

若f属于所用强连续函数空间的 \(\operatorname{Dom}(\mathscr A)\)，且生成元读出有界，则收缩性给出
\[
\|\mathscr T_{t,n}f-\mathscr P_tf\|_\infty
\le\frac{t}{\sqrt n}\|\mathscr Af\|_\infty.
\tag{18}
\]
证明为 \(\|\mathscr P_sf-\mathscr P_tf\|_\infty\le|s-t|\|\mathscr Af\|_\infty\)，再用(17)及Cauchy–Schwarz。

若进一步 \(f\in\operatorname{Dom}(\mathscr A^2)\)，则在时间t对半群轨道作带二阶余项的Taylor展开，利用 \(\mathbb E(S_n-t)=0\)，得到
\[
\boxed{\ 
\|\mathscr T_{t,n}f-\mathscr P_tf\|_\infty
\le\frac{t^2}{2n}\|\mathscr A^2f\|_\infty.\ }
\tag{19}
\]
积分余项的范数至多
\(\frac12(s-t)^2\|\mathscr A^2 f\|_\infty\)，对任意s,t非负都成立，因此不需要截断Gamma尾。

函数空间须兼容活动0→不应期0、年龄h→活动a的值匹配，并在讨论生成元域时兼容相应生成元迹；本节不把任意有界不连续读出放入该域。事件计数是边界加性泛函，不能把(19)直接当作未证明的全事件CDF误差界。一般强连续轨道仍可从(17)与集中性得到逐f收敛，但可能没有上述固定速率。

## 6. 可计算的平滑读出与误差合成

为避免把未知的 \(\|\mathscr A^2f\|\) 当作常数隐去，可事前定义预测读出
\[
f=q_0^2\mathscr R_{q_0}^{\,2}g,\qquad q_0>0,\quad g\in C_0(E).
\tag{20}
\]
在完整过程的强连续函数空间内，resolvent两次作用给出
\(f\in\operatorname{Dom}(\mathscr A^2)\)。由
\(\mathscr A\mathscr R_{q_0}=q_0\mathscr R_{q_0}-I\)、
\(\|q_0\mathscr R_{q_0}\|\le1\)，
\[
\|f\|_\infty\le\|g\|_\infty,\qquad
\|\mathscr A^2f\|_\infty\le4q_0^2\|g\|_\infty.
\]
因此
\[
\|\mathscr T_{t,n}f-\mathscr P_tf\|_\infty
 \le \frac{2q_0^2t^2}{n}\|g\|_\infty.
\tag{21}
\]
(20)是明确的“未来Gamma等待后读出”：
\(f(\zeta)=\mathbb E_\zeta g(Z_{E_1+E_2})\)，两个等待rate均为q0。
它有两个额外resolvent应用的实际费用，也定义了与原始g不同的预测目标；不能事后换成它而声称原始不连续目标通过。

若实际数值一步算子 \(\widetilde T_q\) 同样是Markov算子，且对所用函数空间有经证明的
\(\|\widetilde T_q-T_q\|_{\infty\to\infty}\le\varepsilon_q\)，则
\[
\|\widetilde T_q^n-T_q^n\|_{\infty\to\infty}\le n\varepsilon_q
\tag{22}
\]
由幂的望远镜展开及两侧收缩性得到。结合(19)可分别记账：
时间随机化误差、Green积分误差、半线截断误差、状态投影误差、实际舍入误差。
有限网格上的点值检查不能替代(22)中的算子范数假设；若只对有限读出证明了误差，就只能对那些读出使用对应逐步界。

更具体地，对本节具有连续密度的resolvent转移律，若数值一步把全部质量放在有限个格点上，原律与数值律互相奇异。由 \(C_0(E)\) 对偶中的总变差范数，它们在所有 \(\|f\|_\infty\le1\) 连续读出上的最坏差为2，即使格距趋零也如此。因此这种原子投影不能以(22)的全 \(C_0\) 算子范数证明收敛。可行的数值路线是保留连续的重构核，或事前限制读出为具有受控连续模、Lipschitz常数或高阶导数的函数类，并对这些读出的逐步弱误差分别求界；不能用有限点吻合替换该条件。

## 7. 分段输入需要携带完整状态

让参数在各物理时间段 \([t_{j-1},t_j)\) 固定为 \(\lambda_j\)，先固定h、a以及同一物理活动坐标。上一段末的活动测度和不应期年龄测度一起作为下一段初态。对初始概率测度 \(\mu_0\)，
\[
\mu_M=\mu_0\mathscr P_{\lambda_1,\Delta_1}
                  \cdots\mathscr P_{\lambda_M,\Delta_M}.
\tag{23}
\]
这里以测度右作用为记号。每段中可用(16)或取得资格的状态核逼近；不重新设置“新鲜神经元”，也不把年龄清零。不同段生成元通常不交换，必须保留时间顺序。

若 \(P_j\) 为精确段算子、\(Q_j\)为Markov近似，定义
\(g_j=P_{j+1}\cdots P_M f\)，则
\[
\|P_1\cdots P_Mf-Q_1\cdots Q_Mf\|_\infty
\le\sum_{j=1}^M\|(P_j-Q_j)g_j\|_\infty.
\tag{24}
\]
由带Q前缀、P后缀的望远镜展开得到。应用(19)时必须检查
\(g_j\in\operatorname{Dom}(\mathscr A_{\lambda_j}^2)\)及其实际常数；
不能把所有段的常数都换成最初f的常数。

h变化会改变已有不应期个体的剩余等待。必须先规定策略，例如“进入时锁定退出时间”并携带该时间，或“当前参数即刻修改剩余时间”并定义显式状态映射。a变化同样需要规定在进入不应期还是退出时读取。式(23)的基本版本保持h、a固定；其他策略由另外的状态转移算子表达，不能以自动更新参数掩去机制变化。

## 8. 移动自由边界的坐标项

以真实对数状态 \(Y_t=\log V_t\)、边界 \(b(t)=\log V_b(t)\)、安全距离 \(x_t=Y_t-b(t)\) 表示神经元。令b为确定的或给定适应的有限变差、绝对连续路径。必须区分以下两个模型选择；只给出固定边界下的(1)不能唯一决定移动边界后的系数。

**时钟随边界移动。** 若绝对状态被明确定义为
\[
dY_t=-\frac{\beta}{\kappa(Y_t-b(t))}\,dt
       +\sqrt{\frac{2D}{\kappa(Y_t-b(t))}}\,dW_t,
\]
则移动坐标满足
\[
dx_t=\left[-\frac{\beta}{\kappa(x_t)}-\dot b(t)\right]dt
       +\sqrt{\frac{2D}{\kappa(x_t)}}\,dW_t.
\tag{25a}
\]
这是把局部时钟规定为当前安全距离的函数，属于额外的动力学建模选择。

**只移动阈值，保持绝对状态动力学。** 若固定参考边界为b0，绝对状态仍遵从
\[
dY_t=-\frac{\beta}{\kappa(Y_t-b_0)}\,dt
       +\sqrt{\frac{2D}{\kappa(Y_t-b_0)}}\,dW_t,
\]
则同一坐标变换给出
\[
dx_t=\left[-\frac{\beta}{\kappa(x_t+b(t)-b_0)}-\dot b(t)\right]dt
       +\sqrt{\frac{2D}{\kappa(x_t+b(t)-b_0)}}\,dW_t.
\tag{25b}
\]
该式要求所访问绝对状态区间内的κ仍有正下界和所需正则性；原先仅在x≥0上的保证不能自动延伸到负的参考距离。若b为常数b0，两种模型都还原为(1)。

边界通信既改变触界事件，也可能按明确选择改变状态时钟。若b本身有随机二次变差，须另行给出其半鞅动力学，并在安全距离的扩散协方差及函数读出的Itô项中保留相应贡献；(25a)–(25b)的有限变差公式不能直接套用。

若边界在一个段端跳升 \(d=b_+-b_->0\)，旧活动距离x变为x−d。旧分布中 \(0<x\le d\) 的质量立即触界，形成事件测度中的原子并进入不应期年龄0；剩余活动测度按平移推送。若d<0，活动距离整体增加。该状态映射保质量，但一般不是处处光滑：有原子状态时，边界经过原子会产生跳变。若活动分布有密度，立即触界质量为 \(\int_0^d p(x)dx\)，其对正d的导数是p(d)。

因此要得到稳定可微的层间接口，可以选择连续边界路径并对密度/弱解做灵敏度分析，或者明确保留跳边界映射及其适用的分布正则性。单纯删除0/1读出不会消除真实边界运动的数学作用。

## 9. 有限首达特征不能表示任意历史状态

以下给出一个直接的有限维反例。考虑本模型子族 \(\vartheta=0\)，固定其他参数，则
\[
L(q;x)=e^{-r(q)x},\qquad
r(q)=\frac{\sqrt{\beta^2+4Dsq}-\beta}{2D},
\]
且q遍历正实数时r遍历正实数。

任选m个固定q特征，再取m+2个互异正坐标 \(x_1,\ldots,x_{m+2}\)。
由行数为m+1的矩阵
\[
M_{0k}=1,\qquad M_{jk}=e^{-r(q_j)x_k},\quad j=1,\ldots,m,
\]
存在非零实向量c满足Mc=0。因为 \(\sum c_k=0\)，c同时有正负部分且总和相等。将两部分分别归一化得不同概率测度 \(\mu_+,\mu_-\)，它们对全部m特征及总质量完全相等。

但有限个不同指数函数在r上线性独立，所以非零函数
\(\sum c_ke^{-rx_k}\)不能对所有r>0消失。于是至少有另一个q*，使两测度的下一事件变换不同。故有限个首达变换读数无法在本模型全族中精确恢复任意活动分布；即便尚未加入不应期年龄，这一缺口已经存在。

这个反例给出了正确的实现要求：选择受限制的可识别状态族，或维护带误差账本的状态近似。有限Q特征可作为网络表示，精确的任意历史状态闭包则需要额外证明，不能由五矩或若干拉普拉斯点自动推出。

## 10. 解析导数、BP与参数编辑

令操作时间微分算子 \(A_0=D\partial_{xx}-\beta\partial_x\)，
\(G_q=(q\kappa-A_0)^{-1}\)，\(\mathcal R_q^0=G_q\kappa\)。
在固定坐标域、边界条件不变、相关复合算子有界且可微的参数范围内，
\[
\delta\mathcal R_q^0
=G_q(\delta A_0)\mathcal R_q^0+
 G_q(\delta\kappa)\,[I-q\mathcal R_q^0].
\tag{26}
\]
它由逆算子求导
\(\delta G_q=-G_q(q\delta\kappa-\delta A_0)G_q\)直接得到。
形状和尺度分别有
\(\partial_\vartheta\kappa=s e^{-\alpha x}\)、
\(\partial_s\kappa=1+\vartheta e^{-\alpha x}\)。
完整reset导数再对(11)–(14)求导，固定q,h分母受Bq控制。

对固定q的n次传播，
\[
\partial_\xi T_q^n
=\sum_{j=0}^{n-1}T_q^j(q\,\partial_\xi\mathscr R_q)T_q^{n-1-j}.
\tag{27}
\]
因此存在由解析核、参数导数和顺序组合组成的BP接口。实际adjoint可以按复合算子结构计算，不需要把一次路径上的硬阈值当作可导函数。若参数改变坐标、reset规则、h或积分域，必须同时对状态映射和边界项求导。

局部目标已给定、有限参数族可识别时，可以延续R15的解析逆映射直接写入参数；完整状态算子并不自动提供全网语义目标到全部参数的唯一逆解。PFT应明确目标泛函、可观测状态、约束与保护集，再对可识别子系统编辑，并保留外部任务验证和失败回滚。

## 11. 对HCSN和HIA的直接实施含义

此构造提供统一的三个接口：

| 接口 | 数学对象 | 必须携带的内容 |
|---|---|---|
| 事件与边界读出 | \(L_q,J\)及R17解析导数 | 当前活动状态或其分布 |
| 连续状态传播 | \(\mathscr R_q,\mathscr P_t\) | 活动测度与不应期年龄测度 |
| 参数编辑/训练 | (26)–(27)或可识别局部逆映射 | 参数来源、保护读出及实际误差 |

HIA适合实现有明确输入/输出契约的0F1区间原语、正Green积分、状态核应用、固定顺序复合及参数字节编辑。原生化需要验证实际舍入、内存布局、迭代费用与源到机器码一致性；解释器中的通过不能替代HIA机器码的资格。数值库带严格包围时可能比普通浮点更贵，性能优势须由同任务、同误差预算的真实测量获得。

下一数值资格应先实现(5)正积分的独立误差界、(7)完整物理核、(9)边界通量、(10)/(15)质量恒等式和从不应期初态出发的(14)。然后才固定一个带状态携带的分段输入面板，核验传播误差与导数。R17固定面板的q、x和级数范围不能未经检查扩展到(16)的任意n/t，也不能把R16原有固定锚点界泛化为任意初始状态误差。

本文件给出了从同一首达解析解到完整概率状态算子的推导链，尚待独立审阅。Green积分数值资格、移动边界灵敏度资格、网络任务收益、HIA实际实现、去中心化编辑和全模态规模实验仍需各自的实际证据。
