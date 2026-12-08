# 一般 β 的 harmonic Bernoulli oracle 与小步控制极限

日期：2026-12-08。本文只补充此前 `i=β=1/2` 之外的新结果：一般归一化正流效用的 factory、成本与矩；`β→1` 时不能继承的常数和可选后端；正值尺度与动作相关系数的限制；离散递推到 reciprocal HJB 的符号。未开展 native/provider/optimizer 实验。

`δC−fC²` 的连续 driver 已在 `POSITIVE_HARMONIC_JUMP_BSDE_WELLPOSEDNESS.md` 中推导并发布。这里不把它重复计作新理论；增量是它与新离散 factory 的对应条件及反例。

## 1. i=1−β 的一般 factory

固定生成核、actor 参数点、信息状态、STOP 边界和终端 utility。假定

\[
U_t=(1-\beta_t)+\frac{\beta_t}{q_t},\quad
q_t=E_{\nu_t}[1/U_{t+1}],\quad0<\beta_t\le1.
\]

在同一状态，`β_t` 不依赖所选动作或 actor 参数。可随时间和完整状态变化。设边界 reciprocal utility 满足 `m≤C_leaf≤1`，其中 `m>0` 是事先确定的常数；例如 utility 在 `[1,M]`，则 `m=1/M`。

令 `C=1/U`，则

\[
C_t=\frac{q_t}{\beta_t+(1-\beta_t)q_t}.
\]

因 `q∈[m,1]`，此变换把 `[m,1]` 映入 `[m,1]`。递归程序在每次原 child query 返回一时直接返回一；若 child 返回零，则以概率 `β_t` 返回零，否则从原冻结状态重试。

令 `D=β+(1−β)q`。单次 root query 的返回一概率与尝试数期望分别为

\[
P(B=1)=\frac qD=C,\qquad
A=\frac1D=\frac Cq.
\]

所有子查询和重试都须来自所声明条件 law 的 fresh randomness。只有固定 actor 参数下的原 law 与正性假设成立时，完整成功树的 negative actor score 才保持此前的 unbiased `∇log U₀` 结论。

## 2. 线性期望成本与一般二阶多项式

令 `T_h` 为一次 root query 的全部原 K 调用次数，最多还有 `h` 层。固定 STOP 提前结束。归纳

\[
E[T_h|s]\le\frac hm C_t(s)
\]

的关键是

\[
A\{1+E T_{h-1}\}
\le\frac Cq\{1+(h-1)q/m\}
\le(h/m)C.
\]

在原根状态独立重复查询直到返回一，成本和成功事件允许相关；renewal 方程除以 `C₀` 后得到

\[
\boxed{E[T_{root\ until\ success}]\le H/m.}
\]

primitive 仍计每次内部循环尝试和每次边界 Bernoulli 查询。令 `n=H+1`，相同期望界为 `n/m`，不能把 H=0 时的 terminal 重试算作零工作。

若所有相关节点 `1−β_t≤c≤1`，定义

\[
a_h(m,c)=\frac{h^2}{m}
+\frac{c\,h(h+1)}{m^2}\left(\frac{2h+1}{3}-m\right).
\]

则一次 root query 的二阶矩满足

\[
E[T_h^2|s]\le a_h(m,c)C_t(s),
\]

外层所有失败与成功 root queries 的总二阶矩不超过

\[
b_h(m,c)=a_h(m,c)+2h^2/m^2.
\]

证明与原 score/cost renewal 保持 cost-success 相关性。若 `d₀=(1−q)+E[T_child1{B_child=0}]`，则

\[
E T_h^2=A\{1+2E T_{h-1}+E T_{h-1}^2
+2(1-\beta)d_0E T_h\}.
\]

充分的标量增量为

\[
a_{h+1}-a_h=\frac{2h+1}{m}
+\frac{2c(h+1)(h+1-m)}{m^2}.
\]

累加即上式。primitive 使用 `n=H+1`；leaf cost 1 满足对应基底。若每个 actor score 范数不超过 B，完整成功-tree 方法保留 `E‖G‖²≤B²a_n` 与预登记整体 zero-gradient cap 的 bias `≤B√(a_nb_n)/R`。这是一般常数，不是当前 native 参数已通过资格的声明。

取 `m=1/2,c=1/2`，恰好还原已发布 `a_h=(4/3)h³+3h²−h/3` 与 `b_h=a_h+8h²`。

## 3. β→1 时组合算法的正确时域界

true tilted row 的存活率为

\[
\kappa_t=\frac{\beta_t}{\beta_t+(1-\beta_t)q_t}.
\]

若 `β_t≤β_max<1`，可取

\[
k=\frac{\beta_{max}}{\beta_{max}+(1-\beta_{max})m}<1.
\]

外部 alive edge 数 N 满足有限时域界

\[
E N\le\sum_{n=1}^Hk^n,\quad
E N^2\le\sum_{n=1}^H(2n-1)k^n\le H^2.
\]

因此组合梯度二阶矩可用 `B²` 乘上该有限和。原 `10B²` 依赖特定的 `k≤2/3`，不能在 `β→1` 时保留。

