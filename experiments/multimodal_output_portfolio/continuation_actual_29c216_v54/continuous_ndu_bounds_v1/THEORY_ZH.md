# 连续 NDU 的有界漂移对偶、控制误差界与有限重置终点

## 1. 固定对象

本文承接 `coupled_output_hjb_v1/THEORY_ZH.md`，SHA256 为 `852b985dc24fdd0bb011c34d587902ecd671ff5a1482ce40b29d50a0d4b8c41a`。该稿已证明概率约束 moment-NDU 的局部生成元。本文补足递归效用的有界漂移对偶、光滑值函数残差的控制性能界及有限 reset 的终点条件。

本稿不修改原 paid J、c886、初始 G+ 后继或已冻结实验。真实联合 SDE、条件 law、光滑性和完整残差前提须独立验证。没有新科学执行，所有新 actual 为 null。

固定有限 T，使用通常增广的 Brownian 自然滤过。给定一个非预见输出控制 u，终值 ξ 有界，运行收益 r_t 有界，0≤β_t≤β_bar，相关过程渐进可测。记

\[
\psi(y)=\rho y+\lambda\log\cosh y,\quad\kappa=\rho-|\lambda|>0,
\quad\varphi_\beta(z)=\beta(\sqrt{1+\|z\|^2}-1),
\]
\[
f_t(y,z)=r_t-\psi(y)-\varphi_{\beta_t}(z),\qquad
Y_t=\xi+\int_t^Tf_s(Y_s,Z_s)ds-\int_t^TZ_s\,dW_s.
\tag{1.1}
\]

若真实信息流具有额外非 Brownian 随机源，须扩大噪声表示或加入正交鞅；外部工具输出不能自动当成 Brownian 信息。

## 2. 风险生成元的精确对偶

令 A_β={a: ||a||≤β}，c_β(a)=β−√(β²−||a||²)。β=0 时只有 a=0，约定 c_0(0)=0。

**命题 2.1。** 对有限 z，

\[
\boxed{-\varphi_\beta(z)=\min_{\|a\|\le\beta}
\{a^\top z+c_\beta(a)\},\qquad
a^*(z)=-\frac{\beta z}{\sqrt{1+\|z\|^2}}.}
\tag{2.1}
\]

证明：设 q=||a||。两次 Cauchy–Schwarz 给出

\[
a^\top z-\sqrt{\beta^2-q^2}
\ge-q\|z\|-\sqrt{\beta^2-q^2}
\ge-\beta\sqrt{1+\|z\|^2}.
\]

加 β 得到下界，代入 a* 两式同时取等号。β>0 时该最小点在球内；严格凸性给出唯一性，z=0 时 a*=0。β=0 直接成立。

风险项因而对应有界的条件漂移扰动及固定代价。该变量是数学对偶，不是可事后改变实际质量的评估器。

## 3. 固定控制的适定性与递归对偶

### 3.1 存在、唯一和比较

有 κ≤ψ'(y)≤ρ+|λ| 及 ||Dφ_β(z)||≤β，故 f 全局 Lipschitz。对渐进可测 a_t∈A_{β_t}，

\[
f_t^a(y,z)=r_t-\psi(y)+a_t^\top z+c_{\beta_t}(a_t)
\tag{3.1}
\]

具有统一 Lipschitz 常数且 |f_t^a(0,0)|≤R+β_bar。这里采用 Pardoux–Peng（1990）的 Lipschitz BSDE 框架，以下展开本模型所需估计。

把输入适应过程 (v,w) 代入 f，用条件期望和 Brownian 鞅表示产生 (Y,Z)。对两输入的差，Itô 公式及 Young 不等式给出

\[
E\!\int_0^Te^{as}\left(\frac a2|\Delta Y_s|^2+|\Delta Z_s|^2\right)ds
\le\frac{4L^2}{a}\,E\!\int_0^Te^{as}(|\Delta v_s|^2+|\Delta w_s|^2)ds.
\tag{3.2}
\]

具体使用 2L|ΔY|(|Δv|+|Δw|)≤(a/2)|ΔY|²+(4L²/a)(|Δv|²+|Δw|²)。取 a≥max(2,16L²)，在相同加权平方范数下得到收缩，故 (1.1)、(3.1) 均存在唯一平方可积解；Doob 估计给出 Y 的平方可积最大值。

标量比较可以直接线性化证明。驱动及终值有序时，差方程为

\[
\Delta Y_t=\Delta\xi+\int_t^T[-k_s\Delta Y_s+b_s^\top\Delta Z_s+d_s]ds
-\int_t^T\Delta Z_s dW_s,
\]

