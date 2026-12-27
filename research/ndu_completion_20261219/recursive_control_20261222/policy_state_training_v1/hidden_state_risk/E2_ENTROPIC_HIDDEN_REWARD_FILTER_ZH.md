# E2：隐藏过去 reward 的固定 η entropic 过滤状态

**状态：理论与可执行数学接口候选，待 Root 审阅、待 Git 推送。** 本文不修改已审状态充分性稿，不进行新 H、模型、拟合、求解器或数据调用。目标是在一个固定正 η、有限隐藏 Markov state、有限服务 horizon 的 profile 内，把未公开过去 reward 对后续控制的影响保留下来。物理 belief 与指数权重承担不同职责；这里不声称一般隐藏 NDU 都有同样的有限维闭包。

## 1. 目标、信息与最小 Markov 前件

时点 t 的隐藏状态为 Z_t∈𝒵，𝒵 有限；公开历史 H_t 包含已返回 observations、公开过去动作、服务完成/失败、预算、clock、phase、输出 masks 和模型/目标版本。过去累计增量 reward 为 R_t=Σ_{s<t}r_s，未必由 H_t 揭示。最终目标是在同一 episode 内最大化固定 η>0 的条件 CE：−log E[exp(−η(R_t+未来增量+终端 G))|H_t]/η。若改成每次决策都丢弃未公开 R_t、重新从未来 reward 开始计 CE，那是另一个目标。已知的费用只计一次，且硬预算 owner 的可行性约束仍单独保留。

动作 a_t 只能依据公开 H_t 和合法内部状态选择；如允许随机控制，其随机源在给定 H_t 后不能预见 Z_t、R_t 或未来环境噪声。给定公开 history 与动作后，它不对当前隐藏分布额外筛选。下一服务由联合核 q_t(z′,o,dr|z,a;public_state,version) 描述；为简写，下文省略最后两个固定参数。o 是成功返回时真正公开的 mark，可包含部分 reward 信息；没有返回的 packet 或隐藏质量不能提前当作 o。

```math
P(Z_{t+1}=z',\ O_{t+1}=o,\ r_t\in dr\mid Z_t=z,R_t,H_t,a_t=a)
=q_t(z',o,dr\mid z,a),
\qquad
\sum_{z',o}\int q_t(z',o,dr\mid z,a)=1.
```

这条条件独立是闭包的实质前件：已知当前 Z_t 与公开状态后，下一步核不再依赖遗漏的 R_t 或其他隐藏历史。若未来 dynamics、reward、终端 assessment 还依赖未纳入 Z_t 的隐藏变量，必须扩充状态，不能仍用这个 q。本文取有限 observation 字母表；连续 observation 可在明确支配测度与条件密度版本下作相应 a.e. 公式，不凭零概率点直接相除。假设有限 horizon 内累计 reward 和终端 G 有界，以保证以下指数矩严格正且有限。

## 2. 同时保留物理 belief 与指数加权质量

b_t 是真实物理 law 下的 posterior。ξ_t 不是概率分布，而是把已经发生但未公开的 R_t 的指数因子一起条件化后的向量。两者均只由公开 history、合法已知动作及冻结模型核计算，不读取本次隐藏 Z_t 或隐藏 reward 实值。

```math
b_t(z)=P(Z_t=z\mid H_t),\qquad
\xi_t(z)=E[e^{-\eta R_t}\mathbf1_{\{Z_t=z\}}\mid H_t],
\qquad
m_t=\sum_z\xi_t(z)=E[e^{-\eta R_t}\mid H_t],\qquad
\beta_t(z)=\xi_t(z)/m_t.
```

β_t 是归一的指数倾斜 belief，m_t 保留过去 reward 的总指数矩。它们不能替代物理 b_t 来计算真实输出风险。若 R_t∈[L_t,U_t]，则 exp(−ηU_t)b_t(z)≤ξ_t(z)≤exp(−ηL_t)b_t(z)；因此 b_t(z)=0 当且仅当 ξ_t(z)=0，且 m_t>0。初始没有隐藏过去 reward 时，R_0=0、ξ_0=b_0、m_0=1。若 episode 从中途接续，必须用原历史的 ξ，不能重置成 b。

## 3. 准确过滤：共同分母是物理观察概率

