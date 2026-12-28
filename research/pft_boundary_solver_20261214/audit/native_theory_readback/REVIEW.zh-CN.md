# 真实原生候选编译：独立实际读回

## 结论

对 ROG 实际返回的 `attempt2` 原始包完成独立读回，34 个检查全部通过。没有重新运行 binary、fixture、训练或云任务。此次闭合的是**真实两宿主统计量与原生候选编译/现有 consumer 的行见证 conformance**：验证宿主拥有完整的合成 canonical 行；它并未提供新的原生 stats-only 导入边界，也未验证真实服务 encoder 或模型任务质量。

实际原生执行使用 commit `936a122c9ee85e34fbc6c1125b38578f52d4b198`，编译前 example SHA256 为 `316cc7994e70c14d5d16658f7e1de222f75492bc0cd94913ce67bb97a8876ce9`，冻结 Python 检查脚本为 `1191f7dfff4c452622b0297b6ee559bd2cc42d2d4fac1b4cb2faab1bba0ddf07`。运行记录中的 binary SHA256 是 `0176139d9085e58df9c29d8fe28bf0114ef9849b8150b5ebd8b64799bc969cec`；回收包不含 binary 本体，因此本读回验证的是其记录的一致性，未声称在本地再次逐字节核 binary。

## 实际数值

完整 crate 的原始测试日志记录 `327 tests run: 327 passed, 0 skipped`。原固定 baseline 与两个拒绝输入均按预定条件返回。768 行的独立整数重聚合与输出全 Gram、action-major RHS 逐项相同，两个分片的原来源哈希通过冻结输入 manifest 核验。

| 检查 | 实际结果 |
|---|---:|
| 样本数 | 768 |
| 最大 Q72 normal residual | 52,565,451,900,715,008 |
| 各动作行的向上整数参数误差界（Q24 word） | 32、32、36 |
| 固定误差预算（Q24 word） | 256 |
| 实际参数变化平方和（Q48 word） | 312,585,986,475,541 |
| 固定变化预算（Q48 word） | 1,125,899,906,842,624 |
| 现有 consumer 探针 | 6 个成功，1 个按范围条件拒绝 |

用返回候选和冻结 exact Fraction 最优参数直接重算，三个动作行的 Euclidean **误差平方**均严格小于 1 Q24 word²，且分别不大于报告的 32²、32²、36²。这里还独立验证了 exact Fraction 参数满足原始整数 normal equations，并核对原 Gram 的正对角占优下界，因而没有只靠先前输出中的 `passed=true` 认可最优参数。

7 个预测探针全部用原始整数乘加、朝零截断和原生 digest framing 重算。前 6 个的 logits、value、uncertainty、abstain 和 action digest 逐项相同。固定 broad-domain 探针由现有 consumer 返回 `OutputRangeViolation`；这一项是预定拒绝路径，不能把候选可编译说成全输入域都可执行。候选明确未安装，action execution 也未开启。

## 来源、身份与格式化阶段

原 ZIP 为 33,730 bytes，SHA256 `d1bd63af0113d83c13a512d3a53715ad95319e262c88e18d0e7725079ee42e1d`；26 个 ZIP 成员的内容、长度、SHA 与原 manifest 和解包文件均一致。实际结果 JSON SHA256 为 `f04e777d5b4f37c8f451d0bfe0c45e0e5715ae7b7c927ee3befe789debdc90ef`，baseline 原 stdout SHA256 为 `48f646091a9027fab96baa70afaa9427b8dc749ffbe120afe2ceede7467db72d`。

独立重算了 prior/objective/contract/statistics/head/action 摘要；request SHA、packet/common/candidate provenance 与冻结输入一致。这里的摘要证明字节关系，真实 source 语义和权限来自上游条件，不由摘要算法产生。原 Rust example 本身只检查 provenance 格式和去重并绑定 request，包内容关联由已冻结 prepare 与本次来源字节核对支撑。

测试和 conformance 后按仓库规则执行 `just fix`、`just fmt`，仅 example 有排版改动，没有随后重测。runtime 另行读回格式化后源码 10,926 bytes / SHA256 `1547f061e30c6ceabedd51ac2fbe7cfb8067384d8e136e327ddd70867ccb5d3f`，root 已逐 hunk 核对；这是后续格式阶段，**不把这些新字节称为本次 binary 已重新编译执行的源**。第一次尝试因 sparse checkout 缺少已提交的 `scripts/just-shell.py` 未开始测试；原失败保留，补齐同 commit 的 helper 后才产生本次 327 项运行，没有改 fixture 或预算。

## 可复核材料

- `readback.py`：本次只读检查的完整源码，未导入或调用原检查脚本。
- `READBACK.first.json`：34 项检查、原包成员核验、各动作完整 residual 向量和 exact Fraction 误差平方。
- 原始数据：`runtime-audit/native-peer-conformance-20261214/attempt2/`。
- 原始 frozen fixture：`hepta-private-ci/research/pft_boundary_solver_20261214/peer_native_compile/fixture/`。

上述是数值和执行路径读回；stats-only 数值导入的单独类型、矩阵可接受性、真实样本来源、离散联合矩可实现性及 ID 所有权，仍须分层处理。
