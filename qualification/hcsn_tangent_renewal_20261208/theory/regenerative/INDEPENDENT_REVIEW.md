# 再生边界反馈模型：独立数学审阅

## 审阅结论与范围

本审阅独立读取 stationary 与 transient 的推导和实现，重新推导关键方程，并以另一套计算表达式复核区间证书。没有启动训练，没有修改作者的动力学代码或科学结果。

**在文中明确的局部模型与归一化质量空间内，stationary 双稳态条件、移动边界线性化、延迟响应、零频处理和慢反馈谱排除相互一致。** 本次发现的一个极端参数数值错误已经由作者修复并保留修订记录：零漂移提前返回曾绕过有限值检查。没有发现足以推翻所述 stationary 条件或瞬态传递函数的方程错误。

两个需要同时保留的结果是：

1. 零漂移、非零扩散、反射上端、固定绝对 reset 和确定不应期下，恒等 rate-to-boundary 反馈确实可产生三个精确稳态。
2. 外部两个稳态在标量 stationary-response 控制器中稳定，不意味着真实 population 的瞬态反馈稳定。对于文中原参数和控制器时间常数 1，本审阅给出了两个外分支各自右半平面根的小圆 Rouché 证书；对于时间常数 50，独立复核了两外分支的全频小增益证书。

这些结论属于一个明确增加的神经再生模型。它们不是原金融自由边界的最优性定理，也不是完整网络、非线性全局稳定、训练收敛或 Transformer 性能优势的证明。

审阅使用的固定数值结果为 TRANSIENT_RESULTS.json，SHA256：

    eb9552ca41be3a2e878509903bdcdadc2e9d0d1ba22db1a2e893143026915d20

核对的核心实现身份：

| 文件 | SHA256 |
|---|---|
| stationary_boundary_feedback.py（算术修订后） | 6793dd5f9b7572b833342491808f01f6737908f2fb36db39cbc60586588102fd |
| transient_response.py | 10ecc0e95e0f8dcb6811b9f4cdc25d62b9518d49822daf3204ce90625ce26b55 |
| verify_transient.py | 8c05abf520cce8faac107e993fe84f4a10466a225504cbc0c1a7d20e064f3d16 |

## 1. Stationary 模型核验

### 1.1 均值首达时间

设活动区间为 $(b,L)$，$b<a<L$，上端反射、下端吸收。对 $D>0$、常数漂移 $\mu$，backward 方程为

\[
DT_{yy}+\mu T_y=-1,\qquad T(b)=0,\qquad T_y(L)=0.
\]

文中非零漂移解

\[
T(a;b)=\frac D{\mu^2}
 \left[e^{\mu(L-b)/D}-e^{\mu(L-a)/D}\right]
-\frac{a-b}{\mu}
\]

直接满足 PDE 与两个边界条件。对 $\mu\to0$ 展开，前两个一阶项抵消，得到

\[
T(a;b)=\frac{(L-b)^2-(L-a)^2}{2D}.
\]

边界导数

\[
T_b=\frac{1-e^{\mu(L-b)/D}}{\mu}<0,\qquad
T_{bb}=\frac1D e^{\mu(L-b)/D}>0
\]

与零漂移极限一致。固定边界下，一个周期长度为 $C=d+\tau_b$，故归一化再生事件率 $J=\Phi(b)=1/\mathbb EC=1/(d+T)$ 正确。这里的 $\Phi$ 是重复事件率，不是一次违约概率。

### 1.2 无需 sigmoid 的条件是有明确量词的

对零漂移，令 $A=L-a>0$、$z=L-b>A$、$q=2Dd-A^2$。独立求导得到

\[
\Phi=\frac{2D}{z^2+q},\qquad
\Phi'=\frac{4Dz}{(z^2+q)^2},\qquad
\Phi''=\frac{4D(3z^2-q)}{(z^2+q)^3}.
\]

若 $Dd\le2A^2$，则 $q\le3A^2$，整个开域内 $\Phi''>0$。对于非负 gain，未除以时间常数的控制器残差
$F(b)=b_0+w\Phi(b)-b$
严格凸（$w=0$ 为线性特例），至多有两个根，至多一个稳定根，因此不能在此模型中产生两个稳定分支。

