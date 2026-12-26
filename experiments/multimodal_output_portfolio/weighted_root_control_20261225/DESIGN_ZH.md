# 全 400 维 Hepta 状态上的完整二层加权递归控制

## 新增的可执行接缝

本目录把已发布的局部状态接口接成完整根目标和九个模型参数块的梯度，同时提供逐请求真实执行路径。固定依赖为 `4ead9cb53ba7e1d31cb8491ae48a94ca1db3579b` 的 `weighted_hcsn_integration_20261225`；其 63 个执行文件、原条件终端和 QVI 依赖闭包均逐字节核验。新 profile 为 `hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40`。原 cap38 profile、原数据、原历史结果和冻结函数均不修改。

数据为本目录显式构造的两个公开合成 masked-image 数值输入，每个输入有 32 个可见坐标、32 个缺失零占位；没有读取真实媒体、私有 bank、训练或验证样本。42 维原终端头产生十类 token logits 和 32 个缺失像素参数，原条件联合律对未知标签、图像支持和输出 token 随机性积分。这个接缝使用真实原 QVI 数值函数；它不是自然媒体 decoder 或学习到的外部反馈模型。

## 状态、概率和目标

每个上下文的状态为原 HCSNQ001/F64 的 400 坐标：boundary 8、active 8×40、age 8×8、escape 8。batch API 的第一维是 N≥1；公开资格固定 N=2，逐请求执行固定 N=1。沿用原 boundary 区间、每单元质量守恒、非负容差、76 个物理参数、8×6 初态适配器、5 维编码和每次 16 tick 的 QVI。所有 full-state carry 均回到父节点，初态质量沉积也进入反向传播。

节点 s 的八维偏好输入是原 `2*(boundary-LOW)/SPAN-1`。控制器另接五维编码和两个时钟，形成 15 维输入。原三动作是 Emit、A、B，非末层策略为

\[
\pi_a(s)=1/16+(13/16)\operatorname{softmax}(l(s))_a.
\]

达到第二层后只允许 Emit。新 15→2 固定 kernel 为 A、B 各提供一个不同的二结果概率

\[
p_a(s)=1/16+(14/16)\operatorname{sigmoid}(w_a^T f(s)+b_a).
\]

**这里的 p 是 profile 规定并在执行时真正采样的合成创新随机化。** 它不代表自然环境的外部观测预测，也不代表未知目标的后验。每次先抽取 actor 动作，再只求所选 a 的 kernel，再按其 p 抽取 sign；真实物理输入为原有 `encoded + .25*tanh(driver_raw[a-1]+sign*DELTA)`。因此 p 随受控状态改变的输入导数可合法回传。若未来把 p 改为外部信号预测，必须先建立独立校准和真实因果反馈合同，不能沿 NDU 上升直接修改相信的世界。

每个 a 的两个子值先经过已冻结的非熵 implicit driver。记两子值为 v−、v+，令 z=√[p(1−p)](v+−v−)，原八维偏好给出 (ρ,c,A)，则 y 是唯一解

\[
(1+\rho)y+cy^3=(1-p)v_-+pv_+-A\tanh^2z.
\]

当前边费用在这个 implicit 解外扣；子节点的费用已经在子值内。节点三动作再经过原 eta=4 的 entropic actor 混合：

\[
Q_0=T(s)-3\lambda,\quad Q_a=y_a-18\lambda,\qquad
V(s)=-\tfrac14\log\sum_{a=0}^2\pi_a(s)e^{-4Q_a}.
\]

根对固定上下文权重做一次 entropic 聚合，并扣一次初态费：

\[
J=-\tfrac14\log\frac1N\sum_i e^{-4(V(s_{i,0})-\lambda)},\qquad\mathcal L=-J,
\quad\lambda=0.0005.
\]

这是明确的新组合递归效用。它不是单一 terminal CE，也不是把一般 NDU 写成一次终端采样。actor 的 π、每动作的 p、风险后验和 implicit 子值导数分别承担不同角色。

原终端值在 [0,1]。单步 driver 对共同负下界向零收缩，因此第二层节点下界 −.0015、第一层 −.0105、根节点 −.0195；扣初态后完整 J 下界 −.0200。上界不超过 1。声明的 continuation box [−.35,1] 因此闭合，原 2AR<1 有至少 .325 的统一余量。实现拒绝超出声明区间；没有裁剪子值来凑资格。

## 完整反向传播

