# 有限状态 NDU：从唯一 QVI 解到连续时间控制值

状态：独立新推导，源级研究，尚未 root 或独立同行准入。本文不改 `6afc6650` 原稿，不运行模型、solver、H 或任何科学过程。

## 1. 对象与相对 6afc 的新增条件

前序 `finite_state_ndu_qvi_v1/THEORY_ZH.md` 的最终原文为 12021 B / `6afc6650e4c16ae8b4a387be21f173023a136e7023cccf3a9c194215dae753b8`。它证明有限状态、有限 fuel 的障碍 ODE 有唯一盒内 AC 解，并证明完整时间网格值收敛。它没有仅凭这些结论就定义、构造或验证真实的连续时间受控随机过程。

沿用有限状态 `i∈I`、fuel `k∈{0,…,K}`、有限时限 `T`、固定 Stop 值 `g_ki`、reset 目的 `J_ki(r)` 和非负点费用 `c_ki(r)`。flow 的真实条件跳强度为 `λ_ki,j(a)`，效用率为 `ℓ_ki(a)`，风险强度为 `β_ki(a)`，贴现率 `ρ≥0`。原假设仍为

\[
 \bar\Lambda<\infty,\quad \bar\beta D\le1,\quad
 g_{ki}\in[L,U],\quad \ell_{ki}(a)\le\rho U,
 \qquad D=U-L.
\]

本稿新增以下明确模型条件。

1. 每个 flow 控制集是非空**紧度量空间**，系数对控制连续。reset 集 `R_ki` 严格沿用 `6afc` 的**有限集**，可以为空，故每个非空 reset 最大值均取得，费用有有限 `cmax`。本稿不把它静默推广成任意不连续 reset 映射上的紧集。flow 系数的预测意义是：给定全部当前可见历史与选择的动作，下一自然跳跃的补偿强度确为所列 `λ`。这是模型合同，不是学习损失已经证明世界 law 正确。
2. 采用通常条件下的纯跳 filtration。每个固定策略下，计数鞅具有相应平方可积鞅表示；没有 actor 可见的未来随机数或 target。可用有界强度 Poisson thinning 构造有限状态过程。允许非预见历史策略；后面构造的策略只需要当前时间、状态和 fuel。
3. 策略由可预测 flow 动作、至多 `K` 个严格降 fuel 的 reset 和一个不晚于 `T` 的 Stop 组成。reset 时间可相同，但逐个执行、每次 `k→k−1`；停止后不再控制。每次自然跳跃先产生一个联合目的状态，再进行可见的控制决定。若跳跃触发即时 reset，必须按这个有序的零时长节点处理，不能把未扣费用的最终状态冒作自然跳跃的 continuation。
4. 终端 `T` 允许剩余 fuel 的有限即时 reset，再 Stop。因此优化终端值为原 (B) 的包络；固定策略可以选择较差的终端链，其值不预设在原盒内。若业务禁止终端 reset，需要采用原稿所列相容条件或另立不连续终端问题。

`M=max(|L|,|U|)`、`ellbar=max|ℓ|`、`cmax=max c` 均有限。若没有 reset，取 `cmax=0`。外部任务分布 `μ` 固定；不通过改变跨请求权重制造效用改善。

## 2. 定义连续时间递归 NDU，而非只命名一个 ODE

固定策略的一段 flow 从时刻 `s` 延续到下一次 reset 或 Stop 的时刻 `σ≤T`。令自然目的状态 `j` 的补偿计数鞅为

\[
 dM_j(t)=dN_j(t)-\lambda_j(t)dt.
\]

当前状态、fuel 和动作决定下面的 driver：

\[
 f^a_{ki}(y,z)=\ell^a_{ki}-\rho y
 -\beta^a_{ki}\left(\sqrt{1+\sum_{j\ne i}\lambda^a_{ki,j}z_j^2}-1\right).
 \tag{1}
\]

该策略在本段的值定义为 BSDE 的解

\[
 Y_t=\xi+\int_t^\sigma f^{a_r}_{k_r i_r}(Y_r,Z_r)dr
       -\sum_j\int_t^\sigma Z_j(r)dM_j(r).
 \tag{2}
\]

