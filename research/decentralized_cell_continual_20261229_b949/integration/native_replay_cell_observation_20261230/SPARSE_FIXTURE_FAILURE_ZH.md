# Native Replay Cell 回归：SparseConfig 夹具修复

## 原始实际执行

- 仓库：TrillionniumFoundation/hepta-private-ci。
- 固定受测源：`cbb3af528ec0bba8b62988fe08da9ab83ae01b73`，tree `734c397c9e8c9f6333603e6066ea5a0350274ee7`。
- [Actions run 52857245870](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52857245870)，job `163629537656`，attempt 1。
- Stage 06 的 `native_replay_cell_head::actual_native_replay_reaches_current_head_and_writable_cell_update_owner` 两次 nextest 执行分别在 0.837s、0.826s 失败，stderr 均为 `Error: InvalidConfig`。这两次失败保留；不是成功资格。
- 同一阶段另外两个实际测试通过；阶段总体 3 项中 2 通过、1 失败，退出码 100。
- 原阶段记录的日志 SHA256：`e7038a894cc0036c754a20aedbb82d314004cd2e847d8d85c80d6a2cda6b0854`；本审查直接读取 GitHub job 解码日志核对上述结果，未重新运行实验。
- 原资格的 fix/fmt 后处理被失败门阻止；没有将其记为已执行。

## 具体原因与最小改动

`tests/support/native_cell_owner_fixture.rs` 原 blob
`6f8e4ed8314e52dbb5b1d45ab4d49bd8926f922d` 配置了 `width: 4, top_k: 1`。
固定受测源的 `hepta-neuron/src/sparse.rs` blob
`1eec6d5e67f94876f723ca91bf37b13986aa5f5a` 在
`SparseConfig::digest` 明确要求宽度 5..=256，且
`top_k <= width / 5`、`top_k * 100 >= width`。
夹具构造 `NeuronRuntimeConfigV1.native_config_digest` 时直接执行
`native.digest()?`，因此该配置必然被拒绝，尚未进入 Cell owner 入账。

本提交只将夹具宽度由 4 改为 5，保持 top_k=1 和全部生产约束。
`runtime.state_width` 已从 `native.width` 派生，不需要另外修改。

另外逐项核对了后续约束：

- `CellPartitionOwnerV1::new(1, 4)` 的第二参数是
  `max_receipts_per_partition`，不是状态宽度；原值 4 合法，保持不变。
  原 owner blob：`c0e88c8b6e5eabd21429f44c298e527207393303`。
- 实际候选索引为 1、0、3，全部小于新状态宽度 5；ID、索引互异，并且恰有一个 Abstain。
  `CellDefinitionV1::semantic_digest` 不要求候选填满所有状态坐标。
  原 binding blob：`df9d507befe16f66ead690a7e3cc509e51f1aad7`。
- left/right 的 activation_index 仍有意不同于 ridge action-row 顺序。
  两个 ridge 目标行、完整原生输入、当前 artifact、来源许可和真实 owner 断言保持不变。
- 该目标不运行 Sparse 推理来产生学习标签；稀疏定义仅用于现有真实 Cell owner 的合法入账与作用域核验。

## 验证状态与后继执行

这是固定失败源上的一行 test-support 修复，另附本诊断；不包含在建的真实 base/adapter encoder。
本提交没有运行 Rust、fix、fmt，没有启动或重试 CI。
需要在根代理统一冻结的新 SHA 下执行：

```text
just test --locked -p codex-hepta-agentd --test native_replay_cell_head --test-threads=1
```

该目标仍依赖现有同源 CLI 与 `HEPTA_COGNITIVE_TEST_CODEX_EXE` 资格环境。
后继只有实际完成对应业务断言后才能报告通过；本修复不将原失败改写为成功，
也不代表在线训练质量、部署或采用权限。
