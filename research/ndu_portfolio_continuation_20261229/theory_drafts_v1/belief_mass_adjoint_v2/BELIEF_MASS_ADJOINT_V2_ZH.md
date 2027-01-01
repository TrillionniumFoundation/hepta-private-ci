# 联合质量坐标上的 belief–NDU 梯度与零支持边界 V2

状态：SOURCE_ONLY，V2 独立差异审阅待完成。本文推导固定有限联合模型内的训练导数和连续性界，没有执行模型、自动微分、有限差分、滤波或数值求根。V1 及其包含一个正则性阻断的完整审阅原件保留；V2 区分固定参数与参数共同变化的零支持极限。

## 1. 直接训练初值与动态核时的缺口

encoder 给出隐藏初态分布 b，受控 HCSN/cell 模型给出联合核 K_a(x,x′,y)，y 是下一可见状态与新观察的联合标记。动作、观察日程、终止与费用单位固定。对于一个已声明动作，定义联合质量向量

\[
m_y(x')=\sum_x b(x)K_a(x,x',y),\quad
q_y=\mathbf1^\top m_y,\quad b_y=m_y/q_y\quad(q_y>0). \tag{1}
\]

每份 m_y 非负，Σ_y q_y=1。同一素材的各模态不被拆成独立似然。

直接微分 b_y 出现 1/q_y。后验的逐路径导数可能很大，但进入 NDU 的目标是带联合概率的 continuation 矩。应先组合这些矩，再推导其伴随；不能把极小 q 截成零来消除分母。

令 v_y(b,θ)∈[-M,0] 为同一已冻结语义下的 continuation 函数，θ 为实际正在改变的参数。允许 v 有显式 θ 依赖，目标偏好参数 M、ρ、λ、β 固定。v 不是隐藏状态值的任意平均，也不是当前目标标签。若 v 来自策略递归，动作切换、clip、reset 与支持变化均需要各自的边界处理。

## 2. 一阶与二阶矩的质量坐标导数

对非负向量 m，记 q=1ᵀm。定义 perspective 函数

\[
P_v(m,\theta)=
\begin{cases}q\,v(m/q,\theta),&q>0,\\0,&q=0.\end{cases} \tag{2}
\]

在 q>0 处，假设 v 在当前 (b,θ) 的共同邻域具有关于 (b,θ) 的联合 C¹ 扩展。记 g=∇_b v、r=∂_θv（后者固定 b）。对可微参数路径 θ(t) 及 m(t)，

\[
\dot q=\mathbf1^\top\dot m,\qquad
\dot b=(\dot m-b\dot q)/q.
\]

代入 \(\dot P_v=v\dot q+q(g^\top\dot b+r^\top\dot\theta)\) 得

\[
\dot P_v=
\underbrace{[g+(v-b^\top g)\mathbf1]}_{\psi_1}^{\top}\dot m
+q\,r^\top\dot\theta. \tag{3}
\]

式 (3) 没有除以 q 的系数。需要计算 b=m/q 来评价 v 与 g，但不需要先形成含 1/q 的后验 Jacobian，再依赖浮点抵消。

同理，对于第二矩 \(P_{v^2}=qv^2\)：

\[
\dot P_{v^2}=
\underbrace{[2vg+(v^2-2v\,b^\top g)\mathbf1]}_{\psi_2}^{\top}\dot m
+2qv\,r^\top\dot\theta. \tag{4}
\]

这些系数不依赖 v 在 simplex 法向方向的扩展选择。若 g 替换为 g+c1，则 bᵀ1=1 使 ψ₁、ψ₂ 均不变，因此导数只使用 simplex 上的切向信息。

若 |v|≤M、||g||∞≤G，则

\[
\|\psi_1\|_\infty\le M+2G,\qquad
\|\psi_2\|_\infty\le M^2+4MG. \tag{5}
\]

在 critic 导数有共同界时，质量坐标的系数不因 q趋零而含显式的1/q发散。这不声称 posterior 本身具有统一逐路径导数界，也不替代 critic 导数的实际验证。

对于全部已声明分支，

\[
\mu=\sum_y P_{v_y}(m_y,\theta),\qquad
s_2=\sum_y P_{v_y^2}(m_y,\theta),\qquad
\nu=s_2-\mu^2\ge0. \tag{6}
\]

其导数由 (3)–(4) 求和。每个 v_y 都必须是同一完整 critic 对后继 (s′,b_y) 的值，不能在两个矩里使用不同 critic 或 mask。

## 3. 从联合质量梯度进入 NDU

固定本项目的目标

