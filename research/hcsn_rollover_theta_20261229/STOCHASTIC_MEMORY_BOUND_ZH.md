# 共同 Brownian 驱动下正指数记忆的有限时误差

日期：2026-12-29。本稿为独立数学说明，不修改生产代码、旧结果或选择协议，也不声称已经实现随机精确步进。

## 1. 有限时间的均方界

设 W 是给定滤过下的标准一维 Brownian 运动，σ 为可预测过程，E∫₀ᵀσₛ²ds<∞。r、rN 是确定性可测核，其随机卷积可积，且在 [0,T] 上 sup|r−rN|≤ε。当前有界正核满足所需可积性。取零初态，定义

\[
Y(t)=\int_0^t r(t-s)\sigma_s\,dW_s,\qquad
Y_N(t)=\int_0^t r_N(t-s)\sigma_s\,dW_s.
\]

对每个固定 t≤T，Itô 等距给出

\[
\boxed{\mathbb E|Y(t)-Y_N(t)|^2
=\mathbb E\int_0^t|r(t-s)-r_N(t-s)|^2\sigma_s^2ds
\le\epsilon^2\mathbb E\int_0^t\sigma_s^2ds.}
\]

所以 sup₀≤t≤T E|Y(t)−YN(t)|²≤ε²E∫₀ᵀσₛ²ds。σ 可与 W 适应相关，不要求独立。这不是 E sup₀≤t≤T|Y−YN|² 的界，也不是逐路径界；随机卷积随终点改变核，不能直接当作一个 martingale 套用 Doob 不等式。

## 2. 同一噪声下的指数状态

若 rN(u)=Σⱼwⱼexp(−λⱼu)、λⱼ>0，所有模态由同一个 W 驱动：

\[
dq_j=-\lambda_jq_jdt+\sigma_t\,dW_t,\quad q_j(0)=0,
\qquad Y_N(t)=\sum_jw_jq_j(t).
\]

积分因子解与上述卷积逐项相同，有限和可直接交换。它是同一个随机对象，而非仅匹配单模态边际方差的近似。

## 3. 冻结扩散系数的精确一步

在 [t,t+Δ] 上设 σₛ≡σt，且 σt 为左端 F_t 可测。条件于 F_t，

\[
q_j(t+\Delta)=e^{-\lambda_j\Delta}q_j(t)+\xi_j,\quad
\xi_j=\sigma_t\int_t^{t+\Delta}e^{-\lambda_j(t+\Delta-s)}dW_s.
\]

创新向量为条件 Gaussian，均值为零，协方差为

\[
\boxed{C_{ij}=\sigma_t^2\int_0^\Delta e^{-(\lambda_i+\lambda_j)u}du
=\sigma_t^2\frac{1-e^{-(\lambda_i+\lambda_j)\Delta}}{\lambda_i+\lambda_j}.}
\]

小 Δ 可用 −expm1(−(λi+λj)Δ) 避免消差。一般可预测 σ 若在区间内继续随 W 变化，不再自动具有这个条件 Gaussian 公式；精确一步声明限于左端已知的冻结系数。

当 Δ>0、各 λⱼ 互异时，未乘 σt² 的 Gram 矩阵严格正定。对非零向量 v，

\[
v^TGv=\int_0^\Delta\left(\sum_jv_je^{-\lambda_ju}\right)^2du>0,
\]

因为不同指数函数线性无关；若平方积分为零，其解析和恒零，再由在零点的导数及 Vandermonde 矩阵得到 v=0。实际 C 在 σt≠0 时正定；σt=0 或 Δ=0 时退化，重复率也会产生线性依赖。

给每个模态独立噪声会漏掉非零交叉项。给全部模态同一个标量 normal 并分别缩放，协方差至多秩一，亦不等于 K>1 个互异率的 C。一个 Brownian 区间具有多个独立方向，不能仅由该区间的一个总增量代替全部模态积分。

通用参考实现可取 C 的矩阵平方根 L，再令 ξ=LZ、Z~N(0,I)，或使用等价的相关 Brownian 积分构造；需要保留联合协方差。现有确定性 O(K) 常值驱动 step 不是这项随机采样实现。本稿未提供或计时一个新的生产随机步进器。

## 4. 无限时间方差与端口限制

对 r1(t)=erfcx(sqrt(t))，当 t→∞ 时 r1(t)~1/sqrt(πt)，因而

\[
\int_0^T r_1(u)^2du\sim\pi^{-1}\log T\longrightarrow\infty.
\]

若 σ≡σ0≠0，Y(t) 的方差为 σ0²∫₀ᵗr1²，随时间对数发散。固定有限正指数和则满足

\[
\int_0^\infty r_N(u)^2du
=\sum_{i,j}\frac{w_iw_j}{\lambda_i+\lambda_j}<\infty.
\]

因此其方差趋于有限值。有限时域 L2 界与全时间核 C0 界都不保证无限时域方差、相对误差或代数尾部保持。事实上在恒定非零 σ 下，原核与有限指数核的误差方差也渐近为 (σ0²/π)log T；与有限指数项的交叉积分收敛，无法抵消该对数项。

以上讨论对应脉冲核 r 的卷积端口。独立低通端口的脉冲核为 −r′；对理想 r1，−r1′(u)~1/sqrt(πu) 于 u→0⁺，平方在零附近不可积。将常强度白噪声直接接入该理想低通端口时，通常的 L2 Itô 卷积并不存在，需另行定义噪声正则化或输入模型。它不能沿用本稿关于 r 卷积的结论。
