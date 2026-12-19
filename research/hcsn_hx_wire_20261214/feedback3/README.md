# 裕量驱动的连续随机自由边界

**只传边界或安全裕量会丢失信息。** 下文给出一个连续、可微的反例。取 $\gamma=.4$，$Y=\pm1$，$V\approx2.199834$。两种状态的资产值、边界、对数裕量和 Panic 全相同。Call 分别约为 $.22026$ 和 $.26230$。任何只看前述量的单值解码器在这两点中至少有一点的绝对误差约为 $.02102$ 或更大。解决方法是在已知增益下保留一个带符号的状态量，例如 $\tanh Y$。

这是在[连续指数合同](../INDEXED_ZH.md)和[反馈票息合同](../feedback2/README.md)基础上构造的扩展。当前裕量调节随机边界的波动。两种支付按不同权重变化，只有第一种的票息跟随新债报价。为让一条界面上的每一点都光滑拼接，联立求解界面尺度和第二种支付的本金。首达概率有解析式，反馈报价和股权由一维积分算子确定。

## 一、连续状态与非齐次支付

在风险中性测度下，令 $W,Z$ 为独立布朗运动。写 $G(y)=\cosh y$，$w_\pm(y)=e^{\pm y}/2$，$G=w_++w_-$。设 $A=\sigma^2/2$。候选均衡尺度 $B>0$ 下，

$$
\begin{aligned}
X&=\log[V/(B G(Y))],\qquad V_b(Y)=B G(Y),\\
dX&=\mu\,dt+\sigma\,dW,\qquad dY=\sqrt{2v(X)}\,dZ,\qquad v(x)=.010+.005\tanh x.
\end{aligned}
$$

取 $\mu=-.005,\sigma=.30,r=.08,\lambda=.03,m=2,\alpha=.6,q=.73$。$\lambda$ 是流动性溢价，$q$ 为税后系数，$b=\alpha/m=.30$。这套动力学同时规定了实际资产和边界。给定初始 $V,Y$ 后由定义确定 $X$，两个方程有唯一连续强解。用 Itô 公式得到

$$
\frac{dV}{V}=(\mu+A+v)\,dt+\sigma\,dW+\sqrt{2v}\tanh Y\,dZ,\qquad
\frac{dV_b}{V_b}=v\,dt+\sqrt{2v}\tanh Y\,dZ.
$$

取 $\rho(x)=r-v(x), Q(x)=\rho(x)+\lambda,\delta(x)=\rho(x)-\mu-A$。于是含分红的资产漂移为 $r$，$\delta\ge.025$。$v$ 在每个有限裕量处严格递增，边界的条件波动确实受当前裕量控制。这里的 $B$ 也是波动反馈律中的均衡参数。比较不同候选 $B$ 时同步改变这条反馈律，验证某一根的最优性时固定该律和一致报价。

| 支付成分 | 支付时权重 | 总本金系数 | 总年票息系数 |
|---|---:|---:|---:|
| $+$ | $w_+(Y)$ | $P_+=1$ | $c_+(x)=.14+\gamma\psi(d_+(x))$ |
| $-$ | $w_-(Y)$ | 待求 $P_-$ | $c_-(x)=.45$ |

$\gamma\in[0,.6]$，$\psi(u)=u/(1+2u)$。记 $C_+=.14,C_-=.45,p_i=P_i/m$。两个成分分开报价，$d_i$ 是当时足期限新债的成分价格除以相应权重。旧债也按支付时足期限新债报价重置第一种票息。一份债的本金与年票息分别为 $\sum_i w_i p_i$ 和 $\sum_i w_i c_i/m$。违约时两部分回收 $w_i b V/G(Y)$，合计 $bV$。所有成分共用股东的一个停止决策。选择 $.45$ 作为第二种票息是为了使形状差在算例中容易分辨，符号证明覆盖这一明确配置。

## 二、定价约化及光滑拼接

记 $\mathcal L=A\partial_{xx}+\mu\partial_x$。原二维生成元在 $(X,Y)$ 中是 $\mathcal L+v(x)\partial_{yy}$。因 $w_i''=w_i$，它对 $w_i u(x)$ 的作用为 $w_i(\mathcal Lu+vu)$。等价地，条件于整段 $X$ 路径，$w_i(Y_t)$ 的条件均值等于 $w_i(Y_0)\exp(\int_0^t v(X_s)ds)$。以下算子均在零杀死。令 $\tau=\inf\{t:X_t\le0\}$，$D_t^a=\exp[-\int_0^t a(X_s)ds]$。

