# R1 固定注意力下的局部可塑性：精确条件与量化边界

状态：设计期推导；没有新数值资格、HIA 或模型执行。这里证明的是指定输入域和指定 Reader 算术下的条件结论，不是全 Hepta 的学习/稳定性证明。

## 1. 对齐实际普通 Reader

Q=2^24，Δ=1/Q。X 的 n=16 行、d=12 列全部有效，整数各坐标 |X_ij|≤floor(Q/48)，所以 Σ_j|X_ij|≤Q/4。以 x_i=X_i/Q 表示精确量化输入。

query/key 固定，value/local 为待学向量 v,l，bias 为 b。所有向量系数的合法域包含 [-1,1]，而本协议 Q/K 实际取 ±1/2；b∈[1/4,3/4]。实际生产 dot 是完整 i128 点积后 nearest-even 舍入，再 clamp 到 [-8Q,8Q]，不能用“逐乘积舍入”替代。

对固定输入 X 与固定 Q/K，从真实 Reader 算法得到整数：

    q_i = RNE(Σ_j Qw_j X_ij / Q)
    k_i = RNE(Σ_j Kw_j X_ij / Q)
    s_ik = clamp(RNE(q_i k_k / Q), -Q, Q)
    d_ik = 1 + min(floor(|time_i-time_k|/100000), 1000000)
    W_ik = floor((Q+s_ik)/d_ik),  k≤i
    a_ik = W_ik / Σ_{r≤i}W_ir

空间坐标为零，因此 Multimodal 距离只剩上述时间项。所有 row 均 unmasked；不把 masked count 或 bidirectional 混入本版。

有 |q_i|,|k_i|≤Q/4，所以 |s_ik|≤Q/16；本版距离≤25，因此 W_ik>0，分母严格正。这里依照实际整数 Q/K 运算定义 W，之后的数学把 W 当固定数据；不是对未量化 Q/K 的 softmax 求导。若未来学习 Q/K，本节梯度与强基线不再覆盖它们。

实际可塑性前向为：

    V_i = RNE(Σ_j v_j^int X_ij / Q)
    L_i = RNE(Σ_j l_j^int X_ij / Q)
    R_i = RNE(Σ_{k≤i} W_ik V_k / Σ_{k≤i}W_ik)
    M_i = trunc_toward_zero((R_i+L_i)/2) + b^int
    S = RNE(Σ_i M_i / n)

所有原 ±8Q clamp 在本域中不活跃。必须保留 M_i 的 toward-zero 和其他位置 nearest-even 的区别。V/L/R 在 [-Q/4,Q/4]；M_i、S 在 [0,Q]。所以真实 s_Q=S/Q 是合法概率形状的数，未声明其已经过统计校准。

## 2. 精确实数局部信用

在固定量化 W 的条件下，构造连续 affine surrogate：

    μ_i = Σ_{k≤i} a_ik x_k
    φ_v = (1/(2n)) Σ_i μ_i
    φ_l = (1/(2n)) Σ_i x_i
    φ = (φ_v, φ_l, 1)
    f_θ(X) = θ·φ = v·φ_v + l·φ_l + b

它的 eligibility 可沿行正向累计：
E_v(0)=E_l(0)=0，
E_v(i+1)=E_v(i)+μ_i/(2n)，
E_l(i+1)=E_l(i)+x_i/(2n)，
E_b=1。
标签只在窗口末端提供。这个有界积分状态没有声称自己收缩；一般积分器的自保持增益为1，不能拿旧异步小增益定理把它说成 q<1。固定16行后显式 reset，输入受限，因此这里的有界性来自有限 horizon 和幅度约束。

φ 就是该特殊 affine surrogate 对 θ 的精确导数，不需要通过冻结 attention、encoder 或时间展开做 reverse pass。它仍依赖完整 causal attention 的前驱行；“head-local credit”不等于空间完全局部通信。最小实现仍保留/访问整个16×12 source，以及 query/key 等工作状态；200B eligibility 不是整体存储。

