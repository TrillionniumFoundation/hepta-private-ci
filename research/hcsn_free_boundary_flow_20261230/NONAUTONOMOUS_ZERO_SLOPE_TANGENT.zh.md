# 零线性趋势下的连续首达与更新密度切向

2026-12-30。本文独立推导并静态核验连续b切向，不修改 `nonautonomous_linear_20261230` 的冻结源码或779项资格协议，不运行科学模块、有限差分、模型或新资格。已有离散图资格通过不作为本证明的前提。

## 1. 固定对象与首达结论

释放时刻为s，绝对到达时刻为t，u=t−s>0。从距离x>0出发，漂移为绝对时间函数

\[
\mu_b(v)=a+bv/T,\qquad T>0,
\]

扩散系数sigma>0，吸收边界为0。T是固定漂移时间尺度；对b求偏导时，不把T或到达时刻一起微分。本轮数值问题T=2、x∈[1/4,1]、sigma∈[1/2,1]、a∈[−1/4,1/4]满足下述局部条件。

记q=(s+t)/(2T)。b=0时，首次触零密度为

\[
f_x(u)=\frac{x}{\sigma\sqrt{2\pi u^3}}
\exp\!\left[-\frac{(x+au)^2}{2\sigma^2u}\right].
\]

独立核验得到

\[
\boxed{
\left.\partial_b f_b(s,t)\right|_0
=-\frac{q(x+au)}{\sigma^2}f_x(u)-R_x(u),
}\tag{1}
\]

\[
R_x(u)=\frac{x}{4T\sigma^2}
\exp\!\left[-\frac{ax}{\sigma^2}-\frac{a^2u}{2\sigma^2}\right]
\operatorname{erfc}\!\left(\frac{x}{\sigma\sqrt{2u}}\right).
\tag{2}
\]

候选式的系数、两个负号和绝对时刻q正确。式(1)首先给出连续首达密度的b切向；它本身不是reset流J/M的闭式。第5节再单独证明同距reset模型的第n事件扩展，得到J_b有限闭式和M_b/F1_b有限积分。没有将这些新参照追记为旧779项已经执行的对照。

## 2. 从精确二类方程微分

采用经边界密度恒等式消项后的连续方程

\[
f_b(s,t)=g_b(s,t)+\int_s^t\ell_b(v,t)f_b(s,v)\,dv,
\]

\[
g_b(s,t)=\left(\frac xu-\frac{bu}{2T}\right)
\frac{\varphi((x+u(a+bq))/(\sigma\sqrt u))}{\sigma\sqrt u},
\]

\[
\ell_b(v,t)=\frac{b\sqrt{t-v}}{2T\sigma}
\varphi\!\left[\left(a+\frac{b(t+v)}{2T}\right)
\frac{\sqrt{t-v}}\sigma\right].
\]

其中 \(\varphi(z)=e^{-z^2/2}/\sqrt{2\pi}\)。在b=0，核为0，故f=g=f_x；但核对b的导数不为0：

\[
\ell^{(1)}_0(v,t)=\frac{\sqrt{t-v}}{2T\sigma\sqrt{2\pi}}
\exp\!\left[-\frac{a^2(t-v)}{2\sigma^2}\right].
\]

令 \(p_0(s,t)=\varphi((x+au)/(\sigma\sqrt u))/(\sigma\sqrt u)=(u/x)f_x(u)\)。源项导数为

\[
g^{(1)}_0(s,t)=-\frac{u}{2T}p_0(s,t)
-\frac{q(x+au)}{\sigma^2}f_x(u).
\tag{3}
\]

因为 \(\ell_0=0\)，微分方程不再含未知切向的积分：

\[
\left.\partial_b f_b(s,t)\right|_0
=g^{(1)}_0(s,t)+\int_s^t\ell^{(1)}_0(v,t)f_x(v-s)\,dv.
\tag{4}
\]

直接把b=0的零核从图中删除，再对剩余源项求导，会遗漏式(4)的第二项。

## 3. 卷积积分及精确抵消

令w=v−s，\(\alpha=x^2/(2\sigma^2u)>0\)。式(4)的卷积为

\[
\frac{x}{4\pi T\sigma^2}
\exp\!\left[-\frac{ax}{\sigma^2}-\frac{a^2u}{2\sigma^2}\right]
I(\alpha),
\]

