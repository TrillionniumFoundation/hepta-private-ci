# 12 月 26 日主线的两个增量批次

从[前次主线](MAIN26_ZH.md)核对到 [8d24b825](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8d24b8251f8479faa90508191fabe05ff6869b4f)，再到 [26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805)。经 GitHub 比较确认两次均从前一提交向前推进。对两个增量中的 323 个路径按各自提交读回，按 UTF-8 内容和 Git 对象头复算文件标识，全部匹配。去重后 315 个文件对象，共 2,889,226 字节。[逐项清单](main_u1558.json)保留 Git 标识、字节数及独立 SHA256。所有变更位于同一个 WSP 研究目录。该增量不更新[全分支快照](../HEADS_1048_ZH.md)，也不包含生产配置变更。

| 检查点 | 新提交 | 新路径 | 不同文件对象 | 按路径字节数 |
|---|---:|---:|---:|---:|
| 14:57 UTC | 12 | 231 | 228 | 2,200,562 |
| 15:58 UTC | 8 | 92 | 88 | 709,832 |

## 对四模态输出组合的影响

1. [安全动作编辑 v6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result/V6_RESULTS.zh.md)按原报告跑完 27 阶段，20 个候选均保留，五个最终别名都回退到 E6。测试前模型已经相同，实际新测试世界为零。能优化训练域的有界代理，仍需独立选择和下一任务消费。当前多模态比较保留了未通过的种子与选择结果。
2. [旧编码器支持](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/literature/independent_reviews_r2/legacy4287/SOURCE_AUDIT.zh.md)包含 4,128 个编码参数、147 个续行参数和 12 个额外风险系数。终端使用解析规则。审计训练覆盖需要同时辨别网络权重和决策公式。[终端分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/root_theory/terminal_decoder_ndu_scope/TERMINAL_DECODER_NDU_SCOPE.zh.md)表明若合法提交的两个分数为相反数且概率不等于一半，零分停止无法获胜。GRID 的停止以已有四种输出为备选，有明确的交付效用。
3. [递归比较条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/root_theory/RECURSIVE_NDU_SAFE_EDITING.zh.md)区分逐步保持序和含协方差项的离散价值。GRID 的两层 T 在所需区间内保持序，支持求导和切线界。若替换成含 Z 的一般递归，必须复核整个步骤的有效权重。[配对界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/root_theory/PAIRED_NDU_FINITE_SAMPLE.zh.md)针对完整世界分布的 CVaR 目标，不能把其置信度直接搬给按人物重抽的非线性 J。
4. [注册式权重接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/registered_e6_profile_v1/RESULTS.zh.md)原报告的 32 个宿主检查包含两份真实 E6 容器。[事务设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/registered_p641_runtime_v1/DESIGN.zh.md)明确保留所有者、租约、调用和生产分派的接线要求。HIA 的 GRID 预约和选择程序没有取得替换 E6 或改变普通模型的权限。两类程序的布局、状态和评价都不同。
5. [终端偏移诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/terminal_offset_development_v7/result/RESULTS.zh.md)在 48 个旧世界上有 24,760 次原 Actor 前向。原训练阈值在旧训练组使 J 增加约 0.00376，在选择组 J 不变。该操作修改决策规则，保留原网络参数。多模态复测同样把分派改动和权重改动拆开，[后续训练](../grid/credit/PLAN_ZH.md)在主比较中固定分派。

上述研究结果由相应原报告给出。此次逐项检查文件内容与身份，重点核读理论、实验、核验和发布边界，没有把他线的运行计入本项目的模型数量、独立测试或 HIA 调用。
