# 带噪内部控制编译：独立数学与结果审查

日期：2026-12-08。对象：`weight_work/noisy_boundary_compiler/`。本次独立阅读协议、拟合器、执行脚本、transfer-bound 脚本和中文 README，并从封存 JSON 重新统计全部 160 次拟合；没有重新执行优化或大批前向实验。9 个 delivery 文件、结果记录的本地源码和上游源码 hash 均一致。

## 结论与真实失败范围

当前结果支持一个有限、明确的结论：**给定完整 current laws 与带有已知绝对误差上界的内部 control targets，retention-nullspace 中的 ridge / constrained least squares 能扩大合法可执行编辑的范围；合法性不保证目标行为保真。**

独立重算的数量如下。零噪声重复包含相同确定性问题，不能计为独立统计证据。

| 方法 | 尝试 | 通过运行/参数域 | holdout 最大边界误差 ≤ 1e-4 |
|---|---:|---:|---:|
| 原 exact projection | 40 | 8 | 8 |
| retention LS | 40 | 24 | 24 |
| retention ridge | 40 | 40 | 32 |
| retention trust | 40 | 40 | 32 |
| 合计 | 160 | 112 | 96 |

全部 16 个“合法但不保真”候选均在 `eta=.01`，属于 ridge/trust。最坏 holdout 边界误差为 `0.0046352043`。原程序不编辑时相对 teacher 的最坏误差是 `0.0032058422`，因此某些噪声编辑甚至比保留原程序更差。README 第 6 节明确披露这一点；总状态 `PASS` 表示数值资格与记录完整性通过，**不表示 160 次编辑全部成功**。

## 1. 目标噪声同时影响 design 和 RHS

`run.py:47–49, 271–285` 根据 noisy controls 重新调用原 `design_context`，同时重建 C/R/b columns 与 inverse-tanh RHS。不是在干净矩阵上单独添加 RHS 噪声。

设真实 control 为 `u*`，观测为 `u*+e`，`||e||∞≤eta`。真实 teacher 的行界满足同一权重 `v` 下预算 `κ*=.75`，则

\[
\widetilde t-\widetilde D\theta^*
=(\widetilde t-t)-(\widetilde D-D)\theta^*,\qquad
|r_i|\le\left(L_{t,i}+\kappa_*v_i/v_{\min}\right)\eta.
\]

这里 `L_t=1/[1-(u_cap/U)^2]`，`u_cap=max|observed u|+eta<U`，覆盖真实与观测之间的整条线段。control-dependent columns 的影响由真实 teacher 的 weighted contraction certificate 控制。`robust_compiler.py:76–82` 使用 observed targets 与预先声明的误差界，未访问 clean target 或 holdout 来选择 regularization。量化不要求均值为零，也符合这条确定性界。

`run.py:83–159` 额外保留 clean root residual、teacher 在数值 retention nullspace 外的 projection error，以及由 design perturbation 乘该误差形成的修正。这些是实际 teacher fixture 的事后数值修正，不应误称无需 ground truth 的线上误差证书。

## 2. 参数界没有把欠条件问题隐藏掉

在 full-column-rank noisy reduced matrix 上，LS 误差等式 `z_hat-z*=A_tilde^+ r` 成立。feature derivative 给出 `||E||₂≤sqrt(m) eta K_i`；乘正交 null basis 不增加范数，Weyl 下界也随之成立。README 明确指出：下界为负时只是这条充分条件失效，不等价于实测矩阵已经降秩。

Ridge 分解同时保留 noise transfer 和 shrinkage bias；正则化没有被描述成无代价恢复 teacher。当前 ridge 规则是预先固定的 deterministic choice，不是从本轮 holdout 调到最优。

约束 trust 使用 `theta=theta0+Nz`，每行 `||z||≤.1`。四行正交分块因此满足全局 edit norm `≤.2`，但这比一个全局 `.2` 球更严格。README 正确避免宣称求得整个全局球上的最优解。teacher 每行 edit `.03`，确实在该信赖域内。

## 3. Trust certificate 和数值最优性

`robust_compiler.py:34–47` 将 weighted L1 ball 展开为全部符号面：下层 3 个非零约束系数对应 8 面，上层 5 个对应 32 面；这与逐项绝对值约束等价。

