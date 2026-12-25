# 对数双通道数值反解的独立静态审核

日期：2026-12-19。状态：数学和源码静态审核完成，科学调用数为 0。没有调用 forward、inverse、资格 driver、训练或科学面板。以下解析界不是未执行实验的通过结果。

## 1. 审核对象

读取的 /tmp/hcsn-qvi-log-chart-v1/log_chart.py 为 6857 字节，SHA256：

fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a

log-root 括号、四组规范化 Taylor 系数、导数比值、解析正逆 Jacobian 和 returned-coordinate replay 逻辑相互一致。本接口限于归一化、主动区的平稳 QVI 双通道坐标；不是金融原文的全部债价/equity 核、完整时变密度网络或实际首次通过变换。

## 2. 反解变量

设 s,lambda>0，u=log s，v=log lambda，q=u+v，z=exp q。定义

\[
F(z)=z+e^{-z}-1,\quad C=F(z)e^{-v},\quad P=(1+z)e^{-z},
\quad g(z)=z-\log(1+z)=-\log P.
\]

内部输出为 \(\xi=\log C\)、\(\eta=\operatorname{logit}P\)。这里 P 是所定义的 SmoothRisk，不能与真实折现首次命中变换 exp(-lambda*s) 混用。

给定有限 eta，令 \(\ell=\operatorname{softplus}(-\eta)>0\)、\(L=\log\ell\)，则 g(z)=ell。g 严格递增且值域为正实轴，唯一根确定 q，随后

\[
v=\log F(e^q)-\xi,\qquad u=q-v.
\]

因此算法无需先形成可能下溢的 C、P 或 1-P。实数逆的输出域为 R²；不等于程序支持每个有限 binary64 输入。

## 3. 对数括号与根残差

由 \(g(z)=\int_0^z t/(1+t)\,dt\) 得

\[
\frac{z^2}{2(1+z)}\le g(z)\le\min(z,z^2/2).
\]

故对 g(z*)=ell，

\[
z_L=\max(\ell,\sqrt{2\ell})\le z_*
\le z_U=\ell+\sqrt{\ell^2+2\ell}.
\]

源码对数下界 max(L,(L+log2)/2)，以及上界

\[
\operatorname{logaddexp}\left(
L,\frac{L+\operatorname{logaddexp}(L,\log2)}2\right)
\]

正确，避免了直接构造 ell²。

若 ell<=2，zU/zL=sqrt(ell/2)+sqrt(1+ell/2)；若 ell>=2，该比值为 1+sqrt(1+2/ell)。所以初始 log 区间宽度统一不超过 log(1+sqrt2)。精确实数的 64 次二分使宽度不超过该数除以 2^64。浮点中点停滞、求值舍入须另计，不能把理想二分界当作程序最终误差保证。

此外

\[
1<\frac{d\log g(e^q)}{dq}=
\frac{z^2}{(1+z)g(z)}<2.
\]

上界来自 g 的积分下界；下界等价于 log(1+z)>z/(1+z)。因此真实 log g 残差以常数 1 控制真实 q 误差。程序检查的是近似残差，仍需加上 primitive 与 L 的求值误差。

## 4. 小 z 规范化与截断余项

在 z<=0.1，源码以 Horner 求值保留 k=0,...,18：

\[
\begin{aligned}
F/z^2&=\sum_{k\ge0}(-1)^kz^k/(k+2)!,\\
[1-(1+z)e^{-z}]/z^2&=\sum_{k\ge0}(-1)^k(k+1)z^k/(k+2)!,\\
(1-e^{-z})/z&=\sum_{k\ge0}(-1)^kz^k/(k+1)!,\\
g/z^2&=\sum_{k\ge0}(-1)^kz^k/(k+2).
\end{aligned}
\]

系数、符号、Horner 次序正确。交替递减项的首个遗漏项给出余项绝对界：

\[
z^{19}/21!,\quad20z^{19}/21!,\quad z^{19}/20!,\quad z^{19}/21.
\]

最末界不超过 10^-19/21；且 g/z²>=1/[2(1+z)]>=1/2.2，故仅 Taylor 截断导致的 log g 误差小于约 1.1e-20。该界没有包含 Horner 舍入或分支切换误差。