若 `σ` 是 Stop，则 `ξ=g_ki`。若 `σ` 是 reset，则本段终值为下一段在目的状态的值减**一次** `c_ki(r)`。同一时刻的多个 reset 依 fuel 顺序反向连接。reset 不另乘折扣；未来费用的时间贴现已由 driver 中的 `−ρY` 产生。若 Stop 的 emit/setup 费用已经计入 `g`，不得再次相减。

尤其当自然跳跃触发 reset 时，本段终值是该原始目的节点上的、已净扣 reset 费用的 continuation。先结束这段 BSDE，再连接 reset 后的下一段。这样保留了风险算子所在的概率节点；不能把风险前/后的费用位置随意交换。预算状态只是决定动作是否合法，不是第二次从效用中扣费。

对同一状态/动作的固定 `λ`，有全域 Lipschitz 界

\[
 |f(y,z)-f(y',z')|
 \le\rho|y-y'|+\bar\beta\|z-z'\|_\lambda,
 \qquad \|z\|_\lambda^2=\sum_j\lambda_j z_j^2.
 \tag{3}
\]

该界来自增广欧氏范数 `sqrt(1+||z||²)` 的 `1-Lipschitz` 性，并不声称该 driver 对任意终值具有全域比较。零强度通道只按零权重识别，不能除以 `λ_j`。

在第 1 节的鞅表示合同下，存在唯一性可直接由带权 Picard 构造得到。冻结输入 `(y,z)` 后，通过条件期望及鞅表示求线性 BSDE 的输出 `(Y,Z)`。两次输出的终值差为零；对 `e^{at}|ΔY|²` 用 Itô 公式和 Young 不等式，得到

\[
 E\int_0^\sigma e^{at}\left(\tfrac a2|\Delta Y|^2+\|\Delta Z\|_\lambda^2\right)dt
 \le E\int_0^\sigma e^{at}\left(
 \frac{4\rho^2}{a}|\Delta y|^2+
 \frac{4\bar\beta^2}{a}\|\Delta z\|_\lambda^2\right)dt.
 \tag{3a}
\]

故在左侧定义的平方范数下，取 `a>max(4ρ,8βbar²)` 使映射的平方收缩系数至多 `max(8ρ²/a²,4βbar²/a)<1/2`。Banach 迭代给唯一解；有限 `T` 使带权与不带权空间等价。随机有界终点可将 driver 在 `σ` 后置零。按给定策略最多 `K` 个 reset 的最后一段向前连接，产生完整策略值。零强度通道在相应 seminorm 商空间内识别。这个构造使用全域 Lipschitz 保证**存在唯一性**，没有用它替代 jump comparison。

可给出足够的确定有界估计。令

\[
 C_E=1+2\rho+2\bar\beta^2.
\]

若本段 `|ξ|≤B`，对 `e^{C_Et}|Y_t|²` 使用跳跃 Itô 公式并取条件期望；利用

\[
 2|Y|\,|f(Y,Z)|
 \le \bar\ell^2+C_EY^2+\tfrac12\|Z\|_\lambda^2,
\]

可得

\[
 |Y_t|^2\le e^{C_ET}(B^2+T\bar\ell^2).
 \tag{4}
\]

先取 `B=M` 处理无 reset 的策略，再用终值上界 `max(M,B_{k−1}+cmax)` 对 fuel 归纳，得到所有有限 fuel 固定策略的有限确定界 `B_k`。这界通常远宽于 `[L,U]`，但足以提供后文的可积性。固定策略的值绝不因最优值有 Stop 下界就自动拥有该下界。

## 3. 坏策略出盒：原比较不能直接套用，但有更强的单侧方法

单状态、`g=L=0,U=1,ρ=Λ=0,ℓ=−1`，即使取 `β=1` 仍满足原 `βD≤1`。强制 flow 到 `T` 的策略有 `Y_t=−(T−t)<L`，而最优 Stop 值为 `0`。这直接否定“所有固定策略都在原盒内”。

全域普通比较也不成立。例如 `β=1,λ12=1/100`，在盒外向量 `v=(-3/2,1/2)` 上，

\[
 \partial_2 F_1(v)=\tfrac1{100}\left(1-\frac{2}{\sqrt{26/25}}\right)<0.
\]

提高第二个 continuation 反而降低该生成元分量。因此不能沿任意策略值与候选值之间的线段假装所有非对角导数仍非负。

关键额外结构是：**每个固定控制的 `F^a` 在全域凹**。令

\[
 F_i^a(v)=\sum_j\lambda_j(v_j-v_i)+f_i^a(v_i,(v_j-v_i)_j).
\]

