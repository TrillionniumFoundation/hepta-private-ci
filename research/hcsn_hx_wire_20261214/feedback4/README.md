# 连续随机边界上的股权与真实新债损失

**结论。** 直接沿用[上一版合同](../feedback3/README.md)时，第二种债的信用损失在接触处严格有斜率，因而不可能实现整条界面的双通道光滑拼接。保留原随机状态和内生报价反馈，改为下述期限、回收率及状态相关的流动性利差后，可以联立解出界面尺度、两种票息和第二种本金。在 $\gamma\in[0,.12]$ 上，两个成分各自的股权和新债损失都在同一条界面上一阶拼接。债损严格为正且随安全裕量严格递减。

这里的 Put 是带有同一流动性利差、相同支付规则的无违约债与风险债之价差。它是触界损失的现值。无需把首达概率加工成双路径概率。该推导从[静态债损拼接](../debt_put/README.md)推广到支付时重置的随机状态合同。合同设计和神经读出是对 [He–Xiong 模型](../HX_DERIVATION.md)的扩展。

## 一、原合同的障碍

沿用 $w_\pm(y)=e^{\pm y}/2,G(y)=\cosh y$，$V_b=B G(Y)$，$x=\log(V/V_b)$。候选均衡下

$$
dX=\mu\,dt+\sigma\,dW,\quad dY=\sqrt{2v(X)}\,dZ,\quad
v(x)=.010+.005\tanh x,\quad\mu=-.005,\quad\sigma=.30 .
$$

$W,Z$ 独立。原测度下 $(X,Y)$ 的生成元是 $\mathcal L+v\partial_{yy}$，$\mathcal L=A\partial_{xx}+\mu\partial_x$，$A=\sigma^2/2$。因 $w_i''=w_i$，对权重 $w_i$ 的债券成分，约化折现率是 $Q(x)=r+\lambda(x)-v(x)$。下文 $r=.08$，股权的约化折现率 $\rho=r-v$，资产分红率 $\delta=\rho-\mu-A$，税后系数 $q=.73$。

上一版 $m=2,\lambda=.03,\alpha=.6,C_-=.45$，每单位时间偿还本金 $p_-=P_-/m$。由[上一版区间界和本金公式](../feedback3/README.md)得 $bB<p_-<.87$，$b=\alpha/m$。例如上界可取 $[1.6(.129+.30\times.314)+.45(.732-.73)]/(1-.584)$。记 $u^0_-(0,s)$ 为接触点上剩余期限 $s$ 的无违约债成分。对全轴 $Q\le.105$，故

$$
\partial_s u^0_-(0,s)=\mathbb E_0\left[e^{-\int_0^s Q(X_t)dt}
\left(C_-/m-Q(X_s)p_-\right)\right]>0 .
$$

于是 $\ell_-(s)=u^0_-(0,s)-bB$ 从正值严格上升。令 $\tau$ 为首次触界。对 $x>0$，真实损失满足

$$
L_-(x)=\mathbb E_x[e^{-\int_0^\tau Q(X_t)dt}\ell_-(m-\tau)\mathbf1_{\tau\le m}]
\le \ell_-(m)\Pr_x(\tau\le m).
$$

右侧与左侧在零同值，右侧斜率严格为负。因此右侧差商的上极限已排除 $L_-'(0+)=0$。由于 $w_+,w_-$ 线性无关，不能靠另一成分在整条界面上抵消它。

## 二、可行替代和无违约基准

保留 $(X,Y)$ 的连续随机动力学。改取 $m=5,\alpha=.8,b=.16$，设实际流动性利差 $\lambda(x)=.03+v(x)$，令约化债券折现 $Q=.11$ 为常数。利差在原物理坐标中仍随裕量变化，股权折现 $\rho$ 仍为变系数。这里证明这一组改动足以恢复可行性，未断言每一项改动都必需。

令 $p=P_+/m=.2$。第一种的总年票息系数为 $c_+(x)=C+\gamma g(x)$，第二种为 $c_-(x)=C_-$，本金系数为 $P_-=m p_-$。实际支付按 $w_\pm(Y)$ 加权，每份债票息除以 $m$。任何旧债按支付时足期限新债的价格重置票息。记 $\beta=bB$，

$$
g(x)=\psi(\widetilde d(x)),\qquad
\psi(u)=u/(1+2u),\qquad
\widetilde d(x)=
\begin{cases}d_+(x),&x>0,\\ \beta e^x,&x\le0.\end{cases}
$$

