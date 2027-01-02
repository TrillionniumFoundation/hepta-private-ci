# 森林预算修复前失败审阅档案

日期：2027-01-02。本目录保存独立审阅的历史失败与来源，不是当前候选的通过报告。正文 [`FOREST_BUDGET_CODE_REVIEW_ZH.md`](FOREST_BUDGET_CODE_REVIEW_ZH.md) 的结论仍为“需要修订”，且只绑定下列修复前源码：

| 源文件 | 审阅时 SHA256 |
| --- | --- |
| budget_messages.py | dc091b4f7504fbea6747c948bf6339eb24829ff0091c25daffd65bd8e67f9023 |
| forest_budget_feedback.py | 61971950d7b8a7d16b7743d4cc943c0ab901074ce3e9c00a2c3dea7eb4accdaf |

## 原失败及处理口径

R1 是微小费用/对偶的原目标相消：无约束最优值为 0 的纯控制能量案例返回负值，或把可表示的正费用抹为 0。普通绝对误差门会漏掉该尺度错误。当前规范实现采用更稳定的分区算术及二元熵原目标，是否通过须查看绑定新源码的新运行，不能改写此档案。

R2 是高度数树的 degree² 重复邻居卷积。R3 是缓存消息系数门没有覆盖峰值存活内存。这两项可以通过算法优化解决，也可以作为真实复杂度和资源合同明确保留。本次规范理论已明确后者；不把分量层前后缀复用称为节点邻居层复用，不把 `max_coefficients` 称峰值 RAM 硬限额。

审阅曾取得的 120 个 engine 案例/2,467 项检查、16 个 facade 案例/496 项比较及历史边界检查，仅属于上述旧源码和旧运行；不得拼接成修复后候选的资格总数。原始失败值和工作计数完整保留。

## 恢复材料身份

- [`FOREST_BUDGET_CODE_REVIEW_ZH.md`](FOREST_BUDGET_CODE_REVIEW_ZH.md) 与 [`review_forest_candidate.py`](review_forest_candidate.py) 从原已完成的编辑工具调用恢复。此前没有独立记录二者的文件 SHA256；现在的哈希只标识恢复后的文件，不声称曾与旧磁盘哈希核对。
- [`FOREST_CANDIDATE_REVIEW_RESULTS.captured_stdout.json`](FOREST_CANDIDATE_REVIEW_RESULTS.captured_stdout.json) 来自原已完成运行的完整 stdout：`write_stdin` 会话 34703、chunk `256b10`。当时同一结果对象同时写文件并打印；这里保留可见 stdout 全文，未按摘要重算或补造 JSON，也不声称找回旧磁盘原件。
- 历史脚本保留原 `ROOT=/tmp/hcsn_4ef88f28/...`。它是原运行入口的归档，不是当前可直接复用的资格入口；本次未悄悄改路径后复用旧结果。原文提到的 `FOREST_CANDIDATE_REVIEW_RESULTS.json` 对应本目录带 `captured_stdout` 标记的恢复输出。
- [`PROVENANCE.json`](PROVENANCE.json) 保存文件身份和范围。规范源 `count_potential.py` 没有复制到本目录。

当前理论与合同见 [`../THEORY_ZH.md`](../THEORY_ZH.md)；正式试验集中在 [工具目录资格入口](../../../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/README_ZH.md)。源更新和新资格不消除本次历史失败。

## 后续普通费用与极小对偶下溢

独立定向复核另外发现 `11e4c0b3…2121d` 在普通非零费用下未按极小对偶选择 mp，导致最终可表示的约束增量被中间下溢抹零。该次四例旧结果与 `8a4b7079…2300c9` 修复后新结果分别保留在 [`underflow/`](underflow/REVIEW_ZH.md)；新结果见 [`FIX_REVIEW_ZH.md`](underflow/FIX_REVIEW_ZH.md)。它们不修改上述更早审阅的源身份。

修复后的三项可表示正增量均正确舍入；最终不可非零表示的正增量明确拒绝。次正规数正确舍入仍可能有明显相对量化误差，不能冒称统一高相对精度，也不能将其误判成实现漏算。固定四例复核与正式森林资格保持独立范围。
