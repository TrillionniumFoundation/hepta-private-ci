# 固定 C 源码审阅 v1 → v2

原 v1 的全部 11 个文件已原字保存在 `source_review_v1/`，协议 SHA 为
`324786eae6d3b84034f5594abc19b52ee317e92ca1780ba73f732169b693ee35`。
v1 没有任何科学执行。v2 也仅供源审阅，没有调用求解器、图遍历器或真实数据解析。

算法、风险预算、终点控制族、零 own 质量默认 STOP、顺序与资源提案均不改变。

本次仅补严格的输入/独立核验防线：

- `terminal_box.validate` 对 alpha 执行相同 Fraction 位数上限；固定 eta 入口核 eta 的精确类型和位数。
- `verify_eta` 自己核 rows/alpha/cap，要求 feasible 为 bool，所有数值 witness 字段为受限 Fraction。
- 可行 witness 的 decisions 必须是完整 list，长度等于终点数；每项必须是受限 Fraction，拒绝短、长、浮点或整数替代，不依赖主端 parser。
- `path_reference.audit_policy` 独立要求 alpha、每个决策以及 row 的 mass/fee/correct 是 Fraction；它不沿用主算法的类型假设。

独立、不可变的完整 v2 审阅副本在 `source_review_v2/`。后续合成资格和控制器是另行冻结的工作，不在此处冒充已完成或已授权执行。