$$
\begin{aligned}
D(x)&=\mathbb E_x[D_m^Q\mathbf1_{\tau>m}],&
H(x)&=\mathbb E_x[D_\tau^Q\mathbf1_{\tau\le m}],\\
K g&=\mathbb E_x\int_0^{m\wedge\tau}D_t^Q g(X_t)\,dt,&
S&=K1/m,\qquad
\mathcal R g=\mathbb E_x\int_0^\tau D_t^\rho g(X_t)\,dt.
\end{aligned}
$$

于是新债、股东流入和股权的系数满足

$$
d_i=p_iD+bBH+Kc_i/m,\qquad
f_i=\delta(x)Be^x+d_i-p_i-qc_i,\qquad E_i=\mathcal R f_i .
$$

总股权 $\mathcal E=w_+E_++w_-E_-$。停止区 $E_i=0$，报价延拓为 $d_i=bBe^x$。设计目标为全界面 $V=B\cosh Y$ 上价值匹配及光滑拼接。匹配由杀死保证。因 $w_+,w_-$ 线性无关，整条界面的法向一阶条件要求两个系数各自满足 $E_i'(0+)=0$。

设 $\phi(x)=\mathbb E_x D_\tau^\rho$，则 $(\mathcal L-\rho)\phi=0$，$\phi(0)=1,\phi(\infty)=0$。定义