若 $Dd>2A^2$，则 $\Phi'$ 有唯一内部峰值，位置、临界 gain 与 cusp baseline 为

\[
z_c=\sqrt{q/3},\qquad
w_c=\frac{4q^{3/2}}{3\sqrt3D},\qquad
b_{0,c}=L-\sqrt{3q}.
\]

fold 参数曲线

\[
w(z)=\frac{(z^2+q)^2}{4Dz},\qquad
b_0(z)=L-\frac32z-\frac q{2z}
\]

也核对无误。取 $w_c<w<w(A)$，两个 admissible fold 均位于 $b<a$。再选择文中给出的 baseline 开区间，可得到三根和稳定—不稳定—稳定的标量排列。

因此必要充分性准确表述为：**在零漂移模型中，存在某个 admissible gain/baseline 产生标量双稳态，当且仅当 $Dd>2(L-a)^2$。** 它不是说满足该不等式后任意 gain/baseline 都双稳，也不是非零漂移的统一分类。

### 1.3 有理三根例

对

\[
D=L=1,\quad a=9/10,\quad d=351/200,\quad
b_0=-5/2,\quad w=45/8
\]

有 $q=7/2$，且

\[
F(b)=\frac{(z-\tfrac12)(z-1)(z-2)}{z^2+\tfrac72},
\qquad z=1-b.
\]

三个根及时间常数为 1 时的标量导数为：

| $b$ | $T$ | $\Phi$ | $F'(b)$ |
|---|---:|---:|---:|
| $-1$ | $399/200$ | $4/15$ | $-1/5$ |
| $0$ | $99/200$ | $4/9$ | $1/9$ |
| $1/2$ | $3/25$ | $8/15$ | $-1/5$ |

不变区间两端的标量漂移 $2/5$ 与 $-36/295$ 核对正确。弱 gain 隐梯度和收缩结论的分母 $1-w\Phi'$ 正确；它在 fold 趋零，因此解析表达式不能消除病态梯度。

fold 报告中的 $\partial F/\partial b_0=1$、$F_{bb}=w\Phi''$ 指的是未除以控制器时间常数的残差。真实 ODE 右侧导数还需除以 $\tau_b$；作者已明确这一记号。

### 1.4 完整 population 的 stationary law

活动密度

\[
p_b(y)=\frac{\Phi(b)}D\min(y-b,a-b)
\]

和年龄密度 $q_b(\xi)=\Phi(b)$ 满足 reset 导数跳跃与质量
$\Phi(b)[T(a;b)+d]=1$。因此三个根确实对应完整模型的三个 stationary solutions。

但 $\Phi\le1/d$ 是 stationary 率上界。它不限制瞬态 $J(t)$ 的峰值。因而标量控制器的不变区间和 $b_0+w/d<a$ 不能直接证明真实移动边界永远保持 $b(t)<a$。TRANSIENT_THEORY.md 已正确限制为正 reset gap 附近的小扰动与特征谱问题。

## 2. 瞬态形状导数、延迟与零频核验

### 2.1 没有遗漏移动边界一阶项

在零漂移 stationary density 附近，写

\[
b=b_*+\beta e^{st},\qquad p=p_*+u e^{st},\qquad J=J_*+j e^{st}.
\]

对 $p(t,b(t))=0$ 求形状导数，必须有

\[
u(b_*)=-\beta p_*'(b_*)=-J_*\beta/D.
\]

通量的一般形状导数为