\[
h(u)=(1+\rho)u+\lambda\log\cosh u,\quad
z=\mu-\beta(\sqrt{1+\nu}-1)-c,\quad
U=\operatorname{clip}_{[-M,0]}h^{-1}(z),
\]

其中 ρ>λ≥0、β≥0、βM≤1、c≥0。令 w=h^{-1}(z)、s=√(1+ν)。在 clip 不活跃且当前参数路径可微时，

\[
\dot U=
\frac{(1+\beta\mu/s)\dot\mu-\frac{\beta}{2s}\dot s_2-\dot c}
{1+\rho+\lambda\tanh w}. \tag{7}
\]

证明是对 ν=s₂−μ² 和 h(w)=z 作链式求导。分母至少1+ρ−λ>0。式 (7) 是固定目标的导数，不允许为了提高报告值而同时修改 β、M、时钟或观察日程。

若 w严格小于−M，clip 的导数为0。对一般标量 clip，w严格大于0时也为0；在这里的合法非正 continuation 与非负费用下，w>0不会发生。边界 w=−M 和 w=0 的单侧方向导数分别为 max(0,\(\dot w\)) 与 min(0,\(\dot w\))，一般不能使用一个与方向无关的 Jacobian。

令 \(a=(1+\beta\mu/s)/h'(w)\)、\(d=-\beta/(2s h'(w))\)。在内部光滑区间，质量向量的伴随为

\[
\overline m_y=a\psi_{1,y}+d\psi_{2,y}. \tag{8}
\]

显式 continuation 参数项为 Σ_y q_y(a+2dv_y)r_y，费用项为 −∇_θc/h′(w)。把 (1) 求导，

