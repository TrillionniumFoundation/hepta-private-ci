# main 移动后的增量复核

冻结审计基线仍为 [`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e76b324a27d8fdb4a3aeddbf2794123c860c48d5)。根任务随后观察到 main 已移动到 [`b49ecb2b7b88c95a855572b815bc514ac8413ca2`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b49ecb2b7b88c95a855572b815bc514ac8413ca2)，本文件单独审阅这一增量，不覆盖或改写 [inventory](inventory/README.zh-CN.md) 的固定快照。

**这一增量不改变七类 Cell、显式 V4 宿主、HIA 源码和 RSI 完成度的原结论。** 新提交直接以旧主线为第一父提交，只有 Matrix 集成测试诊断日志相关的三个文件变化：新增两个 fixture 文件、修改一个测试入口；生产 `cell/neuron/Agentd`、学习实现与研究声明文件均无变化。

## 新主线范围

|指标|冻结基线|本次 follow-up|
|---|---:|---:|
|跟踪文件路径|12,548|12,550|
|工作树语义字节|175,723,743|175,725,937|
|Rust 文件|6,834|6,836|
|`.hia` / `.hepta` 后缀源文件|0|0|
|`cell_roles.rs`|缺少|缺少|
|`terminal_host.rs`|缺少|缺少|
|`shared_terminal_replay.rs`|缺少|缺少|
|`cell_circuit_route.rs`|存在|存在且 blob 不变|

本次重新展开完整新旧根树，原清点的 **21 条关键路径绑定全部相同**。根树从 `7ecfd2d62f36f8d3427bf72b3a8a125069b993b1` 变为 `790ce6fe9c3022ddaa2e5c78aab152a50d408bb3`。以上是固定两次 commit 的结论，不能代替之后继续移动的远端状态。

## 三项源码差异的完整阅读

完整 patch 为 98 行、4,141 字节，已逐项读完；未省略任何变更文件。

|文件|变化|审阅结果|
|---|---|---|
|[`real_synapse_process_diagnostics.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-matrixd/tests/fixtures/real_synapse_process_diagnostics.rs)|新增 19 行|先做 UTF-8 有损转换，超过限制时向前寻找完整字符边界；最终日志文本连同截断标记最多 8,192 字节。|
|[`real_synapse_process_diagnostics_tests.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-matrixd/tests/fixtures/real_synapse_process_diagnostics_tests.rs)|新增 41 行|三个测试覆盖 ASCII 精确边界、2/3/4 字节字符与非法 UTF-8 输入的截断结果。|
|[`real_synapse_e2e.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-matrixd/tests/real_synapse_e2e.rs)|引用 helper，替换原截断代码|旧逻辑可能在非字符边界调用 `String::truncate(8192)`，并在 8,192 字节之后额外追加标记；新 helper 解决这两项诊断输出问题。|

静态检查中，截断边界初值为上限减标记长度，且当前字符串确实长于上限；递减到字符边界再截断，因此不会使用超出字符串的索引。这里约束的是最终日志**文本**，并不包括 `eprintln!` 的其他前缀，也不对输入 log buffer 或完整有损转换的临时内存建立新上限。

这三个测试随 `real_synapse_e2e.rs` 入口受 `unix` 与 `real-synapse-e2e` 特性条件约束。本次 follow-up 没有执行该测试 target，不把新增测试写成已运行通过。

## 对整体审计的影响

- 七类角色枚举路径及显式 V4 装配路径仍未进入该 main，不能因为另一个 PR 被合并而上调这些完成度。
- 原 21 条 cell/学习/路由关键路径的 blob 全部不变，未发现改变架构或训练结论的增量。
- 新增内容属于测试诊断维护，不构成新的 HIA 实现、七类端到端集成、学习收益或 RSI 证据。
- [main_followup.json](main_followup.json) 包含新旧 commit/tree、三条精确 blob 变化、新源码字节摘要、patch 摘要、路径状态及复核命令。

新主线字节总量由已经独立复验的基线清单，加上三个全部读取并验证对象哈希的变更 blob 推导；其他跟踪路径的模式和 blob 身份全部相同。具体字节数记录在 JSON 中，沿用基线跟随仓库内部符号链接的工作树语义。**本次完整阅读的是 98 行变更，不是重新逐行语义审阅 12,550 个文件，也不是刷新所有远端分支头。**
