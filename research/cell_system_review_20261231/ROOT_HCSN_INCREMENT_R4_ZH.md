# HCSN 原费用优化与 PRED 合同：最新并发增量审阅

本件全文读取了提交 `899bc2d6388428000740bdcc83f37b4672686563` 的恒定策略原费用优化结果、全域界证明和高费用唯一最优性证明，以及提交 `1fe6825160733003c27d63f6248a0a9cd7b8050c` 的 PRED 原结果、生产适配器和回归源。本次未重跑其科学搜索、积分、Rust 构建或实际执行器。

## CTRL：风险可行之后，直接比较原费用

[优化器原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/899bc2d6388428000740bdcc83f37b4672686563/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_RESULT_ZH.md)保留原 CountPotential、带符号费用、完整历史、reset／不应期活动时钟和预冻结风险阈值。一次独立科学运行报告 22,674 项断言，随后 4,959 项只读结果检查；五个主场景都达到各自事前 gap 目标，四个严格降费，高费用场景保持原 `+U`。

| 固定场景 | 原费用上端 | 所选费用上端 | 全局 gap 上界近似 | 原目标 |
| --- | ---: | ---: | ---: | ---: |
| single_moderate_fee | 0.340241229687 | 0.177762223412 | 0.0000535175 | 0.0001 |
| single_high_fee_tradeoff | 27.7502810683 | 27.7502810683 | 0.0000822640 | 0.0001 |
| pair_shared_event | 0.695538762604 | 0.498223944760 | 0.00477431 | 0.005 |
| multireset_shared_event | 1.16098411746 | 0.324513974388 | 0.00499150 | 0.005 |
| pair_active_age | 0.581472181728 | -0.071649156794 | 0.00942125 | 0.01 |

表中只是原区间端点的显示近似，接受使用原件中的精确有理区间。负费用来自原带符号费用，不能截零。第五场景原本只有费用面板，此次优化器事前另冻结 ε=0.8；另外四项沿用原 hold 阈值。

[全域界推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/899bc2d6388428000740bdcc83f37b4672686563/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/CONSTANT_POLICY_OPTIMIZATION_ZH.md)在每个 Cell 的恒定动作族内，用完整 episode 耦合证明未来计数随动作不增、活动时间不减；用独立 Cell 的计数律和带符号区间乘加形成盒费用下界。每次二分保持完整动作域覆盖，未决叶仍参与全局下界，只有严格风险不可行或已证费用支配才能删除。

这使有限预算下的 `J_selected ≤ U_best` 与 `L_global ≤ J_const*` 成为可检查的上下界，而不是把搜索终止当作所有盒已经解决。原运行仍有 266 个前沿盒，全部纳入下界。只有 15 个点另用 200 位密度参考对照；底层点值区间核仍是明确的信任边界。

[高费用原例证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/899bc2d6388428000740bdcc83f37b4672686563/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/SINGLE_EVENT_COST_MONOTONICITY_ZH.md)在完整 `u∈[-1,1]` 上给出严格导数上界 `J'(u)<−1805303/7436000<0`，说明 `+U` 是该原例唯一最优恒定动作。此前 hold 的原费用增加约 0.4647692385 仍保留；正确的选择器在这里应允许不改变策略。

原优化器科学墙钟 56.715667019 秒、CPU 56.480003265 秒、子进程峰值 RSS 106292 KiB。它使用 HeptaRuntime 独立 Linux CPU 环境；此前 Colab 配额和 Kaggle 账户阻断原件保留。这些是该原运行报告的资源事实，不是本件新执行，也不是跨系统速度优势。

**对 Cell 的具体影响：** CTRL 可复用这个原费用比较器，先保持原根状态、概率律、历史和 deadline，再对可执行 stored float 核风险与费用。搜索、迁移和验证自身的实际消耗还必须进入系统层 NDU；旧根的费用保证不能转移到另一状态或另一费用合同。恒定族结果也不推出一般历史反馈策略的最优性。

## PRED：真实生产结构错误已有前后像对照

[PRED 原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1fe6825160733003c27d63f6248a0a9cd7b8050c/tools/hcsn/predictor_contract_20270102/REPORT.md)记录原公开预测对象可被改成非法结构，但适配器、learned runtime 和原资格执行器仍返回 Accepted。修复在原适配器检查 synthetic 标记、Q32 outcome 域、正计数、唯一 next-state、checked 概率和及 branch-count 转换。

原前像 R1 的八项回归为一通过、七失败，实际资格执行器接受了七种非法输入；修复后原 crate 的 28 项测试均通过，同一实际执行器保留原生产者正例并拒绝七种非法输入。更早 R0 的测试 import 编译失败保持独立，不并入结果。根端全文读了最终两份相关 Rust 源，确认这些条件在生成 Accepted 回执前执行。

该结果限 HeptaRuntime ai395、Rust default feature 与原执行器边界；没有 HIA feature、业务收益或 durable owner 提交。原报告明确未验证 count 与 branch probability 是否遵循生产者的定点归一化公式，也未认证训练数据或重算 estimate digest。下一接线须保持这个边界：结构合格、来源真实、原当前版本可用和业务状态已提交是分别需要证据的事实。

## 合并与后继约束

上述并发生产修改在 R66 中原样保留。当前 Gaussian worker 的 prior-migration 仍缺独立 profile、完整 `21,072→17,648 B` 协议、正式 native 注册和原 owner 的一次见证派发；其固定源码审计与实现候选分别推进。新的 selection20、ACT preparation、native78 和 migration48 各自按固定输入实测，不把这些互相不同的门合并成“全仓通过”或“自主 RSI 已完成”。
