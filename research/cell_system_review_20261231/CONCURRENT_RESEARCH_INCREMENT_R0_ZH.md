# Hepta 并发研究增量审阅 R0

会话日期：2026-12-31，America/New_York。原件中的 2027-01-02 UTC 时间保持原样。固定审读提交为 0b10cf70589530865d672874602627adaac27800；该提交已由本轮 8d0c5cf27e6dd7dbb8096cdcc20f1ff969467c87 保留。

本报告来自完整研究报告、证明原文和原执行清单的读取。本轮没有重跑这些科学任务，也没有重新计算全部私有数组、14,062,272 个整数点积项或 Copy5 的全部 771 个原件。每项结果绑定原执行和原范围。

## 1. HCSN V5：微小正值与不可表示值已分开处理

[V5 原资格报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/hcsn_fbsde_review_20261231/forest_budget_20270102/QUALIFICATION_ZH.md)记录 2,110 项断言，含 32 个小案例、长度 16／64／128 的三条路径、16 个拒绝案例及三次根调用。候选调用 69 次、旧枚举 41 次、独立枚举 32 次、独立转移 3 次；通常数值域最大归一化误差为 4.740999259844614e−15。原 science wall 3.3192 s、CPU 3.2853 s。四节点固定案例中位数约 0.004060451 对 0.020649733 s，约 5.09 倍，仅属于该原主机和该案例。

[完整 underflow 修复审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/hcsn_fbsde_review_20261231/forest_budget_20270102/review/underflow/FIX_REVIEW_ZH.md)对四个预先固定的 430 位参考案例分别记录：

| 参数 | V5 原结果 |
| --- | --- |
| λ=1、fee=.2、δ=1e−150 | 正常数 1.2414447280901483e−301 |
| 同前、δ=1e−160 | 正确舍入 subnormal 1.24e−321，相对量化误差约 1.07935e−3 |
| 同前、δ=1e−170 | 真值约 1.24e−341，无法用正 binary64 表达，显式 ArithmeticError |
| λ=1e100、fee=2e99、δ=1e−80 | 正值 1.241444728090148e−261，修复旧中间量下溢 |

成功的正常数、正确舍入 subnormal 与不可表示而拒绝必须分别传递。不能把不可表示的正 KL 静默改为数学零，也不能给全部 subnormal 统一相对精度承诺。δ>0 且两侧支持均存在时的严格正性给出分支依据；真正的结构零由对应条件决定。

这直接影响 PRED／CTRL：微小信息量或价值差被错误归零，会改变选择和信用分配。V5 解决的是实际数值可靠性问题，模型容量、一般非线性控制及全任务收益仍分别评价。

## 2. 真实末层训练方向已算出，原验证失败保持

[原独立读回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/frozen_head_direction_stdlib_20270102/actual_local_v2/ROOT_INDEPENDENT_READBACK_ZH.md)及原结论 Git blob 59072298c183f68a9ab7bf121664d9c8432e8b3c 对保存的真实 hidden、rank-8 fullfit 与 signed PCM 做了标准库整数／有理核算。原一次 science 包含 64 个训练样本、270,336 个 binary64 word、219,723 个 logit 和 14,062,272 个整数点积项；模型、tanh、fit、SVD、NDU inverse、参数写入均为 0。

使用实际 image atom 支持 [-4,0]，训练方向导数的严格区间为 [3.9625167953391734e−7, 4.937403367762195e−7]。α=1 给出 F 改善下界 1.9812583976695867e−7、U 下界 1.93293502211667e−7、训练平均 MSE 下降 9.74887675019522e−7。α=1 就是旧 fullfit，而该模型已被原验证门拒绝。这次没有生成新权重、验证样本或采用结果。较紧支持 [-5/4,-1/4] 是未启用条件分支，不能替换实际支持。

原 science 9.07133737 s 与外层 10.85390119 s 相互嵌套。独立读回有 45 项原聚合与身份检查，未重算全部点积项。接续应核真正 OOF 输出、实际执行舍入、费用与独立数据；再次证明同一个训练方向为正不能解决泛化问题。

## 3. 四个 OOF 输出的凹目标提供有限搜索规则

[原证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/oof_output_portfolio_20270102/OUTPUT_PORTFOLIO_CONCAVITY_ZH.md)及其独立数学审阅固定四个已保存 post-tanh 输出，w≥0、Σw≤1，包含零输出。它是输出空间组合；折回 pre-tanh 权重时必须另核表达与执行误差。

