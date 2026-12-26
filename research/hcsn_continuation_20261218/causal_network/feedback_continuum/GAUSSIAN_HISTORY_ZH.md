# 连续边界的精确标量历史表示与 Gaussian 弱观测

日期：2026-12-18（America/New_York）。状态：独立审阅前推导稿。
固定确定性 Lipschitz 边界 b、`μ∈R, σ>0, x0>0, xr>0, r>0`，冷启动。
沿用相邻文件的首达/再生模型。以下为连续恒等式，尚无新求解器、VJP 或
速度实验。

## 1. 对出生时刻共享的核

定义日历边界增量

\[
 d(t,s)=b(t)-b(s)-\mu(t-s),\quad
 K_b(t,s)=\frac{d(t,s)}{t-s}q_\sigma(t-s,d(t,s)),
\]
\[
 g_x^u(t)=\frac{x-d(t,u)}{t-u}q_\sigma(t-u,x-d(t,u)),\qquad t>u.
\]

出生于 u、距离为 x 的首达密度满足

\[
 f_x^u(t)=g_x^u(t)+\int_u^tK_b(t,z)f_x^u(z)dz.                   \tag{1}
\]

关键在于 K 不依赖出生 u 或初始距离 x。renewal 方程为

\[
 J(t)=f_{x0}^0(t)+\int_0^{(t-r)_+}J(s)f_{xr}^{s+r}(t)ds.
\]

把 (1) 代入两项，再交换最后一个双重积分的次序。共同核前的括号成为

\[
 f_{x0}^0(z)+\int_0^{(z-r)_+}J(s)f_{xr}^{s+r}(z)ds=J(z).
\]

首达统一界、`∫J≤1+floor(T/r)` 与 K 的可积弱奇性保证 Fubini 合法，
包括 K 为负的情形。于是

\[
 \boxed{J(t)=g_{x0}^0(t)+\int_0^tK_b(t,s)J(s)ds
              +\int_0^{(t-r)_+}J(s)g_{xr}^{s+r}(t)ds.}           \tag{2}
\]

给定 b 时，组合核由一个 `(t−s)^(-1/2)` 上界加一个有界延迟核控制。
Volterra resolvent 给出唯一连续解，与实际 renewal 解相同，不能任意
选择另一条负通量“解”而丢弃概率含义。

(2) 不要求空间网格或每个出生 cohort 的独立密度，仍依赖完整的边界/
通量历史。这不是仅含当前 `(b,J)` 的有限维 Markov 闭合。一般边界直接
离散的历史算术为 `O(N²)`，没有自动的平移不变卷积或 FFT 加速结论。

## 2. 弱奇性不能用普通对角值代替

K 在 t=s 通常具有 `(t−s)^(-1/2)` 奇性，不能填入一个有限“末点值”
就使用普通矩形公式。如果最后一格相对边界斜率恰为常数 q，常数通量的
精确对角权重为

\[
 \int_0^h q\,q_\sigma(u,qu)du
 =\operatorname{sign}(q)\operatorname{erf}
              \left(\frac{|q|\sqrt h}{\sigma\sqrt2}\right).       \tag{3}
\]

q=0 时取零，绝对值严格小于 1。这可用于 product-integration，但尚未
规定整段插值、非线性反馈求解、误差门或反向链，不是完成的求解器。

## 3. 活跃密度的自由 Gaussian 分解

记绝对位置 y。自由初始密度减去全部首达后的自由继续运动，再加延迟
reset 的自由出生密度，得到对 `y>b(t)` 的恒等式

\[
 \begin{aligned}
 \rho(t,y)={}&q_\sigma(t,y-b(0)-x0-\mu t)\\
 &-\int_0^t J(s)q_\sigma(t-s,y-b(s)-\mu(t-s))ds\\
 &+\int_0^{(t-r)_+}J(s)q_\sigma(t-s-r,
                    y-b(s+r)-xr-\mu(t-s-r))ds.                  \tag{4}
 \end{aligned}
\]

证明先对单个 cohort 用强 Markov 性，将自由密度分为未吸收和已吸收两
部分，再按 renewal 出生源相加；全部吸收密度按定义合成 J。右侧正负项
相消后才得到非负活跃密度。数值实现仍需审计相消条件数、负值和源端点
误差，不能由单项公式简单就跳过这些问题。

尤其不能直接把空间导数送入吸收项积分，再令 `y→b(t)` 而忽略核的
边界极限跳跃；这样会漏掉通量的 jump 项。相邻首达方程提供了正确 J，
不通过这类不合法的极限交换重建它。

## 4. 质量与安全距离矩

对 `Z∼N(m,s²)`、s>0，定义

\[
 H_0(m,s)=\Phi(m/s),\qquad
 H_1(m,s)=m\Phi(m/s)+s\phi(m/s),
\]
\[
 H_2(m,s)=(m^2+s^2)\Phi(m/s)+ms\phi(m/s).                        \tag{5}
\]

它们依次为 `P(Z>0), E[Z_+], E[Z_+²]`。对 (4) 在 `y>b(t)` 积分，
或乘以 `y−b(t)`、其平方后积分，即得

\[
 \begin{aligned}
 M_k(t)={}&H_k(x0-d(t,0),\sigma\sqrt t)\\
 &-\int_0^t J(s)H_k(-d(t,s),\sigma\sqrt{t-s})ds\\
 &+\int_0^{(t-r)_+}J(s)H_k(xr-d(t,s+r),
                             \sigma\sqrt{t-s-r})ds,
 \quad k=0,1,2.                                                 \tag{6}
 \end{aligned}
\]

源端点按对应极限解释：reset 侧分别趋于 `1,xr,xr²`；吸收侧 H0 趋于
1/2，H1/H2 趋于零。积分本身不受单点赋值影响，数值端点规则则会受影响。

M0 是活跃概率，且 `M0(t)+∫_(t−r)_+^tJ(s)ds=1`。`κM2` 可以作为
明确定义的群体二次安全距离 Call 类观测，其收益函数来自本模型选择，
并非原金融论文 equity value 的无条件移植。累计 `∫J` 是期望事件数，
存在重复 reset 时与“至少发生过一次事件的概率”不同。

## 5. 与有限空间聚合的区别与后续门

旧 `aggregate_renewal` 对同一有限空间算子精确聚合，保留网格密度，主
算术仍包含密集空间核。这里在连续 Gaussian 模型上完成空间积分。两条
路线不是同一有限映射，也尚无同误差、同成本的速度比较。

还需冻结弱奇性求积、源端点和反馈插值，再用仿射/非仿射边界检查值和
导数，建立非负/守恒误差门，最后比较同精度内存与时间。HIA 的 Gaussian/
erf 批量执行仍需真实浮点 ABI 和数值资格，现有整数/布尔接口不会因
这些公式自动获得新能力。当前稿件仅提供可检验的数学规约。