SLSQP 求解稍向内的 row radius / contraction budget，最后用原外部预算验收，未 clipping。原始可行无约束 LS 是同一凸约束问题的全局最优解，所以其 fast path 合理。其余解额外记录 optimizer 状态、约束违反和数值 objective gap；最终合法域并不只靠 optimizer success。

对外部可行集中的 candidate `t`，任意非负 multiplier `lambda` 都给出

\[
F(t)-F(t^*)
\le 2(R/R_{\rm inner})\|\nabla F+G^T\lambda\|
-\lambda^Tg(t).
\]

这是凸性加 feasible-set diameter 的后验界，不要求这些 NNLS multipliers 恰为最优 KKT multipliers。代码 `robust_compiler.py:121–149` 用外部约束 residual 而不是把轻微内域违反伪装成不可行性，也正确取消了 solver 的 objective rescaling。它仍是浮点数值 certificate，未提供 interval-arithmetic 的严格舍入包络。

本轮 112 个 accepted candidates 最大 weighted row bound 为 `0.7499999999000001<.75`；最大 retention boundary error 为 `8.17124e-14`。这些数值与 README 一致。

## 4. 从参数变化到自主边界误差

对同一固定 full law/context，candidate map 在 weighted infinity norm 下收缩。把 candidate 固定点方程减去 teacher 方程，再用 tanh 的 1-Lipschitz 性，可得

\[
\|\widehat b-b^*\|_\infty
\le\frac{\max_i B_iv_i}{1-\kappa}
\max_i\frac{|d_i(u^*)\Delta\theta_i|}{v_i}.
\]

`run.py:163–197` 加入 teacher preactivation residual 和 candidate fixed-point residual；其单位和加权范数一致。自主验证重新调用完整控制求解器，没有把 noisy / clean target control 直接当作运行输出。

Transfer 分析在所有 fits 冻结后才声明，`FOLLOWUP_ANALYSIS.md` 明示时间顺序，并保留原 `RESULTS.json` hash。LS 使用 `d_hold N A_plus`；ridge 保留 bias；trust 用 teacher 可行性和凸目标 gap 推出

\[
\|\widetilde A(\widehat z-z^*)\|
\le\|r\|+\sqrt{\|r\|^2+2m\epsilon_{opt}}.
\]

这些推导有效，也解释了“大权重误差、小特定 holdout 行为误差”可以共存。它们是 **已知 teacher 的固定 contexts 条件验证**：holdout design 在 teacher control 处计算，浮点 arithmetic correction 也借助已知 teacher 来估计。它们没有给未见 OOD law/context 或未知 teacher 的部署证书。README 第 5 节和后续分析说明已给出这种范围限制。

每个 accepted candidate 的第一个 holdout 另外使用独立 numerical-threshold/renewal oracle；最大 control/b 差 `1.12355e-13`。这不是对全部 24 个 holdout 都做独立 oracle，更不是 moving-law 多时刻轨迹检验；报告措辞与实际一致。

## 5. 成本、隔离与结论边界

从实际 records 重新求和：

| 成本项 | 秒 |
|---|---:|
| clean training / retention teacher target 获取 | 0.479555 |
| holdout teacher 与 no-edit baseline | 0.613396 |
| 40 份共享 noisy target-field design | 1.506039 |
| 全部 160 次拟合及 certificate | 0.140926 |
| 自主与独立验证 | 42.512491 |
| 整个首次资格脚本 | 45.455714 |

共享 design 只按 40 份计一次；各行 record 重复存储其耗时不应累加 4 次。总脚本时间还含清洁设计、汇总和少量其他工作。这些是此数学资格的实测成本，没有相同监督下的 BP timing 对照，所以不能作为训练加速比。

检查 `fit()` 的参数流：它只接 original、retention systems、observed requested systems/controls、公开域和预设超参数；clean teacher / holdout 在后续 `parameter_bounds` 与 validation 中使用，未返回拟合器。没有看到利用 holdout 调整 lambda、trust radius、噪声等级或接受阈值的路径。

因此接受本轮作为 noise-aware conditional compilation 的独立资格，并接受所有失败记录。它未关闭：从 raw task labels 产生内部 paths/controls、跨时间 credit assignment、长期 moving-law 误差、全模态泛化、无条件 teacher 识别、从零大模型替代 BP 或训练成本优势。