平方根是增广范数，故负平方根加线性项凹。对任意全域 `y` 和盒内候选 `v`，

\[
 F_i^a(y)-F_i^a(v)\le DF_i^a(v)\cdot(y-v).
 \tag{5}
\]

若 `y_i−v_i=δ=max_j(y_j−v_j)≥0`，只需在**切点 `v`** 使用非对角偏导非负、行和 `−ρ`，便得右端不大于 `−ρδ`。`y` 可以在盒外。这是单侧比较，不是任意两个盒外策略之间的比较。

必须固定 `a` 后使用 (5)。`F=max_aF^a` 不一定凹；例如两个线性动作给 `F(v)=max(0,v_2−v_1)`，已是非凹函数。后文只用实际策略动作的切线及 `F^a(V)≤F(V)`，从不对最大化后的 `F` 虚构全域支撑梯度。

## 4. 候选值的合法强度 tilt

令 `V_k(τ,i)` 为 `6afc` 已证明的唯一解，真实时间为 `t=T−τ`。在固定策略当前 flow 段上定义

\[
 v_t=V_{k_t}(T-t,i_t),\quad
 u_j^V(t)=V_{k_t}(T-t,j)-V_{k_t}(T-t,i_t),\quad
 S_V=\sqrt{1+\sum_j\lambda_j(t)(u_j^V(t))^2},\quad
 \eta_j(t)=-\frac{\beta(t)u_j^V(t)}{S_V}.
 \tag{6}
\]

系数全部可预测，`−1≤η_j≤1`。若 `λ_j>0`，则实际上 `η_j>−1`：只有 `βu_j^V=1` 且 `S_V=1` 才可能相等；前者要求正的非零差，后者与 `λ_j(u_j^V)^2>0` 矛盾。若 `λ_j=0`，该通道没有跳跃，不把其可能的 `η_j=−1` 当作正强度通道，也不做除法。此论证覆盖临界 `βD=1`。

新强度为 `λhat_j=λ_j(1+η_j)≥0`，总强度至多 `2Λbar`。有限时自然跳数由强度 `Λbar` 的 Poisson 数支配；reset 另外至多 `K` 次。密度

\[
 Z_t^V=\exp\left(-\int_0^t\sum_j\lambda_j\eta_j\,ds\right)
       \prod_{r\le t:\,\text{自然跳跃}}(1+\eta_{j_r}(r))
 \tag{7}
\]

是正的真鞅：它是局部鞅，且全过程由 `exp(Λbar T)2^{N_T}` 支配，该上界具有有限矩，故局部化可去掉。正强度实际发生的跳跃因子严格正；得到等价概率测度 `Q^{π,V}`。不要求所有通道有统一正的 `λ` 下界或 uniform `1+η` 下界。

这里改变测度是 verification 的数学工具，不是 actor 获得未来信息，也不是修改原真实模型的控制 law。

## 5. 对所有允许坏策略的 verification 恒等式

对任意第 1 节的固定非预见策略，定义三个候选残差：

\[
 r_f(t)=\partial_\tau V_{ki}(T-t)-F^a_{ki}(V_k(T-t))\ge0,
\]
\[
 r_s=V_{ki}(T-\sigma)-g_{ki}\ge0,
 \qquad
 r_r=V_{ki}(T-\tau)-[V_{k-1,J}(T-\tau)-c_{ki}(r)]\ge0.
 \tag{8}
\]

时间导数只需几乎处处。`V` 是 AC 且状态/fuel 有限，各坐标的例外时间可合并成确定的 Lebesgue 零集；这不影响随机路径的时间积分。Stop 残差在最后一次实际 Stop 状态计算，reset 残差每次按真实 fuel 顺序计算。

令本段策略的自然跳跃 BSDE integrand 为 `z^π`，候选的为 `u^V`。定义全域非负的凸性余量

\[
 c_t=\beta\left[
 \sqrt{1+\|z^\pi\|_\lambda^2}-S_V
 -\frac{\langle u^V,z^\pi-u^V\rangle_\lambda}{S_V}
 \right]\ge0.
 \tag{9}
\]

这只是增广范数在 `u^V` 处的支撑平面差，不要求 `z^π` 来自盒内策略。若 `β=0`，它为零。