由于 convex weights，||φ_v||_1≤1/8、||φ_l||_1≤1/8。故
||φ||_2²≤1+2(1/8)²=33/32。
对本代固定 parent θ_ref，batch 目标

    F_B(θ) = (1/(2|B|)) Σ_{z∈B}(f_θ(z)-y_z)²
             + (λ/2)||θ-θ_ref||²,  λ=1/1024

在 box K=[-1,1]^24×[1/4,3/4] 上凸且 L-smooth，L≤33/32+1/1024=1057/1024。
θ_ref 是本代实际采用的完整 parent，不根据当前 batch 改变。新 batch 对应不同 F_B；一个 batch 下降不推出整个训练集、V 或 E 下降。

## 3. 原 Reader 与 surrogate 的偏差

每次 value/local dot 的舍入误差≤Δ/2。relation 的归一化非负权重不会放大 value 舍入误差，再加自己的 nearest-even，因此 relation 偏差≤Δ。mixed 的除2与 toward-zero 再产生≤Δ/2。所以每行 mixed 偏差≤(Δ+Δ/2)/2+Δ/2=5Δ/4。最终行平均再 nearest-even，得到

    |s_Q(X;θ)-f_θ(X)| ≤ 7Δ/4.

上述界对整个 K 一致；没有省略中间 clamp，前面已证明它们不活跃。f 和 s_Q 都在[0,1]，标签y∈{0,1}。半平方目标的真实版本 F_Q,B 与 F_B 因此满足

    |F_Q,B(θ)-F_B(θ)| ≤ 7Δ/4,

同一个正则项不贡献这项误差。Brier 使用未乘1/2的平方，所以对应偏差上界是7Δ/2。这个 uniformly bounded 误差不让整数函数变成可微函数；逐网格的实际效用仍须用普通 Reader 读取，不能叫精确整数梯度。

## 4. HIA eligibility 与梯度的声明量化

冻结如下顺序：

    μhat_ij = RNE(Σ_k W_ik X_kj / Σ_k W_ik)
    φhat_vj = RNE(Σ_i μhat_ij / (2n))
    φhat_lj = RNE(Σ_i X_ij / (2n))
    φhat_b = Q

输出仍表示 Q24。相对上节 exact rational φ，value 每坐标误差≤3Δ/4，local≤Δ/2，bias为0，故
||φhat/Q-φ||_2≤sqrt(39)Δ/2。

每个例子的残差来自真实 Reader 的 S-yQ，而不是 HIA 自己替换的预测。先 nearest-even 每坐标 residual×eligibility/Q，再对16例整数和除16 nearest-even，再计算并 nearest-even λ(θ-θ_ref)，最后相加；λQ=16384精确。所有调用/输出必须对同一 parameter/source/batch 绑定，旧结果不能挪给另一个版本。

令 ĝ 为上面整数梯度向量表示的实数，g=∇F_B(θ)。由 |s_Q-y|≤1、||φ||≤sqrt(33/32) 得保守界：

    ||ĝ-g||₂
      ≤ [ (7/4)sqrt(33/32) + sqrt(39)/2 + (3/2)sqrt(25) ] Δ
      =: ε_g.

最后一项覆盖 per-example product、batch mean、regularizer 三次每坐标≤Δ/2的舍入。若实现改变舍入顺序、累积精度、batch大小或 regularizer，必须重新审此界，不能套现成常数。被消融的 last-row/shuffled credit 不满足这个 approximation bound。

## 5. 投影、稳定性与有限编辑充分条件

主更新固定 η=1/2：

    θ+ = argmin_{z∈K∩ΔZ^25} ||z-(θ-ηĝ)||².

矩形网格可逐坐标 nearest-even 后夹到明确整数端点；ties固定偶数。实现要生成新参数材料，不能修改正在使用的 θ。因此任何更新/长训练均保留在K，全部真实输出在[0,1]。这是闭域和数值有界保证，不是任务改进、单一最优点收敛或 general RSI stability。

