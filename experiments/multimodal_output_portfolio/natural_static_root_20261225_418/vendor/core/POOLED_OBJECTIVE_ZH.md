# 等权 context 的 pooled NDU 目标与可见输入接口

本模块只聚合已经正确构造的每情景 log moment。它不加载媒体、改变 decoder、生成策略或添加第二套 score。接口为 `aggregate(log_moments, eta=4.0)`：非空 tuple，每项须为 CPU、float64、零维、有限 Tensor；context prior 固定等权。eta 是固定正有限标量，不作为可训练 Tensor。输入原有的 policy/payoff/state/feedback autograd 链全部保留；返回的风险权重也不 detach。

输出 `PooledObjective` 包括 `pooled_ce`、`loss=-pooled_ce`、`mean_conditional_ce`、各情景 `conditional_ce`、`weights` 和 `pooled_log_moment`。它可接受无梯度的冻结值作评价，但不会凭空给常数构造参数依赖。

## 正确目标和 VJP

设每情景已经构造完整有限叶律：

\[
\ell_i=\log\sum_j\pi_{ij}(\theta)e^{-\eta R_{ij}(\theta)},\quad
C_i=-\ell_i/\eta.
\]

\(R_{ij}\) 必须先合成同一次输出的多模态质量与实际路径费用；不能分别求各模态 CE 后相加，也不能把随机费替换为平均费再扣。全局目标为

\[
U=-\frac1\eta\left(\operatorname{LSE}(\ell_1,\ldots,\ell_n)-\log n\right),\quad
L=-U,\quad w_i=\frac{e^{\ell_i}}{\sum_k e^{\ell_k}}.
\]

因此 \(dL=\sum_i (w_i/\eta)d\ell_i\)；若接口提供的是条件 CE，则其 loss cotangent 是 \(-w_i\)，不是 \(-1/n\)。**不能把 L 写成权重乘条件 CE 的平均**，因为 w 本身依赖参数且该表达式不是上述 log-sum-exp 目标。

令 \(\rho_{ij}=\pi_{ij}e^{-\eta R_{ij}}/\sum_k\pi_{ik}e^{-\eta R_{ik}}\)，则

\[
dL=\sum_{i,j}w_i\rho_{ij}\left(\frac1\eta d\log\pi_{ij}-dR_{ij}\right).
\]

这同时包含 policy score 和 payoff 路径，包括共享参数通过 payload/state 影响后继 policy 的链。若完整 `log_moment` 已由 `logπ−eta*reward` 可微构造，普通 autograd 已有这两项；外面再添加一遍 REINFORCE/score 会重复计算。若上游主动 detach 了概率、reward 或中间状态，本聚合器不能补回丢失链。

log-sum-exp 的凸性给出 \(U\le n^{-1}\sum_i C_i\)，相等当且仅当各条件 CE 一致。两种目标甚至可给相反方向：两个等权情景确定 reward 为 \(\theta\)、\(1-2\theta\)，eta4、theta0 时，pooled loss 导数是 \((-1+2e^{-4})/(1+e^{-4})<0\)，平均条件 CE 对应 loss 的导数却是 \(1/2>0\)。这不是实现噪声，而是全局风险偏好不同。

## 人工资格草案

`verify_pooled_objective.py` 不读取任何媒体或真实模型。它固定 3 个可见情景，每个情景 root3 × child2 共 6 个事件；同一 5 参数向量同时控制 root/child 概率、连续 state 和终端 reward。全局 18 原子直接展开、完整 autograd、独立逐原子 policy/payoff VJP 应一致；6 个方向用两步长共 12 次比较。另检查删除 policy 或 payoff 的负对照、非均匀事件概率/非均匀风险权重、返回 weights 保持梯度、Jensen 等号与反号例，以及 8 个非法/下溢输入拒绝。

这里的非均匀权重是 tilted context 权重及条件事件概率，不是偷偷改成非均匀 context prior。资格源码在根公开冻结前不运行；检查通过也不产生媒体效果、训练改善或总体保证。

## Soft 训练与 actual payload 必须分开

自然媒体新切片显式区分连续 soft decoder/feedback 与实际序列化、解码后反馈。前者的 loss 梯度仅属于所声明的 soft 图：ASCII 概率、连续数值像素/波形、soft floor policy 等都按其定义回传。后者按实际 payload、整数 count16 策略和真实 evaluator 另行产生完整有限律。

训练时不能将 actual 前向、soft 反向的 straight-through 混合称为 actual codec 的准确梯度。本模块本身没有 STE；上游必须保持声明的图。若 reward 使用 `min` 等非光滑操作，自动微分在 tie 处给定的是所选 subgradient，不能将其说成处处唯一的经典导数。

第一次序列化后的反馈可能改变后继 16-F64 carry、policy 和输出，故不能把终端一次 PNG 量化误差界直接用作整个两轮闭环的误差界。须分别报告 soft pooled CE、soft 平均条件 CE、actual pooled CE、actual 平均条件 CE，以及实际模式之间的 gap；用于选择的 actual 指标必须按预注册规则计算。input memory/copy 仅含已观测 payload 和公开缺失 mask，隐藏 target 只能出现在离线 reward，不得进入 actor、copy buffer 或后继状态。

这些规则沿用项目已区分的 [root CE 与平均条件 CE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md) 语义。此处只落实聚合接口和可执行导数资格，不把 16-F64 自然媒体 carry 与另一个 full-law QVI 的 400 坐标状态混同。
