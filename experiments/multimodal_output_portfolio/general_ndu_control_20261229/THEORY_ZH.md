# 未知解的非 entropic 标量 NDU 控制：有限网格定理与数值资格

本目录实算未知的价值 U、噪声系数 Z 与三动作反馈表。它补上此前已知解析 U/Z 敏感度资格之外的一个明确环节：在固定、可检查的离散模型上求解非线性递归效用控制。这里的“一般”指 driver 同时非线性依赖 U/Z 且不采用 entropic 二次 Z 形式；不代表覆盖任意 driver、任意维数或任意神经网络。

## 1. 固定问题与动作作用位置

状态在长度 L 的圆周上，时间为 [0,T]，动作集合 A 有限。给定固定的周期终值 g、漂移 b_a(x)、运行收益 r_a(t,x)、常数扩散 σ>0，以及

\[
f_a(t,x,u,z)=r_a(t,x)+\alpha u+\kappa\tanh u+\beta\ell(z),
\quad \ell(z)=\tanh z.
\]

仅在线性资格配置中令 κ=0、ℓ(z)=z。实际求解器只接收 g、b、r、driver 系数、动作与网格；解析解只供资格程序在求解完成后比较。运行收益中动作成本系数固定，求解器不训练或更改效用目标。

连续候选模型是 dX=b_a(X)dt+σdW、dU=−f_a(t,X,U,Z)dt+Z dW、U_T=g(X_T)。本目录首先定义并证明下述离散模型。动作改变下一状态的分布，也改变当前 r_a；α、κ、β、σ 在本实现中不依动作变化。每个动作候选共享同一个下一时间价值函数，但其条件均值、噪声与协方差分别计算。

未知非线性实例固定为

\[
A=\{-1,0,1\},\ L=2\pi,\ T=1,\ \sigma=0.8,
\quad b_a(x)=0.35a+0.10\sin x,
\]
\[
g(x)=\sin x+0.3\cos(2x),\quad
r_a(x)=0.15\cos x+0.08a\sin(2x)-0.06a^2,
\quad (\alpha,\kappa,\beta)=(-0.2,0.35,0.45).
\]

tanh 的曲率改变符号；本证明不假设 driver 全局凹，不宣称该实例具有全局风险厌恶公理。有限动作枚举足以证明以下离散最优性。

## 2. 三点状态预测与真实协方差

令 h=L/N、Δ=T/M、x_i=ih、t_n=nΔ。状态索引按 N 取模，但计算增量时使用未取模的 D_j=jh，j∈{−1,0,1}。在当前 (x_i,a) 处记 b=b_a(x_i)，定义

\[
q=\sigma^2\Delta/h^2,\quad
p_-=q/2-b\Delta/(2h),\quad p_0=1-q,\quad p_+=q/2+b\Delta/(2h).
\]

这些概率满足 E[D]=bΔ、E[D²]=σ²Δ。令 B=max_{a,i}|b_a(x_i)|。q≤1 与 Bh≤σ² 是概率非负的充分条件；另要求 B²Δ<σ²。中心化创新及其实际协方差为

\[
\xi_j=(D_j-b\Delta)/\sigma,\qquad
E[\xi]=0,\qquad
\Sigma=E[\xi^2]=\Delta-b^2\Delta^2/\sigma^2>0.
\]

因此除以 Δ 一般不等于除以 Σ。代码在浮点表示中再次减掉数值均值，并由实际概率和数值创新求 Σ；它还记录概率质量、创新均值和方差恒等式的误差。

给定三个下一时刻值 y_j，定义

\[
m=\sum_jp_jy_j,\qquad
z=\frac{\sum_jp_jy_j\xi_j}{\Sigma},\qquad
R_j=y_j-m-z\xi_j.
\]

直接代入得 E[R]=0 与 E[Rξ]=0。R 是必须保留的正交鞅差；三个正概率分支的中心化随机变量空间通常有二维，单个 ξ 只生成一维。若只有两个正概率分支且 Σ>0，该残差才恒为零。离散 BSDE 采用

\[
u=m+\Delta f_a(t_n,x_i,u,z),\qquad
u=y_j+\Delta f_a(t_n,x_i,u,z)-z\xi_j-R_j.
\]

这个分解是逐分支代数恒等式。一般鞅离散化需要正交项的背景见 Briand–Delyon–Mémin [2]；本目录没有直接套用其连续收敛定理，该文采用的二次变差积分与此处 Δ 积分也不能未经换算互换。

σ=0、Σ=0 或不可表示的正协方差明确拒绝。确定性退化问题需要另定义不含 Z 投影的 profile，当前不实施。

## 3. 隐式根的存在、唯一性与区间

设 L_u=|α|+|κ|、L_z=|β|。有 |f_u|≤L_u、|f_z|≤L_z。假设 ΔL_u<1，令

\[
A_0=1-\Delta\alpha>0,\quad v=m+\Delta[r_a+\beta\ell(z)],
\quad F(u)=A_0u-\Delta\kappa\tanh u-v.
\]

