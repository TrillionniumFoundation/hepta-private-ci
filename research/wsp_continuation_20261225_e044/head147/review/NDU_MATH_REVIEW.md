# NDU 编辑合同独立数学复核

复核对象：主线尚未发布的 `NDU_EDITING_CONTRACT.zh.md`。本复核不改变任何冻结参数、数据或选择结果。

## 正确的核心关系

有限收益分布下，若 eta 域包含最优阈值，$J(\pi)=\max_\eta G_\eta(\pi)$；在基线最优 eta 上提高 support 是提高基线 J 的充分条件，但不同时保证三个预算。先混合完整 PMF 再算 CVaR 的规定正确。

对同一 law、同一费用、同一调用价及允许动作域，有限 DAG 的占用恒等式成立。以 $J=G_\eta+r_\pi(\eta)$ 替换后得到完整 J 的 eta-gap 分解。参数域不同或 terminal decoder 不同时，不能默认沿用同一非负 Bellman gap。

## 需要明确的价格前提

若 Bellman teacher 使用 $c+\lambda$，但报告 J 使用原价 c，则正确分解是

$$J_c(\pi^*)-J_c(\pi)
=\sum_s d_\pi(s)g_{c+\lambda}(s)
 +r^c_{\pi^*}(\eta)-r^c_\pi(\eta)
 +\lambda\big(E_{\pi^*}N-E_\pi N\big).$$

这里 $r^c=J_c-G_{\eta,c}$。若 Bellman 和 J 都使用原 c，最后一项消失。草稿中“固定调用价格”应明确是哪一个价格，避免将 lambda=0 的恒等式直接用于带影子价 teacher。

## 2A epsilon 界：同一受限动作域下成立

令允许动作集为固定 terminal t 与合法 continuations；原 terminal scores 保持、mask 和 first-argmax 规则一致。理想分数为 $y$，实际分数为 $\hat y$，对合法 continuations 有误差界 epsilon，t 的误差为零。对 teacher 动作 $a^*$ 和候选动作 $a$，

$$y_{a^*}-y_a
=(y_{a^*}-\hat y_{a^*})+(\hat y_{a^*}-\hat y_a)+(\hat y_a-y_a)
\le2\epsilon.$$

共同正尺度 A 将分数差变成 Bellman gap，故 $g\le2A\epsilon$，再按候选占用求和即得 support loss 界。若两动作之一为 t，可进一步用 A epsilon，但统一的 2A epsilon 界有效。

必须明确这是受限 teacher。反例：deadline 无 continuation，原 posterior=0.9 固定 SUBMIT_1，而评估 law posterior=0.1；eta=1、费用为零时 unrestricted teacher 的终端效用高出 1.6。此时 continuation 误差 vacuously 为零，但对 unrestricted teacher 的 gap 不是零。因此不能跨 terminal 动作域使用该界。

## 对偶方向正确，但上界对象必须写全

草稿的三个非负乘子符号正确：对可行策略 $L(\pi;\mu)\ge J(\pi)$。设声明的策略/参数域为 $\Pi$，则

$$J^*_{\rm feasible}\le D(\mu):=\sup_{\pi\in\Pi}L(\pi;\mu),\qquad\mu\ge0.$$

也可以使用经证明不低于 D 的可计算上界；不一定要真的求出 maximizer。单个候选的 L 值不是对全体可行策略的上界，受限拟合获得的 L 值也不是。由于负 CVaR 对 eta 还需最大化，固定 eta 的 optimum 一般只是不高于 D 的受限值，不能当作 D 的上界。无需假定强对偶；本文未证明也不应声称强对偶成立。

## 表述边界

- 对“实际保存坐标”的代理证书，必须先从保存字计算 exact delta 并重新认证；requested delta 的证书不能代替它。即使 actual-delta 证书通过，也只覆盖冻结二次目标，不覆盖 Actor 的浮点 argmax 或 NDU 全局最优。
- 当前 X 已扣声明的 read/repair/latency 路径费用，所以应写“J 包含声明路径费用和调用价，未包括所有硬件、实际时延、滑点和研究成本”，避免“只含调用价”的歧义。
- STOP 不可达条件应明确使用实际机器 posterior、三个 terminal 都合法；它是固定参数域限制，不是已经证明模型质量改善。

在这些前提写清后，草稿核心数学关系成立，且与当前 v3 requested/realized 分离的证书方向一致。

## 修订版复核

2026-12-25 重新读取的修订版已明确写入：原调用价与影子价格的差项、受限 terminal teacher 的前提、实际保存并重跑 Actor 的误差、`sup L` 才构成上界、原147证书仍需实际验证、已有路径费用与实际硬件成本的区别。该版核心数学关系通过独立复核。所读文件身份记录在 `V3_STATIC_REVIEW.json` 的 `reviewed_inputs.ndu_contract`，本结论没有修改任何候选或冻结实验参数。
