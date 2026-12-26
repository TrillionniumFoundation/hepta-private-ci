# 全 8 边界读出的真实 QVI 受控训练：独立 profile

本目录检验一个明确的表示瓶颈修正，并将它接回真实 Hepta 有限控制树。它不改变旧 `hepta_controlled_training_20261225` 的 16-run 研究，也不声称消除了整个全模态大模型研究的 blocker。先发布源码和协议，再执行人工数据资格，再按协议训练。首次失败与所有负结果都保留。

## 1. 改动与既有依据

物理演化直接复用冻结的 `qvi_batch.py`，SHA256 为 `40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca`。这仍是 8 cells 的完整 boundary、active、age、escape 概率律：400 个存储坐标，8 个质量约束，392 个内在自由坐标。没有用通用 tanh 网络替代 Hepta 的 phase/reset/first-passage 算子。

旧读出是 upper4 的时间均值与最后值；深度 0 时两组完全重复，关于 5 维输入的 Jacobian 秩至多为 4。新读出为

\[
\phi(s)=2(b-L)/S-\mathbf1\in\mathbb R^8,
\qquad L=-0.45,\quad S=0.4.
\]

深度 0/16/32 统一读当前 8 个边界，不读历史均值，因此新树不再保存旧 upper4 累计量。actor 只看到 `phi8 + encoded5 + depth/budget2`；这是受限可见信息类，不假设等于完整状态最优控制类。

既有固定网格 simplex/boundary 不变性与 C² 论证位于 `tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md`；完整反馈 adjoint 的条件连续极限论证也已存在。新工作是全 8 读出、共享控制树、score 和 state/input 链的组装资格。[既有主仓固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221)；[已冻结旧控制训练](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f746b1f8ebd576985ffcb6067c7c1da3f47a78a1/experiments/multimodal_output_portfolio/hepta_controlled_training_20261225)。

## 2. warm 参数映射的作用域

ResetDeposit 初边界满足

\[
b_0=L+S\sigma(\theta_{68:76}+Ax+b_A),\qquad
\phi(s_0)=\tanh((\theta_{68:76}+Ax+b_A)/2).
\]

直接模型隐藏层为 `tanh(x W + c)` 时，取 `A=2W.T`、`b_A=2c−theta_initial`，保留相同 encoder 和 head，在零 QVI tick 后实现同一个实数函数。映射不读标签、目标图或 validation 样本；它是函数保持编译，保留原 direct 模型的 BP 训练血缘。配对数值资格与代数等式分别报告，不泛称所有浮点字逐字一致。

映射后的权重必须满足 `[-16,16]` 盒约束，不能裁剪后仍声称函数保持。两个冻结 mapped checkpoint、原 direct checkpoint 和训练 summary 的 SHA 都写入 `all_boundary_study.WARM`。加载时同时核对 teacher body 和 `model_fit` normalizer。warm 的 actor 与 A/B driver 采用和 cold 相同的预设 seed 初值。

`theta_initial + adapter_bias` 有 8 个平移 gauge。新 profile 与旧受控 16-run 一样，在全局 norm clipping 之前冻结 base 的 8 项及其 Adam m/v，只更新 adapter bias。固定 base 又保留 adapter 原盒是明确受限参数族，不等于允许两块独立移动的更大盒族。

## 3. 联合目标与完整共享树梯度

每个输入先编码一次、构造一次真实 ResetDeposit 初态。动作是 Emit、A、B；A/B 各用 `x + 0.25*tanh(driver_raw)` 驱动原 QVI 16 ticks，最多 refine 两次。七条终止路径为 E、A、B、AA、AB、BA、BB。所有节点共享参数，actor 只读当前合法状态。

叶端生成真实 categorical token，补全 32 个缺失像素。训练奖励为

\[
R_{i\ell k}=\tfrac12\mathbf1\{k=y_i\}
 +\tfrac12(1-\operatorname{MSE}_{64}(I_{i\ell},I_i^*))-\lambda W_\ell,
\quad\eta=4,\quad\lambda=0.0005.
\]

记路径概率为 `alpha`、token 概率为 `p`，最小化完整联合律的

\[
\mathcal L=\eta^{-1}\log Z,\qquad
Z=N^{-1}\sum_{i,\ell,k}\alpha_{i\ell}p_{i\ell k}e^{-\eta R_{i\ell k}}.
\]

设 `a=.5*(1−MSE)−lambda*W`、`kappa=1−exp(−eta/2)`，精确 token 求和得到

\[
m_{i\ell}=e^{-\eta a_{i\ell}}(1-\kappa p_{i\ell,y_i}),\qquad
\omega_{i\ell}=\alpha_{i\ell}m_{i\ell}/\sum_{j,r}\alpha_{jr}m_{jr}.
\]

