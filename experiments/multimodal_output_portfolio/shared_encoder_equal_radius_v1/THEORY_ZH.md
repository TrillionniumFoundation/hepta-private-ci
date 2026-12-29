# 同初态、同名义半径的两方向比较

状态：SOURCE_ONLY。本文和入口只设计一次新的有限菜单；未运行模型、控制求解、区间入口或 H。原 shared_encoder_joint_v1 的 32 次更新、两 seed 中 wrong 终点优于 joint 的结果全部保留。本试验不重新解释为旧四步训练的因果结论。

## 1. 比较对象与来源

固定原 source `18d37de13bcca35c45d7986def90b80283c7268d`。原 `training.py` 定义 loss 为两 train context 的 NDU 值均值的负数，保存的是 `unclipped_loss_gradient`，因此本菜单的上升方向是该向量的负数。原 clip 是正标量，不能改变非零向量方向；本菜单不重新调用 backward、clip 或原 update。

每个 seed 34101、34102 读取原 shared-initial 的完整 80 个 F64 words，并与四臂 step0 的 `parameters_before` 逐 word 对齐。joint 和 omitted_denominator 的梯度均取该同一点。原后续 step1–3 和 final 属于不同参数点；它们不能当作同点方向对照。本入口读取整个原 RESULT 但不使用 eval 梯度或后续梯度构造任何候选。

80 坐标顺序原样保留：trunk.weight 18、trunk.bias 6、z_head.weight 24、z_head.bias 4、alpha_head.weight 24、alpha_head.bias 4。真实 SharedEncoder 是三层 Linear、共同六维 tanh trunk 和 z/alpha 两头；并非 identity driver。

## 2. 半径及浮点候选的精确定义

设原 joint step0 实际落盘前后参数是 θ⁰、θ¹。把每个 F64 word 当作精确 dyadic 实数，定义

\[
R_0=\sum_{i=1}^{80}(\theta_i^1-\theta_i^0)^2,\qquad r_0=\sqrt{R_0}.
\]

不以 `LR * reported_gradient_norm` 替代 R₀。实现先用有理数精确计算 R₀，再按预声明的两个舍入步骤构造 `r0_float = math.sqrt(float(R0))`。四个共同名义半径为 `ldexp(r0_float,-k)`，k=0,1,2,3。理想半径平方 R₀/4ᵏ 同时以精确分数保存。

令各臂保存的 loss 梯度为 ℓ。先精确求 N=Σℓᵢ²，再定义 `n_float = math.sqrt(float(N))`，`scale = radius / n_float`。每个坐标严格执行一次乘法、一次加法：

\[
\widehat\theta_i=\operatorname{RN}\bigl(\theta_i^0+
      \operatorname{RN}(\text{scale}\,(-\ell_i))\bigr).
\]

这里不声称 Python/libm 的 sqrt 已取得正确舍入的独立资格。其实际 binary64 返回值和每个候选 word 都被记录；严格长度诊断来自独立的整数格点界。所有候选各自从 θ⁰ 构造，绝不从上一个半径或另一方向递推。不会再调参数来强行使两臂实际长度相等。

对于任意已保存的非负有理数 x=n/d，令 P=128，

\[
k=\left\lfloor\sqrt{\left\lfloor n2^{2P}/d\right\rfloor}\right\rfloor.
\]

整数 isqrt 给出 k；于是 k/2ᴾ≤√x<(k+1)/2ᴾ。若 k²d=n2²ᴾ，上下端点可取相等。所有整数、乘方和分子分母受固定 bit 与工作帽约束。两个长度区间相减按 `[aL-bU,aU-bL]`，无需浮点 sqrt 宣称严格符号。

每个候选保存精确 Δ=θ̂−θ⁰、精确 ‖Δ‖²、实际浮点 subtraction 的 words、实际长度外向界、与理想半径及名义 F64 半径的长度差界。每个同 seed/半径的方向对保存两臂 ‖Δ‖² 的精确差和长度差外向界。零实际更新保留；零或不可表示的梯度范数使入口失败，不替换方向或扩大半径。

## 3. 瞬时方向定理与不能推出的有限步结论

若真实参数目标 F 在共同初态可微，g=∇F(θ⁰)≠0，则在所有单位方向 d 中

\[
g^T(g/\|g\|)=\|g\|\ge g^Td.
\]

这只是精确梯度的同点、同真实长度、瞬时结论。保存的 joint 向量来自 F64 Torch 和有界近似内层求解；本包没有真实 80 参数梯度误差界，不能把它直接等同 g，也不能用四维 z 偏导区间冒充该误差界。

若另有 ‖g−ĝ‖≤ε，且 dⱼ=ĝ/‖ĝ‖，则

