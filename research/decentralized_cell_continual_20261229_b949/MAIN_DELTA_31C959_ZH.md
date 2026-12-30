# Main 31c959 增量复核

核验时间：2026-12-30 18:09 America/New_York。Hepta main 从 ecbec8d2b56780f706d6e0d5b44fc528086f6700 前进到 31c959d1f5e25e6bd8399aba1e321dad7fbd489d，共 7 提交、19 个新增 research 文件；没有 Rust、HIA、Cargo/Bazel 变更。Chain main 仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。本次逐路径取回并同步 19 个原 blob，不据此声称已合并整个 main 历史。

## 实际增加了什么

精确有限 belief 核恢复了三个完整 runtime 文件，输入是已声明的有限联合 K[a][x][x′][y] 和严格 Fraction prior。它验证全部动作行并输出 PREDICTED_ONLY、UPDATED 或 SUPPORT_MISMATCH；不把零支持观察改为 epsilon，也没有将四种同源模态的似然相乘。主控已全文阅读 contract.py、exact_update.py、接口和协议。这个代数核不认证来源、不产生实际自然 prior，也不调用 NDU。

恢复清单明确原八项中六项来源已恢复；旧 SOURCE_PINS_V1.json 与 freeze_source_only.py 仍缺原件。不能把这一目录称为完整原包。28 案例是原手工计划，实际 update 调用仍为 0；本轮同步没有导入或执行这些源码。

有理校准 V2 的输入位数检查已放在 gcd 之前；核心半径用有理 log2 上界和向上 dyadic 整数根。主控已全文审阅 150 行当前代码、163 行数学说明及独审差异。统计覆盖前提仍是外部义务；两个函数目前也没有绑定共同 generation/history/action/样本成员的组合接口。实际半径和补全调用仍为 0。

## 补全几何的精确区别

真正的整数经验补全集是 D；所用集合 C=conv(D) 是其连续凸包。公式 sum_i(k_i/n−q_i)_+ 只精确计算到 C 的 TV 距离。n=1、未揭示任何标签、q=(1/2,1/2) 时，到 C 距离为 0，而到 D 距离为 1/2。这个说明阻止把连续松弛的可行解宣称成离散编辑已经可达到。

真实经验分布仍在 D⊆C 内；因此此前同一覆盖事件下 eta≤min(1,epsilon+missing_mass+d(q,C)) 的保守界成立。该几何澄清保留条件覆盖和 NDU 稳健值界，但没有新增自然样本覆盖、模型收益或执行结果。

## 对当前持续任务的影响

这些新增文件不改变当前 cbb3af5 的 Rust 原生资格或 1cb9cb0 的耦合遗憾资格所引用的 frozen runtime。新 Circuit 稳定性/验收推导采用上述真实条件和几何区别。实际科学运行仍遵守各自原协议和完整冻结，不以此次源码同步生成通过数量。