\[
\dot m_y(x')=\sum_x \dot b(x)K_a(x,x',y)
+\sum_x b(x)\dot K_a(x,x',y). \tag{9}
\]

因此可先把 (8) 拉回 b 与 K，再通过实际 encoder/HCSN 的已验证导数拉回 θ。约束 b 与 K 归一化的参数化必须参与该链式法则；不能在自由坐标上修改概率后跳过归一化或真实生成律。

## 4. 零质量处的方向导数

由于 |v|≤M，有 |P_v(m)|≤M||m||₁，所以 (2) 在 m=0 连续。连续不代表有单一梯度。

固定 θ，取非负方向 d，Q=1ᵀd。对 t≥0，

\[
P_v(td)=
\begin{cases}tQ\,v(d/Q),&Q>0,\\0,&Q=0.\end{cases}
\]

故原点的单侧方向导数为

\[
D P_v(0;d)=Q\,v(d/Q). \tag{10}
\]

对一般可行路径，以下条件必须分别陈述，不能把逐变量连续性当作联合连续性。统一假设邻域内 |v|≤M，且 t↓0 时 m(t)≥0。

**固定参数。** θ=θ₀ 不变，m(t)=td+o(t)。若 Q>0，则 q(t)/t→Q、b(t)→b₀=d/Q；只要 v(·,θ₀) 在 b₀ 连续（第5节的 Lipschitz 条件足以保证），就有 P_v(m(t),θ₀)/t→Qv(b₀,θ₀)。

**精确射线与变化参数。** m(t)=td、Q>0、θ(t)→θ₀ 时，b(t)=b₀ 恒定；此时仅要求 v(b₀,·) 在 θ₀ 连续，便得到同一极限。

**质量与参数共同变化。** m(t)=td+o(t)、Q>0、θ(t)→θ₀ 时，要求 v 在 (b₀,θ₀) 联合连续。一个可核验的充分条件是：θ₀ 邻域内 v(·,θ) 有统一 belief-Lipschitz 常数 L₀，且 v(b₀,·) 在 θ₀ 连续。确实，
\[
|v(b(t),\theta(t))-v(b_0,\theta_0)|
\le L_0\|b(t)-b_0\|_1+
|v(b_0,\theta(t))-v(b_0,\theta_0)|\to0.
\]
从而 P_v(m(t),θ(t))/t→Qv(b₀,θ₀)。在这些条件下，变化参数对新生分支没有额外一阶项；结论依赖正确的联合极限，并非仅靠 q=O(t) 就能得到。

**零方向。** 若 Q=0，非负 d 只能为0，m(t)=o(t)。统一有界性直接给 |P_v(m(t),θ(t))|/t≤M||m(t)||₁/t→0，无须定义 d/Q。对于 P_{v²}，同一证明适用，统一界改为 M²。

**共同正则性不可省略的反例。** 取两状态 x=b₁∈[0,1]、θ≥0，以及 0≤φ≤1、支撑包含于[-1/2,1/2]、φ(0)=1的光滑 bump。令 θ>0 时 v(x,θ)=−φ((x−θ)/θ²)，θ=0 时 v(x,0)=0。每个固定 x 下 v 对 θ 在0连续；每个固定 θ 下 v 对 x 光滑且有有限 Lipschitz 常数；所有值均在[-1,0]。这些 Lipschitz 常数在 θ→0 时没有共同界。取 m(t)=(t²,t−t²)、θ(t)=t，0<t<1，则 q=t、b₁=t、d=(0,1)，但 P_v(m(t),t)=−t，而基点 Qv(d/Q,0)=0。第二矩为+t，同样不满足错误的基点延拓。加入质量1−t、continuation恒0的另一个分支，取 β=λ=c=0、ρ=1，得到合法 NDU U(t)=−t/2。这是 V1 共同变化路径假设不足的反例；原稿和独立审阅均保留。

**反例。** 在两隐藏状态上取 v(b)=−b₁²，M=1。沿 e₁、e₂、e₁+e₂ 三方向，式 (10) 分别为 −1、0、−1/2，不具有线性可加性。因此无法由一个固定向量同时表示全部可行方向的梯度。

可把该例嵌入完整归一化的两观察模型：新分支质量 m_y(t)=td，另一分支质量为1−tQ、continuation恒为0，t足够小时非负。取 β=λ=c=0、ρ=1，则 U=μ/2。三个方向的 NDU 单侧导数分别为 −1/2、0、−1/4。clip 在可行方向上给出同样结果。零支持分支若被自动微分代码直接删除并给零梯度，会丢失第一和第三方向的真实一阶贡献。

P_v 在原点具有对所有非负方向共同的线性导数，当且仅当 v 在 simplex 上是一个仿射函数：若导数为 aᵀd，取 Q=1 得 v(b)=aᵀb；反向代入立得。simplex 上的常数项可以吸收到 a 中。

即使 v 是非恒定仿射函数，v² 通常不是仿射函数，所以风险项所需的 P_{v²} 仍可能没有共同线性导数。只有第一矩的线性化不够。

支持新生必须已经包含在声明的结果字母表、continuation 与完整策略合同中。实际观察到原精确模型判为 q=0 的结果时，现有 core 仍返回 SUPPORT_MISMATCH；式 (10) 不授予继续执行或填补未知未来结果的权限。

## 5. 无最小分支概率的连续性界

固定 θ。假设每个 v_y 在 simplex 上以 L 为共同的 l₁-Lipschitz 常数，且 |v_y|≤M。对非负 m、m̂，设 q≥q̂。两者质量均正时，

\[
qv(b)-\widehat qv(\widehat b)
=(q-\widehat q)v(b)+\widehat q[v(b)-v(\widehat b)].
\]

又因为

\[
\widehat q\|b-\widehat b\|_1
=\|(m-\widehat m)-(q-\widehat q)b\|_1
\le\|m-\widehat m\|_1+|q-\widehat q|
\le2\|m-\widehat m\|_1,
\]

所以

\[
|P_v(m)-P_v(\widehat m)|\le(M+2L)\|m-\widehat m\|_1. \tag{11}
\]

若一个质量为零，直接用 |P_v(m)|≤M||m||₁ 即得同样结论；交换两者覆盖 q<q̂。由于 v² 的 l₁-Lipschitz 常数不超过2ML，还得到

\[
|P_{v^2}(m)-P_{v^2}(\widehat m)|
\le(M^2+4ML)\|m-\widehat m\|_1. \tag{12}
\]

对于两份总质量均为1的联合质量表，记 D_m=Σ_y||m_y−m̂_y||₁。由 (11)–(12)，

\[
|\mu-\widehat\mu|\le(M+2L)D_m,\quad
|s_2-\widehat s_2|\le(M^2+4ML)D_m.
\]

两份均值都在[-M,0]，且两个方差非负，因此

\[
|\Phi-\widehat\Phi|
\le (1+\beta M)|\mu-\widehat\mu|
+\frac{\beta}{2}|s_2-\widehat s_2|
\le A_{M,L}D_m,
\]
\[
A_{M,L}=(1+\beta M)(M+2L)+\tfrac{\beta}{2}(M^2+4ML). \tag{13}
\]

若另有同一 simplex 上的两个 critic 族 v、v̂，均在[-M,0]且 max_y sup_b|v_y(b)−v̂_y(b)|≤ε_v，以及非负费用 c、ĉ，则

\[
|U(m,v,c)-U(\widehat m,\widehat v,\widehat c)|
\le\min\{M,C_0[A_{M,L}D_m+\varepsilon_v+|c-\widehat c|]\},
\quad C_0=(1+\rho-\lambda)^{-1}. \tag{14}
\]

证明先固定 v 比较质量，使用 (13)；再固定 m̂ 比较 v 与 v̂。第二步使用既有 NDU 盒内 sup-norm 1-Lipschitz 性，故只需 ε_v，不必把它再次放大成两个矩的粗界。最后应用逆函数与 clip 的 Lipschitz 性。L 只需覆盖第一步固定的 v 族。

已发布 approximate-belief 稿给固定有限任务的策略值一个 TV-Lipschitz 常数 Λ_m 时，可取 L=Λ_m/2 用于此处的 l₁ 范数。这个常数只属于相应的同任务模型和已声明 critic，不能自动移植到任意神经 critic。

由 (1) 和所有核行精确归一化，

\[
D_m\le\|b-\widehat b\|_1+
\sup_x\|K_a(x,\cdot,\cdot)-\widehat K_a(x,\cdot,\cdot)\|_1. \tag{15}
\]

证明是在 bK−b̂K̂ 中加减 b̂K，逐项取绝对值，使用 K 行和1和 b̂ 的凸组合。若初值 TV≤δ₀、联合核逐行 TV≤η，则 D_m≤min(2,2δ₀+2η)。此处需要同一动作含义、隐藏空间和联合观察字母表；参数名相同不能代替这些条件。

## 6. 动作切换与完整训练目标

对有限动作集合，设每个 F_a(θ) 连续并在方向 d 上有单侧导数。令 V(θ)=max_a F_a(θ)。则

\[
D V(\theta;d)=
\max_{a\in\arg\max F(\theta)}D F_a(\theta;d). \tag{16}
\]

证明：若存在非最大动作，它们与最大值的有限个正差有正的最小值；连续性使这些动作在足够小邻域内仍不能胜出。若全部动作均达到最大值，直接进入下一步。对剩余有限个最大动作使用各自的一阶展开，余项的最大值仍为o(t)，即得 (16)。唯一严格最优动作存在时，可使用该动作的局部导数；平局时不能平均各梯度冒充 (16)。

同一理由适用于有限完整反馈策略集合，但不会降低其枚举复杂度。实际优化器只找到局部候选时，式 (7)–(16) 不证明已取得全部参数或全部连续 allocation 的全局最优。

训练接入顺序是：保留实际可见 encoder 输入和版本；计算共同联合质量 m；正质量分支按 (3)–(8) 评价完整后继 critic 和伴随，支持新生则沿已声明可行方向使用 (10)；沿 (9) 传到 encoder 和受控动态核；分别处理 clip、策略平局、reset 与支持新生；最后用真实生成分布的误差与改进门接受或拒绝参数更新。

解析 HCSN flow 导数只能提供 (9) 中相应的局部链式项。实际 first-passage/reset 的事件时刻敏感性、跨cell反馈及全图数据依赖仍须由其各自的模型证明和实现验证。本文没有将解析流直接等同于完整训练解。

预测分布 Q 下的目标导数不自动等于物理生成分布 P 下的改善。Law V2 的共同覆盖、完整成本和新旧策略误差门继续适用；对物理参数或 encoder 变化复用旧数据还需要有效的生成律传输条件。

## 7. 固定后继资格范围

下一次实现资格应预先固定有限联合质量、共同 critic 及其独立导数、正支持与极小正支持、支持新生方向、clip边界和动作平局。正支持处将质量伴随与独立链式式子核对；支持原点采用 (10) 的单侧方向真值，不能以中心差分跨出非负质量域。

本稿只给完整数学公式和纸面反例，没有新增算法入口或实际资格。所有零支持状态语义、失败费用、观察时序、自然校准与全图 HIA 状态均保持各自原证据。

## 项目依据

- BELIEF_NDU_CONTROL_V2_ZH.md，Git blob c3e0a47dd9a98e20e4b3cde8fe540c7945df2c4b：联合质量、后验与同一完整 critic 的矩。
- APPROXIMATE_BELIEF_POLICY_V1_ZH.md，Git blob 36dd6d06d6e052bb40f1338fed2f9a1a860999c2：有限共同任务的 belief TV 界及无最小概率分母的路径误差界。
- LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md，Git blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e：物理生成律与预测律的区别、校准与真实改进条件。

以上三篇原文已完整阅读。本文的质量坐标伴随、零支持方向反例、perspective 连续性界和组合推导为新增纸面工作；新稿尚待独立审阅。