令 d=θ+-θ。因为当前 θ 本身是合法 lattice competitor，精确最近点性质给出
ĝ·d≤-||d||²/(2η)。
和 smoothness 合并：

    F_B(θ+) - F_B(θ)
      ≤ -(1/(2η)-L/2)||d||² + ε_g||d||.

在η=1/2、L≤1057/1024时，正系数至少991/2048。再加入两个端点的真实量化目标误差：

    F_Q,B(θ+) - F_Q,B(θ)
      ≤ -(991/2048)||d||² + ε_g||d|| + 7Δ/2.

因此当
(991/2048)||d||² > ε_g||d|| + 7Δ/2
时，对该固定 batch 的真实半平方+正则目标有严格下降的充分条件。它不是必要条件；若不成立，不能断言没有改善。d=0、LSB盲区、不同batch、模型外Q/K变化不受严格下降结论保护。本版不为每一步额外读取全数据以强行满足此式；真实采用由独立V门决定。

连续无量化 projection 可得更强的1/η系数，但对非凸 lattice 不能直接引用那个变分不等式。这里有意使用仅依赖“θ也可选”的保守1/(2η)，避免把连续投影定理不加条件套到离散更新。

若与未量化 ideal projected step比较，box projection非扩张和坐标舍入还给出
||θ+ - Π_K(θ-ηg)||₂ ≤ η ε_g + sqrt(25)Δ/2。
这个一步界可用于实现核对；跨训练步累积需另用相同输入/参数规则，不能把所有真实学习轨迹宣称收缩。

## 6. 算术资格必须验证的范围

输入域使 dot 完整绝对和≤Q²/4；固定16行下 W总和≤17Q，weighted value绝对和≤17Q²/4，weighted source单坐标绝对和≤17Q²/48。这些数学量均远小于u64/i64上限，但 signed 编码的 P/N 中间量仍需逐表达式证明，不能只证最终量而宣称机器算术安全。

旧 B3 两状态核的偏置技巧只可作实现参考；新 kernel 的 actual ABI/source/library 独立版本。禁止直接把三个Q24整数相乘再塞u64（Q³=2^72）；用本节固定的逐阶段舍入和已证界。输出先全部算完并校验，再唯一写出；输入错误保留所有输出原字节。该零写合同不声称断电、非法指针、重叠缓冲或并发原子。

最小资格需覆盖：
1. 与独立 signed 整数定义逐字一致，外加 Fraction 的真实固定W/φ/误差界；不要两边共用同一舍入函数。
2. 正负LSB、nearest-even正负ties、mixed toward-zero、box端点、所有零/全部非零行、最远时间距离。
3. 原 Reader S 与独立原始Q24前向一致；score→Sparse activation恒等路径真实检查。
4. 错长度/schema/形状/非法mask/参数或值越界、批结果来源不一致，完全零候选/零提交。
5. 至少一个实际候选改变原参数，完整普通 Reader输出随之变化；下降失败同样保留，不能只筛好例子。
6. 最小资格的数据与公开任务T/V/E隔离，不通过扫描“找到好seed”改科学协议。

本文件不给未来测试的预先PASS或预计精确数量。资格源码和案例固定后再独立审、构建、首次执行；失败版本不可覆盖。

## 7. 什么仍然不能由这组公式推出

固定 attention 的 affine class 让 exact local gradient 和强凸优化对照成立；它没有解决深层、跨cell、参数相关input、可塑Q/K、改变router或persistent MEM的信用。当前积分式 trace 的作用也不等于 gBTSP plateau机制已经实现。没有全系统自修改定理，没有跨任务泛化保证，更没有量化程序逐点导数与实数 trace 的普遍等价。

要研究真正 recurrent LEARN，后续应回到 E[t+1]=J[t]E[t]+B[t]，并把传入参数相关输入与跨cell影响纳入；对角近似误差、稳定性和成本重新匹配。不能用本片25参数成功作为这些未实现路径的代替证据。
