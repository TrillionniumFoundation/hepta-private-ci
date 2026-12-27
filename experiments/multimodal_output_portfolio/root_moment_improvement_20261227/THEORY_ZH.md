# 固定生成器的完整路径 root 指数矩直接策略改进

## 1. 本轮闭合的问题与适用范围

旧研究的动态 RN 策略已经强于部分新 entropic critic 策略。把期望效用回归改成指数矩回归，不能自动保证受限线性 controller 得到更好的 root 风险效用：critic 近似误差、下游策略改变、共享系数、训练分配和 hard 动作都可能影响结果。本轮直接消去训练状态上的 critic 回归，用冻结生成器的全部有限分支求精确条件矩，并优化它们组成的完整路径目标。旧动态策略作为候选零保留，所有路径计入实际访问的 controller 成本。

这解决的是一个有限、可枚举的两输出实例：数字类别 token 与 8×8 灰度图像。生成器、可见特征、转移概率、离线质量定义和 MAC 费用均冻结；导出的策略仅更新原有 token-conditioned 线性 head。此处不证明自然语言、声音、图像、视频全模态训练已完成，也不证明任意 Neural Differential Utility（NDU）或无限维最优控制的存在、唯一性与可解性。

源模型、部署语义与质量函数依据固定 commit `6e802aa9b714ecb400f4489b619693816728859d` 中的 [canonical_generator.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/frozen_digits_entropic/canonical_generator.py)、[moment_critic.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/frozen_digits_entropic/moment_critic.py) 与 [METHOD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/frozen_digits_entropic/METHOD_ZH.md)。本文件的数学命题均针对下文明确给出的模型。

## 2. 联合生成树与全部路径成本

令训练输入为固定的 $x_1,\dots,x_N$。初始 token $i$ 按 $p_0(i\mid x)$ 采样。root 选择 STOP、T 或 I；T 再按 $p_T(j\mid x,i)$ 采样 token，after-T 选择 STOP 或 I；I 产生依赖当前 token 的图像，after-I 选择 STOP 或 T，后者按 $p_{IT}(j\mid x,i)$ 采样。五条路线为 STOP、T、TI、I、IT。真实图像与 token 的联合分支来自同一冻结前向树，不能替换成独立边缘分布。

原特征宽度 $d=100$；root 两输出 head 收费 $2d$，实际访问的 child 一输出 head 收费 $d$。root STOP 也支付 root head；child STOP 也支付已访问的 child head。令 $B=5792$、$c_T=3200$、$c_I=4928$：

| 路线 | 完整线性 MAC 成本 | $d=100$ |
| --- | --- | ---: |
| STOP | $C_0=B+2d$ | 5992 |
| T | $C_T=C_0+c_T+d$ | 9292 |
| I | $C_I=C_0+c_I+d$ | 11020 |
| TI、IT | $C_2=C_0+c_T+c_I+d$ | 14220 |

这些路径均低于固定 18000 MAC 预算。实际无 head 的固定路线 fallback 有更低成本，必须单独核算；将相同固定动作装入 dense head 不会保留该成本优势。上述 MAC 只计指定线性层，不能冒充总 FLOPs、GPU 时间、内存或端到端延迟。

离线终端质量记为 $q_0(x,i),q_{TI}(x,i,j),q_I(x,i),q_{IT}(x,i,j)$。其中 T 结束时图像仍为初始图像，因此质量为 $q_0(x,j)$。固定 $\eta=2$、$\lambda=5\times10^{-6}$，构造含全部成本的终端矩：

$$
\begin{aligned}
A_0(x,i)&=\exp[-\eta(q_0(x,i)-\lambda C_0)],\\
A_T(x,i,j)&=\exp[-\eta(q_0(x,j)-\lambda C_T)],\\
A_{TI}(x,i,j)&=\exp[-\eta(q_{TI}(x,i,j)-\lambda C_2)],\\
A_I(x,i)&=\exp[-\eta(q_I(x,i)-\lambda C_I)],\\
A_{IT}(x,i)&=\sum_jp_{IT}(j\mid x,i)\exp[-\eta(q_{IT}(x,i,j)-\lambda C_2)].
\end{aligned}
$$

