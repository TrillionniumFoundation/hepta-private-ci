# 真实 QVI 控制树上的固定递归效用与完整梯度

本切片只新增效用递归及其 adjoint。原 all8 编码器、ResetDeposit 初态、400 坐标完整群体状态、A/B 驱动的每段 16 个真实 QVI tick、共享 actor/双输出 head 均按 [47f47a9 冻结版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47f47a91152ccacad4de113a776370326c1e2c13/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225) 复用，逐文件核对其首次资格所绑定的 SHA。没有新建通用 tanh 动力学代替 Hepta。

这里给出可训练的**固定有限情景递归效用**，不是一般连续 NDU/FBSDE 的精确离散化。温度、终端 reward、价格、深度与 actor 信息类在资格前固定；不通过调整温度把新旧数值差异称为效果提升。当前仅允许人工资格，不授权新的真实数据训练，也不改旧 16/32 模型协议。

## 1. 状态、信息与账本

输入为半遮挡的 64 像素观测，编码成 5 维 held input；初态 adapter 和 encoder 各计算一次。物理 carry 为每 cell 的 boundary、40 active、8 age 与 escape，共 400 个存储坐标，8 个质量约束下内在维数为 392。每次选择 A/B 后，完整 carry 沿既有算子推进 16 tick；两次 refinement 后强制 Emit。

Actor 只读取当前 8 个归一化 boundary、5 维已编码观测、generation/budget 两项，共 15 列。它不能读取标签、缺失像素真值、完整未来轨迹或 reward。完整物理状态是 Markov carry，但 actor 使用严格更小的信息类；不能据此声称求得全状态无约束最优策略。

| 项目 | 实际抽象费用 |
|---|---:|
| 根 encoder | 1，整条路径一次 |
| Continue | actor 1 + 16 tick = 17 |
| Emit | actor 1 + 两个 decoder 2 = 3 |
| 动态 0/1/2 次 refinement | 4 / 21 / 38 |
| 静态绕过 0/1/2 次 refinement | 3 / 19 / 35 |

单位价格固定 \(c=0.0005\)。这些是注册的抽象操作数，不是测得的 FLOPs、MAC 或时延。当前训练 evaluator 枚举全部分支，因此训练耗费与实际 lazy inference 路径费用分别记账。静态绕过必须调用既有 `infer_static`，不能执行 actor 后再把费用删掉。

每个离线情景 \(i\) 包含可见输入及监督 target。效用可以用这个固定情景的 target 计算 reward，但 actor 的函数签名和 forward 图没有 target。本文的节点 \(V_{iv}\) 是**离线情景条件值**，不能直接作为推理时可读的带标签 critic。对真实分布中“给定同一可见输入后，未知标签/缺失内容仍有条件随机性”的更一般问题，按可见 filtration 构造递归效用还须对相应条件目标分布或信念积分；本切片没有解决该额外建模问题。

## 2. 固定递归定义

定义 \(\mathcal C_\kappa(p,q)=-\kappa^{-1}\log\sum_a p_a e^{-\kappa q_a}\)，\(\kappa>0\)。终端 token 是实际 10 类 categorical law，32 缺失像素由 sigmoid 生成，32 可见像素直接复制。先组成 reward，再对 token 事件求和：

\[
G_{ivk}=\tfrac12\mathbf1\{k=y_i\}+\tfrac12(1-\mathrm{MSE}_{64,iv}),\quad
T_{iv}=\tfrac12(1-\mathrm{MSE}_{64,iv})-\tfrac14\log[(1-p_{iv,y_i})+e^{-2}p_{iv,y_i}].
\]

不能用“正确类别概率”直接替代已实现 token 的 0/1 原子后再取指数；上式已经准确积分这两类正确/错误事件。标签仅出现在离线的 \(T\) 计算。

对节点 \(v\)、generation \(g\) 固定

\[
Q_{iv,E}=T_{iv}-3c,\qquad Q_{iv,A/B}=V_{i,v(A/B)}-17c,
\quad V_{iv}=\mathcal C_{\kappa_g}(\pi_{iv},Q_{iv}),
\quad (\kappa_0,\kappa_1,\kappa_2)=(4,2,1).
\]

深度 2 只有 Emit，因此此处 \(\kappa_2=1\) **没有任何值或梯度作用**。不可展平的有效变化来自深度 1 的 \(\kappa_1=2\)。最终目标为