一般 factory 下，一个剩余深度 d 的组合行有

\[
E K_{row}\le d/m,\qquad E W_{row}\le(d+1)/m.
\]

于是

\[
E K_{total}\le\frac1m\sum_{t=0}^{H-1}(H-t)k^t
\le\frac{H(H+1)}{2m},
\]

primitive 类似把 `H−t` 换为 `H−t+1`。若 k 与一有固定间隔，可以再用几何和；若没有，原线性常数 `6H` 不能继承。

### β=1 应考虑不同后端

当所有 `β_t=1` 时，flow 为零，`C_t=Eν C_next`，递归 Bernoulli query 不再内部重试：它只走一条原物理路径，再进行 terminal Bernoulli。根直到成功的原 K 调用期望仍不超过 `H/m`。这比 fresh-lookahead 组合的一般二次界更合适。

该特殊成功路径正是 Doob terminal tilt，路径密度为 `C_terminal/C₀≤1/m`。在物理 law 下，固定支持策略的 score increments 构成 martingale differences，因此

\[
E_{physical}\left\|\sum_{t<\tau}S_t\right\|^2
=E_{physical}\sum_{t<\tau}\|S_t\|^2\le HB^2,
\]

对固定 STOP 的 bounded stopping time `τ≤H` 也成立。故这个后端的成功-path 梯度有更好的界 `E‖G‖²≤HB²/m`。

在没有提前 STOP 的 β=1 模型中，组合 outer edge 数恰为 H，确实不可能保持 N 的统一常数界。这一特殊后端的等价性经过 terminal tilt 证明；不能因此在 β<1 的一般组合程序中随意复用内部成功 tree 的未来路径。

这个特例还把 sampling 要求降为正确的**完整原 episode law**：一次 query 没有分叉或同-prefix 重试，不必为中途信息状态显式构造 posterior branching oracle。但固定 public 初态仍需正确的根条件环境 law；不能用人为选定 target 代替它。若目标本来是对已声明 joint data law 的 global terminal harmonic 聚合，可从该 joint law 抽完整根 episode，private target 仍只供离线评分。

无 flow 的 reciprocal tower 会展平为 terminal harmonic 目标。这一已知退化不能被称为一般正流效用 NDU 偏好已经解决；它只是一个具备不同计算优点、需明示目标的合法后端。

## 4. 一般流效用不是同一个 factory

若原递推为 `U=i+β/q`，则 raw reciprocal 为 `q/(β+iq)`。上面的“child 失败后按 β 返回零”实现的是 `i=1−β`，不是任意 i。

反例：`i=0,β=9/10`、终端 utility 恒为 1，则 `U=9/10,C=10/9>1`，raw C 无法作为 Bernoulli 成功概率。它仍是合法正值倒数；失败的是该概率表示，不是效用定义本身。

### 时间依赖的确定 utility floor

若 `i_t≥0,β_t>0` 与 actor 无关，且对该层所有状态/动作共用，可预先选 `b_H>0` 不超过边界 utility 下界，并递推

\[
b_t=i_t+\beta_t b_{t+1}>0.
\]

定义 `Ctilde_t=b_t/U_t≤1`。当 `b_{t+1}` 是条件转移之外的确定量时，有

\[
\widetilde C_t=
\frac{\widetilde q_t}{\beta'_t+(1-\beta'_t)\widetilde q_t},\quad
\beta'_t=\frac{\beta_t b_{t+1}}{b_t}\in(0,1],\quad
\widetilde q_t=E_\nu\widetilde C_{t+1}.
\]

这是已知正乘法归一化，根 `b₀` 不依赖 actor，故 `−∇log Ctilde₀=∇log U₀`；没有给 utility 加一个会改变 harmonic 偏好的平移项。要使用前述成本界，还须给出整个时域上 `Ctilde≥m>0` 的事先下界。

如果 `b_next` 随随机后继状态变化，则一般不能把它从 `E[Ctilde_next/b_next]` 中提出。本文没有把 time-only floor 公式自动推广到这种情况。

### 动作相关 i_a、β_a 与共同单位

纯控制始终可以在正域写成

\[
\max_a U_a
\quad\Longleftrightarrow\quad
\min_a\frac{q_a}{\beta_a+i_aq_a}.
\]

若要用同一父节点尺度 b 保持这个 argmax/min 转换，b 必须对所比较动作相同。有效系数为 `β'_a=β_a b_next/b`、`i'_a=i_a/b`；恢复 `i'_a+β'_a=1` 要求

\[
b=i_a+\beta_a b_{next}\quad\text{对所有可行动作同时成立}.
\]

分别对每个动作选择 `b_a=i_a+β_a b_next`，再直接最小化 `b_a/U_a` 会改变选择。例如两个动作 `U_A=2,b_A=1` 与 `U_B=3,b_B=2`，最大 U 选 B，而最小归一化 C 却选 A。

即使存在共同 floor，动作相关系数也不自动继承旧“只有 outer alive negative actor-score”的公式。若使用 policy 平均的系数，平均系数本身依赖 actor；若每次尝试按抽到的动作选择 failure coin，通常又定义了不同的非线性随机策略松弛。必须先声明该松弛及直接导数，再证明其算法。