终端矩由真实完整分支计算；标签和 clean target 仅用于这些离线训练/评价量。部署 head 和真实 rollout 不可接收这些量。

## 3. 精确 root 目标与 score 梯度

设 root 概率为 $\pi_0,\pi_T,\pi_I$，after-T 的继续概率为 $h(x,i,j)$，after-I 为 $k(x,i)$。同一策略的精确条件矩为：

$$
\begin{aligned}
Q_0&=A_0,\\
Q_T(x,i)&=\sum_jp_T(j\mid x,i)[(1-h(x,i,j))A_T(x,i,j)+h(x,i,j)A_{TI}(x,i,j)],\\
Q_I(x,i)&=(1-k(x,i))A_I(x,i)+k(x,i)A_{IT}(x,i),\\
\bar Q(x,i)&=\sum_{a\in\{0,T,I\}}\pi_a(x,i)Q_a(x,i),\\
m_\theta(x)&=\sum_i p_0(i\mid x)\bar Q(x,i),\qquad
M(\theta)=\frac1N\sum_{r=1}^{N}m_\theta(x_r),\\
\mathrm{CE}_{\mathrm{root}}(\theta)&=-\frac1\eta\log M(\theta).
\end{aligned}
$$

因为 $\eta>0$ 且对数严格递增，最小化 $M$ 与最大化此经验总体的完整路径 root CE 完全等价。$\frac1N\sum_x[-\log m(x)/\eta]$ 是另一目标；不能先对各输入取 log 再平均。所有 $Q_a$ 都保留完整终端成本，禁止先减一次费用再在 root 重复收费。

训练中的活动 root head 使用 $\pi=\operatorname{softmax}((0,s_T-b,s_I-b)/\tau)$，即先将三个 logits 除以 $\tau$ 后做 softmax；child 使用 $h=\sigma((s_{AT}-b)/\tau)$、$k=\sigma((s_{AI}-b)/\tau)$。$b$ 为固定原 margin。下式针对未除温度的 head score，且各项已包含经验平均的 $1/N$：

$$
\begin{aligned}
\frac{\partial M}{\partial s_a(x,i)}
 &=\frac{p_0(i\mid x)}{N\tau}\pi_a(x,i)[Q_a(x,i)-\bar Q(x,i)],\quad a\in\{T,I\},\\
\frac{\partial M}{\partial s_{AT}(x,i,j)}
 &=\frac{p_0(i\mid x)\pi_T(x,i)p_T(j\mid x,i)}{N\tau}
 h(1-h)[A_{TI}-A_T],\\
\frac{\partial M}{\partial s_{AI}(x,i)}
 &=\frac{p_0(i\mid x)\pi_I(x,i)}{N\tau}
 k(1-k)[A_{IT}-A_I].
\end{aligned}
$$

证明：对有限和逐项求导，使用 $\partial\pi_a/\partial\ell_b=\pi_a(1_{a=b}-\pi_b)$ 和 $\sigma'=\sigma(1-\sigma)$ 即得。共享线性系数的梯度为对应 score 导数乘可见特征，再汇总所有共享该系数的输入与节点。after-T head 按新 token **j** 选系数，root/after-I 按 **i** 选系数。祖先占用概率 $\pi_T$、$\pi_I$ 必须保留；将各节点独立等权回归会失去 root 目标。

这里对离散策略的概率进行解析微分，相当于把 score-function 期望在有限动作树上精确求和。对已经固定的 token 分支及生成器权重不做 pathwise 求导；也没有将离散 token 的 argmax 当可微函数。若以后联合训练生成器，必须另行加入其条件概率导数，以及连续图像路径、encoder 和奖励对生成状态的导数，并处理状态分布随参数变化；当前梯度不包含它们。