\[
J=-\tfrac14\log\left[\tfrac1n\sum_i e^{-4(V_{i\emptyset}-c)}\right],\qquad L=-J.
\]

\(\gamma=\beta=1\)，没有熵奖励。root 的 encoder 费仅扣一次；停止时间随机的费用已通过每条边进入对应 \(Q\)，不能改成 \(\mathrm{CE}(G)-E[C]\)。另报告同一真实路径/token law 的普通 `physical_flat_root_ce_eta4` 与物理质量、成本；递归目标的量纲相同不意味着跨目标数值可当作性能增益。

## 3. 同温度恢复与不可展平反例

**同温度命题。** 若所有节点、终端 token 与 context 温度都为 4，则 \(e^{-4V_v}=\sum_a\pi_a e^{-4Q_a}\)。由叶向根代入，边费因子相乘，得到全部 7 路径 × 10 token 原子的准确总矩；再对 context 求平均，恰是旧全局 root CE4。该函数恒等式对所有 admissible 参数成立，因此在可微点所有共享参数与输入导数也一致。资格同时检查值、所有 9 个参数块、输入 cotangent 和终端风险权重，不能只检查一个标量 loss。

**非展平命题。** 取等概率终端原子 \((0,1,1/2,1/2)\)。第一种分组的递归值为

\[
R_1=\mathcal C_4\bigl((1/2,1/2),(\mathcal C_2((1/2,1/2),(0,1)),1/2)\bigr).
\]

同温度版本是原子的普通 CE4。非退化随机变量的 CE 随正风险温度严格下降，故 \(\mathcal C_2(0,1)>\mathcal C_4(0,1)\)；外层严格单调，因而 \(R_1\) 大于该普通 CE4。将**同一终端概率律**改为两组 \((0,1/2)\)、\((1,1/2)\)，得到另一个递归值 \(R_2\ne R_1\)。它依赖声明的条件结构，不能表示为一个只依赖该无条件终端律的固定温度 entropic CE。脚本直接核对两组及同温度等式；这是纯有限例子，不是 Hepta 训练效果。共同路径费用 38c 只平移这些值，不能制造或消除差异。

精确核对：令 \(t=e^{-1}\in(0,1)\)，则

\[
e^{-4R_1}=(1+6t^2+t^4)/8,\qquad e^{-4R_2}=(1+t)^2(1+t^2)/8.
\]

第二项减第一项是 \(t(1-t)^2/4>0\)，故 \(R_2<R_1\)。普通终端 CE4 的 exponential moment 是 \((1+t^2)^2/4\)，与第一项之差为 \((1-t^2)^2/8>0\)。因此这不是依赖浮点近似才出现的差异。

## 4. 有限动作混合的确定性顶点性质

对固定 \(Q\)、\(\pi\in\Delta\)，由 \(e^{-\kappa Q_a}\ge e^{-\kappa\max Q}\) 得

\[\mathcal C_\kappa(\pi,Q)\le\max_a Q_a.\]

在最大 Q 动作的 simplex 顶点达到等号；更一般地，等号当且仅当概率支持都落在最大值动作。由有限树反向归纳，没有熵奖励/强制混合约束且正确 continuation Q 已知时，自由策略类可取确定性最优动作。物理输出随机性仍可保留。

这不要求全数据同一路线。两个在行动前已观测的状态可以分别有 \(Q=(1,0)\)、\(Q=(0,1)\)，逐状态确定性选择可优于固定全局动作。有界共享 softmax 则属受限策略类，通常不能精确表示顶点；`argmax(actor logits)` 不等于 `argmax Q`，未经验证不能声称 greedy 化改善。离线标签条件 Q 的 argmax 不是合法在线 oracle。

该命题涉及动作彩票。真实驱动 \(d=\alpha d_A+(1-\alpha)d_B\) 在非线性状态转移之前连续作用，不等于按 \(\alpha\) 抽取终端输出律，仍可能有内部最优。本文不以顶点结论否定连续 allocation，也不声称 Merton 闭式 portfolio。

本 QVI 的群体概率律给定观测和动作后按确定算子推进，没有额外采样的中间外生分支。因而阶段 κ 的变化主要作用于受限 softmax 的动作彩票；在上述已知 Q、逐完整状态自由选择的 Bellman 范围内，确定性最优动作可去掉这层彩票，中间 κ 对该最优值没有独立作用，终端 token 的 η4 风险仍保留。此结论不能绕过隐藏 target 或共享可见策略约束。非展平例并未证明 Merton 式中间风险交易优势；旧自然媒体 stateful 图的创新分支和 payload 反馈可作为后续另行声明的中间随机风险入口。