\[
I(\alpha)=\int_0^u (u-w)^{1/2}w^{-3/2}
\exp\!\left[-\frac{x^2}{2\sigma^2w}\right]dw.
\]

代换 \(z=\sqrt{u/w-1}\) 给出

\[
I(\alpha)=2e^{-\alpha}\int_0^\infty
\frac{z^2}{1+z^2}e^{-\alpha z^2}\,dz
=\frac{\sqrt\pi e^{-\alpha}}{\sqrt\alpha}
-\pi\operatorname{erfc}(\sqrt\alpha).
\tag{5}
\]

这里

\[
\int_0^\infty\frac{e^{-\alpha z^2}}{1+z^2}\,dz
=\frac\pi2e^\alpha\operatorname{erfc}(\sqrt\alpha)
\]

可由 \((1+z^2)^{-1}=\int_0^\infty e^{-(1+z^2)y}dy\) 与Tonelli交换得到，所有被积项非负且alpha>0时积分有限。

式(5)第一项的完整系数为

\[
\frac{x}{4\pi T\sigma^2}\frac{\sqrt\pi}{\sqrt\alpha}
\exp\!\left[-\alpha-\frac{ax}{\sigma^2}-\frac{a^2u}{2\sigma^2}\right]
=\frac{u}{2T}p_0(s,t).
\]

它精确抵消式(3)第一项；第二项为−R_x，得到式(1)。这是实数恒等式，不意味着任意浮点求值顺序都没有损失精度。

## 4. 可微交换与绝对时钟

在紧的有限时间三角域、x和sigma远离0、a/b有界邻域内，源项及b导数在u→0有Gaussian平坦衰减。指数可写为

\[
-\frac{x^2}{2\sigma^2u}-\frac{x(a+bq)}{\sigma^2}
-\frac{(a+bq)^2u}{2\sigma^2}.
\]

后两项的正增长有统一界，第一项由−c/u控制且c>0。因此所需有限阶u负幂乘指数均有可积支配，源与切向可在对角线零延拓。

核及其b导数在v→t为O(sqrt(t−v))。在b=0足够小邻域，C到C的核算子范数小于1，Neumann逆统一收敛；g和K对b在相应范数下可微，故式(4)合法。其具体卷积也可直接用支配收敛：w→0由w^(−3/2)exp(−c/w)控制，w→u由sqrt(u−w)控制。这里不声称x=0或sigma=0有同样性质。

首达式等价于

\[
\left.\partial_b f_b(s,s+u)\right|_0
=\frac{s}{T}\partial_a f_x(u)+h_x(u),
\qquad
\partial_a f_x(u)=-\frac{x+au}{\sigma^2}f_x(u),
\]

\[
h_x(u)=-\frac{u(x+au)}{2T\sigma^2}f_x(u)-R_x(u).
\tag{6}
\]

把q误写成u/(2T)会漏掉释放时刻s/T。确定不应期后的释放必须保留该绝对时钟。

密度的b切向没有被本证明声明为处处负。a<0时可以重新分配不同到达时刻的密度；首达概率/计数的单调性与逐时密度符号不是同一命题。

## 5. 同距reset与确定不应期的第n事件密度

本节附加且明确使用以下模型：初始在绝对时刻0释放，首次事件前没有不应期；每次事件后保持确定时长r>0，再从同一距离x、同一sigma重新释放。漂移仍是同一个绝对日历函数a+bt/T；没有未reset的跨事件记忆、其他cell反馈或随机不应期。

令第k次active excursion长度为tau_k>0，释放时刻为

\[
s_k=\sum_{l<k}\tau_l+(k-1)r.
\]

第n事件时刻为 \(t=\sum_{k=1}^n\tau_k+c\)，其中 \(c=(n-1)r\)，并记u=t−c。b=0时联合持续时间密度是 \(\prod_k f_x(\tau_k)\)。给定总和u的条件分布可交换，即使a>0时首达分布是缺陷分布，这个有限u的正密度条件化仍然合法。常漂移卷积恒等式给出 \(f_x^{*n}(u)=f_{nx}(u)\)。

对固定tau向量求b导数，式(1)的第一项产生