叶端 token-logit cotangent 是 `−omega*kappa*p_y/[eta*(1−kappa*p_y)] * (e_y−p)`；缺失像素 logit 的 cotangent 是 `omega*(sigmoid(logit)−target)/64 * sigmoid_derivative(logit)`。先合成 token、图像与费用再求全局 posterior；平均条件 CE 只是诊断。

节点 v 的 posterior 后代总质量为 `M_v`，经动作 a 的后代质量为 `M_va`。actor-logit cotangent 是

\[
\bar z_{va}=\eta^{-1}(M_{va}-\pi_{va}M_v).
\]

它同时产生 actor 参数与输入梯度：输入 cotangent 的前 8 项回到当前边界，接下来的 5 项回到共享 encoder 输出。新读出仅需 `boundary_bar += 2*feature_bar/SPAN`，覆盖全部 8 个坐标。

每条真实 segment 使用原 `q.pullback`，将 child 的完整 400-state cotangent 返回 parent，并累加共享 body、held-input 与对应 driver 的梯度。多个 child 必须相加。根节点只调用一次 `initial_pullback`，随后把初态、各 tick driver、actor 的 encoder-output 通道相加，再回传 encoder 权重和输入。完整梯度仍返回 base 初态项，冻结发生在 optimizer 阶段。标签与未见像素仅进入离线 reward/adjoint。

这里没有以自由节点概率优化的 envelope 替代共享参数链，也不假设 argmax(actor logits) 一定改善 sampled actor。论证先限定于固定网格有限 QVI 函数组合；资格不证明训练全局收敛或网格趋零后的统一控制最优性。

## 4. 饱和区导数与数值资格

encoder 的实数 tanh 导数使用 `4*sigmoid_derivative(2*raw)`，不使用 `1−rounded_tanh(raw)^2`。在 raw=±20/±40，后者可能恰为零，光滑实数模型导数仍非零。资格将局部导数及真实 ResetDeposit→all8→decoder→reward 完整局部链，与 90 位 mpmath 参考比较；参考常数由实际存储 F64 字转换。

这是光滑实数模型的数值 adjoint，不是浮点舍入阶梯函数的导数，也不要求 F64 差分分辨饱和区前向变化。一般工作区另用两个步长做独立差分，并保留去掉 score、actor-state/input、下 4 个边界 cotangent 的负对照。

## 5. 成本、实际推理与候选类

抽象计费为 encode=1、每 tick=1、paired decoder=2、每次实际 controller 调用=1，包括末端强制 Emit。深度 g 的动态 work 为 `4+17g`，静态固定路线为 `3+16g`，共同 cap38。静态 bypass 真正跳过 actor；推理仅推进尚未 Emit 的 cohort。整树训练、评价与真实 lazy 执行成本分别记录。

这些单位不是 FLOPs、MAC 或实测延迟。warm d0 的抽象 work3 相对旧 direct 的 work4 差额只是 accounting 约定；另报共同 work4 的 root CE、图像误差、token 正确概率和实测秒数，不以费用差制造加速结论。

随机路径费用必须逐原子撤销：对 `R + lambda*W` 重新求 gross quality CE。一般不能用 `net CE + lambda*E[W]`。资格包含明确的随机费用反例。

## 6. 32-run 比较与经验选择限制

知情时点：本 32-run 计划、源码和 117 候选规则写定后、发布冻结前，根代理报告旧 16-run 的两个 seed 都选择静态候选，动态对最强静态的 validation 改进均为 0。该新增信息如实记录；没有据此调整本研究的 seed、更新次数、价格、arm 或选择规则。

两 seed × cold/warm × joint 加 7 条分别训练静态路线，共 32 次独立 240-update full-batch 训练，每次严格 120+120 分段，完整恢复 Adam m/v、global step、normalizer、history。warm 另有 direct 的 240-update 训练血缘，不能称其与 cold 拥有相同累计训练预算。实际共享预训练每 seed 计一次，每个 warm 部署模型另列 480-update 血缘。

每个面板 8 个训练后模型：joint 产生 7 个静态与 sampled/greedy 两个动态候选，其他 7 个模型各产生 7 个静态候选，共 58。warm 额外保留冻结 mapped d0 零更新基线，形成 59；合并 117 候选，其中 113 为真正静态 bypass。按物理 root CE 选择，精确相等先低期望 work，再固定 index。cold、warm、合并三组都报告。

这保证经验 validation 目标上的基线包含性，不保证新数据改进。公共 digits 和原 validation 已用于此前研究与架构诊断，不能追认其独立性。confirmation 不进入 forward、reward 或任何候选重选。保留全部负结果、最强静态竞争者、原 no-update warm 基线以及所有训练和搜索成本。

完整执行规则、输入 SHA、候选顺序与阈值以 `ALL_BOUNDARY_PROTOCOL.json` 为准。发布本目录时尚未运行新的真实数据训练；synthetic 资格、实际资源与最终结果分别附原始回执后才能报告。
