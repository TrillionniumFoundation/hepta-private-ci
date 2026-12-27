# 正重置间隔与立即循环：拼接正则性及数值接口规格

本节沿用已经证明的常系数重置 QVI。目标是补齐立即循环接口，并区分可微的原始价值读出与在状态边界、制度交界处不可微的精确事件计数。本稿是原 Git blob a928594bdbe00f191187eeb0eb0bbe50f8ba4712 的独立数学审阅修订版；原稿身份保留。本轮未执行新数值资格，也未修改任何已冻结的正 gap 实验。

## 1. 统一边界坐标

取 \(\sigma,\rho,r,a,K>0\) 及 \(\mu,c,H\in\mathbb R\)。\(\lambda\) 是
\((\sigma^2/2)\lambda^2-\mu\lambda-\rho=0\) 的正根，
\(q=e^{-\rho r}\in(0,1)\)、\(\varepsilon=1-q>0\)、
\(h=H-c+\mu/\rho\)。定义

\[
\delta=\chi-q=\varepsilon(1+\lambda h)+\lambda\rho K/a.
\]

令

\[
Y(\delta,q)=
\begin{cases}
y>0:\ y+q(e^{-y}-1)=\delta,&\delta>0,\\
\delta/\varepsilon,&\delta\le0,
\end{cases}
\qquad b=H-Y/\lambda.
\]

\(\delta>0\) 时是正重置间隔 \(H-b>0\)；\(\delta\le0\) 时直接化成

\[
b=c-\mu/\rho-1/\lambda-\rho K/(a\varepsilon)\ge H.
\]

正分支方程也可写成
\(\delta=\varepsilon y+qF(y)\)，
\(F(y)=e^{-y}-1+y\ge0\)。
其左侧关于 \(y\ge0\) 的导数为
\(1-qe^{-y}\ge\varepsilon>0\)，因而正根唯一，且

\[
\delta\le y\le\min(\delta/\varepsilon,\delta+q).
\]

这提供有限括区。小 \(y\) 时 \(F\) 应按稳定级数计算；原始
\(y+q\,\operatorname{expm1}(-y)\) 在 \(q\) 接近 1 时仍可能相消。
数学上仍有原 Lambert \(W\) 闭式，数值实现可使用固定上限的括区求值，并记录迭代、残差和范围。

若 \(\widehat y\ge0\) 的精确方程残差为
\(r_y=\varepsilon\widehat y+qF(\widehat y)-\delta\)，则

\[
|\widehat y-y|\le |r_y|/\varepsilon.
\]

因此小绝对残差本身不能在很小 \(\varepsilon\) 时保证小根误差。
浮点资格还须计入残差求值误差，或利用经过验证的括区宽度；上式是精确算术误差界，不是全浮点域数值保证。

## 2. 边界与光滑读出的 \(C^1\) 拼接

将 \(\delta,q\) 作为独立坐标，正分支有

\[
Y_\delta=\frac1{1-qe^{-y}},\qquad
Y_q=\frac{1-e^{-y}}{1-qe^{-y}}.
\]

负分支有
\(Y_\delta=1/\varepsilon\)、
\(Y_q=\delta/\varepsilon^2\)。
两侧在 \(\delta=0\) 共同趋于
\((1/\varepsilon,0)\)，因此 \(Y\) 和 \(b\) 在所述实参数正域内为 \(C^1\)。
二阶导数满足

\[
Y_{\delta\delta}^{+}=-q/\varepsilon^3,\qquad
Y_{\delta\delta}^{-}=0.
\]

由于 \(0<q<1\)，该拼接不是 \(C^2\)。
这里的 \(Y_q\) 保持 \(\delta\) 固定；物理八参数导数必须同时通过
\(\delta\)、\(q\)、\(\lambda\) 和 \(H\) 使用链式法则，不能把它误当作保持 \(\chi\) 固定的导数。

令 \(s_+=(x-b)_+\)、\(z=\lambda s_+\)，统一的原始价值及读出为

\[
U(x)=\frac a\rho\left(b-c+\frac\mu\rho+\frac1\lambda\right)
+\frac a{\rho\lambda}F(z),\qquad
C=\frac a{\rho\lambda}F(z),\qquad
P=(1+z)e^{-z}.
\]

\(F(0)=F'(0)=0\) 且 \(P'(0)=0\)，所以原始 \(U,C,P\)
对物理状态和参数均为 \(C^1\)，包括 \(x=b\) 与 \(\delta=0\) 的交点。
立即循环分支 \(U(b)=-K/\varepsilon\)，与每个不应期结束立即再干预的价值一致。
新的原始值接口可复用相应价值与 QVI 诊断公式，但每个额外输出的梯度仍须逐项判断。

在 \(x\le b\) 时 \(C=0\)、\(P=1\)，因此
\(\log C\) 和 \(\operatorname{logit}P\) 不为有限实数。
原始值的 \(C^1\) 性不能直接扩展成原严格主动区间 log/inverse API 的全域资格。

## 3. 精确事件计数的两类折点

按到达边界立即计入一次事件、随后等待不应期 \(r\) 再从 \(H\) 出发的约定，令

\[
D=1-qe^{-\max(Y,0)},\qquad
R_\rho(x)=e^{-\lambda(x-b)_+},\qquad
N_\rho(x)=R_\rho(x)/D.
\]