$d_i$ 是按对应权重除过的新债报价。触界时两个成分分别按 $w_i(Y)\beta$ 回收，合计 $bV$。为避免改变支付规则，**无违约孪生债**也跟随同一外部参考报价 $\widetilde d$，即便参考过程曾越界也按当前潜状态查询。无违约债本身继续支付到期。该定义等价于用一份保证偿付的相同合同作比较。若在担保后改以担保债自己的价格重置票息，会改变基准。

记 $P_s$ 为 $X$ 的全轴转移算子，$P_s^+$ 为在零杀死的转移算子。定义已除以期限的算子及首达函数

$$
\mathcal U=\frac1m\int_0^m e^{-Qs}P_s ds,\qquad
\mathcal K=\frac1m\int_0^m e^{-Qs}P_s^+ ds,\qquad
H_u(x,s)=\mathbb E_x[e^{-u\tau}\mathbf1_{\tau\le s}].
$$

写 $H=H_Q(\cdot,m)$，$F=H_0(\cdot,m)$，$D=e^{-Qm}(1-F)$，$S=\mathcal K1=(1-D-H)/(Qm)$。风险债、无违约债、损失和股东流入为

$$
d_i=p_iD+\beta H+\mathcal K c_i,\qquad
u_i^0=p_i e^{-Qm}+\mathcal U c_i,\qquad L_i=u_i^0-d_i,
\qquad f_i=\delta Be^x+d_i-p_i-qc_i .
$$

其中 $p_+=p$。股权 $E_i$ 满足 $(\rho-\mathcal L)E_i=f_i,E_i(0)=0$，取增长为 $O(1+e^x)$ 的解。权重混合后的股权为 $w_+E_++w_-E_-$。停止区股权为零，报价采用即时回收。每个成分都要求 $E_i'(0+)=L_i'(0+)=0$，因为拼接必须对每个 $Y$ 成立。

## 三、四个拼接条件如何消元

**股权条件。** 记 $\phi(x)=\mathbb E_x e^{-\int_0^\tau\rho(X_s)ds}$，$w(x)=e^{\mu x/A}\phi(x)$，$N=\int_0^\infty w$，$\langle f\rangle=\int_0^\infty wf/N$。沿用[股权的半线积分恒等式](../feedback3/README.md)，

$$
E_i'(0+)=N\langle f_i\rangle/A,\qquad
a=\langle\delta e^x\rangle=A(1-\phi'(0))/N .
$$

令 $U=a+b\langle H\rangle,W=\langle S\rangle,Z=W-q,\Lambda g=\langle\mathcal K g-qg\rangle$。第一种的股权拼接给出

$$
(U/b)\beta + Z C +\gamma\Lambda g=p(1-\langle D\rangle).
$$

**损失条件。** 记 $h=-H'(0+)>0$，$z=e^{-Qm}[-F'(0+)]/h$，$t=(1-z)/(Qm)$。则 $D'(0+)=hz$，$S'(0+)=ht$。定义

$$
\overline g=
\frac{1}{mht}\int_0^m e^{-Qs}(P_sg)(0)\,[-\partial_x H_Q(0+,m-s)]\,ds .
$$

这是对未来状态的正加权平均，$\overline1=1$。证明是先用强马尔可夫性把 $\mathcal U-\mathcal K$ 写成首次触界后才付的票息，

$$
[(\mathcal U-\mathcal K)g](x)
=\frac1m\int_0^m e^{-Qs}(P_sg)(0)\,H_Q(x,m-s)\,ds .
$$

导数在 $s=m$ 附近由常数乘 $(m-s)^{-1/2}+1$ 控制，可以对 $x$ 求右导数。取 $g=1$，全轴常数票息没有斜率，杀死部分的斜率为 $ht$，故权重归一。代回债损方程，

$$
L_+'(0+)=h\,[\beta-zp-t(C+\gamma\overline g)] .
$$

因此应把静态拼接条件中的票息替换为 $\widehat C=C+\gamma\overline g$。$g(0)$ 一般不同于 $\overline g$。

**联立消元。** 令 $\zeta=tU/b+Z$。先解无反馈的第一种合同，再得到带反馈的系数，

$$
\begin{aligned}
C_0&=\frac{p(1-\langle D\rangle-zU/b)}{\zeta},&
\beta_0&=zp+tC_0,\quad B_0=\beta_0/b,\\
\widehat C&=C_0-\gamma(\Lambda g-Z\overline g)/\zeta,&
C&=\widehat C-\gamma\overline g,\quad \beta=zp+t\widehat C,\quad B=\beta/b .
\end{aligned}
$$

第二种无报价反馈，两个条件线性齐次缩放给出唯一的 $p_-=pB/B_0$、$C_-=C_0B/B_0$。这样只剩一个全轴报价固定点。整个求解无需对每个 $Y$ 单独找根。