`weighted_control_adjoint.gradients` 从 `−context_posterior` 开始。每节点 actor 的风险后验乘该节点 value bar，原 `innovation_objective.actor_pullback` 负责 floor-softmax 的真实 score 导数；核心入口断言其 eta4、13/16、1/16 等常量一致。每个 action 的 implicit pullback 分别产生两个 child bar、当前父状态偏好 bar、p 的 bar。p 经固定 kernel 的 `14/16*sigmoid'` 回到 15 维真实输入。

局部所有边界、编码、head、actor 和 law-map 输入梯度相加后，20 条物理边逐条调用原 `q.pullback`，保留完整 boundary/active/age/escape carry；随后调用原 `q.initial_pullback` 和 encoder chain。实际 loss 的 terminal credit 非负，所以直接复用原条件终端的负效用 VJP，无需人为重定义终端。训练 credit 不再乘一次物理 reach。

仅以下原九块进入 SGD：`encoder_w, encoder_b, body, adapter, driver_raw, actor_w, actor_b, head_w, head_b`。固定创新 kernel、八维偏好系数映射、目标联合律 provider 都不属于优化器参数。目标 law-map 读取原 observed，不读取可训练 encoder；未知目标没有成为 actor 输入。对 observed 的导数包括 target-law logits 和 support 的真实输入链。该 law 在本 profile 中不因内部创新 sign 更新，不声称已经解决真实外部反馈的 Bayes 更新。

## 运行费用与可执行推理

cap40 的新收费是：encoder/initial state 1；Emit 的 controller 1+两个 head 2；refinement 的 controller 1+所选 kernel 1+原 16 tick。kernel 的 1 单位是新 profile 明示的抽象 tariff，并非测得的 GPU 秒。三种实际终止路径总费用分别为 4、22、40，节点余款为 39、21、3。

`weighted_control_runtime.run` 在廉价形状和数值准入后先记费，再执行 encoder/initial state；之后每次实际 controller、kernel、tick、head 均先记费，失败尝试保留账本。它不接收 target 或 target law，不计算未选 action 的 kernel，也不构造全树来选路。资格中实际让此函数遍历每个上下文的 21 条终止路径，与全树的 400 维状态和 head 比较；含有限参数造成 encoder/head 溢出的计费回归。

离线训练确实计算整棵树和反向传播。报告保留它的全树 ledger、真实原函数调用数、tick examples、reverse tick examples 和 wall seconds，不能用单路径 40 单位来隐去训练成本。若未来部署先算整树 Q 再挑动作，必须为整树计算另行付费，不能沿用本采样执行账本。

## 独立外部指标与一次固定训练资格

每个上下文完整输出 21 条终止路径的 π·p 实际概率、深度、费用和原条件终端 CE。独立 stdlib 积分计算

\[
\mathrm{CE}_{\rm external}=-\tfrac14\log\frac1N\sum_{i,r}P_i(r)
  e^{-4(T_{i,r}-\lambda(4+18d_r))}.
\]

这里不能使用训练的风险后验。由于原终端也使用 eta4，这个式子对应原输出与未知目标联合效用再减真实随机路径费用的平坦 terminal CE。它与新的递归 J 分开保留。

唯一预声明训练切片使用 anchor 的一次完整梯度 g，分别从同一个 anchor 提出 raw SGD 三个候选 `theta-s*g`，s 固定为 .001、.01、.1；不归一化 g，不从前一候选继续，不根据结果修改步长。资格要求候选 `NDU > baseline+1e-10` 且独立外部净 CE `>= baseline+1e-10`，然后按 NDU 最大、固定序号最小选取；无合格者退回 baseline。全部成功、拒绝或失败候选及参数、梯度范数、物理成本均保留。

此规则只检查所声明两个合成上下文及已知 F64 有限模型。正 margin 不是严格舍入误差界，也不产生统计置信结论。它演示完整训练→forward→独立评价→采纳/退回，不证明对自然媒体的收益、泛化、神经网络全局最优或原用户总体目标已全部闭合。

## 复现

把本目录与固定 commit 的 `weighted_hcsn_integration_20261225` 保持为相邻目录，在含原依赖所需 NumPy/Pillow 的 Python 环境运行：

```sh
python verify_weighted_root_control.py --output results/new_execution_identity
```

输出目录必须不存在；执行前后核对本目录冻结 manifest 与原依赖闭包。80 位 Decimal 参考重算递归层与系数，48 项双步长差分核验完整链，7 个遗漏链负对照各核验两步长；这些是实现和有限模型核验，不是 outward-rounded 数学证明。源码、参数、方向、状态、输出、路径律和失败账本均可审计。
