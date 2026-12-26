# 两仓增量核对至 2026-12-26 09:17 UTC

[上次](UPDATE23.md) · [主线目录重建](main24.json) · [上游提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e) · [独立复算](wsp24_review.py) · [数值](wsp24_review.json) · [测试](test_wsp24_review.py)

Hepta 主线在 36b599a 之后新增 173 项、改动 2 项，均在 research。重建后根为 48de62b1ab88f9931f49907f0d3afc89ad317295，共 20,144 个非目录路径，6,970 个 Rust 文件。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。当前独立研究分支保留原提交基础，通过固定提交回读主线，不覆盖并行工作。

### 上游已完成的部分

[第 24 节记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/milestone24_evidence/README.zh.md)说明原云端调用没有进入科学执行，状态仍 UNKNOWN。首轮本地读取失败，根因是原合成样本与消费者都把合法动作当六项布尔掩码，真实数据使用递增索引列表。修正后上游在既有 128 个训练世界扫描 887 个区间，885 个左端点在半径内。按已给定的目标和共享偏置族报告的最优点为编号 160，对应 32 字节候选。真实扫描与合成入口测试的范围不同。新留出入口的 16 方法和 40 次顶层调用仍属合成验证。

### 独立核对范围

从本次提交的 Git 变更逐个匹配[发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/MILESTONE_24_PUBLICATION.json)中的 174 个路径与内容对象。按路径排序的清单每行是 Git 对象、空格、路径及换行。清单摘要已固定，未逐个执行其科学程序。[公开选择结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/e6_actual_radius_frontier_local_v2/run_q1/RESULT.json)为 51,219 字节。上游报告引用的是脱敏前的 51,549 字节原件，清单记录 22 处路径替换。已对公开版核对完整内容标识。

按整数分数复算原点和选点的目标，逐偏置把精确差舍入到二进制 64 位，重算选点与首个超限点的存储距离。前者平方约 0.032008，后者超过 1。没有公开逐世界输入和完整私有曲线供本次重建，故不能独立重证全部区间最优或完整模型的等价。

| 训练目标的变化来源 | 对总目标的贡献 |
|---|---:|
| 平均回报 | −0.01491076 |
| 风险下降乘 1/4 | +0.00524079 |
| 调用减少乘 1/100 | +0.01135741 |
| 合计 | +0.00168744 |

保持风险权重 1/4，调用单价需严格高于 0.00851424 左右才有优势。保持调用单价 0.01，风险权重需高于约 0.169505。两权重同时按比例调低约 10.1664% 即抵消全部优势。这是同一对训练点的敏感性，未改选候选。完整 Actor、原生写回恢复、新世界质量和生产接收未凭此闭合。

### 其他并行进展

[Hepta 的逐端重授予计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/339b05495d705bdf11a14cfb14fc156bc04bd019/research/cell_utility/generation/lexical/repair/handoff/cell/sdk/resume/PLAN.md)把本地服务与双方共同发布拆开。该页为离线模拟预案，外部真实授权和身份独立性仍缺。[Chain 的 428 分支再核对](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/974f4502b57cbf7f71c10b20a8265d42b5d5940f/qualification/trajectory-useful-learning/public_fit_next.md)报告 426 个提交、224 棵 crates 树和 295,778 对路径与内容。相比 427 分支出现一个已知路径的新版本，35 条路径的分类候选变为 51 对，匹配上限仍为 31/60。该结果来自上游报告，[本轮独立重建](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e5e2cb831e5da1010ca38db601d1e810ca28cf02/qualification/trajectory-useful-learning/circuit_transfer/SLOTS.md)截至 427 分支，两者的输入不同。

WS 指向上述固定主线的 research/wsp_continuation_20261225_3b67 目录。以下命令只读取公共清单和选择结果。

~~~bash
set -eu
python3 -B -m unittest test_wsp24_review
python3 -B wsp24_review.py "$WS" | cmp - wsp24_review.json
~~~
