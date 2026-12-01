# 固定原价格驱动的圆周相位模型：阈值、连续恢复与梯度

本目录给出一个明确增加圆周相位状态的神经模型。它用 He–Xiong 固定合约的权益与债务损失作为连续反馈，在不执行离散 reset 的情况下产生静息与重复脉冲，并允许对有限时间的连续输出直接求导。**这属于经典 theta / quadratic integrate-and-fire（QIF）家族的价格反馈变体。圆周拓扑和恢复机制是新增假设；不是原金融吸收模型自身已经具有重复发放，也不是首次提出 SNIC 或光滑相位神经元。**

当前可见仓库中已有 `native-excitability`、`phase_onset` 的吸收/reset 阈值分析，以及 `byte_lm` 的带 reset 相位读出。可见源码检索没有发现本目录的无 reset 圆周向量场；这一仓库差异不等于科学新颖性证明，也不声称解码审计了所有历史压缩载荷。

## 1. 原证券价格和单调性的适用条件

令 \(x=\log(V/B)\ge0\)，\(B\) 是原合约的内生违约边界。复用
[`native_graph.py`](../../hcsn_stopped_voltage_20261201/deep-native-direct/native_graph.py)
及其 Table I 固定参数：

\[
A(x)=E(Be^x)/B,\qquad
L(x)=\frac{d_{\rm no\ default}-d(x)}{P}.
\]

