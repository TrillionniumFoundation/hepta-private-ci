# 局部权重编辑与全局 NDU：效用不下降的充分条件

日期：2026-12-20（America/New_York）。这是针对实际源码契约的数学补充；没有新增模型前向、训练、测试集评估或生产准入。有限时域比较采用明确假设下的反向归纳，不宣称发现通用全局优化算法。

## 1. 先固定实际效用语义

固定提交[dd25ea192c1be82044066706d38d894f74865ee6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dd25ea192c1be82044066706d38d894f74865ee6)中的[NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/docs/learning/NDU_FBSDE_SPEC.md)同时定义内生偏好与递归效用：

$$
dP_t=b_\theta(\cdots)\,dt+\sigma_\theta(\cdots)\,dM_t^P,\qquad
dU_t=-f_\phi(\cdots,U_t,Z_t)\,dt+Z_t\,dM_t^U,\quad U_T=G_J.
$$

源码规格明确区分预测、行为策略、递归价值、噪声敏感度$Z$和权重梯度。$Z\Sigma=B$求解正确，不等于已得到参数梯度或更高效用；标准折扣加性reward只是注册特例。

比较新旧权重时，必须固定外部目标$J$、真实聚合器、终端标准与单位。把utility estimator输出乘以2而不改变行为和外部结果，会制造内部数值上涨，不构成效用改进。候选可以改善同一价值的估计，不能通过修改成功尺度取得“提升”。

## 2. 不依赖权重梯度的有限时域比较

设$V_k(h)$是旧策略在共同历史语义$h$上的真实递归价值。候选策略的一步算子记为

$$
\mathcal B'_k[v](h)
=\mathcal R_J\!\left(h,a'_k(h),
\mathcal L(v(H_{k+1})\mid h,a'_k(h))\right).
$$

其中包含候选实际诱导的转移、观察、Reset、费用、事件时长和终止规则；随机动作的情形相应纳入动作条件分布。对标量价值，假设算子保持continuation的次序，终端效用相同，且在其完整相关历史域满足

$$
\mathcal B'_k[V_{k+1}](h)\ge V_k(h).
$$

则候选真实价值满足$U'_k(h)\ge V_k(h)$。证明：终端相同；若下一层比较成立，则

$$
U'_k=\mathcal B'_k[U'_{k+1}]
\ge\mathcal B'_k[V_{k+1}]
\ge V_k.
$$

有限次反向归纳给出$U'_0\ge V_0$。多维递归价值还需明示相应偏序与算子的单调性，不能自动沿用标量结论。

此条件不限制候选由GPT、解析投影或梯度法产生。困难在于验证真实continuation及候选规律：旧$V$须定义于候选可达历史及算子读取的全部后继支持，包括适用的风险/模型不确定性支持。仅检查旧策略采样过的几条轨迹不够。

Reset与变长终止必须映射到同一有限时域与明确吸收规则。一般递归NDU中，终止后简单补零reward不一定保持终端效用；吸收阶段需要按定义保持该值。

递归效用单调性与时间一致性的经典理论背景见Duffie与Epstein，*Stochastic Differential Utility*，Econometrica 60(2), 353–394，[作者全文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。上述有限归纳只使用列明的假设，没有把一般连续时间FBSDE自动等同于本离散算子。

## 3. 近似critic需要支付误差裕量

若在相关域具有统一界

$$
\|\widehat V_k-V_k\|_\infty\le e_k,
$$

真实候选算子对continuation的Lipschitz常数为$L_k$，计算近似$\widehat{\mathcal B}'_k$的统一误差不超过$\delta_k$，则充分条件为

$$
\widehat{\mathcal B}'_k[\widehat V_{k+1}]
-\widehat V_k
\ge e_k+L_k e_{k+1}+\delta_k.
$$

由两次误差估计，

$$
\mathcal B'_k[V_{k+1}]-V_k
\ge
\widehat{\mathcal B}'_k[\widehat V_{k+1}]
-\widehat V_k
-\delta_k-L_ke_{k+1}-e_k
\ge0.
$$

如果旧策略的近似递归残差上界为$\widehat r_k$，旧算子计算误差为$\delta_k^{\rm old}$，也可使用

$$
e_k\le\widehat r_k+\delta_k^{\rm old}
+L_k^{\rm old}e_{k+1},
$$

从已声明的终端误差界反向传播。这里的界需覆盖全部相关支持；平均MSE、几条探针或经验方差不能直接充当统一界。有限时域不要求每个$L_k<1$，也不推出无限时域收敛。

## 4. 与真实实现的对应

[recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/recursive.rs)实现1–512个事件的标量零噪声路径：

$$
U_k=\operatorname{clip}\left(
r_k+\operatorname{round}_{Q32}(\gamma_kU_{k+1})
\right),\qquad 0\le\gamma_k\le1.
$$

在输入和运算被接受的域内，非负折扣、nearest/ties-to-even舍入及截断保持次序，支持单调比较。但舍入对实数输入有跳变，不能直接宣称该离散算子具有实数递推的$\gamma_k$-Lipschitz常数。误差公式中的$L_k$须针对实际算子和度量另行成立；量化误差计入$\delta_k$。若比较未截断实数目标，还需计入截断差异。

一般随机NDU中，即使固定$Z$，显式离散化也须检查$u\mapsto u+\Delta t f(u,z)$的单调性；$Z$随continuation联动时需检查整个耦合映射。协方差正定不代替该条件。

[group.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/group.rs)按调用者提供的continuation、current、cost和risk计算net并与合法abstain比较。它并未独立证明这些价值估计正确；提高输入critic值不能充当改进证据。

## 5. 本轮执行决定

HIA的作用域和owner检查解决“编辑了什么、可能影响哪里”。上述比较再明确“为什么局部改动可能支持全局非退化”的充分条件。当前Laya/HCSN证据尚不具备完整候选规律和统一continuation误差界，因此该条件没有被标为已满足，也未新增数值准入内核。

原规格要求独立未来效用candidate LCB > baseline UCB，并联合保留能力、支持范围等门槛；置信区间必须针对相同真实估计对象，候选选择和反复监控需预定多重比较分配。理论比较不能替代该实际验收。本轮12个非零HCSN候选继续全部拒绝。

## 6. 已读源码固定身份

| 文件 | Git blob |
| --- | --- |
| docs/learning/NDU_FBSDE_SPEC.md | d7ecc62df03eb1cf9456787b5cc7d916c414b258 |
| codex-rs/hepta-ndu/src/recursive.rs | e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d |
| codex-rs/hepta-ndu/src/group.rs | 5557036931785474c250d74253cac1226d8104fe |

源码核验与数学推导相互区分。这里没有把只读源码、量化回算或解析恒等式标为模型收益实验。
