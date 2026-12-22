# Round 0 原生人口观测：审阅前冻结材料

唯一新任务 `upper32-native-population-round0-d01ae8c518bc-v1`。本入口冻结时尚未编译或启动原生观测；只有输入原字提取、Python AST 检查和只读环境核对。后续实际执行必须有独立 `execution-v1/` 原始收据，不能将本设计当成已运行结果。

- [REFERENCE_POPULATION_FORCING_20261221_ZH.md](REFERENCE_POPULATION_FORCING_20261221_ZH.md)：按真实 law 展开 `(T−T*)p*`，区分 active 人口、释放 age0、符号与有序乘积。
- [PROTOCOL.md](PROTOCOL.md)：固定原 round 0 的 8 个候选×32 例、native 接口、完整 schema、预定容差、资源/失败边界。
- [native_observer.rs](native_observer.rs)：实际 `Network::forward(Retain)` 与原顺序 forced law；完整人口存储、下层逐位核对和 mismatch override。
- [run_observation_once_v1.py](run_observation_once_v1.py)：同一原 Rust 编译器的独立 build/once-run/parity 驱动；无科学重试，无网络。
- [audit_observations_v1.py](audit_observations_v1.py)：对原保存 features/logits/forced rows 的只读一致性检查。
- [prepare_inputs_v1.py](prepare_inputs_v1.py) 与 [INPUT_MANIFEST.json](INPUT_MANIFEST.json)：45 个固定来源/衍生输入的核验记录。
- [FREEZE.json](FREEZE.json)：本审阅版本的完整源码/协议/input 与外部依赖 pins。

新理论项为 `Δt/(2h) * Δv * H a* + age0* * (deposit(b_next)−deposit(b_next*))`。质量加权可减少旧最大列界对尚未释放 age1..age7 的过度计费，但不会自动使非负标量递推收缩；带符号传播的实际改善仍需新观测。

正常完整数组约 57.24 MB。共享下层只有经同次原生逐位比较后才能去重，完整八 cell 人口可按明确 schema 重建。全部候选与所有失败保留。该任务不改变原 Colab 比较，不读 development，不重新求目标/回归/候选，不宣称得到新确认集或严格 native 数值证明。