**定理 1（单侧 verification）。** 在第 1 节的明确连续时间 NDU 模型中，对任意固定允许策略，从任意当前状态、fuel 和时间开始，有

\[
\begin{aligned}
 V_k(T-t,i)-Y_t^\pi
 =E_t^{Q^{\pi,V}}\Big[&e^{-\rho(\sigma-t)}r_s
 +\int_t^\sigma e^{-\rho(s-t)}[r_f(s)+c_s]ds\\
 &+\sum_{\tau_l\in[t,\sigma]}e^{-\rho(\tau_l-t)}r_{r,l}\Big]\ge0.
\end{aligned}
 \tag{10}
\]

当前时刻已经决定的 reset 也计入有序和式；终端多个 reset 按实际顺序逐个计入。这个公式没有把费用再扣一次：`r_r` 是候选边界误差，不是额外费用。

证明：在每段 flow 上对 `V_k(T-t,X_t)` 用有限状态跳跃 Itô 公式，得到

\[
 dV=-f(V,u^V)dt-r_fdt+\sum_j u_j^VdM_j.
\]

令 `D=V-Y^π`、`Δz=u^V-z^π`。由 (9) 的定义，恰好有

\[
 f(V,u^V)-f(Y^\pi,z^\pi)
 =-\rho D+\sum_j\lambda_j\eta_j\Delta z_j+c_t.
\]

在 `Q^{π,V}` 下，`dM_j=dM_j^Q+λ_jη_jdt`，线性 `Δz` 项抵消。因此

\[
 d(e^{-\rho t}D_t)
 =-e^{-\rho t}(r_f+c_t)dt
   +e^{-\rho t}\sum_j\Delta z_jdM_j^Q.
\]

reset 两侧由同一次费用的连接关系得到 `D_pre−D_post=r_r`。对所有有限 flow 段求和，reset 边界项逐项保留；最终 `D_stop=r_s`。取条件期望即为 (10)。

可积性不依赖策略值在原盒内：(4) 和有限 fuel 给所有段统一的有限 `B_K`；实际正强度通道的跳跃 integrand 为有界前后值差，故在 `λdt` 意义下有界。候选差有界、强度有界、(7) 的密度有有限矩，随机积分可合法去掉局部化并取期望。

于是 `V` 对**全部本稿允许策略**给上界，而不仅对始终留在原盒内的策略给上界。这个加强依赖全域凹性和在候选处合法的 tilt。对任意普通 Lipschitz driver，不能照搬这一结论。

这不把原 driver 变成全域单调偏好。若还要求在同一固定控制/策略下任意两组有序终值都可适用普通 BSDE 比较，需要另行资格化包含相应 continuation 的共同盒，或限制终值/策略类。例如用 (4) 对这两组数据得到的共同 `[-B_K,B_K]` 并额外满足 `2βbar B_K≤1` 是一个保守充分域；原 `βbar D≤1` 不自动推出它。改为全域概率约束风险算子也是另一目标，不能静默替换。本定理只利用候选一侧的可行切线，却足以识别该固定模型的控制最优值。

## 6. 非预见选择、接触是否取得与最优策略

候选的剩余时间值连续。固定 `(k,i)`，映射 `(t,a)↦F^a_{ki}(V_k(T-t))` 连续，控制集紧度量。最大值存在，且可以选择 Borel 最大化动作。

一种不隐含选择 oracle 的构造是：为紧控制集选逐层有限闭覆盖，单元直径趋零。在每层，选与此前单元相交后仍达到全局最大值的第一个闭单元。固定有限层单元上的最大值连续，故这个分支选择是 Borel。所得紧单元嵌套、直径趋零，唯一极限为 Borel 最大化动作。若只要 `ε` 最大化，用固定可数稠密动作列中第一个满足 `F^a≥F−ε` 的动作即可。

定义当前候选接触差

\[
 d_{ki}(t)=V_{ki}(T-t)-O_{ki}(V_{k-1}(T-t))\ge0.
\]

当 `d>0` 时 flow，并使用上述最大化动作；当 `d=0` 时，若 `V=g` 则 Stop，否则选择第一个达到 `V=V_{k-1,J}−c` 的 reset。若到达 reset 后仍接触，继续同一规则；每次 fuel 严格下降，最多 `K` 次后 Stop 或重新进入 flow。