\[
j=D[u'(b_*)+\beta p_*''(b_*)].
\]

本例在吸收边界附近 $p_*''=0$，所以 $j=Du'(b_*)$。这里的消项依赖零漂移，不能原样推广到非零漂移。若加入漂移，稳态边界附近通常有 $D p_*''=\mu p_*'$，需要保留对应项。

Leibniz 质量导数中的 $-\dot b\,p(t,b(t))$ 恰为零，并非遗漏边界运动。reset 的位置 $a$ 是固定绝对位置，所以 reinjection 只产生 $j e^{-sd}\delta_a$；没有 reset 位置变动造成的 $\delta_a'$。

确定年龄输运在 modal ansatz 下给出 $q_1(\xi)=j e^{-s\xi}$，到期释放为 $j e^{-sd}$。文中使用 $J(t-d)$ 时同时要求相容历史，语义正确。

### 2.2 传递函数

对 $k=\sqrt{s/D}$、$Z=L-b_*$、$A=L-a$，首达变换与 killed Green function 满足

\[
h_s(y)=\frac{\cosh(k(L-y))}{\cosh(kZ)},\qquad
D\partial_yG_s(a,b_*)=h_s(a).
\]

由边界源与 reinjection 源分解

\[
u=-\frac{J_*\beta}{D}h_s+j e^{-sd}G_s
\]

得到

\[
\chi(s)=\frac j\beta
=\frac{J_* k\tanh(kZ)}
 {1-e^{-sd}\cosh(kA)/\cosh(kZ)}.
\]

分子中的形状响应不可省略。独立核对 transient_response.py 中的 $\chi'$ 与 BVP：左右区间的坐标缩放、reset 的导数跳跃符号以及吸收端通量约束都一致。

### 2.3 可去奇点和质量方向

令

\[
Q(s)=\int_{b_*}^{L}h_s(y)\,dy=\frac{\tanh(kZ)}k,\qquad
B(s)=\mathbb E\int_0^C e^{-st}\,dt.
\]

则 $\chi=J_*Q/(DB)$，且

\[
Q(0)=Z,\quad B(0)=1/J_*,\quad
\chi(0)=J_*^2 Z/D=\Phi'(b_*).
\]

对真实归一化质量扰动，闭环特征式为
$1+\tau_b s-w\chi(s)=0$。
原始整函数行列式

\[
F(s)=(1+\tau_b s)
 [\cosh(kZ)-e^{-sd}\cosh(kA)]
-wJ_* k\sinh(kZ)
\]

恒有质量方向产生的 $s=0$ 因子。应除以该因子；除后零频值为 $(1-w\Phi')/J_*$。在 fold 上这一值仍为零，真实临界根没有被错误移除。

正扩散首达时间有连续非格点分布，故 $K(s)=\mathbb Ee^{-sC}$ 在闭右半平面、$s\ne0$ 满足 $|K(s)|<1$。因此没有被传函分母隐藏的非零右半平面 renewal 极点。$\cosh(kZ)$ 的零点均对应负实 $s$，在本次审查域内也不会产生额外问题。

右半平面不可观测模态也可在本模型内排查：若 $w>0$ 且 $\beta=0$，控制器给出 $j=0$，随后吸收边界的 $u(b)=u'(b)=0$ 迫使齐次二阶解为零，年龄模态亦为零。若 $w=0$，右半平面内先有 $\beta=0$，再由 $1-K(s)\ne0$ 得到 $j=0$。这支持本模型的右半平面谱覆盖；不应扩大为任意耦合网络的模态完备性结论。

## 3. 独立右半平面根证书：时间常数 1

作者给出的时间常数 $1/100$ 正实根反例由连续性和初等指数不等式证明，逻辑正确。本审阅另核验了时间常数 **1**，使结论直接覆盖有理例原来的标量稳定性标签。

先用独立的复数公式寻找候选，再对原始整函数 $F$ 使用 60 位向外区间算术。以 $r=10^{-6}$ 的闭圆盘为域，区间计算给出：

| 分支 | 圆心 $s_0$ | $|F(s_0)|$ 的保守上界 | $|F'(s_0)|$ 的保守下界 | 圆盘上 $|F''|$ 的保守上界 |
|---|---|---:|---:|---:|
| $b_*=-1$ | $0.08147941295522568+1.7095567852074014i$ | $2\times10^{-15}$ | $3.5$ | $8$ |
| $b_*=1/2$ | $2.730641209405105+2.555753938158118i$ | $4\times10^{-16}$ | $0.45$ | $0.25$ |

两个圆盘都严格位于右半平面。由 Taylor 积分余项，在圆周上

\[
|F(s)-F'(s_0)(s-s_0)|
\le |F(s_0)|+\tfrac12 M r^2.
\]

低分支上，右侧不超过 $4.002\times10^{-12}$，而线性项模至少为 $3.5\times10^{-6}$；高分支上相应为 $1.254\times10^{-13}<4.5\times10^{-7}$。Rouché 定理保证每个圆盘内恰有一个 $F$ 的零点。该处既不是 $s=0$，也没有被乘掉的分母零点，因此是归一化线性模型的真实右半平面特征根。

系数为实数，故共轭根同样存在。**两个外 stationary 分支在时间常数 1 时均谱不稳定。** 这里证明的是每个分支至少有一对这样的根，没有宣称已经隔离该分支的全部不稳定根。

完整复现代码见附录 A。区间库自身属于计算可信基底；这不是 proof assistant 的形式化证明。

## 4. 时间常数 50：全频区间证书的独立复核

审查了 verify_transient.py 的低频、区间中频与高频三段实现，并独立以 **80 位区间算术**重算已保存的全部区间，没有调用原 certificate 函数。

独立实现使用
$\cosh(x+ix)=\cosh(x)\cos(x)+i\sinh(x)\sin(x)$，
而非复用作者的 complex-exp 表达式。模型参数和区间端点均由 Fraction 精确构造。

核验结果：

| 分支 | 低频半盘 | 中频覆盖 | 区间数 | 低频上界（显示近似） | 中频最大上界（显示近似） | 高频上界（显示近似） |
|---|---|---|---:|---:|---:|---:|
| $b_*=-1$ | $|s|\le1/25$ | $[1/25,1]$ | 4 | 0.878370049690 | 0.515514033727 | 0.070070667482 |
| $b_*=1/2$ | $|s|\le1/10$ | $[1/10,8]$ | 73 | 0.883028847817 | 0.937241718377 | 0.211002043394 |

77 个区间的端点以有理数检查，无重叠替代缺口、无提前终止。每个中频段内 $|B|$ 的下界严格为正，每个整段 loop 上界都小于 $19/20$。所存 binary64 上下界的方向也逐项核对；它们用于便捷显示，区间判断本身没有先压缩为 float。

便于跨语言读取，可直接使用如下更保守的有理全频上界：

\[
b_*=-1:\quad \sup|L(s)|<878371/10^6<1,
\]
\[
b_*=1/2:\quad \sup|L(s)|<937242/10^6<1,
\qquad L(s)=\frac{w\chi(s)}{1+\tau_b s}.
\]

推导中的必要条件均已检查：

- $|Q(s)|\le Z$ 来自首达变换的概率表示；
- $|B(s)-\mathbb EC|\le |s|\mathbb EC^2/2$ 与中点 Lipschitz 界来自同一 cycle；
- 中频使用中点模的区间下界减去整段 Lipschitz 损失，没有把中点值当作整段最小值；
- 高频使用 $\operatorname{Re}\sqrt{s/D}\ge\sqrt{|s|/(2D)}$，并且双曲函数界随半径单调改善；
- $L$ 在闭右半平面解析，零频已延拓，高频一致趋零，因此虚轴界可通过大半圆和最大模原理延拓到整个右半平面。

结论是：**两外分支在时间常数 50 时，归一化线性模型没有闭右半平面特征根。** 这比离散 Nyquist 采样更强。没有据此证明任意初值的非线性稳定或全局正 gap。

中分支满足 $w\chi(0)=10/9>1$。对任意 $\tau_b>0$，实轴上特征式在零处为负，趋向正无穷时为正，故必有正实特征根。该结论不依赖中分支有限频率采样。

## 5. 证明与数值诊断的分界

| 项目 | 本审阅认定 |
|---|---|
| 均值首达公式、零漂移双稳态必要充分条件、有理三根 | 解析结论，适用域如上 |
| 时间常数 $1/100$ 两外根的正实特征根 | 解析反例 |
| 时间常数 1 的两个外分支各一对不稳定根 | 独立区间/Rouché 计算辅助证书 |
| 时间常数 50 两外分支的右半平面排除 | 解析界加区间覆盖的充分证书 |
| 任意足够慢控制器的谱排除 | 文中的存在性证明成立，但未给统一最小时间常数 |
| 有限 contour 的整数绕数 | 数值诊断；没有自动变成完整根隔离证明 |
| 有限起点的其他复根搜索 | 数值根证据；未证明枚举完全 |
| Hopf 频率、横截斜率与局部延拓 | 谱穿越候选的数值核验；未证明稳定周期轨道 |
| 全局 moving-boundary well-posedness、非线性稳定、网络训练优势 | 仍未获得结论 |

特别是，解析高频排除只关闭高频尾部，不能单独给未经区间控制的有限 contour 采样补上严格性。当前时间常数 50 的结论来自单独的小增益证书，不依赖把数值 winding 0 当作定理。

## 6. 已发现并闭合的算术问题

原 stationary 实现对零漂移均值和导数提前返回，绕过了函数后部的有限值检查。例如合法的有限输入 $D=10^{-320}$、$b=-1$ 会让均值静默返回 infinity，而文档承诺拒绝算术域外值。

作者已将零漂移分支统一接入有限值检查，相关源码现为上表中的修订 hash。主例参数和解析定理不受此问题影响；原 RESULTS.json 保留，STATIONARY_GUARD_RECHECK.json 与 STATIONARY_ARITHMETIC_GUARD.json 记录了修订后完整数学复验。修订没有被伪装成原冻结字节未变。

## 7. 对研究目标的实际含义

本次已经把“线性风险率反馈是否必须另加 sigmoid 才能产生多稳态”缩小为一个可证明的模型问题，并给出无需 sigmoid 的构造。同时也给出反面证据：仅检查 stationary 的 $1-w\Phi'$ 不能保证真实瞬态反馈可用于稳定训练。

后续仍需分别解决：

- 真实 population 的全局 gap 保持和生成算子适定性；
- 从特征谱条件到所需函数空间中的线性/非线性稳定性；
- 非线性振荡、中心流形和第一 Lyapunov 系数；
- 多单元耦合后的传函、延迟分布和谱条件；
- 计算离散化、移动边界/事件导数与深网络训练的对应关系；
- 在同质量、同保持要求下的实际训练时间与能耗比较。

金融类比在这里提供了生成元、首达和边界分析工具；额外反射端、reset、不应期与 rate-to-boundary 控制器仍是需要独立验证的神经建模选择。

## 附录 A：独立 Rouché 证书复现代码

下面代码不导入作者的 transient 实现，不运行训练，也不写结果文件。参数、圆心与半径以有理数或精确十进制字符串进入区间库。复平方根通过实部/虚部显式构造，避免当前 mpmath.iv 不支持通用 complex sqrt 的接口问题。

    from mpmath import iv
    iv.dps = 60
    D = iv.mpf(1)
    delay = iv.mpf(351) / 200
    gain = iv.mpf(45) / 8
    tau = iv.mpf(1)
    A = iv.mpf(1) / 10
    radius = iv.mpf("0.000001")
    delta = iv.mpf(["-0.000001", "0.000001"])

    def derivatives(s, Z, J):
        modulus = iv.sqrt(s.real * s.real + s.imag * s.imag)
        k = iv.mpc(
            iv.sqrt((modulus + s.real) / (2 * D)),
            iv.sqrt((modulus - s.real) / (2 * D)),
        )
        kp = 1 / (2 * D * k)
        kpp = -1 / (4 * D * D * k * k * k)

        def block(length):
            positive = iv.exp(k * length)
            negative = iv.exp(-k * length)
            c = (positive + negative) / 2
            sh = (positive - negative) / 2
            cp = length * kp * sh
            cpp = length * kpp * sh + length * length * kp * kp * c
            return c, sh, cp, cpp

        cz, sz, czp, czpp = block(Z)
        ca, _, cap, capp = block(A)
        exponential = iv.exp(-s * delay)
        u = exponential * ca
        up = exponential * (cap - delay * ca)
        upp = exponential * (capp - 2 * delay * cap + delay * delay * ca)
        v = k * sz
        vp = kp * (sz + k * Z * cz)
        vpp = (
            kpp * (sz + k * Z * cz)
            + kp * kp * (2 * Z * cz + k * Z * Z * sz)
        )
        f = (1 + tau * s) * (cz - u) - gain * J * v
        fp = tau * (cz - u) + (1 + tau * s) * (czp - up) - gain * J * vp
        fpp = 2 * tau * (czp - up) + (1 + tau * s) * (czpp - upp) - gain * J * vpp
        return f, fp, fpp

    cases = [
        ("low", "2", (4, 15), "0.08147941295522568", "1.7095567852074014"),
        ("high", "0.5", (8, 15), "2.730641209405105", "2.555753938158118"),
    ]
    for label, z, j, real, imag in cases:
        Z = iv.mpf(z)
        J = iv.mpf(j[0]) / j[1]
        x, y = iv.mpf(real), iv.mpf(imag)
        center = iv.mpc(x, y)
        box = iv.mpc(x + delta, y + delta)
        f, fp, _ = derivatives(center, Z, J)
        _, _, fpp = derivatives(box, Z, J)
        left = abs(f) + abs(fpp) * radius * radius / 2
        right = abs(fp) * radius
        assert left.b < right.a
        assert x.a > radius.b
        print(label, "Rouche PASS", left.b, right.a)

## 附录 B：独立全频证书核验代码

在本目录运行下列代码。它读取作者已经保存的有理 partition，但不调用原 certificate 函数；重新计算所有中点值和 Lipschitz 损失，并检查全覆盖。JSON 浮点显示字段按其 binary64 值读取，真正模型常数与频率端点始终使用 Fraction。

    from pathlib import Path
    from fractions import Fraction as F
    from mpmath import iv
    import json
    iv.dps = 80
    report = json.loads(Path("TRANSIENT_RESULTS.json").read_text())

    def exact(x):
        x = F(x)
        return iv.mpf(x.numerator) / iv.mpf(x.denominator)

    def ch(x):
        return (iv.exp(x) + iv.exp(-x)) / 2

    def sh(x):
        return (iv.exp(x) - iv.exp(-x)) / 2

    def complex_cosh_diagonal(x):
        return iv.mpc(ch(x) * iv.cos(x), sh(x) * iv.sin(x))

    for certificate in report["slow_feedback"]:
        b = F(certificate["boundary"])
        D, L, a = F(1), F(1), F(9, 10)
        delay, gain, tau = F(351, 200), F(45, 8), F(50)
        Z, A = L - b, L - a
        mean = delay + (Z * Z - A * A) / (2 * D)
        J = 1 / mean
        second = (
            delay * delay + delay * (Z * Z - A * A) / D
            + (5 * Z**4 - 6 * Z * Z * A * A + A**4) / (12 * D * D)
        )
        assert F(certificate["cycle_mean_exact"]) == mean
        assert F(certificate["cycle_second_moment_exact"]) == second
        assert F(certificate["rate_exact"]) == J
        lo = F(certificate["low_frequency_halfdisk_radius"])
        R = F(certificate["high_frequency_radius"])
        g = gain * J * J * Z / D
        low = exact(g) / (1 - exact(lo * second / (2 * mean)))
        x = iv.sqrt(exact(R / (2 * D)))
        h = ch(x * exact(A)) / sh(x * exact(Z))
        high = (
            exact(gain * J) / (exact(tau) * iv.sqrt(exact(D * R)))
            * ch(x * exact(Z)) / sh(x * exact(Z)) / (1 - h)
        )
        safe = F(878371, 1000000) if b == -1 else F(937242, 1000000)
        assert low.b < exact(safe).a and high.b < exact(safe).a
        cursor = lo
        for item in certificate["intervals"]:
            left, right = F(item["left"]), F(item["right"])
            midpoint, half = (left + right) / 2, (right - left) / 2
            assert left == cursor and left < right
            assert F(item["midpoint"]) == midpoint
            omega = exact(midpoint)
            u = iv.sqrt(exact(midpoint / (2 * D)))
            H = (
                complex_cosh_diagonal(u * exact(A))
                / complex_cosh_diagonal(u * exact(Z))
            )
            phase = iv.mpc(
                iv.cos(omega * exact(delay)), -iv.sin(omega * exact(delay))
            )
            B = (1 - phase * H) / iv.mpc(0, omega)
            lower = abs(B).a - exact(half * second / 2)
            assert lower.a > 0
            bound = (
                exact(gain * J * Z / D)
                / (lower * iv.sqrt(1 + exact(tau * left) ** 2))
            )
            assert bound.b < exact(safe).a
            assert bound.b < exact(F(19, 20)).a
            assert bound.b <= exact(item["loop_upper"]).a
            assert exact(item["B_whole_interval_lower"]).b <= lower.a
            cursor = right
        assert cursor == R
        print("INDEPENDENT SMALL-GAIN PASS", str(b), str(safe))