`root_only` 只软化并训练 root，两个 child 保持原始 **hard 动作**，因此 $Q_T,Q_I$ 是冻结下游 hard 策略的精确条件矩标签。`all_heads` 对三个 head 共同软化和训练，$Q_T,Q_I$ 每次随当前策略重算。这两种模式均不拟合独立 critic。分支求和消除了该有限训练树的动作采样误差，仍存在有限输入样本误差、受限策略类误差和软化误差。

## 4. 同成本嵌套与 hard 候选保留

令 $\theta_0$ 为原有 RN controller，$H$ 为原 hard 动作规则：root 依次比较 STOP、T、I，最大值平手保留较早动作；child 仅当 score 严格大于原 margin 才继续。优化器访问候选 $\theta_1,\dots,\theta_K$。在同一冻结训练总体上，以 literal canonical hard scorer 逐个评价 $M(H(\theta_k))$，初始化 best 为 $\theta_0$，仅在新矩低于 best 超过 $10^{-12}$ 时替换。

**经验嵌套命题。** 若评价函数、训练输入、生成器、质量和计费均固定且算术精确，最终保留者满足 $M(H(\hat\theta))\le M(H(\theta_0))$，故 $\mathrm{CE}_{\mathrm{root}}(H(\hat\theta))\ge\mathrm{CE}_{\mathrm{root}}(H(\theta_0))$。证明为对候选序列归纳：初始相等，每次保留或严格减小同一个标量目标。数值实现以指定浮点 scorer 和阈值执行，并在结束时重新核对。

该命题不要求软目标单调，也不声称 hard 参数空间全局最优。原策略若最好则原样返回，平手也保留它。它不保证新输入分布改善、不保证 bootstrap 或集中界通过、不保证比单独无 head 的固定路线更好。逐轮 hard monitoring 使用训练总体，属于训练过程；它不能使用验证或新评价数据。`hard_objective` 回调只接收 policy，由调用方负责将其绑定到已声明训练输入；接口本身不能阻止错误绑定数据集。

矩标签精确并不令共享线性 head 表达任意逐状态最优动作；有限温度的随机策略也不等同于最终 deterministic 策略。因此保留 hard 候选是必要的实现环节，不能用 soft loss 下降替代实测 hard 结果。

## 5. 冻结配置、数据职责与可复现执行

冻结算法为 SciPy `L-BFGS-B`，解析 Jacobian，温度依次 `(0.05, 0.01)`，每阶段最多 50 次迭代；`maxcor=10,maxls=20,ftol=1e-12,gtol=1e-8,maxfun=1250`，`l2_anchor=0`。第二阶段从上一阶段最终 soft 参数启动；每个阶段的迭代终点和最终点都进入 hard 监控，最后返回跨阶段最佳 hard 候选。优化器到达上限或线搜索失败的状态必须原样报告。选项语义参见 [SciPy 官方文档](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-lbfgsb.html)。

依 `PROTOCOL.json`，两个新配置均从每个冻结 checkpoint 的原 RN 策略开始，使用同一批原 1078 个训练输入。旧方法把 539/539 分别用于 child/root；这里总训练输入匹配，但每个 head 的数据暴露不同。预注册 `matched_RN_joint_train` 使用同 1078 输入、原 RN 拟合器、指定 ridge/margin，帮助区分数据分配变化和目标/优化变化。原 RN 和真实 static fallback 均保留；所有配置和三个 checkpoint 全部报告，不按评价集挑赢家。

原 359 validation、360 test、3823 confirmation 已在历史研究使用，只作本轮冻结后的历史重放。候选权重、源码和完整训练记录封存后才获取官方 MNIST test，以固定面积平均 28→8 和固定腐蚀程序得到全部 10000 行。它是跨数据集新输入，不能称 OptDigits 同分布独立 holdout；图像行 bootstrap 不能证明 writer 独立。后续一旦依据其结果修改方法，该总体即为历史评价数据。正式数据和计算环境身份以协议、candidate seal、执行回执为准。

部署只需原 100 维可见特征与新系数，路径 dense MAC 合同不变。`prepare_batch` 在离线训练时复制并只读冻结所有特征、概率、终端矩；检查有限值、概率归一化、原 current-token 特征约定和路径预算。默认 `evaluate_policy` 使用 batched F64 einsum，真实资格与 hard 回调必须使用原逐向量 head 计算；数学相等不保证临界阈值附近浮点动作逐位相同，故需要显式比较并保留任何差异记录。