\(A\) 是归一化权益续存价值；\(L\) 是原债券的损失分量，**不能把它当作另一个独立最优停时 put，并强行要求 \(L'(0+)=0\)**。原文的证券定价、equity value matching 和 smooth pasting 见 He–Xiong (2012) 的式 (8)–(12) 及附录。本文保持这些价格函数不变，后面引入的相位运动不是该论文的资产随机微分方程。[1]

原代码写成

\[
a=\frac{c}{q},\quad q=r+\text{liquidity premium},\quad
c_m=(P-a)e^{-qm},\quad d_b=\alpha_{\rm recovery}B/m,
\]

其中 \(c=\text{annual coupon}/m\)、\(P=\text{aggregate face}/m\)。以 \(\tau_x\) 表示起始 log-margin 为 \(x\) 的首次触壁时间，则

\[
L(x)=\frac{1}{P}\mathbb E\left[
\{c_m+(a-d_b)e^{-q\tau_x}\}\mathbf1_{\{\tau_x\le m\}}\right].
\]

假设 \(a\ge d_b\)、\(P\ge d_b\)。函数
\(g(t)=c_m+(a-d_b)e^{-qt}\) 在 \([0,m]\) 非增，且
\(g(m)=(P-d_b)e^{-qm}\ge0\)；把它在 \(m\) 后延为零后仍非增。
同一 Brownian 路径下，初值更大的过程触壁时间逐点不早于初值较小的过程，因此 \(L\) 非增。默认合约的 \(a=71\)、\(d_b=40.4649092344\)、\(P=61.68\) 满足条件。

权益的单调性也可从同一固定边界的定价方程推导。设

\[
\mathcal G=\tfrac12\sigma^2\partial_{xx}+\mu\partial_x,
\quad\mu=r-\delta-\tfrac12\sigma^2,\qquad
s(x)=\delta Be^x+d(x)-\text{overhead}.
\]

权益满足 \((\mathcal G-r)E+s=0\)、\(E(0)=E'(0)=0\)。由
\(d'=-PL'\ge0\) 得 \(s'>0\)。对方程求导，\(w=E'\) 满足

\[
(\mathcal G-r)w+s'=0,\qquad w(0)=0.
\]

在原来的无爆炸根增长条件下，killed resolvent 表示给出

\[
w(x)=\mathbb E_x\int_0^{\tau_0}e^{-rt}s'(X_t)\,dt>0\quad(x>0).
\]

其中资产项的贴现积分因 \(\delta>0\) 收敛。因此本合约有
\(A'(x)>0\)（\(x>0\)）、\(A'(0)=0\)、\(L'(x)\le0\)。这里是固定现金流条件下的证明；不是对任意金融合约或任意可训练价格参数的无条件断言。

## 2. 新增的圆周状态与精确定义

内部状态是 \(\phi\in\mathbb R/(2\pi\mathbb Z)\)。定义

\[
x(\phi)=\frac R2(1+\cos\phi)=R\cos^2(\phi/2),\qquad R>0,
\]

\[
\boxed{\dot\phi=(1-\cos\phi)+(1+\cos\phi)
\{I+\beta L(x(\phi))-\alpha A(x(\phi))\}.}
\tag{1}
\]

本次固定 \(R=0.8\)、\(\alpha=0.2\)、\(\beta=0.4\)，且 \(L\) 使用原始归一化债务损失，内在驱动中没有再除以 \(L(0)\)。输入、时间及 \(\alpha,\beta\) 均为新增神经模型的无量纲量；这不是直接把金融模型的年份解释为神经元生物时间。

输出可以是 \(x\)、\(A(x),L(x)\)，或连续风险读出
\(r=1-x/R=\sin^2(\phi/2)\)。所谓一次 spike，仅在评估时记录 lifted phase 穿过 \(\pi+2k\pi\)。计算中保持 lifted phase 连续，不按 spike 分支重置状态；训练不使用整数计数。

在 \(\phi=\pi\) 有 \(x=0\)、\(\dot\phi=2\)，所以相位穿越横截面是横截的。另一方面，\(\dot x=-(R/2)\sin\phi\,\dot\phi=0\) 在该处成立：**margin 是接触零后恢复，而不是穿入负 margin；不能把 \(x=0\) 当作横截事件来套用隐函数事件梯度。**

\(-\alpha A\) 与 \(+\beta L\) 分别降低和提高相位速度。由于 \(\dot x\) 的符号还取决于半周，不能把前者在整个周期都解释为同方向的膜电位恢复力。生物意义需要额外建模和数据验证。

## 3. 固定输入下的全部平衡点与精确阈值

对 \(x>0\) 定义

\[
F(x)=\alpha A(x)-\beta L(x)+1-R/x.
\]

当 \(\alpha,\beta\ge0\) 时，

\[
F'(x)=\alpha A'(x)-\beta L'(x)+R/x^2>0,
\qquad \lim_{x\downarrow0}F(x)=-\infty.
\]

向量场可写成

\[
\dot\phi=\frac{2x}{R}\{I-F(x)\},\qquad x>0,
\]

并在 \(x=0\) 以值 \(2\) 连续延拓。因此精确临界输入是

\[
I_c=F(R)=\alpha A(R)-\beta L(R)=0.28537425643360936.
\]

- \(I<I_c\)：严格单调性给出唯一 \(x_*\in(0,R)\)。圆周上有两个平衡点
  \(\phi_\pm=\pm\arccos(2x_*/R-1)\)。在平衡点
  \(\partial_\phi\dot\phi=x_*F'(x_*)\sin\phi\)，所以负相位点稳定、正相位点不稳定。
- \(I=I_c\)：两点在 \(\phi=0\pmod{2\pi}\) 合并，形成二次退化点。
- \(I>I_c\)：全圆周 \(\dot\phi>0\)，所有初始相位沿同一旋转轨道运动，具有有限周期。这个一维结论不包括耦合网络的同步或全局稳定性。

此处使用一个固定原价边界 \(B\)。跨层连续传递的 \(x\) 是该边界的对数安全裕度；本实验没有训练动态移动的 \(B(t)\)，也没有证明一般 moving-boundary PDE 的闭式解。

## 4. SNIC 渐近及其经典来源

令 \(\varepsilon=I-I_c>0\)，则在 \(\phi=0\) 附近

\[
x=R-R\phi^2/4+O(\phi^4),
\qquad
\dot\phi=2\varepsilon+\frac{RF'(R)}2\phi^2
+O(\varepsilon\phi^2+\phi^4).
\]

把周期积分分成临界点邻域与外部，外部对 \(\sqrt\varepsilon T\) 的贡献趋零；邻域进行二次尺度变换得到

\[
T(I)=\int_{-\pi}^{\pi}\frac{d\phi}{\dot\phi},\qquad
\boxed{\lim_{\varepsilon\downarrow0}\sqrt\varepsilon\,T(I_c+\varepsilon)
=\frac\pi{\sqrt{RF'(R)}}.}
\tag{2}
\]

本合约 \(RF'(R)=1.3894137467100744\)，极限系数为
\(2.6652262191250444\)。长期 firing rate \(1/T\) 在临界点具有平方根起始，仍然不是对 \(I\) 光滑的函数。

经典 theta/QIF 关系在这里可以直接算出：令 \(v=\tan(\phi/2)\)，则

\[
\dot v=v^2+I+\beta L\left(\frac R{1+v^2}\right)
-\alpha A\left(\frac R{1+v^2}\right).
\]

取 \(\alpha=\beta=0\) 就是经典 QIF / theta 神经元，它本身已经有相同类型的 SNIC。价格反馈改变阈值、周期系数及整个向量场；**SNIC 和连续相位训练并不需要金融价格才能成立**。Ermentrout–Kopell (1986) 与 Ermentrout (1996) 已给出相关相位框架及 Type I 临界行为。[2][3] GPU 消融因此需要同拓扑、匹配 onset 的 plain theta 臂。

onset 匹配时，native 取 \(I=I_c+D\)，plain 取 \(I=D\)。由价格单调性，

\[
\omega_{\rm native}-\omega_{\rm plain}
=(1+\cos\phi)\{\alpha[A(R)-A(x)]+\beta[L(x)-L(R)]\}\ge0.
\]

所以 \(D>0\) 时，\(T_{\rm native}(D)\le T_{\rm plain}(D)=\pi/\sqrt D\)。两者在初始 \(\phi=0\) 的速度都为 \(2D\)，但匹配 onset 不等于匹配整个周期或恢复速度。即使后续训练有差别，也可能部分来自时钟速度变化，不能直接全部归因于价格特征的表达力；本实验不利用 holdout 再调时间尺度。

为检查这项混杂，GPU 协议另预定 `circle-plain-rate`：把 plain 的整个向量场乘以固定 \(\gamma=\sqrt{RF'(R)}\)。其周期 \(\pi/(\gamma\sqrt D)\) 匹配 native 的 near-onset 主阶系数。这个额外控制不替换原 plain 臂，也不匹配所有 \(D\) 的周期或整条轨迹；例如其初始速度变为 \(2\gamma D\)，已经不同于 native 的 \(2D\)。标量源码及已归档结果保持冻结，该额外臂的步长检查由 GPU 构建协议单独记录。

## 5. 为什么边界处光滑，以及光滑性没有涵盖什么

固定正 maturity、volatility 下，本合约的 continuation 闭式由有限项指数、Gaussian CDF 和解析积分组成，在 \([0,R]\) 有实解析的右延拓。原 stopped extension 在 \(x<0\) 的定义不参与 (1)。默认合约的右导数是

\[
A'(0+)=0,\qquad L'(0+)=-1.6296098593015356.
\]

令 \(\eta=\phi-\pi\)，则 \(x=R\eta^2/4+O(\eta^4)\)。由 equity 的 value matching / smooth pasting，

\[
A(x(\phi))=O(\eta^4),\qquad
L(x(\phi))=L(0)+L'(0+)R\eta^2/4+O(\eta^4).
\]

所以两条价格在圆周上的复合函数及 (1) 都实解析。**这不是说原来包含吸收后的 \(x\)-空间 stopped loss 在零处可微；其左右导数一般不同。**

`native_graph.prices(0, True)` 因 stopped 分支返回 loss 导数零；新辅助函数 `prices_right` 显式使用右导数，供 Hermite 表构造。1025 点的三次 Hermite 表在节点匹配价格与一阶导数，所以插值模型是 \(C^1\)，不声称表模型仍 \(C^\infty\)。查询范围固定为 \([0,R]\)，辅助函数拒绝外推。

两点 \(\phi\) 与 \(-\phi\) 有相同 \(x,A,L\)，却处于不同的运动分支。因此输出价格不识别内部完整状态；神经元必须保留相位或等价的恢复分支。不能只保留 \(x\)，就宣称得到一个同样会重复发放的一维自治区间 ODE。这个不可识别性也是仅凭某时刻输出直接编辑内部动力学的限制。

## 6. 有限时间 BP 的成立范围

设各神经元以连续的 \(x,A,L\) 读出相互耦合，连接权重有限，外源输入连续或在已知且不依赖参数的时刻分段切换。向量场在紧圆环上的状态与权重导数有界，因此有限时间解唯一存在，并对初值、权重可微。固定切换时刻的流映射复合仍可微。精确价格对应光滑流；Hermite 版本至少有连续一阶导数。

对参数 \(\theta\) 的切向方程是普通 ODE：

\[
\dot S=J_\phi f\,S+\partial_\theta f.
\]

没有因 spike 触发的状态跳变，也就不需要 reset 的 saltation 修正。连续读出的 BP/伴随可直接使用此方程；对 RK4 求导得到的是对应离散积分器的梯度，仍需控制积分与插值误差。

这个结论不包含以下对象：整数 spike count、参数相关的分支/reset、无限时间 firing rate，以及仅用 \(x\) 观测来反演整个相位。即使有限时间导数存在，也可能随着时间或网络深度变得极大或极小，不能推导出全局优化容易或训练优于 Transformer。闭式价格计算也不会自动把耦合递归网络的权重估计变成一次线性解。

## 7. 可复现实验与数值边界

执行：

```bash
python qualification/hcsn_boundary_telemetry_20261201/smooth_phase/scalar.py
python qualification/hcsn_boundary_telemetry_20261201/smooth_phase/plot_scalar.py
```

`scalar_results.json` 保存全部参数、环境、原始数值及误差。这里的误差是 FP64 独立数值对照，不是 outward-rounded 区间证书。

![原始数值生成的圆周动力学与梯度检查](scalar_figure.png)

1. **静息与重复发放。** 输入 \(I_c-0.05\) 的稳定相位约为 \(-0.37723716\)。输入 \(I_c+0.05\) 在 80 个模型时间单位内产生 6 次诊断 crossing；直接 ODE 间隔与周期积分约 \(12.55106326\) 一致。
2. **临界渐近。** 六个 \(\varepsilon=10^{-2},\ldots,10^{-7}\) 的周期积分验证式 \(2\)。小 \(\varepsilon\) 时采用局部价格导数的正向积分构造价格差，避免两个接近价格直接相减；8/16 节点规则另作对照。最初直接价格差版本在 \(10^{-7}\) 触发积分细分警告，未将其误差估计作为最终证据。
3. **插值。** 1025 节点 Hermite 表在 65,550 个独立检查点的 A/L 最大误差约为 \(2.65\times10^{-13}\) 与 \(9.46\times10^{-14}\)；一阶导数误差约为 \(1.02\times10^{-9}\) 与 \(3.72\times10^{-10}\)。这只是本固定合约、该区间的实测检查。
4. **积分步长。** 594 个初相位/输入组合覆盖 onset 匹配驱动 \(D\in[-0.2,1.2]\)，另含 \(D=0,\pm10^{-6}\)。native 用 \(I=I_c+D\)，plain theta 用 \(I=D\)。每 token 时长 0.2，四步 RK4 对 DOP853 的相位最大误差分别约为 \(4.42\times10^{-8}\)、\(4.64\times10^{-8}\)；读出误差分别约为 \(1.97\times10^{-8}\)、\(1.74\times10^{-8}\)。步长减半后误差约降低 16 倍。不能由单 token 检查推导长递归网络同样的误差界；GPU 同权重长轨迹另行检查。
5. **跨计数改变的网络梯度。** 两单元以连续 \(H(x)=L(x)/L(0)-A(x)/(1+A(x))\) 耦合。固定网格寻找第一个终点计数改变的耦合参数括区，只作为数学压力检查，不接触训练/holdout 数据。该处一个神经元的计数从 4 变成 3，连续读出仍收敛到同一值。解析切向 ODE 与独立 forward-only 有限差分逐级对照；左右导数差随扰动缩小。这不是声称整数计数自身可微。

该压力点 \(\kappa\approx-0.0309106063376\)，切向导数约为 \(-1.060494550279\)。独立 forward-only 差分在步长 \(10^{-4},10^{-5},10^{-6}\) 的绝对误差依次为 \(2.81\times10^{-5},2.80\times10^{-7},1.12\times10^{-9}\)。这里保留两侧不同的整数计数，没有通过固定计数分支避开变化。

GPU 训练协议与结果单独位于 `gpu/`，本目录的标量结果不预设其精度、速度或能源胜出。

## 原始文献

[1] Zhiguo He and Wei Xiong (2012), *Rollover Risk and Credit Risk*, Journal of Finance 67\(2\), 391–430. [作者原文 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。

[2] G. B. Ermentrout and N. Kopell (1986), *Parabolic Bursting in an Excitable System Coupled with a Slow Oscillation*, SIAM Journal on Applied Mathematics 46\(2\), 233–253. [DOI](https://doi.org/10.1137/0146017)。

[3] Bard Ermentrout (1996), *Type I Membranes, Phase Resetting Curves, and Synchrony*, Neural Computation 8(5), 979–1001. [DOI](https://doi.org/10.1162/neco.1996.8.5.979)，[原文 PDF](https://www.gatsby.ucl.ac.uk/~pel/tnlectures/papers/ermentrout96.pdf)。该 PDF 前 23 页对应本篇，后附材料不作为本目录证据。
