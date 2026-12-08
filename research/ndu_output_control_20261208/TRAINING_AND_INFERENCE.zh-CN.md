# 从 Hepta 联合生成器到递归 NDU 训练与推理

本文件给出与当前源码能力相接的实现设计。已执行结果见
[审计](AUDIT.zh-CN.md)；本文中的目标接口、训练阶段和资格条件不能
替代对应的实际执行证据。

## 1. 要优化的是同一个条件生成过程

对输入 `x=(text,audio,image,video,mask,timestamps)` 和固定任务 J，定义

\[
c=E_\phi(x,J),\qquad
S_0=I_\theta(c,\varepsilon_0,P_0,B_0,\mathcal O_0).
\]

其中 `c` 为可持续读取的条件上下文，`epsilon_0` 是有明确 law 的初始
随机性，P 是仓内 NDU 的偏好状态，B 为剩余预算，O 为输出义务。
encoder 可以生成初态和条件场；不必把全部条件信息压成一个不可再
读取的向量。它也不替代生成过程中的创新。

完整状态应包含共享 Hepta memory、各模态 latent、P、剩余预算、物理
计时、各分支生成进度、媒体时间、已交付前缀、语义承诺和信息 belief。
对于已公开的文本前缀或已发送的音视频片段，后续神经 reset 不能把
这些外部承诺删除。未来随机数不能通过 seed 或 diagnostic 偷渡给策略。

四个时间轴必须分开：物理执行时间、各模态生成进度、音视频媒体时间、
训练更新编号。修改 kernel 的内部 dt 不会自动降低实际 CPU/GPU 开销。

输出是联合 tuple 或同步 stream：

\[
Y=(Y^{text},Y^{audio},Y^{image},Y^{video},\text{alignment},\text{relations}).
\]

目标可以评价正确性、跨模态一致性、同步、风险、延迟与实际资源。
若用户必须得到某模态，其交付应进入可行动作/停止约束；有限的奖励
惩罚并不等于履行硬义务。所谓 portfolio 权重用于控制生成和资源配置，
不是把文字、波形和像素直接相加。

## 2. 与仓库的准确接口

| 接口 | 当前可复用部分 | 尚须实现或验证的部分 |
| --- | --- | --- |
| 原始多模态输入 | 研究版实际 encoder；主线 shared/stem 投影和 mask 约束 | 自然文本、长语音、高分辨率图像和视频的充分表示与训练 |
| 联合 forward law | sampled Hepta core、真实四模态 decoder、独立随机流、codec | 大容量联合语义、可变生成进度、同步及完整连续极限 |
| 训练基线 | proper joint kernel score、完整量化输出 law、global-H score、raw-emission CV | 新数值候选完整 cohort；更广分布与长时序稳定性 |
| NDU 值评估 | 主线 deterministic reference；既有有限 harmonic 递归 | 实际模型上的多步 conditional continuation 与校准 |
| 动作选择 | modality portfolio 的预算/执行握手；既有 Q41/Q5 反馈资格 | 实际多步 continuation 校准、可选择的付费观察与闭环净收益 |
| 原生运行 | 已有研究 owner、参数身份和媒体/成本 receipt | 所选新 profile 的原生一致性、完整目标环境资格 |

主线源码和定义以
[`494689d1`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)
为基线；NDU 的 P/U/Z 语义以
[NDU_FBSDE_SPEC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/learning/NDU_FBSDE_SPEC.md)
为准。拟合新 source 不能冒用旧 kernel/profile 的执行资格。

## 3. 第一版应使用真实离散核

先暴露以下结构，而非声称当前 interval-end reset 已满足连续 semigroup：

```text
encode(raw_input, task) -> public_context, initial_state
legal_actions(state, obligations, remaining_budget) -> actions
advance(state, action, owned_innovation) -> next_state, kernel_terms, cost
emit(state, owned_emission_innovation) -> canonical_media, codec_terms, cost
observe(actual_delivery, fixed_task) -> observed_outcome
continuation_value(state, action, fixed_profile) -> value, error_evidence
```

`kernel_terms` 包含真实事件 law、连续 transport 和必要的可预测 score。
随机数、诊断值、训练 target 和公开 policy state 应在类型/receipt 上
区分。未评分的 latent 不能被误当成已经交付的真实媒体。

每个动作的转移 law 可以写为

\[
S_{k+1}\sim P_\theta(\cdot\mid S_k,a_k),\quad
B_{k+1}=B_k-C_k,\quad t_{k+1}=t_k+\Delta t_k.
\]

如果成本或耗时随机，则把它们与下一个状态联合建模；不能仅约束
`E[C]` 却宣称逐条轨迹不超预算。STOP0、直接交付、继续生成与付费
观察必须在同一真实可行动作集中比较。

## 4. 选择一种具体 NDU profile 后再训练

