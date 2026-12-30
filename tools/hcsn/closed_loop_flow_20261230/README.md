# 最小有限闭环 HCSN：固定金融读出、显式恢复和完整记忆

本目录声明并实现一个最小的确定性概率神经状态模型：两个 cell，每个有 near、far、recovery 三个概率状态。它用于检查完整闭环的 BP、守恒和收缩。本轮没有原 checkpoint 恢复、训练任务、数据拟合或基础模型质量比较；资格协议通过以前不预先声称数值通过。

此三状态 generator 是本轮明确选择的神经模型，尚未由 He–Xiong 连续扩散自动离散和校准得到。Call/Put 名称指冻结金融核的两类读出特征：Call 来自股权值，Put 使用 first-passage F；后者既不是普通看跌期权价格，也不是新闭环的真实触界概率。两个概率 cell 的耦合 ODE 不等于两条相互作用随机 cell 的精确边际律；后者的相关性尚未闭合。

数学合同继承 [FINITE_NETWORK_CONTRACT.zh.md](../../../research/hcsn_free_boundary_flow_20261230/FINITE_NETWORK_CONTRACT.zh.md)，本目录将其具体实例化。本文的实数结论与有限 F64 检查分开。

## 1. 金融读出只构造一次

features.py 校验并使用已冻结 R11 FullHX：

    BASE = [.08,.02,.23,.6,.27,.01,1.,6.39,61.68]
    active log-distance = (1/8, 1/2)
    A(x) = E(x)/(b + E(x))
    D(x) = F(x,m)
    c = [[A(1/8), D(1/8)], [A(1/2), D(1/2)], [0,1]]

b 是该固定金融参数组的边界。权益 E、未贴现 first-passage F 和归一化后的 c 均保存。恢复状态约定 Call=0、风险特征=1、log-margin=0；活动 log-margin 为 1/8、1/2，仅作诊断，不增加第三反馈通道。

不裁剪异常金融输出；若 b 非正、E 为负、F 或 c 不在合法域，则失败并保留记录。实际 FullHX 构造一次，equity 和 first_hit 各调用两次，连同 source SHA、输出和实际入口计数分别记录。它是固定基函数构造，不是拟合。

**存储的 binary64 数定义本次确定系数**，不是精确金融定价误差包络。c 固定且不对金融参数、边界或距离求导，后续理论只需其存储值在 [0,1]。两个 cell 使用相同 c。

## 2. 完整状态与闭环

概率 p 的 shape 是 (2,3)，记忆 q 的 shape 是 (2,2,3)，依次表示 cell、Call/Put 通道、记忆模态。完整状态有 6 个概率坐标和 12 个记忆坐标。

    y = p @ c                              # (2,2)
    lambda = (1/4,1,4)
    weights = (1/4,1/2,1/4)
    memory_readout[j,c] = sum_m weights[m]*q[j,c,m]
    q_dot[j,c,m] = -lambda[m]*q[j,c,m] + y[j,c]

这是声明的三模态有限谱，每个源 cell/通道都有三项。正权重没有改动原 dq=−λq+input 方程；其 DC 增益是 Σw/λ=25/16，**不是单位 DC**。本次没有声称这三项完成了 Q4 的全时间逼近。H 可带符号，因此经过 H 的有效反馈不自动是正核。

W、H 均为 (2,2,2)，第一维是接收 cell，后二维是源 cell/通道：

    z_i = external_i/4 + bias_i
          + sum_jc W[i,j,c]*y[j,c]
          + sum_jc H[i,j,c]*memory_readout[j,c]
    bias = (1/16,-1/16)

两个通道经同一个标量 z 混合，不称为两个独立 logit 端口。所有源概率和记忆参与反馈；外部输入表固定且不依赖待微分参数。

令 s=σ(z)，转移率为

    u = 1 + s/4               # near -> far
    d = 1 + (1-s)/4           # near -> recovery
    v = d                     # far -> near
    nu = 1                    # recovery -> far
    Q = [[-u-d,u,d], [v,-v,0], [0,1,-1]]