因为 F′(u)=1−Δf_u≥1−ΔL_u>0，且 F(u) 在 u→±∞ 时分别趋于 ±∞，所以唯一实根存在。由 |tanh u|≤1 得根的封闭区间

\[
\frac{v-\Delta|\kappa|}{A_0}\le u\le
\frac{v+\Delta|\kappa|}{A_0}.
\]

实现从 v/A_0 开始，Newton 提案不在剩余根区间时改用二分；最多 64 次更新，未达到残差标准则报错。返回的不是迭代次数替代的成功标记，而是实际 F(u) 残差。独立资格用 SciPy Brent 根，不调用主求根器。

## 4. 逐坐标单调性：必要检查与充分门

把上节唯一根记为 T^a_{n,i}(y)。对下一时刻每个坐标 y_j 隐式求导，当前状态、动作、概率及 ξ 固定：

\[
\boxed{\frac{\partial T^a_{n,i}}{\partial y_j}
=\frac{p_j\,[1+\Delta f_z\xi_j/\Sigma]}{1-\Delta f_u}.}
\]

分母由 ΔL_u<1 保证为正。一个对全部 y 都成立的充分门为

\[
\Delta L_z\max_j|\xi_j|/\Sigma\le1.
\]

由于 max_j|ξ_j|=(h+|b|Δ)/σ，全网格可检查的更保守条件是

\[
L_z(h+B\Delta)\le\sigma(1-B^2\Delta/\sigma^2).
\]

结合 q≤1、Bh≤σ²、B²Δ<σ² 和 ΔL_u<1 即得所有偏导非负。若 B,L_z>0，可先选 h<min(σ²/B,σ/L_z)，再取足够小 Δ，同时满足

\[
\Delta\le h^2/\sigma^2,\quad
\Delta<1/L_u,\quad
\Delta\le\frac{\sigma-L_zh}{L_zB+B^2/\sigma}.
\]

相应常数为零时直接使用前面的不含除零表达式。实现采用严格大于 64 倍机器 epsilon 的正余量；默认 Δ 只预先满足扩散与 u 门，再显式检查 z 门，不能把默认网格视为保证任何 driver 均合法。

各偏导求和时 E[ξ]=0，因此

\[
\sum_j\frac{\partial T^a}{\partial y_j}=\frac1{1-\Delta f_u}
\le C_\Delta:=(1-\Delta L_u)^{-1}.
\]

沿两个输入值之间的线段积分，得到单调性及 sup 范数 Lipschitz 界 C_Δ。门之外确实可能失败：取 p_-=p_+=0.125、p_0=0.75、ξ=(−1,0,1)、Δ=Σ=0.25、f=2z，把左侧 successor 提高 1，当前 u 反而改变 −0.125。该反例不宣称连续模型无解，只说明不能略掉离散单调门。

## 5. 有限离散反馈最优性与稳定性

允许策略在时刻 n 根据已观察的完整状态/分支历史确定一个 A 中的动作，不允许预见下一次创新。定义 V_M(i)=g(x_i)，以及

\[
V_n(i)=\max_{a\in A}T^a_{n,i}
\big(V_{n+1}(i-1),V_{n+1}(i),V_{n+1}(i+1)\big).
\]

对任意历史策略，终值与 V_M 相同。假设它各下一分支的条件价值均不超过 V_{n+1}，单调性使其当前动作的价值不超过 T^a V_{n+1}，进而不超过 V_n。向后归纳证明 V 支配所有上述历史策略。有限动作最大值可取得，按最小动作索引处理平局所得时间/状态表 π* 的各步恰好取等号，因此其固定策略评价等于 V。该证明无需在所有指数多的历史策略上显式枚举。

记 R_* 为固定运行收益的绝对上界。T^a(0) 对应 z=0、m=0；|u|≤ΔR_*+ΔL_u|u|，故 |T^a(0)|≤C_ΔΔR_*。由 Lipschitz 界得到

\[
\|V_n\|_\infty\le C_\Delta\|V_{n+1}\|_\infty+C_\Delta\Delta R_*.
\]

若 ΔL_u≤1/2，则 C_Δ^M≤exp(2L_uT)，从而迭代上述不等式得到与网格无关的有限界。L_u=0 时直接得到 ||V_n||∞≤||g||∞+TR_*。

## 6. 求根残差与离散控制差距

每步对所有动作/状态的最大根残差记为 r_n，根误差由 F′ 下界至多为 C_Δr_n。以精确系数、精确条件聚合为前提，计算值误差预算递推为

\[
E_M=0,\qquad E_n=C_\Delta(E_{n+1}+r_n).
\]

证明：精确 Bellman 算子与计算算子在同一下一时刻值上至多相差 C_Δr_n，下一时刻误差至多放大 C_Δ，三角不等式给出递推。对计算选出的反馈表 π̂，其精确固定策略评价 W^{π̂} 与计算价值也满足同一个递推，因为每步所选候选仍在相同残差界内。因此

