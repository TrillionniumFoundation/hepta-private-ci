# 有限二阶矩下的 CE 多项式梯度方差与一致性

本补遗不修改 controlled_ce_approximation 的冻结源码、目标或验证协议。它补充一个更适合无界 score 的充分条件：不要求样本梯度处处有界，只要求正确的条件均值与有限二阶矩。以下结论为数学推导；有限验证仅检验预声明的例子。

## 1. 定理与替换界

固定 \(\eta>0\)、\(0<r<1\)、整数 \(1\le d\le M\)。令
\((Z_i,G_i)\) 跨样本 IID，\(|Z_i|\le r\)，
\(\mathbb E G_i=g=\nabla_\theta\mu\)，\(\mu=\mathbb E Z_i\)，且

\[
\mathbb E\|G_i\|^2\le K_2^2<\infty .
\]

\(G_i\) 可以是有限维参数向量，可以与同一索引的 \(Z_i\) 相关。
固定 CE 多项式的梯度估计写为
\(\widehat g_d=\sum_i w_iG_i\)，其中 \(w_i\) 是不同索引多项式对 \(Z_i\) 的导数。定义

\[
A_d=\sum_{j=0}^{d-1}r^j,\quad
B_d=\sum_{j=1}^{d-1}jr^{j-1},\quad
C_d=A_d+rB_d=\sum_{j=0}^{d-1}(j+1)r^j
\le(1-r)^{-2}.
\]

因为 \(w_i\) 不含自己的 \(Z_i\)，

\[
w_i=-\frac1{\eta M}\sum_{j=0}^{d-1}(-1)^jU_j^{(-i)},\qquad
|w_i|\le\frac{A_d}{\eta M}.
\]

用一个独立样本对替换第 \(\ell\) 对。对于 \(i\ne\ell\)，当 \(M\ge2\) 时，

\[
|w_i-w_i^{(\ell)}|
\le\frac{2rB_d}{\eta M(M-1)}.
\]

这来自对 \(Z_\ell\) 的多线性导数界；其余 \(M-2\) 个变量的乘积绝对值不超过对应的 \(r\) 次幂。
替换差恰好分成