定义两个服务矩阵。Q_o 是普通转移加 observation 的质量，K_o 多乘一次当前增量 reward 的指数；这次相乘不可遗漏，也不可在下一 CE 备份中重复扣算。

```math
Q_o(z,z')=\int q_t(z',o,dr\mid z,a),\qquad
K_o(z,z')=\int e^{-\eta r}q_t(z',o,dr\mid z,a),
\qquad
D_o=P(O_{t+1}=o\mid H_t,a)=\sum_{z,z'}b_t(z)Q_o(z,z').
```

对 D_o>0 的真实 observation，两个 posterior 的准确更新如下。b 用 Q，ξ 用 K，但它们的分母都是同一个物理 D_o。不能用倾斜观察质量代替 ξ 的分母后仍称该结果为 ξ。

```math
b_{t+1}(z')=\frac{\sum_z b_t(z)Q_o(z,z')}{D_o},\qquad
\xi_{t+1}(z')=\frac{\sum_z\xi_t(z)K_o(z,z')}{D_o}.
```

**直接证明。** b 的式子是 Bayes 公式。对 ξ，先将对新公开 history 的条件期望写为事件 O=o 上的分子除 D_o；将 R_{t+1}=R_t+r_t 代入，再按 Z_t 分解，使用第 1 节的 Markov 条件独立，得到下一式。公开动作的独立随机化若存在，其条件概率在 Bayes 分子分母中是同一个公开因子，故抵消；这不允许动作读取隐藏 Z。

```math
\xi_{t+1}(z')
=\frac{E[e^{-\eta(R_t+r_t)}\mathbf1_{\{Z_{t+1}=z',O_{t+1}=o\}}\mid H_t,a]}{D_o}
=\frac{\sum_z E[e^{-\eta R_t}\mathbf1_{\{Z_t=z\}}\mid H_t]
\int e^{-\eta r}q_t(z',o,dr\mid z,a)}{D_o}.
```

若 D_o=0，则该 observation 在模型的当前公开 law 下不可能；不定义 0/0，不输出“均匀 posterior”或沿用旧 belief 来冒充更新成功。实际收到这种 mark 应保留原状态与 observation，报告模型/来源不一致或未覆盖分支。bounded reward 前件下，D_o>0 必然使新的总指数矩也严格正；浮点下溢得零是数值失败，不是可删去的概率事件。

## 4. 倾斜归一与总 moment 必须成对保存

将 ξ=mβ 代回更新式，记倾斜观察质量 K̄_o=ΣβK_o。β 的归一分母是 K̄_o，而 m 的更新还含 K̄_o/D_o；这样才与 ξ 的物理条件定义一致。

```math
\overline K_o=\sum_{z,z'}\beta_t(z)K_o(z,z'),\qquad
\beta_{t+1}(z')=\frac{\sum_z\beta_t(z)K_o(z,z')}{\overline K_o},
\qquad
m_{t+1}=m_t\frac{\overline K_o}{D_o},\qquad
\log m_{t+1}=\log m_t+\log\overline K_o-\log D_o.
```

Σ_oD_o=1，但 Σ_oK̄_o=Σ_zβ_t(z)E[exp(−ηr_t)|z,a] 一般不等于 1。因此 K̄_o 不可直接当作真实 observation probability。只保存归一 β 会丢失 episode 条件 CE 所需的总 moment；只保存 b 和 m 也可能丢失过去 reward 与当前隐藏状态的相关性，第 7 节给出同 b、同 m 但动作相反的例子。log m 是一种等价表示，不改变上述数学；具体数值实现仍需范围与舍入验收，本文没有执行它。

## 5. 什么时候 ξ 可以简化成 scalar×b

若 R_t 已由公开 H_t 确知，则 ξ_t(z)=exp(−ηR_t)b_t(z)。这是一个充分条件。它不是必要条件：即使过去 reward 未揭示，只要其条件指数矩对当前隐藏状态相同，也可能得到同样的分解。准确的代数条件如下，零 posterior 的 z 不需要作条件除法。

```math
\xi_t(z)=b_t(z)\,E[e^{-\eta R_t}\mid Z_t=z,H_t],\qquad
\xi_t=c_t b_t
\iff
E[e^{-\eta R_t}\mid Z_t=z,H_t]=c_t
\ \text{for all }z\text{ with }b_t(z)>0.
```