`work` 只计每次 soft 调用的 dense head 前向及梯度 MAC，分别为 $N d(G^2+3G)$。该账本不包含生成树枚举、exp/log、归约、优化器、hard scorer、复制、I/O，也不代表端到端计算开销；runner 应另报 wall time、环境与实际调用计数。离线全树不能作为部署时的免费 oracle 输入。

## 6. 独立数值资格及其边界

`qualify_method.py` 的参考枚举逐个访问五条路线，以标量 `math.fsum` 计算独立期望，不调用本方法的 backup 来生成预期答案。它仅使用固定小型合成 fixture，不读取真实历史评价集或 MNIST。`QUALIFICATION_FINAL.json` 记录 NumPy/SciPy 版本、源文件 SHA256 和以下八组结果：

| 核验 | 最终结果 |
| --- | --- |
| 三个温度的完整 soft 终端矩对独立枚举 | 最大绝对误差 $1.11\times10^{-16}$ |
| 全部 60 个共享参数对独立枚举中央差分 | 最大绝对误差 $6.82\times10^{-11}$ |
| root_only 的 30 个活动参数及冻结 hard child | 最大梯度误差 $7.96\times10^{-11}$，child 梯度为零 |
| hard 全路径与 root CE 聚合 | root CE 0.2662635788；平均条件 CE 0.2771142440，确实不同 |
| 全路径 controller 收费 | 零费用 CE 0.3204684212；含费用 CE 0.2662635788 |
| 旧候选嵌套、冻结 children、输入 policy 不变 | 小型 fixture CE 0.2662635788 → 0.4045516056 |
| hard 评价平手 | 精确保留旧策略 |
| 非法概率与超预算 | 两项均拒绝 |

这些是参考实现的有限数值资格，不能证明任意输入的浮点正确性，不能作为真实生成质量改进的证据。第一版 root_only 曾冻结 child 系数却仍软化其动作；在真实训练与新数据访问前已修正，旧源码及七项回执保留在 `pre_freeze_v1`，不与最终八项资格混用。最终 `method.py` SHA256 为 `d47c1f4646b042b9517a0607a37f0b0b9137a6d331eb98e4fb7057c921d83586`，`qualify_method.py` 为 `60970c2bb8ca03036c994901e1c04b4da1f780f275b215616eb51665ddf40de8`。

## 7. 对 NDU、Merton 类比和 HIA 的实际含义

这里的 encoder 输出可以作为受控生成过程的初始可见状态；动作决定后续生成分支、计算支出和终端联合输出。完整路径风险目标由一个 root 指数矩明确表达，因此具备可执行的动态控制实例。与 Merton 类比仅在“给定状态、资源与风险偏好，优化序贯控制”这一层成立：T/I 是改变条件生成分布的动作，输出并非可线性交易的资产，连续仓位的凸性、外生收益模型或经典闭式解不能直接移植。

本实例的 entropic CE 有精确有限树递归；一般 NDU 还须明确递归 aggregator、时间一致性、状态充分性、随机驱动、预算状态与终端偏好，才能讨论对应 HJB/BSDE 和训练梯度。encoder 初值可行不等于 latent 状态已满足 Markov 条件，也不等于跨模态偏好已得到可校准的共同质量尺度。

HIA 可用于表达可观测状态、合法动作、预算、费用、终端 utility 与训练/部署的类型边界，并为编译后的 rollout 生成语义核验。本轮 Python 参考实现没有调用 HIA compiler/runtime；其数值成功不能记为 HIA 集成完成。真正的 HIA 闭环还需将本协议编译为可执行 head/状态机，证明或核验联合分支、离散采样、停止动作和全部成本与 canonical 语义一致。自然全模态、一般 NDU 与 HIA 集成均继续作为独立待闭合事项，不能由本轮的经验嵌套命题替代。
