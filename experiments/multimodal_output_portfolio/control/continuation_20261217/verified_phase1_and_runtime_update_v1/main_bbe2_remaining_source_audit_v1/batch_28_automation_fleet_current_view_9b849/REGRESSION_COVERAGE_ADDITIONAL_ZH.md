# F27 恢复问题的新增测试覆盖说明

本文件为 Batch 28 新发现的覆盖事实，不覆盖或改写已冻结的 Batch 27 REPORT、FINDINGS、DELIVERY。全部来自固定 `9b849ab60cb26677831b3fcac409317093e9585e` 源码的完整阅读；没有测试运行。

## 1. 高编码 TaskFlow generation

已读 `codex-rs/hepta-automation/tests/durable_causal_chain.rs`（Git `da1bbf09fb31b3d1422020b129ee2333eb8824a6`）全部 955 行。其中第 768–824 行确实覆盖 prepared 后尚未跨 uncertainty 边界的 raw generation 1→2 恢复和第二次 step attempt。第 826–876 行覆盖同一准备阶段遇到 retirement 的普通情况。

因此 F27-01 的正确表述不是“没有恢复测试”，而是“第一次 raw 1→2 的用例没有区分 raw generation 与后续已经很大的 encoded generation”。生产编码位于 `hepta-automation/src/automation_taskflow.rs`（Git `653713c961a005581434e264d0cc48e803b19633`）第 850–875 行，过期 Running 比较位于第 131–142 行。

新回归须沿原普通 API 完成并冷开：第一次接管已经保存 encoded generation 后，再做 raw 2→3；另独立覆盖同 raw owner generation 下 step attempt 增加。不能人工把 saved generation 降回 raw 值，不能清掉历史事件，也不能只重复一个永远停留在首次接管的测试。仍活跃的 foreign fence、未决 dispatch 和 Indeterminate 必须保持拒绝。

## 2. 原 Indeterminate → owner ProvenAbsent → durable Queued → 冷开接管

已读 `codex-rs/hepta-automation/tests/authorized_effect.rs`（Git `cd38411236e725b4c81e40af5e034dfcc40d2071`）全部 1,310 行。

| 既有范围 | 起点与终点 | 与 F27-02 完整路径的关系 |
| --- | --- | --- |
| 672–733 | 异步 NotFound lookup | 没有完成 durable run 冷开再 claim |
| 839–1027 | 缺失或 Indeterminate observation 经恢复变为成功 | 没有 ProvenAbsent 后 Queued 接管 |
| 1029–1156 | BeforeProviderContact 之后的 absence、冷开和 next generation | 起点不是已有原 Indeterminate observation |
| 1158–1310 | 当前撤销拒绝、补偿与 terminal recovery | 不覆盖原 Indeterminate 经 absence reconciliation 的后续 claim |

另有 `durable_causal_chain.rs`、`automation.rs` 的普通 negative-proof 重试，但它们走 automation_dispatch_outcomes，不能替代 authorized-effect dispatch ledger 的 reconciliation 读取。

新回归应只使用已注册 owner、当前普通许可和已有恢复 API：先产生并持久保存原 Indeterminate observation；后来合法 owner 提供 ProvenAbsent；必须先合法收束旧 step、持久 requeue 为 Queued；冷开后保留原 observation 和 reconciliation，使用严格更新且合格的 fence 进行正常 claim。读取或 reconcile 本身不得重新 dispatch provider。

需明确两个拒绝方向：没有有效 reconciliation、或依旧 Indeterminate，仍拒绝接管；Succeeded、Failed、Cancelled 不能当作 ProvenAbsent 复活。修改仅使 claim 消费与 effect ledger 同一个有效 observation，不扩大 proof 的发放者或 permit 范围。

## 3. Qualification 结构回放的两项 absence transition

已读 `codex-rs/hepta-automation/tests/taskflow_kernel.rs`（Git `669aba59ab6d273e359449467d23edebef41c732`）全部 510 行；原测试覆盖正常 Start/Wait/Resume/Succeed、frontier 和 owner/claim 结构条件，没有从 Indeterminate 出发的两项 proof-bound absence transition。

基础 writer `src/taskflow.rs`（Git `58ed59765077e9f7a9580eb78e7b6bdf0065425a`）第 1490–1526 行接受的状态应作为既有规范；opt-in `src/taskflow_kernel.rs`（Git `6ff5ffa99b044e3cde266e34f770401ad09b7690`）第 412–442 行只对齐 RequeueProvenAbsent 与 CancelProvenAbsent 的来源集合及诊断。

回归需比较普通 writer 产生的 durable 历史和 qualification reader 的最终投影。qualification 仍只读且无执行资格；不能因为结构回放通过就将缺 owner 证据的 UNKNOWN 当作确定不存在，也不能改变无关 terminal-state 限制。

ROOT 已安排后继修复在独立新目录编写 source、tests 与精确 patch。本批只交覆盖事实和回归需求，不修改原 50 源码或已冻结 B27。