\[
-\frac1{2T\sigma^2}
\sum_{k=1}^n(2s_k+\tau_k)(x+a\tau_k)
\prod_l f_x(\tau_l).
\]

这里s_k是积分变量的函数，不是需要另作b导数的自由变量。条件于总和u：

\[
\mathbb E\sum_k[2\sum_{l<k}\tau_l+\tau_k]x=nxu,
\qquad
2rx\sum_k(k-1)=nxc,
\]

\[
\sum_k[2\sum_{l<k}\tau_l\tau_k+\tau_k^2]=u^2,
\qquad
\mathbb E\,2ar\sum_k(k-1)\tau_k=acu.
\]

故整个条件均值恰为

\[
(nx+au)(u+c)=(nx+au)t.
\tag{7}
\]

剩余项为 \(-n(R_x*f_x^{*(n-1)})(u)\)。设p>0、d=a²/(2sigma²)，常漂移Laplace变换为

\[
\widehat f_x(p)=\exp\!\left[-\frac{x}{\sigma^2}
\left(a+\sqrt{a^2+2\sigma^2p}\right)\right].
\]

由 \(\mathcal L[\operatorname{erfc}(x/(\sigma\sqrt{2u}))](p+d)
=e^{-x\sqrt{2(p+d)}/\sigma}/(p+d)\)，得到

\[
\widehat R_x(p)=\frac{x}{4T\sigma^2}
\frac{\widehat f_x(p)}{p+d}.
\]

因此 \(n\widehat R_x\widehat f_x^{n-1}=\widehat R_{nx}\)。所有函数在有限时域连续、为指数阶，p>0的卷积和Laplace唯一性适用。这里只变换已经导出的固定n卷积；不依赖把无限时域非自治模型的Laplace变换与b微分交换。

结合式(7)，第n事件连续密度j_(n,b)满足

\[
\boxed{
\left.\partial_b j_{n,b}(t)\right|_0
=-\frac{t(nx+au)}{2T\sigma^2}f_{nx}(u)-R_{nx}(u),
\quad u=t-(n-1)r>0.
}\tag{8}
\]

同式还可写成 \(h_{nx}(u)+c\,\partial_a f_{nx}(u)/(2T)\)，与线性renewal方程的有限卷积展开一致。首项系数是绝对到达时刻t，不是仅active时间u；r通过u和这个日历时钟进入。

u<=0时整项定义为0。因为nx>0，f和R在u→0均以Gaussian尾平坦趋零，该零延拓不产生打开新事件项时的边界质量或b导数项。

## 6. J_b有限闭式，M_b/F1_b有限积分

对有限观察t>0，最多 \(\lceil t/r\rceil\) 次事件有非零密度。边界上下一项u=0按零延拓处理，故

\[
\left.\partial_b J_b(t)\right|_0
=\sum_{n=1}^{\lceil t/r\rceil}
\left.\partial_b j_{n,b}(t)\right|_0
\tag{9}
\]

是有限闭式和。在本轮t=T=2、r=1/4，共8个active项，第9项边界为0。

令y=nx、c=(n−1)r、u=t−c>0。第n项累计概率的b切向为

\[
D_n(t)=\int_0^u
\left[-\frac{(v+c)(y+av)}{2T\sigma^2}f_y(v)-R_y(v)\right]dv.
\tag{10}
\]

注意积分中是变化的到达日历v+c，不能把式(8)在终点的t误当成积分全程的常数。初始首达累计概率满足 \(\partial_b F_1(t)|_0=D_1(t)\)，期望事件数满足

\[
\left.\partial_b M_b(t)\right|_0
=\sum_{n=1}^{\lceil t/r\rceil}D_n(t).
\tag{11}
\]

有限项、有限时域以及前述Gaussian支配使参数微分与积分/求和可交换。式(10)为有限连续积分表示，本文不将其说成已经实现或数值验证的初等函数闭式。所有积分端点都按正距离的平坦零延拓理解。

式(1)、(8)提供新连续b切向真值，式(10)需要另记数值求积误差。独立oracle实现和资格应另行冻结；旧779项只验证其既有离散对照范围。本文没有提供严格浮点区间证书，没有改变现有BP/解析离散结果，也不产生训练、性能或泛化优势结论。