当 \(x\le b\) 时立即触发，首达时间为零，所以 \(R_\rho=1\)；
严格主动 \(x>b\) 时才可去掉正部写成 \(e^{-\lambda(x-b)}\)。
从 \(H\) 出发的首达折现量为 \(e^{-\max(Y,0)}\)，上述分母来自
\(N_\rho(x)=R_\rho(x)[1+qN_\rho(H)]\)。

### 3.1 制度交界 \(\delta=0\)

\(\delta<0\) 时 \(D=\varepsilon\)；
\(\delta>0\) 时 \(D=1-qe^{-y}\)。
在 \(\delta=0\)，\(D\) 连续，但

\[
D_\delta^-=0,\qquad D_\delta^+=q/\varepsilon.
\]

固定 \(\lambda,q,H\) 和严格主动初值 \(x>H\)，在交界处
\(R_\delta=-R/\varepsilon\)，因此

\[
N_\delta^-=-R/\varepsilon^2,\qquad
N_\delta^+=-R/\varepsilon^3.
\]

两者不同。\(N_\rho\) 连续，却不能在制度交界返回一个冒充唯一导数的 Jacobian。

若固定初值 \(x=H\)，两种折点相交：左侧 \(R_\rho=1\)、
\(N_\rho=1/\varepsilon\)，右侧 \(R_\rho=e^{-y}\)，从而

\[
N_\delta^-=0,\qquad N_\delta^+=-1/\varepsilon^3.
\]

若固定 \(x<H\)，交界附近仍有 \(R_\rho=1\)，对应
\(N_\delta^-=0\)、\(N_\delta^+=-q/\varepsilon^3\)。
所以 \(x>H\) 的公式不能直接用于交点或非主动初值。

### 3.2 状态边界 \(x=b\)

即使远离制度交界，固定模型参数时仍有

\[
N_x^-=0,\qquad N_x^+=-\lambda/D.
\]

这是首达事件在状态边界的尖点，与分母 \(D\) 在制度交界的折点不同。
精确 event Jacobian 必须分别处理这两条非光滑曲面；原始 \(U,C,P\) 的光滑拼接不会消除它们。

## 4. 长期事件率的范围

以下长期率明确指从重置点 \(H\) 开始的再生过程。
立即循环 \(H\le b\) 时，每个周期只含不应期，故 \(\nu=1/r\)。
正间隔 \(H>b\) 且 \(\mu<0\) 时，平均主动首达时间为
\(Y/[\lambda(-\mu)]\)，所以

\[
\nu=\left[r+\frac{Y}{\lambda(-\mu)}\right]^{-1}.
\]

固定 \(\lambda,q,\mu,r\)，从 \(\delta>0\) 接近交界时
\(\nu\to1/r\)，但两侧导数不同：

\[
\nu_\delta^-=0,\qquad
\nu_\delta^+=-\frac{\nu^2}{\lambda(-\mu)\varepsilon}
=-\frac1{r^2\lambda(-\mu)\varepsilon}
\quad(\delta=0^+).
\]

因此负漂移情况下长期率在制度交界连续但不是 \(C^1\)。

若 \(\mu=0\)，正间隔的首达时间虽几乎处处有限但均值无穷，长期率为零；
若 \(\mu>0\)，正间隔首达分布有缺陷，重复周期几乎必然最终遇到不再触发的一次主动过程，长期率也为零。
所以 \(\mu\ge0\) 时，正间隔侧的 \(\nu=0\) 与立即循环侧的 \(1/r\) 在制度交界产生跳变。

这些断言针对从 \(H\) 开始的长期再生率。对其他初始状态，尤其正漂移下的严格主动初值，还须另外计入首次命中是否发生；不能无条件把 \(1/r\) 赋给所有初值。

## 5. 数值接口及资格范围

新模块应保留原冻结正间隔源码不变。新 boundary 返回实际分支、
\(\delta,Y,b\)、定义域门、根残差/括区及八参数 Jacobian；
\(\delta\le0\) 用解析式，\(\delta>0\) 用稳定求根或充分验证的旧公式。
\(b\) 有唯一一阶导数，原始 smooth evaluate/diagnostics 可以使用它；
\(D\) 的参数 Jacobian 在制度交界不唯一，应显式不提供。

精确 event forward 与 event Jacobian 宜分开：前者可报告两分支及交界的连续值；
后者必须在 \(\delta=0\)、\(x=b\) 及分别声明的有限精度不确定带拒绝。
拒绝门须由冻结协议定义，不能选择一侧导数后称为唯一梯度。
原始光滑值接口、精确事件接口和既有严格主动 log/inverse 接口的定义域须分别报告。

浮点 \(r=\log(2)\) 不等于精确符号 \(\ln2\)。
即使 binary64 的 \(q\) 或 \(\delta\) 恰好舍入到 \(1/2\) 或 0，
独立高精度计算同一 binary64 输入也可能得到微小非零 \(\delta\)。
资格必须同时报告 computed-interface 及高精度原参数事实，不能替换参数语义来制造精确交界。

建议固定小面板：两个立即循环内部点、一个独立正间隔点、一个计算交界点及左右扰动。
只资格新增范围，不重跑旧正间隔面板。
保存原参数、两侧状态、\(U,C,P\) 和八参数 Jacobian、
event forward、两种事件导数拒绝、QVI 残差与失败。

数学 \(C^1\) 没有自动给出全浮点域的误差保证；
数值域与实际覆盖分别声明。本稿只包含解析推导及实现规格，尚未为新全制度模块运行数值资格。