在这个等式成立且未来核只依赖当前 Z/public state 时，条件总 moment 可因式分解为 c_t 倍物理未来 moment；总 CE 为 −log c_t/η 加未来 CE。已知 R_t 时前项就是 R_t。这个公共标量可从当前动作排序中提出，但不能从完整 episode 的值账删掉；也不能删除与过去成本关联的预算、deadline 或其他合法性字段。一次偶然的 ξ=c b 不保证所有后继仍成立，除非整个合同保证每步 reward 公开，或重新验证上述条件矩不变式。

## 6. 用过滤状态评估固定策略，而不做非法 Bellman 拼接

令 π 是同一合法全局策略。终端 assessment 的条件指数矩记为 c_T(z)=E[exp(−ηG)|Z_T=z,H_T]；要求终端的未公开部分在给定 Z_T/public state 后也不再依赖遗漏的 R_T。若不成立，应把相关隐藏变量纳入 Z，或者承认本闭包失败。以 W_t^π 表示同一 episode 全部 reward 的条件指数总矩，固定策略的 tower 公式为：

```math
W_T^\pi=\sum_z\xi_T(z)c_T(z),\qquad
W_t^\pi(H_t,a_t)=\sum_o D_o\,W_{t+1}^\pi(b_{t+1}^{o},\xi_{t+1}^{o},\text{public}_{t+1}^{o}),
\qquad V_t^\pi=-\eta^{-1}\log W_t^\pi.
```

上述等式条件于当前已公开选中的 a_t。若在动作随机化之前评价，则还须先用 π(a|H_t) 对这些 W_t(H_t,a) 求和，再取 −log/η；不能平均各动作的 CE。这里 W_{t+1} 已通过 ξ_{t+1} 包含 r_t，所以外层不能再乘一次 exp(−ηr_t)。每个可达服务都沿同一固定 π 求值；只有另有策略类矩形/合法拼接证明时，才可以在每个状态独立取 min W 或 max V。共享神经参数、同 canonical key 的绑定和全局风险预算不自动满足该前件。若写 W=m·W̄，则恒等地有 W̄_t=Σ_oK̄_oW̄_{t+1}；但若策略或约束依赖 m，不能借这个代数消去状态中的 m，也不能把 K̄ 当成物理概率。

## 7. 精确反例：相同 b 与 m，最优动作相反

取 η=1、Z∈{0,1}，物理 prior 为 (1/2,1/2)，Z 在两阶段保持不变。过去动作 C∈{A,B} 是公开的，可以由一个与 Z 独立的公开硬币选出；之后只返回恒定 observation，不揭示质量 reward。A 的过去 reward 在 Z=0/1 为 0/−log4；B 为 −log4/0。于是两条公开 history 的 b 都为 (1/2,1/2)，但 ξ_A=(1/2,2)、ξ_B=(2,1/2)，m_A=m_B=5/2。它们是同一有限隐藏模型在不同公开过去动作后的合法 posterior，未让 controller 读取 Z。

| 当前 history | ξ | 未来 a₀ 的指数向量 (1,4) | 未来 a₁ 的指数向量 (4,1) | 最大 CE 的动作 |
| --- | --- | --- | --- | --- |
| 已做 A，reward 未揭示 | (1/2,2) | 总 moment 17/2 | 总 moment 4 | a₁ |
| 已做 B，reward 未揭示 | (2,1/2) | 总 moment 4 | 总 moment 17/2 | a₀ |

future 指数向量是 exp(−G(z,a))，即相应终值为 0 或 −log4。CE 为 −log moment，所以比较方向是选更小的 moment。最优值 −log4 严格高于错误动作的 −log(17/2)。若只用物理 b 评估未来两动作，它们的指数均值都为 5/2，无法表达相反的排序；即使再给 m=5/2 也没有帮助。一般固定 η 只需把这些 reward 除以 η，数值 moment 不变。