恢复状态的等待时间是 rate=1 的指数分布，不是 Erlang-2 或定长不应期。事件可观察量定义为进入恢复态的连续通量 p_near·d(z)，退出通量为 p_recovery。它们不作为同一步的瞬时反馈项，不产生事件通量的代数环。没有额外 teleport、刷新或隐藏重置边。

基准 W 的 Call 元素为正、Put 元素为负，H 同样设定，并包含非零 self/cross 项。参数域允许符号变化；稳定性来自下面的完整小增益条件，不能仅凭“股权恢复力”的名字推出。

## 3. 可提前检查的域与实数收缩

公开接口要求每行 p0 是存储数意义下精确归一的概率向量，0≤q0_jcm≤1/λ_m，|W_ijc|≤1/16，|H_ijc|≤1/32，|external_i|≤1。c∈[0,1] 且恢复行固定为 (0,1)。因此实数 ODE 的概率单纯形和记忆盒不变，且

    |z_i| <= 1/4 + 1/16 + 4/16 + (4/32)*(25/16) = 97/128.

这些 sigmoid 率对所有有限 z 都合法、光滑、有界。两个初态共享上述完整域。由图本身的行重叠，α(Q)≥1；又因 u+d=9/4，矩阵最大绝对行和范数满足 ||Q(z)-Q(z~)||∞≤|z-z~|/8。

概率差使用 **L1**，不是少一半的 TV 距离。每个固定通道 c 的半振幅为 (max c−min c)/2≤1/2。因此使用两个概率 L1 距离及十二个记忆绝对差构成 14 维比较系统。取 ω_p=1、ω_q=1/λ，完整 Metzler 矩阵满足

    (M*omega)_p <= -1 + 1/64 + 25/1024 = -983/1024
    (M*omega)_q <= -1 + 1/2 = -1/2
    M*omega <= -(1/8)*omega.

model.stability_contract 用 Fraction 构造并核对这个统一参数域的矩阵，不以观察到的轨迹反推稳定域。连续系统的加权距离

    D = max(max_i ||p_i-p~_i||1, max_jcm lambda_m*|q_jcm-q~_jcm|)

在相同外部驱动和相同参数下满足 D(t)≤exp(−t/8)D(0)。这是本实例的充分条件，不是任意 HCSN 的稳定结论。

## 4. 同步旧状态推进及独立离散界

固定 h=T/N。每步先使用同一旧 p、q 和固定表中的 external[k] 构造全部 cell 的 Q 和 y，再同步更新：

    p_next[i] = p_old[i] @ exp(h*Q_old[i])
    q_next = exp(-lambda*h)*q_old
             + [-expm1(-lambda*h)/lambda]*y_old[:,:,None]

这是一阶 old-state exponential Euler；没有使用外部仿射 Q(t) 的 midpoint 二阶合同。平滑输入的收敛检查同时包含外部输入左端冻结和反馈状态冻结两项误差。

此理想实数离散映射也有自己的收缩界。令 D 为旧状态的加权差距，两个 Q 之差的行和为零。Duhamel 分解中的概率行向量乘 ΔQ 后是零和向量，后续 Markov 半群可用 α≥1 收缩。因此

    ||p exp(hQ)-p~ exp(hQ~)||1
      <= exp(-h)*||p-p~||1 + (1-exp(-h))*||Q-Q~||∞
      <= [exp(-h)+(41/1024)*(1-exp(-h))]*D.

记忆每个模态的归一差距满足

    |q_next-q~_next|/(1/lambda)
      <= [exp(-lambda*h)+(1/2)*(1-exp(-lambda*h))]*D.

由于 41/1024<1/2 且最慢 λ=1/4，两类界都不超过

    rho(h) = (1+exp(-h/4))/2 < 1.

故固定步长的理想映射满足 D_k≤rho(h)^k D_0。rho(h)>exp(−h/8)，不能把连续包络直接套到离散轨迹。浮点运算、matrix_exp 和 ODE 参考误差都不由这段实数推导包含；资格中的有限余量分别记录。