其中 k、b 有界，d≥0。正伴随

\[
\Gamma_{t,s}=\exp(-\int_t^sk_vdv)\,
\mathcal E(\int_t^sb_v^\top dW_v)
\]

给出 ΔY_t=E_t[Γ_{t,T}Δξ+∫Γ_{t,s}d_sds]≥0。先在有界水平停止，再由平方可积估计及有界系数随机指数的矩界取极限，即可保证条件期望合法。

若 |ξ|≤M、|r|≤R，令 M_bar=max(M,(R+β_bar)/κ)。在 +M_bar、z=0 处各驱动非正，在 −M_bar、z=0 处非负，故比较给出全部解的统一界 |Y|≤M_bar。

### 3.2 最不利漂移达到下确界

**定理 3.2。** 对同一 u、概率空间、ξ、r、β，设 Y^a 解 (3.1)，则

\[
\boxed{Y_t=\operatorname*{ess\,inf}_{a\text{ 渐进可测},\ \|a_s\|\le\beta_s}Y_t^a.}
\tag{3.3}
\]

下确界由 a*_s=−β_s Z_s/√(1+||Z_s||²) 达到。证明：f≤f^a，比较得到 Y≤Y^a。由 (2.1)，原解 (Y,Z) 同时解 f^{a*} 的方程；a* 可取渐进可测版本且有界。唯一性给出 Y=Y^{a*}。

有界 a 满足有限时间指数鞅条件。定义 dQ^a/dP=E(∫a dW)_T，则 W^a=W−∫a ds 是 Q^a 下的 Brownian 过程，而

\[
Y_t^a=\xi+\int_t^T[r_s-\psi(Y_s^a)+c_{\beta_s}(a_s)]ds
-\int_t^TZ_s^a dW_s^a.
\tag{3.4}
\]

联合状态 dX=b_u dt+Σ_u dW 在同一测度下的漂移变成 b_u+Σ_u a。这解释局部 HJB 的风险项。这里固定 u 后取内层最不利 a，未交换 `sup_u inf_a`、未建立策略鞍点。λ≠0 时递归 y 非线性仍然存在，不能未经证明改成普通终值期望。

## 4. 真实光滑残差的控制性能界

本节针对没有 Stop/reset 的一段 flow。令真实联合状态和条件收益满足前节条件，所使用控制的状态方程适定。取有界 C^{1,2} 函数 v，要求其 Itô 项平方可积。定义

\[
R^u[v]=v_t+b_u^\top Dv+\tfrac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D^2v)
+r_u-\psi(v)-\varphi_{\beta_u}(\Sigma_u^\top Dv).
\tag{4.1}
\]

**命题 4.1。** 若全访问域 |R^u[v]|≤ε，且 |v(T,x)−g(x)|≤e，则

\[
\boxed{|v(t,x)-Y_t^u|\le e e^{-\kappa(T-t)}
+\frac\epsilon\kappa(1-e^{-\kappa(T-t)}).}
\tag{4.2}
\]

证明：Itô 公式说明 v(s,X_s) 的 BSDE 驱动为 f^u(v,Σ_u^TDv)−R^u[v]。与 Y^u 相减、线性化后，k_s≥κ，z 系数范数≤β_bar，因而

\[
v(t,x)-Y_t^u=E_t[\Gamma_{t,T}(v(T,X_T)-g(X_T))
-\int_t^T\Gamma_{t,s}R_s^u[v]ds].
\]

E_tΓ_{t,s}≤exp(−κ(s−t))，取绝对值得 (4.2)。

**定理 4.2。** 假设全访问域

\[
|\sup_uR^u[v]|\le\epsilon,\quad
R^{\widehat u}[v]\ge\sup_uR^u[v]-\eta,\quad
|v(T,x)-g(x)|\le e,
\]

且 u_hat 非预见、可实现并满足状态方程适定性。对这里允许的一般适应控制类，令 V*_t=ess sup_u Y_t^u，所有条件价值与下式按 P-几乎处处的版本理解。采用确定性 Markov 价值时，可再把该对象记为 V*(t,x)，但不以未经指定版本的逐点 sup 代替 ess sup。于是

\[
\boxed{0\le V^*_t-Y_t^{\widehat u}
\le2e e^{-\kappa(T-t)}
+\frac{2\epsilon+\eta}{\kappa}(1-e^{-\kappa(T-t)}).}
\tag{4.3}
\]