固定实际 β=F64(.1)=3602879701896397/2^55，F(Y)=E[Y]−β(sqrt(1+Var(Y))−1) 在收益向量上凹。支持 [-4,0] 内每个坐标偏导至少 p_i(1−4β)>0。各语音收益 Y_i=−1/4−MSE_i/2 对 w 凹，因此复合目标在四维 simplex 上凹。四条坐标方向导数上界全部≤0，可排除整个非负组合域；全部严格<0时零组合唯一最优。跨零区间不支持这种排除。

沿固定输出射线，a_i=mean(t_i r_i)、q_i=mean(r_i²)，有 Y_i(α)=−1/4−mean(t_i²)/2+αa_i−α²q_i/2。若方向下界 g_->0，令 L=(1+8β)E[q]，则 0<α≤min(1,g_-/L) 给出 F 改善至少 αg_-/2。转换到 U 时继续使用原实际系数字；literal F64(1.02) 与精确 1+F64(.02) 不能混同。原证明已修正漏掉概率权重的范数式。

原文件中的新 OOF 方向执行、新权重、采用与独立收益仍为 0。这是可供 LEARN 使用的有限维搜索／停止规则，不是新的已采用模型。

## 4. Copy5 已有完成的实际执行

[完成件入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/ndu_portfolio_continuation_20261229/shared_capture_copy5_completed_actual_v1/README_ZH.md)及完整实际验收、原终态、读回摘要和完整转移件记录：原 science 与 collector 均退出 0，未为本次审计重跑。所读四件 Git blob 为 c624bbcb3b1f5e5c9e9c63b3de0aa22bf92259d5、78b1bc8195cd513a7607185dda5217ae2b77c46d1、f4db725c8dcce9f4a7dcb6b33dd3b2a5f2020f80、797219456ef2f28ba326e949bf5d477f6042a6497。

一个固定 davis:train:bear:w0000 请求以三个新进程执行 prefix、suffix、charged-failure。原批次 1 native、8 neural、2,193,408 MAC、448 事件、24 拒绝（19+3+2），保留 11 prefix。suffix 有 6 neural、0 native、0 原始输入重读；charged-failure 无模型或 native。原普通 owner 有 23 操作，charged-failure 有 3 操作。

完整输出及验证件的实际 native work 为 55,810；原 spawn receipt 的该字段仍为 null，不回写旧 receipt。最大保留 payload 170,865 B、声明上界 325,536 B，都不能当物理数据库配额证明。

原 collector 记录 771 文件、59,435,177 B，加 497 B host stdout 共 59,435,674 B，原检查数 10,176。后续六个指定输出已完整转移并核对。公开原包 795,877 B、260 成员；私有双数据库包 137,935 B，保留完整身份，此次没有加载数据库。早期有限验收与后来完整转移是两个阶段，不追改旧记录。

因此旧“真实工厂与 dispatch 只有源码”的表述只代表当时状态。该固定 Copy5 原执行与保管已经闭合；它仍未产生新训练或自然任务校准，没有证明全成本泛化优势。此前四请求中 selector 落后于合法 copy 的负结果保持。单进程 AS 和若干资源观察也不构成整棵树资源上限证明。

## 5. Copy5→1 的支配剪枝仍需真实条件

[原前缀门证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b10cf70589530865d672874602627adaac27800/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/copy_catalog_dominance_20270102/COPY5_PRECEDENT_AND_PREFIX_GATE_ZH.md)承认旧 15→5 已完成。新 5→1 是有条件的提案：固定同一 profile、完整八期费用、数据支持和路径可行性；配对视频 loss≤1/32 且 K≤1 时，令 δ_k=31(4−k)/256、b_k,t=max(fee_C4,t−fee_Ck,t,0)/10^10、m_k=δ_k d^8−Σ_t K^(t+1)b_k,t。四个 m_k 全部严格正才保留 C4，否则保留完整五动作目录。没有实际费用和状态就不能提前删候选。

旧实际四进程 native interval 路线、55,810 work、设置费 1,300,000 保持。尚未执行的五进程 Decimal／九根提案不能替换旧成本，更不能把实际工作量改记为九根×283。host 证明成本尚未定价时保持未知。

## 6. 对分化 Cell 的下一步要求

PRED／CTRL 接入明确的数值拒绝和完整费用；LEARN 用 OOF 输出、严格方向界与已保存真实参数；ACT／Router 纳入合法 copy，只有完整支配条件成立才剪枝。Gaussian prior 继续打通完整 joint、原观察时刻、参数迁移和原 owner 的单目标交接。

最终目标仍是新字节被原 owner 采用，另一未来任务实际消费，扣除搜索、失败、评价、迁移、恢复与通信成本后出现独立净收益，并进一步提高后续代改进器发现有效改进的效率。