## 5. 接口与导数对象

    result = model.trajectory(p0,q0,W,H,c,inputs,duration=T,steps=N)

CPU strided float64，T 是常数 Python float，0<T≤8；N 是固定 Python int，1≤N≤256。c 为 (3,2)，inputs 为 (N,2)，两者必须固定且不要求梯度。存储数采用 128-bit Fraction 输入资源门。

只有公开入口检查初态精确质量；内部浮点状态在一次完整 trajectory 内继续传递，不重验成新的精确概率输入，不做归一化、截断、detach 或输入重新包裹。新张量常数不切断输入图。任意前一次浮点结果不自动满足新调用的精确初态合同。

待微分参数是 p0、q0、W、H。状态布局、λ、权重、bias、金融读出、输入表、T/N 固定。direction_metadata 验证 p0 方向的精确零行和，并给出 q/参数盒内仿射方向的对称半径及两侧可行性；半径不覆盖资源门或后续舍入的可表示性。

reference.py 不导入 core：独立重建 sigmoid、Q、旧读出和记忆链，使用

    dy = dp @ c
    dz = dW*y + W*dy + dH*memory + H*dmemory
    dp_next = dp_old*expm(hQ) + p_old*Frechet(hQ,h*dQ)
    dq_next = decay*dq_old + gain*dy_old

它包含完整状态反馈，不冻结记忆来冒充整网梯度。continuous_rhs 则是另一个 18 维连续物理状态 ODE，不是离散 BP 或连续梯度的 oracle。

## 6. 事前资格与费用记录

三个 BP 案例分别为带完整反馈的平滑输入 N=8、常输入 N=16，以及 W=H=0 的常输入 N=8。T 均为 2。每例有 Call-W、Put-W、H-memory、跨 cell 参数、cell0 初始概率、cell0 初始记忆、六者之和这七类方向。显式验证 cell0 初态对 cell1 最终概率的非零影响；W=H=0 则要求该影响消失。

资格包含：

- 18 个完整状态坐标和组合损失的 BP，对照全部 Fréchet 反馈递推；
- 全轨迹概率质量、合法率图、记忆盒、z 域及瞬时事件通量；
- 每步独立 5×5 上三角指数积分进入/退出恢复量，核对恢复质量收支；
- N=16、32、64 对平滑输入连续 ODE 的一阶时间收敛；
- 两个完整初态，T=8、N=64，对照离散 rho 包络及独立连续 exp(−t/8) 包络；
- 40 个事前拒绝控制，以及源身份、实际入口次数和失败保留。

组合损失是 −log(p0_far)−(1/2)log(p1_far)+(1/64)Σλq²+(1/16)Σy_Put；它只用于导数核对，未进行训练或优化。

正常完成时预期 544 次 Torch matrix_exp、57 次 autograd、448 次独立 expm 和 448 次 Fréchet、64 次 flux block expm、3 次 DOP853。动态 ODE RHS 数按实际入口及 nfev 核对，不人为固定。金融核构造与输出求值费用单列。包装器按函数入口记录尝试/完成，包括拒绝或异常路径，并在 finally 恢复；原生内部 kernel 和所有标量算术没有逐项计数。

误差门、固定输入、方向、收敛阶区间、输入域和费用口径由 PROTOCOL.json 预声明。所有失配原样保留，不因首次结果改门槛或删案例。实际依赖版本预检并记录，不把未经依据的精确版本号新增为模型限制。执行前回执和结果中的版本须一致，否则记录执行审查失败；本轮不继承旧任务的 Torch 2.9.1 硬门。

仅在源和协议完成独立审查并冻结后，按操作员选定的 HeptaRuntime 环境进行一次资格；没有自动调参或重复跑到通过的循环。计算优先考虑 Colab，环境安排与数学源冻结分开记录。

本例的完成不等于连续空间 HX 神经 PDE、随机联合过程、阈值相变或大模型训练优势的完成证明。它提供一个可以独立检查的有限闭环计算对象。