接触不是未取得的 infimum。每次自然跳跃/reset 后的当前状态和时间已经可见；若现在没有接触，在该状态保持不变的区间上，`d_{ki}` 是连续确定函数，而且终端包络保证 `d_{ki}(T)=0`。未来零集在 `[t,T]` 内闭且非空，其最小点真实取得。执行时等待该已知候选接触时刻与下一自然跳跃两者的先到者；若先跳跃，观察新联合状态后重新计算。跳率有界且补偿强度对时间绝对连续，自然跳跃与这种可预测接触时刻重合的概率为零；即使在零概率重合路径上，也按预先固定的“自然目的状态后再决策”规则解释。

自然跳数几乎处处有限、reset 数至多 `K`，因此这个构造没有无限即时 reset 或接触决策循环。动作只依赖当前可见时间、状态和 fuel，不依赖未来路径。

**定理 2（控制值等于 QVI 解）。** 对确定的开始时间、状态、fuel `(t,i,k)`，以没有额外初始随机性的条件模型定义标量 `J^π(t,k,i)=Y_t^π`。上述策略 `π*` 实际可执行为本模型的一项非预见策略，并满足

\[
 J^{\pi^*}(t,k,i)=V_k(T-t,i)=\sup_\pi J^\pi(t,k,i).
 \tag{11}
\]

证明：flow 只发生在障碍外，那里 `∂τV=F(V)` 几乎处处；选择的动作达到最大值，故 `r_f=0`。所有实际 reset 和 Stop 都精确接触，故 `r_r=r_s=0`。候选过程及其 `u^V` 因而直接满足本策略每段 BSDE、reset 连接和终值。由分段 BSDE 唯一性和有限 fuel，`Y^{π*}=V`。再用定理 1 对全部策略的上界，得到 (11)。不能仅在 (10) 中令显式残差为零就忽略 `c_t`；这里是先由 BSDE 唯一性证明两个解相同，余量随后也为零。

若把不同 continuation 策略放在同一个条件概率空间上表述随机时刻的动态值，应写 `ess sup_π Y_t^π` 的几乎处处版本，而不是未经版本约定的逐点 supremum。原式 (11) 专指确定开始条件下的标量值；定理 1 的条件上界逐策略几乎处处成立。

这是在新增明确连续时间模型、紧度量动作和可测执行条件下的 verification，而不是从值方程唯一性自动推得的 policy 结论。原文只写“紧”时，本稿的度量/可测结构是新增条件。这里的 supremum 对全部合法非预见策略取值；不能将它改称某个固定共享参数网络类的 supremum，除非另证该类可实现本策略或相应 residual 界。

## 7. 可计算精度合同：连续 ε 策略与不收敛的策略序列

保留第 6 节的**精确接触 Stop/reset**，但 flow 只选 `F^a(V)≥F(V)−ε`。则 `0≤r_f≤ε`、`r_r=r_s=0`。候选与该策略的差在每次 reset 两侧相等，终端差为零。这里直接使用原测度下的差方程

\[
 dD=-[f(V,u^V)-f(Y^\pi,z^\pi)+r_f]dt+\sum_j\Delta z_jdM_j,
 \quad D_{\rm reset,pre}=D_{\rm reset,post},\quad D_\sigma=0.
\]

以 (3) 和 `2|D|r_f≤D²+r_f²`、`2βbar|D| ||Δz||≤2βbar²D²+||Δz||²/2`，对全部分段相加后的 `e^{C_Et}D²` 使用 Itô 公式。`C_E=1+2ρ+2βbar²` 吸收全部二次差项，得到

\[
 |D_t|^2+\tfrac12E_t\int_t^\sigma e^{C_E(s-t)}\|\Delta z_s\|_\lambda^2ds
 \le E_t\int_t^\sigma e^{C_E(s-t)}r_f(s)^2ds
 \le\varepsilon^2(T-t)e^{C_E(T-t)}.
\]

与定理 1 的非负性结合，得到

\[
 0\le V_k(T-t,i)-Y_t^{\pi_\varepsilon}
 \le \varepsilon\sqrt{(T-t)e^{C_E(T-t)}}.
 \tag{12}
\]

因为 reset 差为零，它们不会重新开始物理时钟或重复乘一个完整 `T` 的常数。式 (12) 对 flow 选择是显式近最优界，足以通过 `ε→0` 构造近最优策略族。若数值 Stop/reset 只近似接触，不能继续声称 `r_s=r_r=0`；必须另计接触误差或使用下节的有限网格界。