## 四、全增益区间的可行性和唯一性

对 $0\le \widetilde d\le p$，令 $M=\psi(p)=1/7$，$L=(1-e^{-Qm})/(Qm)$。用[向外取整程序](bounds.py)比较 $\rho\in[.065,.070]$ 对应的两端常折现股权，给出

$$
W<.551<q,\qquad \zeta>1.06664,\qquad
.03569<C_0<.04925,\qquad q/\zeta<.68439,\qquad 0<z<1 .
$$

具体地，若 $\kappa_j$ 为两端方程 $A\kappa^2-\mu\kappa=\rho_j$ 的正根，$\eta_j=\kappa_j-\mu/A$，则 $e^{-\eta_1x}\le w(x)\le e^{-\eta_0x}$。用这两个指数权重夹住 $N,\langle D\rangle,\langle S\rangle,\langle H\rangle$，原点同值给出 $\kappa_0\le-\phi'(0)\le\kappa_1$。程序通过正态分布函数的泰勒积分和余项包络计算所需首达积分。

因 $0\le g,\overline g\le M$，有 $|\Lambda g-Z\overline g|\le q M$，从而 $|\widehat C-C_0|\le\gamma q M/\zeta$。在 $0\le\gamma\le.12$ 内，区间计算得到

$$
C>.00681,\qquad \widehat C<.06099,\qquad
Qm\beta-c_+(x)\ \ge\ z(Qmp-\widehat C)-\gamma M>.00135.
$$

又因 $\widehat C<Qmp$，有 $0<\beta<p$。第二种由基准合同缩放也满足 $0<C_-<Qm\beta$ 和 $\beta<p_-$。这些不等式保证定价更新将 $[0,p]$ 内的参考报价映回自身。可由 $D+H+QmS=1$ 直接看出。

对两个输入报价之差，$\psi$ 为 1-Lipschitz，$|\Delta\overline g|\le\|\Delta g\|_\infty$，$|\Delta(\Lambda g-Z\overline g)|\le2q\|\Delta g\|_\infty$。由消元式，定价更新的全轴压缩率至多为

$$
\gamma \left[2L+(2q/\zeta)(t+L)\right]<.497.
$$

故在这个报价区间内有唯一的有界连续解。固定点方程可写为 $\widetilde d=\widetilde d_0+\gamma T\psi(\widetilde d)$，$T$ 是消元后余下的有界线性响应，含负轴的回收项。对增益求导，