随机控制同样不能读取 Z。对 history A，以概率 p 选 a₁ 的总 moment 为 p·4+(1−p)·17/2，唯一最优 p=1；history B 则唯一最优选择 a₀。若压缩 actor 只见相同的 (b,m)，它在两个 history 只能采用同一随机规则，因此不能同时最优。该例是一个精确数学 profile；公共固定成本若两处相同，会共同缩放指数矩而不改变排序，不能据此宣称实际 observation 或过滤计算免费。

## 8. 输出风险、公开观察与合法资源账

对任意有限所需输出 j，其真实错误事件 e_j 的概率按物理 law 计算。若终端风险在 Z_T/public state 下的条件值为 g_j(z)，则 R_j(H_T)=Σ_z b_T(z)g_j(z)；递推时使用原 q、物理 D_o 和 b 的更新，不使用 β 或 K̄。例如 e=1{Z=1} 在上例的实际概率一直为 1/2，ξ_A 的归一 β_A=(1/5,4/5) 不能把真实风险改成 4/5。若风险依赖过去路径或已完成输出，Z 或公开状态必须保留相应有限 flags；仅有当前隐藏标签的 posterior 不自动充分。

```math
R_j^\pi(H_t,a_t)=\sum_o D_o R_j^\pi(H_t,a_t,o),\qquad
R_j(H_T)=\sum_z b_T(z)g_j(z),\qquad
\text{physical risk does not use }\beta_t\text{ or }\overline K_o.
```

动作抽样前的风险还要按公开 π(a|H_t) 求和。E2 状态还必须包含当前允许服务、剩余 budget/deadline、reserve、refine_counts、phase、paid/completed/output masks 以及目标/模型版本。actor 在付费 observation 成功返回前只能使用旧公开状态；启动即付费而完成才交付的语义不能合并。失败/超时应有固定 kernel/吸收状态或明确的未覆盖处理，不能用数学过滤跳过物理失败前缀。将 public text、packet 与 modality 名称拼到 adapter 时，保持原公开 disclosure 合同；session 身份与统计 state 身份分别绑定。

## 9. 编码器、模型版本与梯度接线

在本有限 profile 中，一个候选控制信息状态是 `(public_control_state, b_t, ξ_t, η, kernel/model/target version)`，或等价地 `(public_control_state, b_t, β_t, log m_t, versions)`。这是有限维实数状态，不是一个自动可穷举的有限状态表。public_control_state 必须保全后继核、合法动作和策略需要的全部公开记忆；若它们仍依赖额外 raw history，就应保留该 history，不能因增加 b/ξ 而自动删去。encoder 若只输出普通 b，必须另证第 5 节的标量分解不变式；否则会丢掉上例中的动作信息。神经 encoder 若输出近似 b/ξ，需要另有过滤误差、profile 值误差与各风险误差验收，不能仅按 embedding 维数认定充分。

当前实际 E64 bank 和 main 接线没有为本模型提供经过估计及验收的联合 q、隐藏 reward 核或终端 assessment 条件律。因此本文的核、维数、误差和自然任务收益都不填实际数值。模型版本一变，旧 posterior 不得无条件复用；应从同一保存的公开 history 按新核重新过滤，或给出专门的状态迁移等价证明。重新过滤的计算成本也需登记。

固定 η、固定公开 history/动作序列与共同支持，在允许微分穿过有限求和/积分的条件下，过滤的参数导数有直接的商法则。记 B_j=Σ_z b_zQ_o(z,j)、C_j=Σ_zξ_zK_o(z,j)、D=Σ_jB_j。∇B 和 ∇C 必须同时包含前一 belief/权重与当前核的导数。

```math
\nabla B_j=\sum_z[(\nabla b_z)Q_o(z,j)+b_z\nabla Q_o(z,j)],\quad
\nabla C_j=\sum_z[(\nabla\xi_z)K_o(z,j)+\xi_z\nabla K_o(z,j)],
\qquad
\nabla b'_j=\frac{\nabla B_j-b'_j\nabla D}{D},\quad
\nabla\xi'_j=\frac{\nabla C_j-\xi'_j\nabla D}{D}.
```

在固定 reward mark 坐标下，∇K=∫exp(−ηr)∇q；若另用固定基础变量和 r_θ 的可重参数化表示，则还须加入 −ηexp(−ηr_θ)∇r_θ 的 chain term，不能漏掉或与 law score 重复计算。D 随模型改变时，两个商式都不能忽略其导数。η 仍固定；训练 η 属于另一公式和目标版本。

