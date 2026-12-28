# 两区间、全状态的成本敏感度恒等式

## 1. 结论和约定

在已证明的常系数重置 QVI 下，取 \(\sigma,\rho,r,a,K>0\)，其余物理参数 \(\mu,c,H\) 有限。干预立即支付成本 \(K\)，随后经过无奖励的不应期 \(r\)，回到固定重置状态 \(H\)；不允许在不应期内再次干预，也不添加免费 shutdown。以下 \(K\) 偏导保持其余参数和观测状态 \(x\) 固定。

以统一接口正文 TWO_REGIME_SEAM_INTERFACE_ZH.md（Git blob b8c8c07e1fc16cc9e17db704487dabd818451763）已证明的 \(C^1\) 边界为前提，本稿给出

\[
\boxed{\ b_K=-\frac{\rho}{aD},\qquad
U_K(x)=-N_\rho(x),\qquad
C_K(x)=\frac{1-R_\rho(x)}{D}\ }.
\]

它们对正重置间隔、立即循环、制度接缝，以及主动区、立即干预区、状态边界都成立。这里仅使用 \(D,R_\rho,N_\rho\) 的连续值，不需要 event Jacobian 在接缝存在。因此可把这些关系作为 smooth 八参数 Jacobian 的独立恒等式检查。

本稿定义 \(A=U(b)\) 为边界价值，避免和其他模块的矩阵或系数 A 混用。本轮仅解析推导，没有调用科学函数、求根、FD 或资格 driver。

## 2. 统一记号与边界全微分

令
\[
\tfrac12\sigma^2\lambda^2-\mu\lambda-\rho=0,\quad \lambda>0,\qquad
q=e^{-\rho r},\quad \varepsilon=1-q,\quad
h=H-c+\mu/\rho,
\]
\[
\delta=\varepsilon(1+\lambda h)+\lambda\rho K/a.
\]

统一坐标为
\[
Y=
\begin{cases}
y>0:\ \varepsilon y+qF(y)=\delta,&\delta>0,\\
\delta/\varepsilon,&\delta\le0,
\end{cases}
\quad F(y)=e^{-y}-1+y,\qquad b=H-Y/\lambda.
\]

再记
\[
Z=Y_+,\qquad D=1-qe^{-Z}
=\varepsilon+q(1-e^{-Z})>0.
\]
正间隔时 \(Z=Y>0\)；立即循环时 \(Z=0,D=\varepsilon\)。后一个表达式适合稳定求值，但这里所有等式均为实数精确算术恒等式。

为明确八参数链式法则，先给出
\[
d\lambda=
\frac{\lambda\,d\mu+d\rho-\sigma\lambda^2\,d\sigma}
{\sqrt{\mu^2+2\sigma^2\rho}},\qquad
dq=-q(r\,d\rho+\rho\,dr),\qquad d\varepsilon=-dq,
\]
\[
dh=dH-dc+d\mu/\rho-\mu\,d\rho/\rho^2,
\]
\[
\begin{aligned}
d\delta={}&(1+\lambda h)d\varepsilon
+\varepsilon(h\,d\lambda+\lambda\,dh)\\
&+\frac{\rho K}{a}d\lambda+\frac{\lambda K}{a}d\rho
+\frac{\lambda\rho}{a}dK-\frac{\lambda\rho K}{a^2}da.
\end{aligned}
\]

隐式方程给出
\[
dY=
\begin{cases}
\bigl[d\delta+(1-e^{-Y})dq\bigr]/D,&\delta>0,\\
d\delta/\varepsilon+\delta\,dq/\varepsilon^2,&\delta<0.
\end{cases}
\]
在 \(\delta=0\) 两侧共同得到 \(dY=d\delta/\varepsilon\)。因而
\[
db=dH-dY/\lambda+Y\,d\lambda/\lambda^2
\]
是接缝上也唯一的全微分。这里对 q 的偏导保持的是 \(\delta\)，不是 \(\chi=\delta+q\)。

只改变 K 时，
\[
\delta_K=\lambda\rho/a,\quad q_K=\lambda_K=H_K=0.
\]
由两侧以及接缝共同的公式得到
\[
Y_K=\frac{\lambda\rho}{aD},
\qquad
\boxed{b_K=-\frac{\rho}{aD}}.
\tag{1}
\]

此处没有对 \(D\) 求导；\(D\) 在制度接缝不具唯一参数 Jacobian，不妨碍式 (1) 成立。

## 3. 统一边界价值 A 及其导数

设
\[
g=a/\rho,\qquad
A=g\left(b-c+\mu/\rho+1/\lambda\right).
\]

直接微分给出全参数公式
\[
\begin{aligned}
dA={}&
\left(b-c+\mu/\rho+1/\lambda\right)
\left(da/\rho-a\,d\rho/\rho^2\right)\\
&+g\left(db-dc+d\mu/\rho-\mu\,d\rho/\rho^2-d\lambda/\lambda^2\right).
\end{aligned}
\tag{2}
\]

另一个完全等价的统一公式来自 value matching。记
\[
C_H=C(x=H)=\frac g\lambda F(Z).
\]
由于 \(U(H)=A+C_H\)，两区间都满足
\[
A=-K+qU(H),\qquad
\varepsilon A=-K+qC_H.
\tag{3}
\]
微分式 (3) 得到
\[
\boxed{\ dA=
\frac{-dK+(A+C_H)dq+q\,dC_H}{\varepsilon}\ }.
\tag{4}
\]