\[
0\le V_n-W_n^{\hat\pi}\le2E_n.
\]

代码还输出 c_n=max_i(max_a q̂_{n,i,a}−q̂_{n,i,π̂})。完整枚举 argmax 时 c_n=0 是离散贪心选择检查；固定策略通常 c_n>0。这个零值本身不是连续控制误差为零的证明。报告中的 2E_0 也只预算隐式求根误差：概率、协方差、缩放及聚合的全部浮点舍入没有采用区间算术包围，故它不是机器级整体误差证书。离散化误差另算。

## 7. 与连续方程的一致性及其边界

对足够光滑周期测试函数 φ，三点矩满足 E[D]=bΔ、E[D²]=σ²Δ、E[D³]=bh²Δ、E[D⁴]=σ²h²Δ。Taylor 展开给出

\[
E[\phi(t+\Delta,x+D)]
=\phi+\Delta(\phi_t+b\phi_x+\tfrac12\sigma^2\phi_{xx})
+O(\Delta^2+\Delta h^2).
\]

再用 Cov(D²,D)=bΔ(h²−σ²Δ) 以及 Σ=Δ+O(Δ²)，可得 z=σφ_x+O(Δ+h²)。隐式根相对 φ 改变 O(Δ)，driver 的 Lipschitz 性使代入该根产生的局部额外项为 O(Δ²)。有限动作取最大保持该一致性，因此目标极限方程为

\[
V_t+\max_a\{b_aV_x+\tfrac12\sigma^2V_{xx}
+f_a(t,x,V,\sigma V_x)\}=0,\qquad V(T,x)=g(x).
\]

在连续极限方程满足比较原则、系数正则、终端条件一致且网格门持续成立时，上述精确算子满足单调、稳定、一致的条件，可依 Barles–Souganidis [1] 的框架讨论价值的 viscosity 收敛。这是条件性极限结论；本目录的完整直接证明是第 2–6 节的有限离散模型。该框架不自动给出 Z 强收敛、反馈表收敛、有限网格的连续误差率或自然解码器最优性。

若使用近似根，渐近论证另需局部根误差/Δ→0；固定 F64 容差和固定工作量上限不能证明任意细网格极限。N512 同算法更细网格是数值参考，不是解析解或独立求解器。

## 8. 资格与失败保留

qualify.py 完成：256 个 Brent 根；三点残差/二点退化对照；故意错用 Δ 除数并加 β=0 消融；432 个坐标导数的中心差分；非法 CFL/隐式门/z 门/零扩散/非法策略拒绝；3 步、8 状态的无 memoization 独立完整树；9 个线性配置各 4 网格；未知非线性 N16→N256 对 N512 参考；所得策略回放及三种常动作评价。

独立树自行计算转移、协方差与投影，采用独立 Brent 根；它没有调用主求解器的网格、动作价值或求根函数。固定策略回放使用主算子，属于一致性检查，不标作独立 oracle。线性配置的解析公式位于 problems.py 的 linear_exact，solver.py 不导入它。线性公式可直接代入第 7 节方程核验。

每次执行创建新的输出目录，已存在则拒绝，异常仍保存失败报告。JSON 保留参数、源 SHA、环境和各资格度量；NPZ 保留数值价值、Z、N128 全时序价值/反馈表，以及每个网格逐时间步求根残差、迭代数与控制差距。旧 local_v1 的内容原样保留，新增输出使用新候选源码及独立执行编号。

## 9. 对 Hepta/HCSN 接口的含义

已闭合的接口是“固定 terminal/driver/状态转移 + 合法有限动作 → 未知 U/Z + 反馈表 + 数值资格”。编码器可以为状态提供初值，HCSN 可以提供受控制的状态演化，但必须另定义其状态充分性、实际噪声、任务终值、资源动作和可验证的动作转移；不能把本例的 sin/cos 收益直接视为真实文本/音频/图像/视频效用。

HIA 可承载状态/动作/效用及 admission 字段的契约，并拒绝不满足条件的 profile。它不会因为语法接入便补上高维 Bellman、学习 driver 的偏差、神经近似误差或真实多模态任务证据。该参考可为后续神经 NDU 控制器提供限定问题上的监督目标与独立数值 oracle；本目录本身没有神经控制器训练，也不使用自然媒体 decoder。

## 一手参考

1. G. Barles, P. E. Souganidis (1991), *Convergence of approximation schemes for fully nonlinear second order equations*, Asymptotic Analysis 4, 271–283, Theorem 2.1. [原文](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf), [出版 DOI](https://doi.org/10.3233/ASY-1991-4305)。这里仅引用单调/稳定/一致加比较原则的收敛框架；本目录具体门与误差递推在上文直接证明。
2. P. Briand, B. Delyon, J. Mémin (2002), *On the robustness of backward stochastic differential equations*, Stochastic Processes and their Applications 97, 229–253. [原文与 DOI](https://www.sciencedirect.com/science/article/pii/S0304414901001314)。这里仅引用一般鞅离散化中正交项的背景。