```math
M_\theta=\sum_z\xi_{t,\theta}(z)F_\theta(z),\qquad
\nabla[-\eta^{-1}\log M_\theta]
=-\frac{\sum_z[(\nabla\xi_{t,\theta}(z))F_\theta(z)+
\xi_{t,\theta}(z)\nabla F_\theta(z)]}{\eta M_\theta}.
```

F_θ(z) 在此表示同一未来策略与终端合同的条件指数 moment，不是前稿的 Riccati F_E。这只是固定 history 上的模型全导数；若求整个 episode 的期望梯度，还要处理 history、动作选择与 observation law 随 θ 的变化。共享 actor 的全局参数在所有 cell 中相同，不能局部各选一个 θ；硬 argmax/RNE/clip 的实际梯度也不能由平滑代理自动替代。本文没有给任何真实环境的无偏 policy-gradient 声明。

## 10. 有界实现接口、拒绝语义与未执行状态

一个最小过滤调用只接收已公开 observation 对应的两个矩阵 Q_o、K_o，以及已绑定版本的 b、ξ。K_o 来自核内对隐藏 r 的积分，不接收本次隐藏 realized r。固定 n=|𝒵| 时，主循环是两次 n×n 矩阵向量乘法；输出 b′、ξ′、β′、m′、D_o、K̄_o 及输入版本。下列是数学参考伪代码，不是已执行的浮点实现或数值验收结果。

```text
filter_step(b, xi, Q_o, K_o, version):
    require fixed n and matching model/target/eta version
    require b >= 0, sum(b) = 1, xi >= 0, same support
    require 0 < sum(xi) < infinity
    require Q_o, K_o obey the declared joint-kernel bounds
    B[j] = sum_z b[z]  * Q_o[z,j]       for all j
    C[j] = sum_z xi[z] * K_o[z,j]       for all j
    D = sum_j B[j]
    if D == 0: return impossible_observation, no posterior
    require D > 0 and 0 < sum_j C[j] < infinity
    b_next[j]  = B[j] / D
    xi_next[j] = C[j] / D
    m_next = sum_j xi_next[j]
    beta_next[j] = xi_next[j] / m_next
    Kbar = sum_j C[j] / sum_z xi[z]
    return b_next, xi_next, beta_next, m_next, D, Kbar, version
```

若单步 reward∈[l,u]，局部矩阵须满足 exp(−ηu)Q_o≤K_o≤exp(−ηl)Q_o，且全部 observation 的 Q 总行和为 1。准确核下，D>0 与同支持条件推出 ΣC>0；实际有限精度若无法确认正性、归一或范围，应返回 numerical_unknown/error 并保留输入/前缀，不能偷偷给分母加 epsilon、删除小质量分支或导出构造成功。

停止、失败与部分输出需要各自声明 observation/终端核，不能仅测试成功 mark。输入只读、完整版本/来源 pin、before/after 身份、工作上界与失败产物属于后续执行壳的职责；本文不预填它们已经通过。物理 budget 与时钟由原 owner 维护；过滤的 n² 算术、核估计、encoder 和服务传输都不是自动免费的。若未来 profile 采用变化 η、一般 nonlinear hidden driver、不可有限表示的历史依赖或未界定 reward，这个有限维闭包定理不直接适用。

## 11. 本次结果与来源边界

本稿从条件期望和 Bayes 公式直接证明 b/ξ 过滤、倾斜归一和总 moment 递推；给出同 b、同 m 而动作相反的精确有限例子，并把真实输出风险继续绑定物理 law。ep11_peer 仅作纯符号窄核，确认分母、支持/正性前件、标量分解条件与 17/2 对 4 的反例；不记作模型或全文执行通过。

它是对[已保存的编码器控制充分性稿](https://chatgpt.com/space/page_2ee732edbbf48191a2bffef31fd0372b)的独立 E2 补充，不编辑旧 Page，不用 Riccati 常数替换当前 entropic profile。实际联合核尚未估计/验收，实际过滤器、encoder 状态适配和自然 decoder 仍待具体来源及执行合同；本稿没有增加任何实际 forward、fit、rollout、CAL/TEST、H 或 Git 调用。
