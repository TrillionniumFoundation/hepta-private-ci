# 真实共享策略与全局初始 NDU 的数值接口

日期：2026-12-25（America/New_York）。主干基线：`c85ff8b89a7111f5deb37e0c42434ab78dac2026`。

## 本次实现

已有 `recursive_node` 对每个节点自由选择最优动作概率，适用于它声明的局部 envelope。真实共享 actor 未必能在所有状态同时实现这个分布，不能直接删去 actor 概率变化的导数。

本次增加 `policy_backup`（实际 actor 与路径费用的完整导数）、`restricted_node`（六通道、不等长事件支持）和 `root_objective`（固定外部 context 分布的全局初始 CE）。这些公式已有理论来源，本次增量是实现与核验，不将有限支持检查记作自然四模态训练或生产采用。

## 实际策略的目标与导数

固定正风险参数 eta、非负温度 tau、合法菜单与正概率支持，条件动作值为

\[
Q_a=-\eta^{-1}\log\sum_jp_{aj}e^{-\eta(r_{aj}+\beta_{aj}V_{aj})}.
\]

实际策略 pi 与 prior pi0 来自两个 logits 向量。程序评价

\[
J(\pi)=-\eta^{-1}\log\sum_a\pi_a
 \exp\{-\eta[Q_a-\tau\log(\pi_a/\pi_{0a})]\}.
\]

令动作层风险信用 W 为指数和中的归一化质量。对实际 actor logits l 和 prior logits b，

\[
\partial_QJ=W,\qquad
\partial_lJ=(\eta^{-1}+\tau)(\pi-W),\qquad
\partial_bJ=\tau(W-\pi_0).
\]

actor 导数包含抽样律与路径费用变化。程序复用已有小 eta 稳定导数，计算 `(1+eta*tau)*law_cotangent`，避免两个接近概率相减后除以 eta。每个动作内部的风险信用记为 w，其他四通道分别是 W_a w_aj、W_a w_aj beta_aj、W_a w_aj V_aj、W_a(p_aj-w_aj)/eta。共享参数对这些对象的贡献必须沿真实依赖相加。

当实际 pi 确实等于逐节点最优 `pi0*exp(Q/tau)` 的归一化时，W=pi，actor 通道消失，恢复已有 soft envelope。tau=0 是明确的无路径正则费用特例，eta 始终为正。

## 全局初始效用

明确选择外层熵风险聚合并固定 context 法则 rho 后，

\[
J_0=-\eta_0^{-1}\log\sum_c\rho_ce^{-\eta_0V_c},\quad
\nabla J_0=\sum_c\omega_c\nabla V_c,\quad
\omega_c=\frac{\rho_ce^{-\eta_0V_c}}{\sum_k\rho_ke^{-\eta_0V_k}}.
\]

rho 是固定评价分布，不能通过降低困难输入的权重宣布能力改善。该外层定义不把任意折扣或异质递归展平为同一终端总回报 CE。

两等概率 context 的反例：V1(theta)=theta，V2(theta)=2-2theta，eta0=1。在 theta=0，条件 CE 均值的梯度为 -0.5，全局初始 CE 的梯度为 +0.6423912339336473；混用会反向更新。

## 实际核验

```bash
python3 experiments/multimodal_output_portfolio/recursive_training_20261224/verify_restricted_actor.py \
  --output experiments/multimodal_output_portfolio/recursive_training_20261224/restricted_actor_verification.json
```

| 检查 | 范围 | 本地结果 |
|---|---|---|
| 独立联合事件定义 | 36 场景，70 位 Decimal，eta 最小 1e-10 | 最大值误差低于 2.23e-16 |
| 实际 actor 六通道 | 216 个方向，STOP 与 refinement 不等长支持 | 最大差分误差低于 3.37e-12 |
| 两阶段共享参数与后继 | 108 坐标，STOP、六通道与 root CE | 最大差分误差低于 1.35e-11 |
| 最优 actor 与既有 envelope | 6 个 profile | 最大值/信用差低于 1.12e-16 |
| 非最优 actor 反例 | 固定 Q、实际策略偏离最优 | actor 导数约 (-0.2653224,+0.2653224)，不能填零 |
| 错误合同 | 12 个风险、温度、支持、折扣及不可表示案例 | 全部拒绝 |

结果文件保留 Python 3.12.16、NumPy 2.3.5、实际耗时和三份源码 SHA-256。这是实现资格检查，不是自然任务泛化、整体训练速度或实际媒体质量结论。

独立审读另发现两个组合层边界，现已修复：两个原语各自保留的正信用相乘仍可能下溢，组合 VJP 现在明确拒绝非零乘积变零；极大有限数的普通概率点积可能溢出，条件均值诊断改用缩放和归一化的有界加权和。根 context 信用与条件 Jacobian 的组合也使用相同检查，并用 `math.fsum` 归约。新增三个下溢拒绝与最大有限数均值用例；最初提交与修复提交可分别核查，不把原数值记录当成修复后源码的验证。

## 连接真实模型

encoder 与 Hepta body 产生当前状态，actor、event head、prior 和费用读取同一版本状态。按真实可行动作保留 outcome/successor 配对，STOP 的终端值必须使用同一效用与成本单位。将六类 cotangent 送回实际前向图，共享 body/encoder 贡献相加、共享后继累加；全局初始 CE 再使用固定 context 风险信用。

推理仍按 `action_probabilities` 与真实事件 p 抽样。`action_credit` 和条件 w 是导数权重，不能替代生成概率。codec、量化、硬停止或 first-passage 改变支持时，需要专门的事件/score 接口；本固定菜单导数不自动穿过不连续变化。实际模型训练与输出评价仍需分别执行，并保留已知代理目标改善而实际质量下降的负结果。

## 来源与复用

- [既有完整生成器导数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)
- [既有正风险原语](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86eb78a3f915f9f0b400f862d83d2657f458640b/experiments/multimodal_output_portfolio/recursive_training_20261224/risk_kernel.py)
- [主干联合控制理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)

`risk_kernel.py` 原字节复用上述既有提交，Git blob 为 `36590bc1f6ce4398a3c33ea712f193898ed1f564`。本次没有将它重新登记为新增算法。