精确相等判定与可测 selector 是数学执行定义，不声称当前机器程序已经实现。浮点触碰、actor 拟合和时钟调度各自需要实际误差与完整动作记录。

即使值完全收敛，也没有一般的 policy 收敛：单状态、两个完全相同的零收益动作、`g=0` 时，每个策略值都为零。让偶数网格选择动作 1、奇数网格选择动作 2，值始终相同，动作序列却不收敛。若要求 policy 参数收敛，还需要唯一最优/稳定选择等独立条件。

## 8. 整栈半离散贪心策略的显式值损失

现在讨论原 (H)、(I) 定义的有限网格模型，不能把它与真实连续时间 process 无条件等同。令 `hΛbar≤1/2`，每个 flow 减少一个时间层，每个 reset 在同一层减少 fuel，终端链有限。`V^n_k` 是精确网格最优值；`J^{π,h}_{n,k}` 是同一策略自己递归得到的值，不以最优 child 值冒充部署值。

### 8.1 出盒策略仍有全域稳定常数

对任意实向量 `x`，不限制于原盒，令 `d_j=x_j−x_i`、`m=Σλ_jd_j`、`q=Σλ_jd_j²`。有

\[
 \operatorname{Var}_{p_h}(x)/h=q-hm^2\ge(1-h\Lambda)q,
\]
\[
 \sum_jp_j|x_j-p\cdot x|
 \le 2h\sum_{j\ne i}\lambda_j|d_j|
 \le2h\sqrt{\Lambda q}.
\]

因此，虽然盒外导数可以变负，其绝对和仍满足

\[
 \|DG_{h,p}(x)\|_1
 \le1+\frac{2\beta h\sqrt\Lambda}{\sqrt{1-h\Lambda}}
 \le1+C_Gh,
 \qquad C_G=2\sqrt2\,\bar\beta\sqrt{\bar\Lambda}.
 \tag{13}
\]

`q=0` 时直接取梯度 `p`；`Λbar=0` 时取 `C_G=0`。折扣 `γ_h≤1` 不增大该界。故每个固定控制的 `T_h^a` 对**全部有限实向量**具有 `L_h=1+C_Gh` 的 sup 范数 Lipschitz 界。不能把一般 `1+O(sqrt h)` 界乘 `T/h` 次后声称稳定；这里确实用了稀有跳跃 `p_j=hλ_j` 的结构。

### 8.2 真实 policy 的上下误差

全域凹性和在盒内最优 child 处的非负梯度给

\[
 x\le v\in[L,U]^d\quad\Longrightarrow\quad
 G_h(x)\le G_h(v)+DG_h(v)\cdot(x-v)\le G_h(v).
\]

因此按 `n+k` 的无环递归归纳，任意有限网格 policy 的 own 值都不超过 `V^n_k`，即使它的 child 值跌出原盒。这里仍不宣称任意两个盒外向量之间保序。

假设在完整状态/时间/fuel 域上，实际所选动作对精确最优表的 residual 有以下上界：

- 若选 Stop，`V^n_{ki}−g_ki≤ε_s`；
- 若选 flow 动作 `a`，`V^n_{ki}−T^a_{h,ki}(V^{n−1}_k)≤δ_h`；
- 若选 reset `r`，`V^n_{ki}−[V^n_{k−1,J}−c_ki(r)]≤ζ_h`。

终端的实际 Stop/reset 链也满足对应界。用 (13) 比较 actual own child 与最优 child，并用 reset 的 `1-Lipschitz`，得到

\[
 0\le\|V^n_k-J^{\pi,h}_{n,k}\|_\infty
 \le L_h^n(\varepsilon_s+n\delta_h+k\zeta_h)
 \le e^{C_GT}(\varepsilon_s+n\delta_h+k\zeta_h).
 \tag{14}
\]

严格证明是时间/fuel 归纳：Stop 分支误差至多 `ε_s`；flow 分支至多 `δ_h+L_he_{n−1,k}`；reset 分支至多 `ζ_h+e_{n,k−1}`。它们分别不超过 (14) 右端。没有使用部署 policy 的值域假设，也没有把 selected Q 的上界冒作最优值。

若选择器使用各动作的近似 Q，且所有这些 Q 对精确最优 child 表的统一误差至多 `e_Q`，并且实际选择比近似 max 至多少 `η_sel`，则真实一决策 residual 至多