一般 recursive utility 可以写为 `dU=-f dt+Z dW+jump martingale`。
不同 f 对应不同风险和跨期偏好；一个 entropic 或 harmonic 实现不等于
所有 NDU。P 的状态变化必须服从固定任务 J，不能允许模型通过修改
评分定义来抬高自己的效用。

对正值 harmonic 示例，设后续值 V 的确定界为 `[m,M]`，`0<m<=M`：

\[
q(s,a)=\mathbb E[1/V(S')\mid s,a],\quad
H(s,a)=1/q(s,a),\quad Q(s,a)=i(s,a)+\beta(s,a)H(s,a).
\]

必须事先保证 Q 仍在所需正值域。若真实费用使 running utility 为负，
需证明给定预算/时域的可行下界，或事先选用可处理该域的另一 profile。
事后加常数让负效用变正会改变 harmonic 风险偏好。

STOP 的值由实际交付和固定 observer 定义。条件 law 应覆盖共同语义
误差与同步误差；各模态单独的高分不能替代整个输出组合的效用。

### conditional critic 的正确目标

critic 要估计的是 `q=E[1/V_next]`。可用正值 head `q=exp(o)` 与 proper
moment loss `exp(o)-X o`，其中 `X=1/V_next`；总体最优解满足 q=E[X]。
在需要 `[1/M,1/m]` 的资格中，还须对 head 支持、边界和校准作明确处理。

拟合 `E[log(1/V_next)]` 再取指数会变成几何聚合，不能替代 harmonic。
一批样本的倒数均值再取倒数，也一般不是总体 H 的无偏估计。
held-out 校准、分层误差和离开训练支持后的行为是独立证据，训练 loss
下降并不证明 uniform Bellman error bound。

## 5. 训练分为可分别验证的阶段

**联合生成基线。** 先训练 encoder、Hepta core 和 decoder 对完整条件
输出 law 的表示能力，使用适当的 likelihood/proper score。当前小模型
的 joint characteristic kernel 对完整量化四模态 alphabet 定义，能够
评价联合依赖；它仍是合成任务，不提供开放语义或自然语言能力证明。

**时间和数值资格。** 在原模型上保留明确的 H1/H3 等时序对照和同工作量
基线。新的 log-complement v2 修复只有在全部模型资格、新 24-run population
和完整 TEST 成功后，才能报告其实际拟合结果。固定 schedule fitting
本身还不是 dynamic NDU training。

**conditional continuation。** 在预先独立划分的训练 source 上收集
`(state,action,next_state,actual_cost)`，以冻结的下一层 target 构造
conditional reciprocal moment。多步迭代记录 target 版本与数据支持；
不能将同一 target 的拟合残差当作对真实最优 value 的误差证明。

**策略改进。** 在同一合法动作集内选择估计的最大 Q，或者训练有明确
动作概率的 actor。baseline、reward-to-go 和 score 使用动作抽样之前
可测的信息。当前步的独立随机 innovation、未来 outcome 或 private
target 不能充当无条件合法的 baseline。

**生成器更新。** 对所选递归目标推导 encoder/core/decoder 的完整梯度，
并与 proper distributional objective 保持明确的训练关系。core 的
hit/reset score、survivor transport、文本 categorical law、量化媒体
law、随机动作/时长和 STOP 均按其实际分布处理。辅助 smooth proxy
只能改变估计器，不能静默改变要优化的 canonical output law。

局部 actor 或生成器更新是非凸优化。HJB 的策略验证定理不等于对
`(phi,theta,critic,actor)` 的任意神经训练找到全局最大值。

**独立评价与部署资格。** 模型和选择规则冻结后，使用未参与设计调整
的确认数据。源、参数、输入、runtime、实际媒体和成本构成完整身份。
只有新 profile 的原生/目标环境资格通过，才能继承其声明的执行边界。

## 6. 正在构造的最小真实 harmonic 梯度接口

下一层资格使用固定离线合成任务，令

\[
V(y)=1+k(y,y_\text{target})\in[1,2],\quad
q_\theta=\mathbb E_\theta[1/V(Y)],\quad H_\theta=1/q_\theta.
\]

这里 k 是现有完整四模态 characteristic kernel。该定义是一个新冻结
的资格评分，不是已学得的多步 critic，也不代表用户的自然任务效用。
target 仅用于离线训练/资格，不对推理策略公开。

真实文本 head 有 63×17=1,071 个组合。由于 k 对文本只依赖两个 head
是否分别与 target 匹配，可精确合并为四个 match/mismatch 组，保留
全部 off-target 概率；再与 1,071 项全枚举对照。应先计算每组合的
`1/(1+k)` 再积分，不能对平均 k 取倒数。

对于 canonical 媒体 payoff，用同一个 raw Gaussian augmentation 上的
smooth proxy 配合 residual likelihood ratio，并保留整个轨迹的
global-H score。现有 kernel CV 已提供相应结构；替换 payoff 后仍须
重新验证目标、随机流、全梯度图和实际媒体一致性。

若 D 是 q 的无偏梯度估计，H 的梯度为 `-q^(-2) E[D]`。normalizer
与 D 必须使用独立抽样；normalizer 在 surrogate 中 stop-gradient。
随机 Neumann 展开可在有界正域内构造无偏 normalizer，但工作量没有
确定上界。固定阶数可给明确尾偏差证书；不能一边硬截断耗时，一边
仍声称随机无限级数的无偏性。该数值接口的证明、代码和实际结果须
分别绑定；它没有使整棵多步 NDU 控制问题自动闭合。

固定 K 的有限多项式 primitive 不保持常数效用，不能当作精确归一化的
certainty equivalent 替换每层递归。它的无偏梯度与原 harmonic H 的
有界偏差梯度是两种准确描述，均不等于整个 NDU profile 已原样实现。

## 7. 推理时的实际循环

```text
state = encode_and_initialize(input, fixed_task, owned_initial_noise)
while not terminal(state):
    actions = legal_actions(state, remaining_budget, deadline)
    if no_legal_continuation(actions):
        execute_registered_delivery_or_failure(state)
        break
    values = evaluate_registered_continuations(state, actions)
    action = select_admissible_action(values, error_evidence)
    if action is STOP:
        deliver_registered_outputs_and_finish(state)
        break
    state = execute_and_account(action, state)
```

planner、critic 和付费观察本身的 CPU/GPU、延迟及费用进入实际成本。
预算不足时必须有已定义的合法交付/失败路径，不能以缺失模态的高分
样本替代原任务义务。

信息获取应是可不选的动作。例如

\[
Q(s,\mathrm{observe})=i_o(s)+\beta_o(s)
\left[\mathbb E\{1/V(S^{\mathrm{observed}})\mid s\}\right]^{-1}.
\]

新状态已扣除观察成本并更新 belief。它要与不付这笔观察成本的生成、
固定 schedule 和 STOP 比较。总是先查询再 fallback，并不包含免费
fixed baseline。已有 online Q41/Q5 资格也不能被改叫这一多步控制的
实际收益证据。

## 8. Merton 类比能提供什么

Merton 的消费/持仓问题给出受约束动态控制的组织方式；其金融财富
方程与闭式持仓比例依赖具体假设。见
[Merton (1971)](https://www.sfu.ca/~kkasa/Merton_71.pdf)。
递归效用与广义 HJB 的经典框架见
[Duffie–Epstein (1992)](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。
这些文献支持数学框架，不证明本项目任何神经实现已经最优。

若只是把独立生成时钟按 `ds_m=a_m dt` 分配，noise 振幅为 `sqrt(a_m)`，
在整个扩展状态/driver 对 a 仿射的条件下，瞬时 Hamiltonian 是线性的。
此时可能是最优切换，而非同时分散权重。共享噪声、偏好相关性、真实
二次风险或并行成本可产生内点组合，但需要由真实 law 推导。

对满足严格凹二次形式的特殊问题，才得到

\[
\max_{a\in\mathcal A}\;g^\top a-\tfrac12a^\top Qa,
\qquad Q\succ0,
\]

并通过带约束的稳定线性求解/active set 求配置。协方差必须是条件
未来效用增量和完整状态耦合所对应的对象；随意计算输出 embedding
的 covariance 并套 inverse-covariance 权重没有这样的最优性保证。

生成模型的随机控制训练已有相关工作：
[Adjoint Matching (ICLR 2025)](https://proceedings.iclr.cc/paper_files/paper/2025/hash/852f50969a9e523ec41d26f2f68bd456-Abstract-Conference.html)
研究 flow/diffusion 的控制微调及特定 noise 条件；
[DiffCon (ICML 2026)](https://proceedings.mlr.press/v306/yang26bk.html)
以转移核重加权和 divergence 代价处理 diffusion 控制。
本项目的核心新增验证义务在实际 Hepta hybrid law、非熵递归 profile、
真实联合多模态语义、硬预算和闭环净收益，不能仅以“用了控制论”作为
新颖性或有效性的证据。

## 9. 完整评价矩阵

| 训练 | 推理 | 主要隔离的问题 |
| --- | --- | --- |
| 分布训练 | 强固定 schedule | 联合生成能力及原始成本基线 |
| NDU 训练 | 同一固定 schedule | 训练目标本身的增益/分布退化 |
| 分布训练 | 动态 NDU 控制 | 推理控制的净增益和规划开销 |
| NDU 训练 | 动态 NDU 控制 | 二者组合与交互，而非混淆贡献 |

所有格子使用相同输出义务和独立 observer，并报告最差任务、失败、
实际成本、分布覆盖、跨模态同步和不确定性。对照包含零查询 fixed、
myopic、受同预算约束的有限 planner、STOP0 和同容量 ordinary 核。
评价需要多个重新训练 replicate；只有 source bootstrap 不能覆盖
训练随机性的全部不确定性。若动态策略输给强 fixed，结论就应保留为
负结果，继续查控制、critic 和成本，而不是放宽 baseline 或删任务。