log F=2q+log(hF)、log g=2q+log(hg)、log(1-P)=2q+log(hT) 是正确尺度分离。即使 exp q 下溢为零，规范化多项式仍有有限正极限，但 2q、最终输出和 Jacobian 仍须通过有限性门。

源码对 x<-36 使用 log(softplus(x))≈x。令 w=exp x，由

\[
\log(1+w)/w=\int_0^1(1+wt)^{-1}dt
\]

及 Jensen 不等式得 \(0<x-\log(\operatorname{softplus}x)<e^x/2\)。在该分支误差小于 1.16e-16。这是有范围的解析近似，不是裁剪概率。

## 5. 导数和全局实数逆稳定性

定义

\[
\alpha=\frac{z(1-e^{-z})}{F},\quad
\beta=\frac{1-(1+z)e^{-z}}F=\alpha-1,\quad
\omega=\frac{(1+z)[1-(1+z)e^{-z}]}{z^2}.
\]

小 z 代码的 hD/hF、hT/hF、(1+z)hT 与大 z 比值均代数一致。zF'-F=1-(1+z)e^-z>0；2F-zF' 在零处为零、导数也是此正量，因此 1<alpha<2，0<beta<1。又

\[
\omega=(1+z)\int_0^1t e^{-zt}dt<1,
\]

因为 exp(zt)>=1+zt 且 (1+z)t/(1+zt)<=1，在积分内部严格不等。于是

\[
J_f=\begin{pmatrix}\alpha&\beta\\-1/\omega&-1/\omega\end{pmatrix},
\qquad
J_{\rm inv}=\begin{pmatrix}1&\beta\omega\\-1&-\alpha\omega\end{pmatrix}.
\]

源码的项和符号正确。解析 Jacobian 微分理想光滑逆，不微分二分算法的离散分支。逆 Jacobian 的绝对行和、列和至多 3，所以 Euclidean 算子范数至多 3；在凸域 R² 积分得到实数逆全局 3-Lipschitz。多 cell 块对角映射取最大块范数，不额外引入 cell 数平方根。

此结论不声称浮点程序严格 3-Lipschitz，不含阈值无穷坐标或 raw 概率舍入逆。

## 6. 返回坐标抵消漏洞及修订

内部 q 准确不保证返回的 u=q-v、v=log F-xi 仍保留 u+v。取 xi=10^16,eta=0，实数 q 在 (0,1)，log F 为常数量级；binary64 在 10^16 附近间距为 2，两个巨大相反坐标可舍入到和为 0，而各自依然有限。

fe063d7d... 版本已在返回前调用实际 forward(coordinates)，检查两通道回放以及重建 q。门为 1e-10+1e-12*abs(target)，q 使用同类尺度；失败时 DomainError，不 clipping。这一修订针对真实 API 的抵消问题，静态比较方向和容差使用正确。该负控的实际结果仍须由冻结执行保存。

## 7. 资格范围与仍需实际证据

- z=0.1 两侧值和导数的浮点连续性必须独立检查；解析 Taylor 余项不代替切换测试。
- 高精度 W_-1 oracle 必须在高精度中形成分支参数。先把 P 转 double 再升精度无法恢复信息。
- eta=1000 对应约 exp(-1000) 的分支距离；600 位十进制精度为指定案例留出余量，应保存原 oracle 字符串与实际误差。
- raw 饱和对照应将高精度 raw C/P 转为 binary64；旧 raw API 的人工 z 支持域拒绝须另列。
- 极端有限输入可能因括号中间量或导数溢出被保守拒绝，不能宣称所有有限 double 均可接受。
- 值、解析导数、有限差分、原数组、失败和成本是不同证据。本审核科学调用数为 0，不提供尚未执行资格的通过率。

前序实数证明为 LOG_OUTPUT_INVERSE_STABILITY_ZH.md，Git blob f7c5fce63cae9e5a6ab3b7a54aa6d4df4495a8c6。本说明补充数值算法范围，不把通用求根或矩阵范数论证称作 HCSN 独有优势。