$$
w=e^{\mu x/A}\phi,\quad N=\int_0^\infty w,\quad
\langle f\rangle=N^{-1}\int_0^\infty wf,\qquad a=\frac{A(1-\phi'(0))}{N}.
$$

将股权方程与 $\phi$ 方程交叉相减，

$$
A e^{\mu x/A}(\phi E_i'-\phi'E_i)=\int_x^\infty w f_i .
$$

增长条件取 $E_i=O(1+e^x)$。因 $f_i-\delta Be^x$ 有界，$\mathcal R(\delta e^x)=e^x-\phi$，无穷远端的 Wronskian 为零。于是 $\langle \delta e^x\rangle=a$，且 $E_i'(0+)=NJ_i/A$，其中 $J_i=\langle f_i\rangle$。先解 $J_+(B,\gamma)=0$，再由 $J_-=0$ 唯一确定

$$
p_-=\frac{B(a+b\langle H\rangle)+C_-(\langle S\rangle-q)}{1-\langle D\rangle}.
$$

这一步把第二种本金作为合同设计变量。若两种本金都事先固定，整条曲线未必满足光滑拼接。没有假设任意两种合同都有这条形状的界面。

## 三、存在、唯一和停止验证

对 $x\ge0$，$\rho\in[.065,.070], Q\in[.095,.100]$。记 $Q_0=.095,Q_1=.100,L=(1-e^{-Q_0m})/(Q_0m)$。$\psi$ 在非负轴上斜率至多为 1，$\|K/m\|\le L$。正向定价映射在有界非负连续函数上压缩率 $\gamma L<.547$，故存在唯一非负有界 $d_+$。随候选 $B$ 增大，$d_+$ 增量至少为 $bH\Delta B$。由此

$$
\partial_B J_+\ge a+(1-.6q)b\langle H\rangle>0.
$$

以下证明 $B$ 落在 $[.45,1.6]$ 内。先在该候选区间验证 $p_+>bB$ 和 $C_+/m>Q_1 bB$。从债价减去 $bB$ 后，终值为 $p_+-bB$，源项为 $c_+/m-QbB$。用相同的布朗增量耦合不同初值，较大的 $x$ 有较长存活、较低折现率。非负递增源项的杀死积分随 $x$ 非减。由正向迭代，$d_+$ 非减且至少是 $bB$。同理，从债价减去 $p_+$ 并上界票息得到

$$
d_+\le D_* = p_+ +(C_+/m-Q_0p_++ .6\times .5/m)mL < .815.
$$

**区间证据的构造。** 对 $j=0,1$，令 $\kappa_j$ 为 $A\kappa_j^2-\mu\kappa_j=Q_j-\lambda$ 的正根，$\eta_j=\kappa_j-\mu/A$。对所有路径逐点比较折现，得 $e^{-\kappa_1x}\le\phi(x)\le e^{-\kappa_0x}$，零点同值又给出 $\kappa_0\le-\phi'(0)\le\kappa_1$。于是 $w$ 在 $e^{-\eta_1x}$ 与 $e^{-\eta_0x}$ 之间，$a$ 在 $A(1+\kappa_0)\eta_0$ 与 $A(1+\kappa_1)\eta_1$ 之间。$H,D,S$ 各自亦由两端常折现问题夹住。例如令 $H_j$ 表示常折现 $Q_j$ 的有限期首达折现，则

$$
\eta_0\int_0^\infty e^{-\eta_1x}H_1(x)\,dx
\le \langle H\rangle\le
\eta_1\int_0^\infty e^{-\eta_0x}H_0(x)\,dx .
$$

[区间程序](bounds.py)用高斯密度的泰勒积分及余项界计算这些常系数积分。将
$J_+(B,0)=B(a+b\langle H\rangle)+p_+(\langle D\rangle-1)+C_+(\langle S\rangle-q)$
加上反馈项，其下上界分别为 $\gamma[\langle S\rangle\psi(bB)-q\psi(D_*)]$、$\gamma[\langle S\rangle\psi(D_*)-q\psi(bB)]$。向外取整给出

$$
J_+(.45,\gamma)<-.01851,\quad J_+(1.6,\gamma)>.05920,\quad
\partial_B J_+>.17212,\quad (1-\langle D\rangle)(p_--bB)>.00626 .
$$

最后一项来自本金公式。故对全增益区间有唯一的正尺度根和唯一配套本金。第二种本金也高于回收，$C_-/m>Q_1 bB$，同样得到 $d_-$ 非减。

**最优停止。** $\delta+\delta'\ge .020$，$d_+-q\gamma\psi(d_+)$ 随 $d_+$ 严格上升，故两个 $f_i$ 均严格递增。由于 $J_i=0$，有 $f_i(0)<0$，且 $\int_x^\infty w f_i>0$ 对所有 $x>0$ 成立。由上式 $(E_i/\phi)'>0$，所以延续区 $E_i>0$。对股权方程求导得到 $(\rho-\mathcal L)E_i'=f_i'-\rho'E_i>0$，零端拼接与正的杀死预解给出 $E_i'>0$。停止区采用即时回收时 $f_i$ 仍递增且非正。总股权便满足原二维变分不等式

$$
\max\{(\mathcal L+v\partial_{yy}-r)\mathcal E+\sum_i w_i f_i,\ -\mathcal E\}=0 .
$$

对折现股权加累计股东流入应用 Itô 公式。两侧的一阶导数相同，界面局部时项消失。所得过程为超鞅，首次接触前漂移为零。有限时域上系数有界给出局部化所需的可积矩。去截尾时用 $\mathcal E\le V+K_0 G(Y)$，两项折现期望分别至多为 $V_0e^{-.025t}$ 与 $K_0G(Y_0)e^{-.065t}$，流入亦折现绝对可积。故首次触界在给定一致报价及反馈律的所有停时中最优。另因 $\mu<0$，从任意 $x>0$ 出发 $\tau$ 几乎必然有限，$\mathbb E_x\tau=x/|\mu|$。这一结论来自漂移布朗首达的拉普拉斯变换在零处求导。证明的唯一性限于所设界面及合同设计族。

## 四、边界和安全裕量为什么不足

令 $t=\tanh y$，$e=[(1+t)E_++(1-t)E_-]/2$。定义

$$
\mathcal A=\frac{\mathcal E}{V_b+\mathcal E}=\frac{e}{B+e},\qquad
\mathcal P=F(2-F),\qquad
F=\Phi\left(\frac{-x-\mu m}{\sigma\sqrt m}\right)+
e^{-\mu x/A}\Phi\left(\frac{-x+\mu m}{\sigma\sqrt m}\right).
$$

$F$ 是 $X$ 对零的有限期首达概率。$\mathcal P$ 可解释为两条独立 $X$ 路径至少一路命中的概率。对 $x\le0$ 延拓 $(\mathcal A,\mathcal P)=(0,1)$。$E_i(0)=E_i'(0)=0$，$F(0)=1$ 且 $F'(0+)$ 有限，故两通道在接触处一阶相接。

**全区间反例。** 对每个 $\gamma\in[0,.6]$，$E_+$ 和 $E_-$ 必定不完全相同。否则方程给出 $f_+=f_-$。令 $R_c(x)=C_--C_+-\gamma\psi(d_+(x))$，则 $R_c\ge .01$。零点报价相等要求 $p_+-p_-=qR_c(0)>0$。远端报价有极限，因为均非减且有界。由有界收敛，$D\to e^{-Q_0m}, H\to0$，若 $g$ 有界且有极限则 $Kg/m\to L g(\infty)$。在远端 $f_+-f_-$ 的极限于是为

$$
-(p_+-p_-)(1-e^{-Q_0m})-(L-q)R_c(\infty)<0,
$$

矛盾。因而每个增益都存在某个 $x$，任取非零 $y$ 与 $-y$，$G(y)$ 相同而 $e(x,y)-e(x,-y)=t(E_+-E_-)\ne0$。这同时排除在该族上只传 $V_b$、只传 $x$、甚至同时传 $(V,V_b,x,\mathcal P)$ 就能精确复原 Call 的方案。给定增益，增加 $t$ 即足够。若接收端只需要事件风险，$x$ 已足以计算此处的 Panic。

下表为 $\gamma=.4,x=.32$ 的数值例子，导数固定 $\log V$。中间行尤其重要，边界在该处没有一阶变化，Call 梯度却依然存在。

| $y$ | $V$ | $\log V_b$ | Call | Panic | $\partial_y\log V_b$ | $\partial_y\mathcal A$ |
|---:|---:|---:|---:|---:|---:|---:|
| −1 | 2.19983 | .468382 | .262303 | .707026 | −.761594 | .770880 |
| 0 | 1.42561 | .034601 | .241865 | .707026 | 0 | −.027579 |
| 1 | 2.19983 | .468382 | .220262 | .707026 | .761594 | −.730045 |

## 五、反传和消息

以下偏导固定 $x$。令 $T_d=I-(\gamma/m)K\psi'(d_+)$，导数按点乘。压缩率给出有界的逆算子，故报价对参数可微。设 $g_i=d_i-p_i-qc_i$，

$$
\begin{aligned}
\partial_B d_+&=T_d^{-1} bH,\qquad
\partial_\gamma d_+=T_d^{-1}K\psi(d_+)/m,\\
B'&=-\frac{\langle \partial_\gamma g_+\rangle}{a+\langle\partial_B g_+\rangle},\qquad
p_-'=\frac{a+b\langle H\rangle}{1-\langle D\rangle}B',\\
\dot E_+&=\mathcal R\left(\delta B'e^x+\partial_\gamma g_++B'\partial_B g_+\right),\\
\dot E_-&=\mathcal R\left(\delta B'e^x+p_-'(D-1)+bB'H\right).
\end{aligned}
$$

这里 $J_B$ 的严格下界确保隐式导数良好定义。令 $\ell=\log V$。在固定 $x$ 的坐标系中，$e_y=(1-t^2)(E_+-E_-)/2$，$e_x,\dot e$ 分别由两成分导数按同样权重混合。输入 $(\ell,y,\gamma)$ 的物理坐标导数为

$$
\begin{aligned}
\nabla x &= (1,-t,-B'/B),\quad \nabla\log V_b=(0,t,B'/B),\\
\nabla\mathcal A &= \frac{B e_x}{(B+e)^2}\nabla x+
 \frac{(0,B e_y,B\dot e-B'e)}{(B+e)^2},\qquad
\nabla\mathcal P=2(1-F)F_x\nabla x .
\end{aligned}
$$

把下游梯度分别乘以上述行向量再相加即可反传。$x\le0$ 时两通道的梯度均为零。边界消息的导数仍按同一公式计算。若 $\gamma$ 因单元而异，需保留它或相应的合同信息。数值上 $\gamma=0$ 与约 $.0942$ 在细网格上产生同一 $B$，但 $x=.32,y=0$ 的 Call 为 $.229960$ 和 $.232672$。这是数值现象，另一个增益在三种步长下从 $.09660$ 移到 $.09470$、$.09422$。第四节的解析反例不依赖此现象。

## 六、四条数值核验路径

[主程序](continuous.py)用对称化的三对角离散生成元谱分解计算债价的有限期转移与积分。令 $k=-\phi'/\phi$，用 $k'=k^2-\mu k/A-\rho/A$ 自远端 $k=\kappa_0$ 向后积分。对有界余项 $g_i$ 使用第三节的 Wronskian 积分，单独解析处理 $\delta Be^x$。主网格 $x\in[0,8]$、步长 $.005$。折现权重的右尾以极限指数率补偿。把上限移至 $9.6$ 后，$B$ 的差小于 $10^{-12}$。固定右端、把步长从 $.01$ 降至 $.005$ 后，$B$ 的差约 $6.65\times10^{-6}$。下面的数字为收敛诊断，只有第三节的区间结论是严格界。

| $\gamma$ | $B$ | $B'$ | $P_-$ | 固定点迭代次数 |
|---:|---:|---:|---:|---:|
| 0 | 1.036818 | .001285 | .963070 | 1 |
| .2 | 1.036533 | −.004087 | .962791 | 10 |
| .4 | 1.035207 | −.009108 | .961490 | 12 |
| .6 | 1.032924 | −.013618 | .959253 | 14 |

以下对照均取 $\gamma=.4$，前三项在[独立核验程序](independent.py)中，第四项在[通道表和反传程序](network.py)中。

1. **独立非均匀网格。** 以双曲正弦映射加密接触区域，债价从到期条件直接按剩余期限推进，两次半步后向 Euler 后接 Crank–Nicolson。股权解三对角方程，以四点单侧导数直接求根。它不使用谱分解、$\phi$ 或积分拼接条件。空间区间数从 160、320 到 640，时间步数从 50、100 到 200，$B$ 与主解的差从 $.0003395$ 降到 $.0000808$ 和 $.0000212$。最细一次 $P_-$ 差 $.0000121$，在 $x\in[0,1.6]$ 两路报价和两路股权的最大差小于 $.000030$。
2. **原二维偏微分方程。** 以 $(\ell,y)$ 直接差分，含相关扩散项 $2v\tanh y\,\partial_{\ell y}$。25 个点的股权、债价方程残差最大值为 $4.41\times10^{-6},2.00\times10^{-6}$ 以下。将相关项删去，股权残差约 $.11959$，缩小步长仍然存在。可见原物理坐标中的边界噪声不能当作与资产无关的外加扰动。
3. **泊松抽样与布朗桥。** 令 $\epsilon=.005$。给定上限 $u$，独立抽取强度 $\epsilon$ 的泊松点。对正路径，诸点处 $\tanh X$ 的乘积的条件均值为 $\exp[-\int_0^u \epsilon(1-\tanh X_s)ds]$，补上常数折现即可。利用相邻正端点间的布朗桥存活率 $1-\exp[-x_1x_2/(A\Delta t)]$ 积掉段内首达。债价用 $d_i-bB=D(p_i-bB)+K(c_i/m-QbB)$，票息时点均匀抽取。股权用 $E_i=B(e^x-1)+\mathcal R(g_i+B\rho)$，积分时点按速率 $.065$ 指数抽取。该方法检查候选报价代回路径定价后的自洽性，仅端点的报价和源项用主网格插值。$x=.32$、50 万样本下，$d_+,d_-,E_+,E_-$ 的估计与主解分别相差 $.251,.016,.670,.918$ 个估计标准误。股权端点有 20 个超出网格，将有界余项按末值延拓。票息端点无超界。
4. **偏导、查表与随机路径反传。** 35 个物理输入点作中心差分，增益每次扰动后完整重求均衡，全部通道与消息的偏导最大差低于 $9.44\times10^{-9}$。按 9 个增益、161 个裕量结点编译 $E_\pm$，沿裕量用精确零斜率接触的 Hermite 插值，再沿增益用三次样条。以相同定价网格检查 5 个未见增益、共 5,985 点，两路值和各偏导的最大差分别低于 $3.41\times10^{-8}$、$5.67\times10^{-6}$。若用较粗的 $.01$ 网格生成表再与细网格比较，最大差分别为 $1.17\times10^{-5}$、$7.70\times10^{-5}$。

**路径反传。** 神经状态使用 $X_{n+1}=X_n+\mu\Delta+\sigma\sqrt{\Delta}\,\xi_n$，$Y_{n+1}=Y_n+\sqrt{2v(X_n)\Delta}\,\zeta_n$。每步读出 $\mathcal A,\mathcal P,\log V_b$，损失为各路径各步输出平方和的一半再取平均。对 $Y$ 更新的跨状态导数是 $v'(X_n)\Delta\,\zeta_n/\sqrt{2v(X_n)\Delta}$。用 128 条固定随机路径、32 步、$\Delta=.025$ 对初始 $\ell,y$ 的共享偏移量和共享增益反传。细网格表与相同噪声下中心差分的最大误差 $1.41\times10^{-11}$ 以下。切断上述跨状态导数后误差约 $.000597$。这里的神经潜状态在触界后继续演化，用于验证离散递推的链式法则。金融停止问题则在第一次触界时终止。该实验没有对离散首达时刻本身求导，也没有证明任务性能或训练加速。

## 复现

本目录独立使用 Python 3.12、NumPy 2.3.5、SciPy 1.17.0 和 mpmath 1.3.0。运行[全部检查](verify.py)后可对照[原始 JSON](results.json)。脚本在导入数值库前将 CPU 线程数设为 1。

~~~bash
python3 -B verify.py > reproduced.json
~~~

批量调用支持有限输入、$\gamma\in[0,.6]$ 和 $x\le3.2$。更大的正裕量需要扩大表，阈下按接触条件精确延拓。

~~~python
import numpy as np
from continuous import Solver
from network import Table

op = Table(Solver(dx=.005), stride=4)
out = op(np.log([2.2, 2.2]), np.array([-1., 1.]), .4)
print(out['A'], out['P'], out['A_y'], out['log_boundary'])
~~~
