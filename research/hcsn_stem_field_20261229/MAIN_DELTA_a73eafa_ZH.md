# main 最后一次只读差异复核：24bc6 → a73eafa

日期：2026-12-29，America/New_York。本报告保存已完成的只读检查，不重新运行新增研究实验，不修改冻结v3源码或既有报告。

## 1. 固定身份与结论

一次 `git ls-remote origin refs/heads/main` 读回的远端main是 **`a73eafa8c5b99c4383c07b321d3d71b3c6f9c798`**，与父任务PR回执中的base一致。该提交时间为 **2026-12-29 09:03:34−05:00（14:03:34Z）**，父提交为 `a809850338fd53a8474991415adb501df5b9981e`，标题是 `research(cell): derive quantized Temporal V2 gain bounds and reachable counterexamples`。

比较起点为 `24bc6b3d7f50cb6fad647b50b2218c488c79b545`，终点为上述完整a73eafa SHA。本轮实现和实际Rust资格仍固定在既定生产源码 `4d328bcbf01400e869a8cb0206411a577e471ec0`；这里没有把后来的研究记录倒签成本轮运行。

**此次main变化不推翻本轮CellHead数值接入、CPU零优化步构造的有限范围，或“HCSN尚未成为完整生产stateful CellKernel/Agentd owner”的结论。新增的有限模型算法及实验记录应准确承认，不能全部归为目录增量，也不能扩张为foundation或RSI完成。**

## 2. 生产接口和实际代码变化

全量name-status差异与重点目录比较表明：hepta-neuron、hepta-types、hepta-infer-core、hepta-integration、hepta-model-api、hepta-learning-artifacts，以及本轮parameter-field/stem依赖没有这段main增量。CellHead、Population JSON、共享编码器、sealed kernel、owner/journal的既有接口保持不变。

实质Rust增量位于hepta-bellman-operator：新增stationary_ndu_policy_interval.rs，增加probe与测试，并通过lib.rs和stationary_ndu.rs导出 `improve_stationary_policy_interval_controlled_v1` 及其options/status/estimate类型。该方法接收已知有限 `FrozenMomentNduModelV1`、基线动作索引及WorkControl，从合法域收紧基线值区间，仅在优势下界严格超过阈值时提出动作替换。源码明确限定为有限count模型；统计误差、抽象误差、在线计算费用和激活责任另行处理。[S1]

已保存资格记录报告54案通过：18个反转基线案例发生66个状态动作替换；正常和重复基线组各18案保持原策略；99个crate测试通过。54案对应36个不同model/policy组合，属于已观察的有限开发模型，且training_steps=0、natural_model_calls=0、natural_quality_claimed=false。**这里是有证据的有限策略改进；不是大模型知识权重训练、独立未来任务泛化或通用RSI增益。本复核只审阅了源码和保存记录，没有重跑这54案或99项测试。**[S2][S3]

## 3. 图/HIA资料：已保存执行与未通过项

新增图记录包含32条、每条420步的合成CPU比较图轨迹：13,440次转移、53,760次坐标更新。保存的结果将范围限定为synthetic scalar comparison graphs，而非部署细胞的实测gain；native_execution=false、rsi_improvement_established=false。[S4]

两种HIA候选都保存了真实构建和资格尝试，但不能因有.so文件就计为原生工作负载通过：

| 候选 | 保存的关键状态 | 对能力声明的影响 |
|---|---|---|
| 一般仿射gain | lowering_refinement=unsupported；int.mul.checked超出当前Safe Core；evaluate被拒；native_cases_executed=0 | 没有512条native workload通过证据 |
| fixed-gain商见证 | lowering_refinement=unknown；验证期限耗尽；evaluate被拒；native_cases_executed=0 | 构建或局部proof不等于完整原生资格 |
| constant-product linear改写 | 7项本地语义测试通过，512冻结用例和1,280组独立整数比较；native_execution=false，lowering_refinement_established=false | 取得本地语义与等价性证据，仍未闭合所需原生精化 |

上述数据均来自已保存SUMMARY/local-validation，本复核未重新执行这些HIA候选、solver或用例。[S5][S6][S7]

新增HIA执行审计也明确：sealed CellKernelV1的具体内核仍为Sparse、TemporalTrace V1/V2。角色包装和mixed dispatch不自动成为HCSN动力学；HCSN phase尚未具有完整checkpoint、逐步提交、冷恢复、迁移及普通Agentd消费链。既有数值HIA phase的真实执行应承认，但不能将其资格转记给尚未接入的新stateful kernel。[S8]

## 4. Temporal V2增量界的精确限定

最新推导直接依据真实TemporalTrace V2整数递推，在参数及时钟匹配时给出带一个Q61舍入单位扰动的增量界，并构造合法初始化后可达的多个量化固定点、投影隐藏误差及单位反馈反例。它没有修改生产Rust，也不声称闭合生产反馈图。[S9]

若任何最终说明将Temporal V2称为“零扰动全域严格收缩”，应收窄为带量化扰动、同驱动等前提下的条件界。该递推与本轮连续两状态renewal核不是同一更新律，不构成对本轮已测有限HCSN任务的反证。

## 5. 与本轮artifact owner资格的关系

main中没有新增stateful HCSN owner，不表示既有普通artifact owner不能发布零步构造产物。本轮随后实际完成的DatasetIndependent admission、隔离真实owner发布、冷pinned加载及只读CellHead消费，是复用既有API获得的新执行证据；它与main目录差异、完整CellKernel/Agentd采用分别计量。不同消费路径重复验证同一27案例、108行特征、648项标量，不增加独立任务分母。

## 固定SHA来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/codex-rs/hepta-bellman-operator/src/stationary_ndu_policy_interval.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/POLICY_INTERVAL_README_ZH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/QUALIFICATION_SUMMARY.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/cloud_graph/RESULT.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_generic/SUMMARY.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain/SUMMARY.json
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_linear_local_validation.json
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/HIA_EXECUTION_AUDIT.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/TEMPORAL_V2_GAIN_DERIVATION.md