证明：任意 u 有 R^u≤ε，带符号的同一伴随式给出 Y^u≤v+e exp(−κΔ)+εA_κ(Δ)。选择策略满足 R^{u_hat}≥−ε−η，故 Y^{u_hat}≥v−e exp(−κΔ)−(ε+η)A_κ(Δ)，其中 A_κ(Δ)=(1−exp(−κΔ))/κ。相减即得，无需预先假定最优控制已取得。

ε=η=e=0 且所选策略存在时得到精确验证结论。所需误差必须覆盖完整访问域、真实联合动力学和完整费用；有限点 PDE loss、FD 吻合或训练平均 loss 不直接提供 ε、η、e。本定理不证明共享神经参数的全局训练最优。

## 5. 有限 reset 的终点左边界

### 5.1 禁止终点 reset 仍可产生跳跃

取两个状态 s0、s1，g(s0)=0、g(s1)=1。flow 不改变状态，r=0、β=λ=0、ρ>0，Stop 随时可选；剩余 reset 次数为一。对每个 t<T，允许零费用、零耗时的确定性 reset Γ(s0)=s1，reset 后可以在同一时刻 Stop；t=T 时仅能取终值 g。

在任意 t<T，从 s0 reset 后立即 Stop 得到 1，其他策略不能超过 1，故

\[
V_1(t,s_0)=1\quad(t<T),\qquad V_1(T,s_0)=0.
\tag{5.1}
\]

这完全满足有限 reset 次数和终点禁止 reset。正贴现也无法消除同一时刻操作造成的左极限差异。

### 5.2 有限次即时闭包及其一致误差

以下只对可在同一时刻完成的确定性 reset 链建立结论。合法动作集可以依赖状态和剩余次数，但在终点邻域内不随时间改变；Γ_a(s) 固定。假定 g(t,s)→g_T(s)、c_a(t,s)→c_{T,a}(s) 在所有可访问中间状态和合法动作上一致。各费用和终值有界，动作集合非空时取上确界；无合法 reset 时只保留 Stop 项。定义

\[
G_0(s)=g_T(s),\qquad
G_k(s)=\max\left\{g_T(s),\sup_{a\in A_k(s)}
\big[G_{k-1}(\Gamma_a(s))-c_{T,a}(s)\big]\right\}.
\tag{5.2}
\]

令 I_k(t,s) 为同一时刻 t 内至多 k 次 reset 后 Stop 的子问题价值。用 g(t)、c(t) 替代 (5.2) 中的终点量即得到 I 的递推。令 δ_g(t)=sup_s|g(t,s)−g_T(s)|、δ_c(t)=sup_{k,s,a}|c_a(t,s)−c_{T,a}(s)|。

**命题 5.2。**

\[
\boxed{\|I_k(t,\cdot)-G_k\|_\infty\le\delta_g(t)+k\delta_c(t).}
\tag{5.3}
\]

证明：k=0 是 δ_g。max 和 sup 对一致范数均为 1-Lipschitz；由归纳假设，reset 分支误差不超过 δ_g+(k−1)δ_c+δ_c，Stop 分支误差不超过 δ_g，得到 (5.3)。这里无需假定上确界由某个动作达到。

完整控制问题包含上述即时策略，因而

\[
\liminf_{t\uparrow T}V_k(t,s)\ge G_k(s).
\tag{5.4}
\]

(5.3) 给出即时子问题的精确极限；若要把 (5.4) 提升为完整 flow/reset 问题的等式，还需要真实短时 flow 的统一估计、reset 状态映射的控制以及实际策略可实现性。本文不把这一步省略。

若对全部合法状态、剩余次数及动作都有

\[
g_T(\Gamma_a(s))-c_{T,a}(s)\le g_T(s),
\tag{5.5}
\]

归纳可得 G_k=g_T。这消除了即时 reset 引起的终点不兼容；其他状态边界、预算边界和 flow 条件仍按真实模型处理。

真实 reset 若需要执行时间，其时钟、进行中状态与费用应进入状态转移和动作可行域。不能为获得连续边界而事后添加未执行的冷却时间。当前有限网格实验的“终点只 Stop”约定保持不变；将来的连续极限必须明确使用 [0,T) 上的结论、终点左边界闭包，或满足兼容条件的闭区间结论。

## 6. 有限图数值误差如何随步长累积

固定同一动作集、同一状态/预算图与同一真实条件 law。令 n 为剩余 flow 步数，k 为剩余零耗时 reset 次数。精确 Bellman 层由 Stop、flow 和合法 reset 分支的 max 构成；flow 对下一层值为 γ_h≤1 的一致范数 Lipschitz 映射，reset 对较低 k 层为 1-Lipschitz 映射。