\[
g^T(d_j-d_w)\ge\|\hat g\|-\hat g^Td_w-\varepsilon\|d_j-d_w\|.
\]

若 F 的梯度在两条实际参数线段上都具有同一个 Lipschitz 上界 L，则实际两步满足

\[
F(\theta^0+\Delta_j)-F(\theta^0+\Delta_w)
\ge\hat g^T(\Delta_j-\Delta_w)-\varepsilon\|\Delta_j-\Delta_w\|
 -\tfrac L2(\|\Delta_j\|^2+\|\Delta_w\|^2).
\]

此式不能用只在未量化计划线段上的 L。本菜单不声称 ε 或 L 已校准，不用它接纳结果。实际比较以新端点严格目标界为准，并把长度差原样列出。旧 same-LR 的两个方向长度不同；旧四步结果也包含每步不同 θ、内层策略和非线性曲率，不能由本瞬时定理否定旧负排名。

## 4. 一次新有限菜单的目标语义

2 seeds × 2 directions × 4 radii 产生 16 个候选。每个候选在原四 context 上各进行一次 B=1 的实际 encoder forward，再用原 Profile 和原 `multitarget_control.solve(profile, deadline=...)` 作一次完整控制求解。共 64 forward、64 bounded solve，0 backward、0 FD、0原更新重放。

输入网络的只有原三维 public_observation。law、targets、价格、clock 和偏好参数来自固定 PUBLIC_INPUT；所有 law 的整数权重和均为 20。z 是绝对初态，不额外扣作生成支出；完整 generation 分母和全部风险 covariance 保持原源码。训练和 eval 的两组 context 都保留；eval 是原来已经用过的 eval，不是新 heldout。

新方向双方均使用 B=1。原初态保存的 encoder 输出来自 B=2；底层浮点归约可能依 batch 形状不同而略有变化。这里的严格区间是实际观察到的 dyadic z、alpha、q 对应的实数控制目标，不是实数神经网络输出包围，也不证明整个 θ→网络→目标机器图的严格误差。原初态比较明确以其原保存输出为基准。

## 5. 新端点 P160 以及真实优化值上界

四个 interval core 文件逐字继承已审 P160 原件，仅对新求解返回的 64 个保存端点各作一次包围；共 320 个已有 root center 的残差包围，不新增 root search。完整 20 q、4 z、4 alpha 偏导都保留，但不把这些 28 维偏导称为 80 参数梯度。

固定 profile 下，Q 是 x≥0、yⱼ≥0、Σx+Σyⱼ≤1。原 curve 满足 αL<log2、targets≥0，在全 Q 上的质量效用凹。风险 F 的固定 law 边际下界为

\[
p_i\left(1-\beta\sqrt{\Delta(1-p_i)/p_i}\right)>0.
\]

P160 核逐项检查该严格门、正的 H′ 全域下界、可行 dyadic q 和完整风险；递增凹的 H⁻¹与凹、坐标递增的风险复合，给出固定完整 Q 上的凹目标。

该 Q 的支撑函数为

\[
h_Q(g)=\max\left\{\max_i g_{x_i},\sum_{j=1}^4\max(0,\max_i g_{y_{ji}})\right\}.
\]

第二项包含零，故没有漏掉 STOP/零支出顶点。由凹函数一阶不等式，Γ=h_Q(∇f(q))−∇f(q)ᵀq≥0，且 f(q)≤max_Q f≤f(q)+Γ。区间核的 Γ 上端和真实值 `[L,U]` 因而给 `[L,U+ΓU]`，不需要借用 full20 的 w/16 输入或其 μ。

对新旧端点，保存策略值差在 `[Lnew-Uold, Unew-Lold]`；两个各自固定 q 优化问题的最优值差在

\[
[L_{new}-U_{old}-\Gamma_{old,U},\ U_{new}+\Gamma_{new,U}-L_{old}].
\]

严格优化值上升条件是 `Lnew > Uold + Gamma_old_upper`，不是只与旧浮点 value 比较。八个初态区间取自已经完成的 40-case 原件，不重算。两 context 均值用整数 floor/ceil 外向平均。P160 membership=false 保留为观察，不会调阈值或篡改严格界。

## 6. 保留与接纳范围

固定输出所有半径、方向对、context、train/eval 均值、负差和未决区间。16 个 train 接纳标志只看原两个 train context；不据 eval 选半径、方向或参数，也不自动更新任何模型。历史两 seed 的 wrong 更优终点记录仍在输入绑定件中。

有限新端点的值上升仍只属于这个合成 NDU 任务。z/alpha 报告头可改变所声明的效用模型；它们必须另受真实 rollout、重构或外部评估标定，才能讨论真实生成质量。此入口不提供该校准、训练收益普遍性、共同参数全局最优或真实环境 law 的证明。
