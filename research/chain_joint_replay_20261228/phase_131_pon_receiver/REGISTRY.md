# PoN 的 18 个参数和 13 项证明义务

**[已验证]** 两次公仓提交 [b8aacd0c](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/b8aacd0cacfcc399b6dbd0131f4754225a3f4f93) 和 [d00c48b1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/d00c48b13c296983eb9b7e5e14c5bb7df07e3178) 的登记一致。归档中的发布回执用于核对提交与树的对应关系。原机对索引按 Git 树编码独立复算，两个树根为 `4bb549babbc13c9cf304a74bd439e519ba20fda3` 和 `afbc1f953d34cbc86cfe687f254ce94db068b111`。第二棵树只新增、改动两份数据可用性测试。两版的 41,915 / 41,916 个索引条目中，各有 36,222 个既有证据条目只核索引。其余 5,693 / 5,694 个实体文件逐一核对 Git blob 与模式，门控调用前后再次重算。

**[已验证]** 每版在 40 个直接提取的文件中含登记的 23 个源文件，共 791,706 字节。其余 17 个用于定位门控、源码读取器、开发边界、调用方、测试和登记所指向的 8 份文档。登记以外的文件没有被视作资格检查的原始分母。两版均用普通及优化 Python 各跑一次 `--check` 和 `--require-qualified`，共 8 次。四次一致性检查退出 0，四次强制资格检查退出 3。门控的两个完整标准输出均来自 d00c48b1 的优化模式，并与其他对应操作逐字节摘要相同。

**[未解决 / 纯概念]** 所有生产行仍依照 `register.json` 原值。按 `unknown_parameters` 分组为 3 + 3 + 3 + 4 + 5 个空值，按 `obligations` 为 13 项 open。五个性质的失败界、实际全生命周期失败界仍未给出。历史审核锚点与当前提交分别留存。

## 生产参数

表中提供每一项独立的证据边界。所有行均保持 null。

|分组|登记键|本次覆盖范围与待补证据|
|---|---|---|
|clocks|activation_confirmation_and_recovery_clock_coverage|激活、确认有显式秒入参。重开和恢复的签名不接收当前秒，外层读数不能替代内部决策时刻。缺其他入口和生产运行覆盖。|
|clocks|wall_clock_skew_and_drift_bound|仅验证同一进程的采样约束。没有独立 UTC 参考、跨设备偏差或长期漂移上界。|
|clocks|wall_to_monotonic_to_model_clock_mapping|可对已观测秒和单调窗口求有限约束解。未确定跨重启、跨机及模型时基。|
|delivery|availability_queue_verification_and_state_service_capacity|本地串行调用不足以约束到达率、排队和并行验证容量。|
|delivery|complete_validated_eligible_delivery_delay|测试发送库和接收库位于同一主机。外部可用时刻、网络路径和完整获权期限未测。|
|delivery|stale_parent_and_retention_bounds|有序历史可重查。没有父块过期和留存期限保证。|
|lifetime|analysis_horizon_and_adaptive_start_budget|本轮是固定长度历史。没有终身观察窗或自适应启动预算。|
|lifetime|initial_private_inventory_bound|本轮从开发创世状态开始。没有外部初始库存证明。|
|lifetime|joint_bad_environment_and_cryptographic_failure_budget|未取得项目联合预算。|
|participation|adversarial_complete_credit_upper_tail|未取得适用的生产概率界。|
|participation|bootstrap_currentness_and_entry_debt_bound|重新打开本机已有存储不能替代新参与者身份和加入债务校验。|
|participation|qualified_honest_production_lower_tail|未取得独立运行域的资格和生产分布。|
|participation|variation_window_and_churn_bound|没有真实运营群体进入和退出的观测窗。|
|resources|all_algorithm_classical_cost_lower_envelope|只保留待证状态。|
|resources|all_algorithm_quantum_cost_lower_envelope|只保留待证状态。|
|resources|cross_fork_batch_cache_and_unpublished_work_composition|没有联合资源记账证据。|
|resources|joint_initial_help_preprocessing_and_residual_state_bound|没有生命周期初态回执。|
|resources|physical_resource_unit_and_scalarization|本轮只核对节点返回的累计量。未给出到物理资源的换算。|

## 证明义务

表中名称按原始 `obligations` 键排列，具体合同文件与原文见随附登记。所有行都保持 open。

|登记键|本次证据边界|
|---|---|
|adversarial-credit-tail|只保留待证状态。|
|all-legal-resource-cost|只保留待证状态。|
|chain-growth|固定单链的正向累计量递增不建立任意合格窗口中的增长速率。|
|chain-quality|没有稳定段的资格归属证据。|
|common-prefix|同路径本机对照没有涵盖分支、独立节点和选择时点。|
|complete-delivery|本地编码传递缺网络、外部资料和资源约束。|
|dynamic-participation|同一数据库的重开未改变运营主体。|
|honest-progress-tail|没有能证明联合环境中进展概率的证据。|
|joint-initial-state|没有终身残余状态边界。|
|lifetime-composition|本地确认不授予执行权，没有联合概率预算合成。|
|mixed-resource-calibration|只保留待证状态。|
|native-to-model|普通与增长账本局部调用可对照确认的必要条件。缺完整有效性、选择、时间和恢复的统一映射。|
|time-target-credit|来源中的时间变量、选择父链和累计量可按有限历史核验。没有任意合格历史到模型物理时间的联合论证。|

## 复算

离线运行 `python3 -IBO verify_pair.py`。具备两棵已物化的历史索引时，可运行 `python3 -IBO pair.py <b8aacd0c目录> <d00c48b1目录>`。该脚本只读索引和实体文件，通过原始门控后将表格输出至标准输出。重演依赖这两次历史的文件分布，不能将缺少证据原件的目录描述为完整归档。