## 5. 递归价值和共享网络的完整 VJP

令 \(\rho_{iva}=\pi_{iva}e^{-\kappa_gQ_{iva}}/\sum_b\pi_{ivb}e^{-\kappa_gQ_{ivb}}\)，root context 风险权重为 \(r_i\)。对 loss \(L=-J\)，

\[
\bar V_{i\emptyset}=-r_i,\quad \bar Q_{iva}=\bar V_{iv}\rho_{iva},\quad
\bar z_{iva}=\bar V_{iv}(\pi_{iva}-\rho_{iva})/\kappa_g.
\]

Continue 将相应 \(\bar Q\) 传给 child，Emit 传给 \(T\)。设 \(w_{iv}=-\bar Q_{iv,E}>0\)，则跨 context/叶的 w 总和为 1。posterior 已是一阶导数系数，不能再多乘一次 score，也不能把所有节点都错除以终端温度 4。

令 \(d=1-e^{-2}\)、\(C=1-dp_y\)、s 为缺失像素 sigmoid 输出，则

\[
\bar o^{token}=-w\frac{dp_y}{4C}(e_y-p),\qquad
\bar o^{image}=w\frac{s-y^{image}}{64}\sigma'(o^{image}).
\]

各节点的 head/actor 参数梯度累加到共享参数；actor 输入梯度继续送回 8 boundary 与 5 维编码输入。child 的 **400 坐标完整 cotangent** 沿原 `q.pullback` 返回，所有 active/age/escape/boundary 分量都加到 parent。全树 6 次 edge reverse sweep，根 `initial_pullback` 恰一次。

Body、held input、driver 的全部复用贡献累加。编码输入同时接收初态 adapter、逐 tick held input、各节点 actor 输入的梯度，再沿 encoder 回传。复制的可见像素另有 \(\sum_v w_{iv}(x_{ij}-y_{ij})/64\) 直接 reward 通道；缺失输入坐标不准注入目标，其 input cotangent 为零。初态 base/adapter bias 的 8 个平移 gauge 仍保留正确 VJP；后续优化仍应按既有 profile 固定 base bias，不能重复更新后把差异全归因于输入相关性。

实现用 log-sum-exp 重标度及稳定 sigmoid/tanh 导数；不能表示的正风险质量或完全下溢的非零乘积显式失败。普通浮点相消/求和舍入仍存在，不能把这些检查称为全 IEEE 逐操作误差证明。

## 6. 资格边界和已有理论的归属

冻结资格只用原 3 行人工输入。36 个双步长比较覆盖 9 参数块、token/image 分开路径、输入/copy 路径和共享树；另有 uniform 全梯度恢复、同终端律不同 grouping、5 个数值拒绝和 target 不进入 forward 检查。删除 score、删除 actor-state 链、把深度 1 score 错除以 4，均是必须显著失败的负对照。`head_w=0` 使 encoder/body/adapter/driver 对 loss 的作用完全来自 actor 可见状态通道，专门检查这条容易漏掉的链。

本工作没有重新证明或声称首次发现真实算子不变性。既有 [固定网格 simplex/boundary 与 C² 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md) 和 [完整 feedback adjoint 的条件连续极限理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md) 属于原项目成果；新增的是固定递归效用在真实共享控制树上的组装和可执行资格。

同一冻结策略、同一物理路径律下，正温度 CE 单调且平移等变，因此每级对终端 sup-norm 误差非扩张；γβ=1 时嵌套也不放大一次终端 codec 误差。可复用 [e36f3e4 的 codec 风险转移范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e36f3e4603d4623f12e5636434eb48c32daa85a8/experiments/multimodal_output_portfolio/codec_risk_transfer_20261225)。若量化结果反馈并改变后续状态、策略或路径，该同律终端界不能直接套用。

资格通过只说明指定离散图在人工点的计算接口成立，不证明训练全局最优、可见状态 critic 充分、真实数据优势、自然四模态效果或连续 FBSDE 存在唯一。尤其未知 target 的可见条件分布/信念建模仍是一般在线 NDU 的独立剩余项，不能用 uniform 回归替代。上述未覆盖事项不得写成已闭合 blocker。