简单反例：两动作 `β₀=1/4,β₁=3/4`，`i_a=1−β_a`，next utility 恒为 2。以概率 p 选第二动作、对系数作 policy 平均时，`U=1+[(1−p)β₀+pβ₁]`。在 `p=1/2`，正确 `∂p log U=1/3`；错误地沿用 common-β 的 `−score` tilted rule，由于所有 continuation 相同却给零。

## 5. 连续小步极限：符号与必要条件

令 `Δ→0`，离散递推使用

\[
i_\Delta=f(t,s)\Delta+o(\Delta),\qquad
\beta_\Delta=e^{-\delta(t,s)\Delta}=1-\delta\Delta+o(\Delta).
\]

假定真正的完整状态转移满足局部生成器一致性

\[
E^a[C(t+\Delta,S_{t+\Delta})]
=C+\Delta(\partial_tC+\mathcal L^aC)+o(\Delta),
\]

且 C 正、有足够光滑性，展开对可行动作局部统一，utility 正值范围稳定。于是

\[
\frac{q_\Delta}{\beta_\Delta+i_\Delta q_\Delta}
=C+\Delta\{\partial_tC+\mathcal L^aC+\delta C-fC^2\}+o(\Delta).
\]

固定策略的形式极限为

\[
\boxed{\partial_tC+\mathcal L^\pi C+\delta C-fC^2=0,\qquad C(T)=1/G.}
\]

原目标最大化 U，对应最小化正 C，因此纯控制的 HJB 形式为

\[
\boxed{\partial_tC+\inf_a\{\mathcal L^aC+\delta^a C-f^aC^2\}=0.}
\]

动作相关 `f^a,δ^a` 在此 Hamiltonian 内；这不等于宣称前述随机 actor factory 已支持任意动作相关系数。

对扩散生成器 `𝓛^a=b^a·∇+½ tr(A^a∇²)`，转回 U 得

\[
\partial_tU+\sup_a\left\{\mathcal L^aU
-\frac{(\nabla U)^TA^a\nabla U}{U}+f^a-\delta^aU\right\}=0.
\]

二次项系数为负的一倍，不是负的二分之一。纯折扣、无流效用、无状态运动时，`U(t)=e^{-δ(T−t)}G`，直接核验 C 方程中的 `+δC` 与 `−fC²` 符号。

若有已知正 STOP 值 F，其 reciprocal obstacle 是 `C≤1/F`；对应形式为 `min{1/F−C, ∂tC+inf_a(𝓛^aC+δ^aC−f^aC²)}=0`。first-hit reset 需要原边界/impulse 条件，不能任意替成 Poisson intensity。有限强度 jump 与 U 的非局部二次修正已在先前 jump 附录处理，此处不重复外推。

上述是 consistency 推导；从局部展开推出最优离散 scheme 的收敛，还需稳定性、适当比较原则及控制/边界条件。没有在本文证明一般神经优化、viscosity scheme 或 foundation model 的全局收敛。

## 6. normalized family 与连续时钟的分界

原 normalized family `i=1−β`、`β=e^{-δΔ}` 只有 `f=δ` 的一阶流效用。一般 `f≠δ` 时不应假装使用同一 failure coin 即实现相同离散偏好。尤其 `f<δ` 时 raw C 可超过一；time-only floor 可提供前述精确尺度转换。

当 `Δ→0,H≈T/Δ` 时，`β→1`。即使物理时长 T 固定，离散 edge 数仍可增长为 `1/Δ`；一个每步恒定 B 的 score 界不会自动变成连续时间有限常数。连续 actor 的参数化、动作更新频率和梯度尺度还要另外定义。

现有 sampled Hepta profile 使用固定 `dt=0.5`，且此前已发现 event memory、slot 更新等完整状态的小步一致性限制。本文的 `Id+Δ𝓛+o(Δ)` 是对未来真实 clock/control law 的要求，不是该冻结 native kernel 已具有连续 SDE/semigroup 极限的证据。

## 7. 新增精确参考

`general_beta_bernoulli_reference.py` 使用同一个两步有限 law，仅检查 `β=9/10` 与 `β=1` 两个新 regime，K/primitive 两个成本 profile，共 12 个 PGF rows；另核 floor 归一化恒等式、动作相关反例、raw C>1、半参数多项式恢复以及两个 Euler quotient 符号恒等式。

- 源码 116 行，SHA `0a38e235bd08987369c17b2ad8e01286ef3fbaa8af081364b863e2fe06733d89`。
- 结果 `GENERAL_BETA_BERNOULLI_REFERENCE_RESULTS.json`，1,969 bytes，SHA `52df1772c60cefab792b4ddc36b69e3c67b6de4e438eff1691c2ee50bf5b5d85`，实际全部通过。
- 依赖只读的 composition Jet/fixture `3bf0f94130f7326e138bd1611021a39ba39ecfc34e614dc8b008f0670fd5a726` 与 Dual/hex `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99`。

0 random draw、0 neural、0 optimizer；没有以该有限 law 的通过代替 native 小步极限、隐含环境 oracle 或正确动作相关随机偏好的资格。
