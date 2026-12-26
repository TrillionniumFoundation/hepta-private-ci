# 同时编辑的交互预算：证明、精确反例与资格结果

## 本轮结论

已证明：给定同一 parent 上冻结的兼容候选，并且对所有可达上下文有有效的负
交互上界，整批效用增益可以由单独增益之和减去交互和完整成本下界。边预算分配
存在，当且仅当每个节点子集的内部交互需求不超过该子集的可用收益容量。

该条件支持并行提出候选、按交互分组和整体版本准入。它不能由“每个 cell 单独
变好”替代，也不能保证任意顺序的中间版本变好。一般证明见 THEORY.zh-CN.md；
参考有理数求解器和独立见证核验器见 exact_budget.py。

## 固定源代码与实际执行

- 源代码冻结：2026-12-14 10:22:54 UTC；SOURCE_FREEZE.json。
- 先于资格执行发布的提交：f72709c7892cafde28e2302013446786205217fc。
- 先尝试 HeptaRuntime Colab qiqian，实际 evaluate 返回 AUTH_KEYRING_LOCKED。
- HeptaRuntime Kaggle qiqian 的请求
  cell-r19-parallel-edit-proof-kaggle-qiqian-f14e-20261214-v1
  已 plan/execute；提交回执为 HTTP_ERROR / unknown，首次只读 inspect 仍为
  RECONCILIATION_REQUIRED。没有重提该请求，没有据此声称云端执行成功。
- 按预先冻结的备用条款，在 ROG 经 HeptaRuntime 单独执行完全相同的 cloud_task.py。
  本地 job：1a274176abe-10ced-182bd；exit 0，输出完整且持久。
- Python 3.14.4；Linux x86_64。只用标准库整数与 Fraction；无模型、无新经验样本。

## 有限精确资格结果

| 检查 | 范围 | 结果 |
|---|---:|---|
| 全上下文交互界推出子集增益界 | 6,561 个三-cell 集合函数，45,927 个子集 | 全部通过 |
| 条件边际增益界 | 同一批函数，78,732 个条件增益 | 全部通过 |
| 最大流与独立子集割枚举 | 729 个预算系统，5,103 个割 | 完全一致 |
| 可行预算见证独立核验 | 396 个可行系统；另 333 个不可行 | 全部通过 |
| 固定二次目标紧界 | 7 个非空子集 | 全部取等号 |
| 陈旧 parent 的增益误差界 | 27 个有理数漂移，81 个 cell 检查 | 全部通过 |
| 三个结构性反例 | 高阶交互、顺序中间版本、读写顺序 | 全部精确成立 |

验证核心 CPU 0.111265560 s，wall 0.113754584 s；包含解释器与包装程序的 child
CPU 0.149420 s，包装层另用 CPU 0.003997729 s，计至归档的 wall 0.171447668 s。
这些是资格程序成本，不是训练成本、推理速度或相对 BP 的加速比。

完整结果：local_v1/results.json。其 SHA256 为
fc1b41ed5f40c4eb9db79ee179a7694b05b3b9e78a1ca5f563c1ac8fc13a2f49。
原始 ZIP 为 15,835 字节，SHA256 为
e61d114636b058a29ed8c5e5cf750838aa484e6a7627abd565b7ee77327233d8。
ZIP 中四个冻结源文件与发布前源文件逐字节相同；运行历史见 runtime_history.json。

## 三个反例分别排除了什么

1. 三个单独编辑各增益 1/3，基础点两两交互全为零，整体增益却为 -1/3。
   这排除了只测基础点 pair test 就能批准全批的推断。
2. 两个单独编辑各增益 3/5，整批增益 1/5，有合法边预算；第二个顺序部署的
   增益仍为 -2/5。这要求整体版本采用，或使用更强的逐步准入条件。
3. 写地址互不重叠、读取会观察他方更新的两个程序，仍产生不同的执行顺序结果。
   同 parent 冻结增量与任意异步执行程序必须明确区分。

## 尚未由本轮证据闭合的事项

真实模型的全上下文界如何低成本构造、真实新用户上的同时置信下界、跨节点原子
采用、完整成本真实性、生产 owner 与全局风险预算，以及 HIA 原生矩阵接口仍是
独立问题。一般理论和小规模精确枚举都不构成这些系统能力的证据。原总账的
CELL-ONLINE-COADAPTATION、CIRCUIT-REAL-GAIN-ENFORCEMENT、CELL-NEW-FOUNDATION-MODEL
和 WSP-GENERAL-BP-SUPERIORITY 不因本轮结果改为已闭合。

复现数学资格可执行：

    python -B validate.py --output /tmp/r19-parallel-new-results.json

输出文件必须不存在。云包装程序另保留源文件、stdout/stderr、成本记录和 ZIP，
输出明确区分有限精确资格与模型实验。