\[
\widehat g_d-\widehat g_d^{(\ell)}
=w_\ell(G_\ell-G_\ell')
+\sum_{i\ne\ell}(w_i-w_i^{(\ell)})G_i .
\]

使用 Minkowski 不等式、\(\|G_\ell-G_\ell'\|_{L^2}\le2K_2\) 和确定性的权重界，得到

\[
\|\widehat g_d-\widehat g_d^{(\ell)}\|_{L^2}
\le\frac{2C_dK_2}{\eta M}.
\]

向量 Efron–Stein 不等式可逐坐标求和，因此

\[
\boxed{\mathbb E\|\widehat g_d-\mathbb E\widehat g_d\|^2
\le\frac12\sum_{\ell=1}^{M}
\mathbb E\|\widehat g_d-\widehat g_d^{(\ell)}\|^2
\le\frac{2C_d^2K_2^2}{\eta^2M}.}
\]

常数 2 是保守的有效上界。若 \(M=d=1\)，\(B_d=0\)，交叉求和为空，不使用任何 \(M-1\) 分母；此时
\(\widehat g_1=-G_1/\eta\)，其真实方差至多 \(K_2^2/\eta^2\)，也满足上述界。

## 2. 截断加采样误差

前一补遗已证明精确算术下
\(\mathbb E\widehat g_d=\nabla_\theta P_d(\mu)\)。由于中心化误差均值为零，梯度均方误差恰好分解为方差加偏差平方：

\[
\mathbb E\|\widehat g_d-\nabla_\theta C_\eta\|^2
\le\frac{2C_d^2K_2^2}{\eta^2M}
+\frac{r^{2d}\|g\|^2}{\eta^2(1-r)^2}.
\]

又因 \(\|g\|\le K_2\)，可用统一界

\[
\mathbb E\|\widehat g_d-\nabla_\theta C_\eta\|^2
\le\frac{K_2^2}{\eta^2}
\left[\frac{2}{M(1-r)^4}
+\frac{r^{2d}}{(1-r)^2}\right].
\]

在同一固定 law、固定 \(\eta,r,K_2\) 下，若 \(M\to\infty\)、\(d\to\infty\) 且 \(d\le M\)，估计因而在 \(L^2\) 中收敛，并依概率收敛。没有证明几乎处处收敛，也没有在仅有二阶矩时声称指数尾界。对足够大的 \(M\)，取
\(d\ge\log M/(2|\log r|)\) 可使两项均为 \(O(M^{-1})\)；这同时给出 \(O(Md)\) cotangent 内核的一种阶数选择，而不是要求 \(d=M\)。

这补足了前文“不自动一致”中的一组充分条件。若 law 随训练参数变化，则需要在相关参数域上统一验证这些常数；点态结论不构成整个训练过程或全局优化的收敛证明。\(K_2\) 也可能随模型参数维数增长，不能据此声称维数无关的样本复杂度。

## 3. 条件分支与真实 score 的适用范围

给定分支状态 \(s\)，若样本对条件 IID、条件均值为正确的 \(\nabla_\theta\mu(s)\)，且
\(\mathbb E[\|G_i\|^2\mid s]\le K_2(s)^2\)，相同证明逐分支成立。进一步积分需要适当的 \(K_2(s)^2\) 可积性及统一的 \(r<1\)。状态依赖的直接导数必须纳入 \(G_i\)。

该结论不修复错误 score、重复计算共享噪声的 score、带偏差 child 梯度或任意复用同一批样本的非线性外层。外层随机 cotangent 的依赖关系仍需单独处理。

若使用固定观测坐标上的正确 joint score \(S\)，并令
\(G=\partial_\theta Z+ZS\)，则

\[
\|G\|_{L^2}
\le\eta(1+r)\|\partial_\theta R\|_{L^2}
+r\sqrt{\mathbb E\|S\|^2}.
\]

因此有限 Fisher trace 和奖励偏导的有限二阶矩可支持 \(K_2<\infty\)。奖励本身有界并不自动保证奖励偏导或 Fisher trace 有界。本补遗没有证明真实 reset law 在所有参数边界、状态和训练轨迹上都满足这些要求，也不以经验 Fisher 估计代替该证明。

## 4. 独立有限验证

固定 \(r=1/3\)、\(s=r/2\)、\(\eta=.7\)，令
\(X\sim\mathrm{Bernoulli}(\theta)\)、\(Z=s(1-2X)\)，并取

\[
G=\left(Z\frac{X-\theta}{\theta(1-\theta)},
1+\sigma W\right),\qquad W\sim N(0,1)
\]

且 \(W\) 独立。其正确均值为 \((-2s,1)\)；第二坐标可以解释为局部均值平移参数的无偏梯度，取足够小的平移仍保持 \(|Z|\le r\)。当 \(\sigma=2\) 时 \(G\) 真正无界，但

\[
K_2^2=\frac{s^2}{\theta(1-\theta)}+1+\sigma^2
\]

有限。预声明协议固定
\(\theta\in\{1/4,2/5\}\)，\(M\in\{1,2,4,6\}\)，
\(d\in\mathrm{unique}\{1,\min(2,M),\min(4,M)\}\)，
\(\sigma\in\{0,2\}\)。全部 36 组保留，共 1000 个离散样本世界。

程序使用独立的 Fraction 组合公式核对冻结 cotangent 的实际 F64 权重，完整枚举离散样本及独立替换，再解析积分 Gaussian 的一、二阶矩。它精确核对期望梯度、每个替换差的平方矩、实际 Efron–Stein 上界、统一方差界和加截断后的均方误差。没有生成 Gaussian 样本，没有 Monte Carlo 方差估计，也没有使用观测方差充当总体界。

执行：

    python -B verify_variance_bound.py --output variance_verification.json

默认引用 ../polynomial_cotangent/polynomial_cotangent.py，其 SHA-256 固定为
eea2320de43bd5ec3307e4e55f47b58c99e847d28005bf70d8d1da299e53d4af。
完整结果、源文件 SHA、版本和线程环境保存在 JSON；stdout 仅输出摘要。
本补遗是数学与有限工程验证，不是新 GPU 科学实验、多模态训练结果或整个控制问题已闭合的声明。

## 5. 方差不等式来源

Efron, B. 与 Stein, C. (1981), “The Jackknife Estimate of Variance”, The Annals of Statistics 9(3), 586–596：[原论文](https://pdodds.w3.uvm.edu/files/papers/others/1981/efron1981a.pdf)。作者的较早技术报告也由 [Stanford Statistics](https://statistics.stanford.edu/technical-reports/jackknife-estimate-variance-0) 保存。此处对有限二阶矩、条件分支和具体常数 C_d 的处理按本补遗列出的替换界推导，不把有限例子当作一般定理的证明。