在 \(Y>0\) 时
\[
dC_H=\frac{F(Y)}{\lambda}dg
-\frac{gF(Y)}{\lambda^2}d\lambda
+\frac g\lambda(1-e^{-Y})dY.
\]
在 \(Y<0\) 时 \(dC_H=0\)；在 \(Y=0\) 时因 \(F(0)=F'(0)=0\)，也有 \(dC_H=0\)。所以式 (4) 在接缝保留唯一全微分。

注意 \(C_H(\theta)=C(H(\theta);\theta)\) 是复合函数。这里的 \(dC_H\) 包含状态 H 随参数变化的贡献，不能直接用固定状态的 C 参数 Jacobian 替代而遗漏 \(C_x\,dH\)。通过 \(F(Y_+)\) 微分自动包含该项。

立即循环以及接缝处，式 (3) 化为
\[
A=-K/\varepsilon,\qquad
dA=-dK/\varepsilon-K\,dq/\varepsilon^2,
\]
与式 (2) 一致。

式 (1) 和定义中的 \(g_K=0\) 给出另一项便于审核的恒等式
\[
\boxed{A_K=g\,b_K=-1/D}.
\tag{5}
\]

## 4. 从边界价值到全状态 U、C

固定观测状态 x，记
\[
s=(x-b)_+,\qquad z=\lambda s,\qquad
C(x)=\frac g\lambda F(z),\qquad U(x)=A+C(x),
\]
\[
R_\rho(x)=e^{-z},\qquad N_\rho(x)=R_\rho(x)/D.
\]

若 \(x>b\)，直接求 K 偏导：
\[
C_K=-g(1-e^{-z})\,b_K
=\frac{1-R_\rho(x)}D.
\tag{6}
\]
若 \(x<b\)，C 在足够小参数邻域内恒为零，\(C_K=0\)，式 (6) 仍成立，因为 \(R_\rho=1\)。

若 \(x=b\)，不能直接声称正部函数可微。但边界 b 已为 \(C^1\)，故小参数增量 \(\Delta K\) 下 \(s=O(|\Delta K|)\)，而 \(F(z)=O(z^2)\)。因此 \(C(K+\Delta K)-C(K)=O(\Delta K^2)\)，有 \(C_K=0\)。在制度和状态边界的交点同样成立。式 (6) 因而覆盖所有状态与两区间。

结合式 (5)、(6)，
\[
U_K=-1/D+(1-R_\rho)/D
=-R_\rho/D=-N_\rho.
\tag{7}
\]

式 (7) 是此模型中“增加单位干预成本使价值按折现事件计数下降”的解析表达。证明只使用已验证公式，不依赖在最优化符号内交换求导的额外假设。

这里不能继续不加判断地对 (1)、(6)、(7) 求第二阶导数。N 在制度接缝和状态边界有折点。例如远离制度接缝、严格主动时，立即循环分支有
\[
N_K=-\frac{\lambda\rho R_\rho}{a\varepsilon^2},
\]
而正 gap 分支为
\[
N_K=-\frac{\lambda\rho R_\rho}{aD^3}.
\]
不能把旧正 gap 的 \(D^{-3}\) 公式外推到立即循环。

## 5. 长期率的精确定义与本轮接口边界

令 M(t) 为截至时间 t 的真实事件数，固定初始状态为重置点 H，并按“到达边界立即记事件、随后等待 r”计数。讨论的是几乎处处极限
\[
\nu_H=\lim_{t\to\infty}M(t)/t.
\]
事件在零时是否计入一次，不改变该极限。

若 \(H\le b\)，从 H 立即触发，随后在每个不应期结束再次立即触发，故 \(\nu_H=1/r\)。若 \(H>b\)，令 \(L=H-b>0\)：

- \(\mu<0\)：主动首达平均时间为 \(L/(-\mu)\)，再生周期平均长度为 \(r+L/(-\mu)\)，所以 \(\nu_H=[r+L/(-\mu)]^{-1}\)。
- \(\mu=0\)：每个主动首达时间几乎处处有限但均值无穷，事件总数随无限时间趋于无穷，长期率仍为零。
- \(\mu>0\)：每个主动周期的命中概率 \(p=\exp[-2\mu L/\sigma^2]<1\)。独立重复后，至少 n 次成功的概率为 \(p^n\to0\)，所以事件总数几乎必然有限，长期率为零。

因此 \(\mu\ge0\) 时，正 gap 侧任意小 L 的长期率都是 0，而接缝 \(L=0\) 及立即循环侧的长期率是 \(1/r\)。这是数值本身的有限跳变，不只是梯度折点。

上述定义不能无条件推广到所有初始 x。例如 \(H\le b,\mu>0,x>b\) 时，首次命中失败的样本路径长期率为0，命中后的长期率为 \(1/r\)；初值不能被省略。

**本轮不扩充长期率数值 API。** 这里的用途是限制解释：同一 binary64 参数的 native \(\delta\) 若舍入为0，而物理 MP \(\delta\) 微正，\(\mu\ge0\) 下可能出现 \(1/r\) 对 0 的差异。不能用 smooth \(U,C,P\) 的容差逻辑宣称物理长期率精确。任何未来接口若覆盖此区域，都需要单独处理分支不确定性及值的不连续性；本稿没有为其运行资格。
