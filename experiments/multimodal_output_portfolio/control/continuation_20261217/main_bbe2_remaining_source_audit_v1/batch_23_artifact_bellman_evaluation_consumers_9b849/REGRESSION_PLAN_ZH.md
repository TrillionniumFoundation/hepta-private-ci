# Batch23 后续窄回归设计（未执行）

所有测试均须由 ROOT 在正常隔离工作副本中依仓根 AGENTS 使用 `just test`。默认格式门为 `just fmt`；若将来增加 Cargo 依赖，再按原要求运行 `just bazel-lock-update` 并包含 MODULE.bazel.lock。本文不声称任何 gate 已运行或通过，不附直接 cargo test 代替指令。

## 1. F23-01 的最小平台检查

限定在 target-host measurement example 的目录 helper 与五个调用点。原生 Windows 下真实打开目录并走原 sync 校验；Unix 行为保持。使用两条固定 Decision、一条/段覆盖一次 rotation、正常 drop、冷 reopen 和 witness/frontier 完整相等。保留不可写/锁冲突/未知写入的原拒绝行为，不扩资源、不改 profile。测量输出继续把 power loss、longitudinal efficacy 和 activation 写 false。

## 2. 数值载荷与产品资格的正常组合

已有 tabular cold-loader 测试是很好的子合同，应增加一个实际消费者回归而非复制内部算法。before/after 数值输出必须由保存的数值载荷产生；资格包的候选概率由同一被加载 policy 产生，并能追溯到输入与权重。freeze plan、holdout consume-before-release、当前 withdrawal、独立 evaluator/observer/selector、owner/lease 和现有阈值全部保持。若缺适配器，这是需要实现的接口工作，不能靠手填 digest“完成测试”。

冷进程只允许 decode/load/predict，不允许再次 fit；旧 checkpoint 回滚应恢复原数值输出，不能只恢复 run id 或 registry generation。保留“不支持模型/输入时拒绝或 abstain”的原合同。这里不承诺新增现成 API，也不把 BellmanTabular 与 CellHead 两种格式混为一类。

## 3. 统计与时间声明的来源

在调用 cluster interval 前明确真实 cluster 形成过程，避免把手工不同标签当作独立样本。校验所测模型预测、实际 held-out outcome 和规范允许的缺失/删失处理。保留 exact ESS/weight gate 与 Q32 报告舍入的区别；未知 outcome 不填零。若声称 longitudinal，使用实际经过的未来窗口与独立观察；虚拟时间测试只验证接口。

## 4. 已有测试应保留的负例

预算耗尽、provider 已消费后失败、committed-but-unknown、撤销、旧 fence、旧独立 anchor、不可验证的当前视图、selected/unselected child 和 confidence/uncertainty abstain 都保持原拒绝或恢复行为。不要用新的重复提交、不同 id、放宽门槛、选择性省略代价来“闭合”它们。只运行与具体改动及仓库要求相关的窄 gate，已有原件与失败历史全部保留。