$$
\partial_\gamma\widetilde d=
[I-\gamma T\psi'(\widetilde d)]^{-1}T\psi(\widetilde d).
$$

同一压缩率控制逆算子。其余合同参数、股权和债损可直接由线性公式求导。这里的唯一性限于给定反馈律、界面形状以及可行报价区间。

## 五、真实债损的严格单调性与最优停止

**债损。** 暂省成分下标，$p_i$ 仍指相应本金。令 $\ell(s)=u^0(0,s)-\beta$。则

$$
L_i(x)=\int_0^m \ell(m-u)k(x,u)\,du,\quad
k(x,u)=\frac{x\,e^{-Qu-(x+\mu u)^2/(2\sigma^2u)}}{\sigma\sqrt{2\pi u^3}} .
$$

由 $\ell'(s)=e^{-Qs}[(P_s c_i)(0)/m-Qp_i]$，有

$$
J(s)=-\ell'(s)-Q\ell(s)\ge Q\beta-\|c_i\|_\infty/m>0 .
$$

这个界来自把剩余票息的期望和端点项都用同一上界控制。对剩余期限求导，利用内部定价方程 $(\mathcal L-Q)L_i=\partial_m L_i$。这里对剩余期限求导时固定合同、总期限分摊系数及足期限报价。得到

$$
\frac{\mathcal L L_i(x)}{k(x,m)}
=p_i-\beta-\int_0^m J(m-u)\frac{k(x,u)}{k(x,m)}\,du .
$$

对 $0<u<m$，密度比中依赖 $x$ 的因子是 $\exp[-x^2(1/u-1/m)/(2\sigma^2)]$，严格递减。积分在 $x\downarrow0$ 时因 $u^{-3/2}$ 发散，在 $x\to\infty$ 时趋零。故 $\mathcal L L_i$ 恰好由负变正一次。$e^{\mu x/A}L_i'(x)$ 的导数与 $\mathcal L L_i$ 同号。它在零点由拼接等于零，在无穷远因 $\mu<0$ 和有界斜率趋零。斜率有界可由有限期高斯核导数的 $O(u^{-1/2})$ 积分界得到。于是 $L_i'(x)<0$ 对每个 $x>0$ 成立，再由远端损失为零得 $L_i(x)>0$。特别是接触分母严格为正，$\ell(s)$ 从 $p_i-\beta$ 下降至 $L_i(0)>0$，真实触界损失在所有剩余期限也都为正。

**报价与股权。** 无违约基准含有状态反馈，因此还要证明价格随裕量递增。第二种直接由常数基准减去递减债损得到。第一种在全轴用高斯平移求导，

$$
d_+'=-L_+'+\gamma\mathcal U[\psi'(\widetilde d)\widetilde d']\quad (x>0).
$$

负轴的 $\widetilde d'=\beta e^x>0$ 已知。正轴右端含 $d_+'$ 的算子为正，范数至多 $\gamma L<1$。由 Neumann 级数得 $d_+'>0$。接触处左右报价相等，不会产生跳跃分布项。因 $1-q\gamma\psi'>0$，$\delta+\delta'\ge .020$，两个股权源项都严格递增。

由 $\langle f_i\rangle=0$ 得 $f_i(0)<0$，停止区采用即时回收时 $f_i$ 仍非正。延续区由半线方程

$$
A e^{\mu x/A}(\phi E_i'-\phi'E_i)=\int_x^\infty w f_i>0
$$

得 $E_i>0$。再用 $(\rho-\mathcal L)E_i'=f_i'-\rho'E_i>0$ 与光滑拼接得到 $E_i'>0$。加权后的总股权满足原二维变分不等式。与[连续界面的停止验证](../feedback3/README.md)相同，拼接消去界面局部时项，有限时域去局部化后折现残项由 $V_0 e^{-.025t}+K_0G(Y_0)e^{-.065t}$ 控制。故在给定一致报价、反馈律下，首次触界比任意其他停时都不差，且由负漂移 $\mu$ 保证几乎必然有限。

## 六、两个成分不能合成同一条归一化损失曲线

若 $\gamma>0$ 而 $L_+=a_0 L_-$ 恒成立，代入第五节的首达积分，作变量代换 $z=1/u$，可得 $\ell_+(m-u)-a_0\ell_-(m-u)$ 乘严格正权重后的拉普拉斯变换对全部 $x^2>0$ 都为零。用一个正指数因子使测度有限再用拉普拉斯变换唯一性，得 $\ell_+=a_0\ell_-$。对剩余期限求导，则 $(P_sg)(0)$ 必须为常数。

但在接触处，负侧参考报价斜率为 $\beta$。由 $L_+'(0+)=0$ 及全轴热核导数的正部积分，

$$
d_+'(0+)\le \frac{2\gamma M}{\sigma\sqrt{2\pi m}},\qquad
\beta-d_+'(0+)>.05508.
$$

故 $g'(0+)\ne g'(0-)$。在零点对布朗增量作单侧展开，

$$
(P_s g)(0)=g(0)+\frac{\sigma\sqrt{s}}{\sqrt{2\pi}}
[g'(0+)-g'(0-)]+o(\sqrt s).
$$

这与常数假设矛盾。因而任意正反馈增益都存在某个裕量，使两条归一化损失曲线不同。给定 $Y$ 的绝对值时，正负 $Y$ 有同一物理界面却可能产生不同的 Put。这里的差异较小，不能据此推断实际任务精度增益。

## 七、层接口与梯度

令 $t_y=\tanh y$，$a_\pm=(1\pm t_y)/2$，$e=\sum_i a_iE_i$，$l(x,y)=\sum_i a_iL_i(x)$。输出定义为

$$
\mathcal A=\frac{e}{B+e},\qquad
\mathcal P=\frac{l(x,y)}{l(0,y)},\qquad
b_{\rm msg}=\log B+\log\cosh y .
$$

归一化必须在把美元损失按权重合成之后进行。对 $x\le0$，按触界吸收延拓为 $(0,1)$。不存在跳空回收假设。$x=0$ 时两路值分别为零和一，对 $x,y,\gamma$ 的一阶导数均与吸收侧相同。实际输入为 $(\log V,y,\gamma)$ 时

$$
\nabla x=(1,-\tanh y,-B'/B),\qquad
\nabla \mathcal P=
\frac{\nabla l(x,y)-\mathcal P\,\nabla l(0,y)}{l(0,y)} .
$$

分子第一项包括 $l_x\nabla x$，第二项是接触分母对 $y,\gamma$ 的变化。忽略它会破坏消息梯度。未归一化债损接触值本身随 $y$ 变化，原始金额的切向导数一般不为零。这里所证的零裕量斜率针对足期限新债。其他剩余期限通常没有同一条件。

[层实现](layer.py)在裕量方向用 Hermite 插值保留四个接触斜率，在增益方向用三次样条，界面尺度用隐式导数作 Hermite 插值。默认 $x\le3.2$，可对有限输入批量调用。返回三个值和以输出为行、输入为列的雅可比矩阵。

~~~python
import numpy as np
from layer import Layer

layer = Layer()
values, J = layer(np.log([1.4, 1.4]), np.array([-1., 1.]), .10)
grad_in = np.einsum('bi,bij->bj', np.ones_like(values), J)
~~~

## 八、数值核验

[主程序](loss.py)用半线反射核计算 $\mathcal K$，对全轴与半线之差用和坐标 $x+y$ 的核积分。令 $a_d=\mu/\sigma^2,\nu=\sqrt{a_d^2+Q/A},s=\sigma\sqrt m$，

$$
J_0(y)=\frac{e^{-\nu y}\Phi(\nu s-y/s)-e^{\nu y}\Phi(-\nu s-y/s)}{m\sigma^2\nu}.
$$

则 $[(\mathcal U-\mathcal K)g](x)=e^{-a_d x}\int_0^\infty J_0(x+y)[e^{a_d y}g(y)+e^{-a_d y}g(-y)]dy$。取右导数即可计算第三节的 $\overline g$。这一步不需模拟违约时间。股权部分使用变系数预解。主网格为 $[0,10]$，步长 $.005$。

| $\gamma$ | $B$ | 基础 $C$ | $C_-$ | $P_-$ | 最大接触斜率绝对值 |
|---:|---:|---:|---:|---:|---:|
| 0 | .77188435 | .04242463 | .04242463 | 1 | $<10^{-14}$ |
| .06 | .77265277 | .03723659 | .04246686 | 1.00099550 | $<2.3\times10^{-13}$ |
| .10 | .77316159 | .03376347 | .04249483 | 1.00165470 | $<3.8\times10^{-13}$ |
| .12 | .77341487 | .03202250 | .04250875 | 1.00198283 | $<4.5\times10^{-13}$ |

以下检验取 $\gamma=.10$。

- **真实损失。** 两个成分的接触金额为 $.02453913$ 和 $.02456131$。在 $x=.32,y=0$ 时，Call 为 $.10964559$，Put 为 $.82582942$。改变 $y$ 为 $-1,1$，保持 $x$ 不变，Put 分别为 $.82592829,.82573049$。
- **局部票息反例。** 实际 $\overline g=.08841672$，而 $g(0)=.09917003$。如果只在损失拼接方程中把前者换成后者并重新联立定价，得到 $B=.77178577$。真实 $L_+'(0+)=.00213457$，归一化后约 $.089785$，不能与常值吸收侧一阶拼接。
- **独立首达积分。** [核验程序](independent.py)用 180 节点高斯积分分别计算全轴现金流和真实首达损失，直接代入第五节的 $\ell$。7 个裕量点上，损失差小于 $1.02\times10^{-12}$，斜率差小于 $9.23\times10^{-12}$，无违约价格减去首达损失后与风险债差小于 $4.37\times10^{-14}$。此项复用候选参考报价。
- **独立重求均衡。** 同一核验程序在全轴对无违约债、半线对风险债分别推进剩余期限方程，再直接用股权和损失的四点单侧斜率联立，未使用消元式或主程序参考报价。$\Delta x=\Delta s$ 从 $.04$ 依次减半到 $.005$，$B$ 误差为 $.000149,.0000364,.00000903,.00000225$。在 $x\in[0,2]$，最细网格的两个成分损失最大误差小于 $5.86\times10^{-8}$，股权最大误差小于 $3.69\times10^{-6}$。
- **梯度核对。** 40 个实际状态重新求解扰动后的合同，全部偏导最大误差小于 $4.06\times10^{-9}$。$7\times161$ 表在 5,325 个非训练结点状态上的值差小于 $6.63\times10^{-9}$，雅可比差小于 $9.93\times10^{-7}$。另检查 303 个接触点和 256 个随机状态的反向乘积，后者与中心差分最大差小于 $1.81\times10^{-10}$。

这些数值为收敛和实现检查。区间证明覆盖配置和增益范围，不为任意浮点计算提供统一误差保证。本目录使用 Python 3.12、NumPy、SciPy 和 mpmath。运行[验证脚本](verify.py)可重算[原始结果](results.json)，单线程执行。

~~~bash
python3 -B verify.py > reproduced.json
~~~