\[
 \delta_{\rm select}\le2e_Q+\eta_{\rm sel}.
 \tag{15}
\]

例如 critic 在盒内且对最优表误差至多 `ε_V`，原费用精确、另有统一算子误差 `η_op`，则可取 `e_Q≤ε_V+η_op`。这必须由完整状态域的误差界或有限完整表验证，训练 loss 或仅 selected reachable 点不替代该条件。实际共享 actor 可以使用 (14)，前提是它的真实动作在这个完整域满足 residual 界；教师标签不会自动使该 actor 满足它。

固定 `T,K`，若 `ε_s→0`、`δ_h=o(h)`、`ζ_h→0`，则网格 own-policy 值与网格最优值之差趋零；再用 `6afc`，其值趋于连续问题的 `V`。这仍是**网格模型 policy 值**的陈述。将网格动作部署到真实连续 process，还需证明该部署对应的每步 law/费用/停止误差；多跳遗漏、反馈时刻、risk scaling 和 terminal/reset 顺序都不能靠值收敛自动略去。

## 9. 与原 6afc 定理的逐条关系

| 原文内容 | 本稿如何使用 | 没有自动继承的内容 |
|---|---|---|
| 有限状态、紧控制、连续系数 | 固定同一模型；为可测选择明确紧度量结构 | 任意真实 encoder 的控制充分性 |
| `βD≤1` 与 `ℓ≤ρU` | 保证候选 `V` 在盒内，候选切线强度合法 | 所有坏策略都留在原盒内 |
| 终端 reset 包络 (B) | 在 `T` 的有限 reset 链精确取得，费用逐次一次 | 禁止终端 reset 的另一业务语义 |
| 盒内 AC 比较/唯一解 | 给候选 `V`，再另做全域单侧 verification | 任意 jump driver 的全域比较 |
| 完整网格值收敛 | 与新增连续控制值身份 (11) 连接 | policy 或网络权重收敛 |
| `ε_s+nη_h+kζ_h` 数值表误差 | 与真实选择 residual、own-policy 稳定界分开 | 用近似最优 Q 代替部署自己的 child 值 |

最强的本稿结论是：在明确的有限 Markov jump/BSDE、紧度量控制、非预见策略与有限 reset 合同内，`V` 既是唯一盒内 QVI 解，又是所有允许策略的连续时间递归 NDU 控制值；无需把坏策略人为限制在原盒内。其关键是每个固定控制的全域凹性与候选处合法的单侧 tilt。

仍未声明的是：当前 Hepta 的 400-word state、固定 16 ticks、固定 `h=1/4,γ=4/5`、真实 hard codec 或共享 projection 梯度已经满足该连续模型；也未证明 foundation tower 可微、原 world law 正确、外部任务权重可以训练，或数值相等接触已在机器上实现。

## 10. 下一有限实验的必要合同

实验应另立 source，不能执行本稿时顺带调用原模型或修改已冻结源。最小目标是验证这条 verification 接口，而不是用局部实验替代定理：

1. 单状态强制负收益 policy：实际 own 值低于 `L`、Stop 最优值为 `0`，保留该负例；核 running fee 只扣一次。
2. 两状态候选切线：包括 `βD=1`、正但很小的 `λ`、零强度通道和盒外负导数点；以完整有理与定向平方根界核单侧切线，不称一般全域单调。
3. 两状态、有终端 reset 的解析线性基准：`β=ρ=ℓ=0`，状态 1 以率 `1` 跳到可 Stop 得 `1` 的状态 2；状态 1 可在终端付 `c=1/2` reset 到状态 2。无 fuel 值为 `1−exp(−τ)`，一单位 fuel 值为 `1−exp(−τ)/2`。实际策略是跳到状态 2 就 Stop，未跳则到终端 reset 再 Stop；不能提前强制 reset 或再扣一次 fee。
4. 同一有限模型的非零 β 小例：若使用数值 ODE/BSDE 必须保存独立验证的值区间与 residual；不能把未受控浮点积分差写成严格增益。
5. 整栈网格 policy：记录所有 state/time/fuel 的真实选择、own child、选项与 residual，独立核 (14)，包括同值 tie 的 policy 不收敛例。费用、外部任务分布与真实转移合同固定。

所有新 actual 和科学运行身份保持 null。实现前需独立 source review；实际值通过自身区间或保存关系检查后才能用于结论。