假定每次实际分支计算的绝对误差分别由 δ_f、δ_r、δ_s 统一控制，且 Stop/终值的 δ_s 覆盖所有层。合法动作和 tie 处理没有被数值实现另行改变。令 E_{n,k} 为完整已计算数值与同图精确控制值的一致误差。

**命题 6.1。**

\[
\boxed{E_{n,k}\le\delta_s+n\delta_f+k\delta_r.}
\tag{6.1}
\]

证明：终点禁止 reset 时，E_{0,k}≤δ_s。其余层按 (n,k) 字典序递推，先降低 k 的 reset 已计算，降低 n 的 flow 也已计算。max 的 1-Lipschitz 性给出

\[
E_{n,k}\le\max\{\delta_s,\ \delta_r+E_{n,k-1},\
\delta_f+\gamma_h E_{n-1,k}\},
\tag{6.2}
\]

不存在的分支删去。将归纳界代入并使用 γ_h≤1，即得 (6.1)。终点若采用另一个明确的有限 reset 闭包，也可以从 E_{0,k}≤δ_s+kδ_r 开始，得到相同界。

若 N≤T/h、K 固定，则 δ_f=o(h)、δ_r→0、δ_s→0 足以使这部分数值误差消失。更具体地，δ_f≤Ch^{1+α}、α>0 时，累计 flow 误差不超过 TCh^α。固定机器字下一个不随 h 缩小的正误差上界，不能自动支撑 h→0 的结论。

这些是同一有限图上的值误差。状态离散、输入量化、条件 law 的估计误差与真实执行误差应另外加入对应的已证明界。局部一致性及 (6.1) 也不单独证明连续 HJB/QVI 收敛；还需要稳定性、正确终点条件与极限问题的比较原理。

## 7. 对训练、推理及 HIA 接口的具体要求

1. **Encoder 与状态。** Encoder 输出初始 law/潜在状态时，训练必须对初始聚合器和后续联合动力学同时求导。已冻结 initial G+ 的 q 种子及直接初始 law 项承担有限模型中的这两个路径；真实潜变量还需要自身状态导数。
2. **控制及误差。** 光滑 critic 的残差界只有覆盖真实联合噪声、全部合法动作、实际费用和访问域时，才能用于 (4.3)。经验训练损失继续作为经验量保存。
3. **Reset、预算与历史。** 缓存键包含时间层、剩余 reset 次数、预算和已提交输出前缀；终点终值与左侧即时闭包是不同对象，不能共用一个未标识值。
4. **精度。** 有限步长实验保存实际 outward 区间；若进行网格细化，则按 (6.1) 同时安排精度，避免只缩小步长而累计舍入误差增加。
5. **HIA。** 可以实现条件 law 的聚合、风险值/梯度、预算判断与有限图 max 内核，ABI 固定输入域、舍入和错误返回。现有有限域 native proof 的结论只适用于其冻结代码及输入域；本文不扩大该证明范围。
6. **目标身份。** 原 paid J、旧 outer-expectation J、初始风险 U 分别保存定义、区间和接受门。对偶、性能界与 reset 闭包都不能把这些目标的实际结果互相替换。

本稿新增数学结论的 actual 字段为 null。有限图实验、真实权重更新和连续控制结论分别保留自身假设、输入与结果。

## 8. 参考及来源范围

- E. Pardoux and S. Peng, “Adapted solution of a backward stochastic differential equation,” *Systems & Control Letters*, 14(1), 55–61, 1990. DOI: [10.1016/0167-6911(90)90082-6](https://doi.org/10.1016/0167-6911(90)90082-6)。本次检索核对出版社摘要和书目信息，未取得受限全文。第 3 节为本稿对所用 Lipschitz 结构写出的估计。
- G. Barles and P. E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations,” *Asymptotic Analysis*, 4(3), 271–283, 1991. DOI: [10.3233/ASY-1991-4305](https://doi.org/10.3233/ASY-1991-4305)。使用其单调、稳定、一致与比较原理相配合的收敛框架；本稿不据此省略本项目 QVI 的边界及比较证明。
- 项目冻结前件：`coupled_output_hjb_v1/THEORY_ZH.md`，SHA256 `852b985dc24fdd0bb011c34d587902ecd671ff5a1482ce40b29d50a0d4b8c41a`；初始 G+ 源码清单 SHA256 `d2be5f1ea5295176aa25259c114743b553ad97d94699f1fb93e1617d047dc54c`。外部检索原始返回另存 `WEB_PRIMARY_SOURCE_LOOKUP.original.json`。
