# 七种职责经过同一执行表，Agentd 接受带角色的决策分区

[代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/22a610e5fd3d714f531f9d49f6b792bcbea8da4a) · [上一层定义与日志](CELL_FAMILY.md) · [文件与计数](cell_population_result.json) · [复核](cell_population_check.py)

## 哪些路径已经接通

[CellPopulationRunV1](../../codex-rs/hepta-neuron/src/cell_population.rs) 现在可以打开指定内核的整张表。原调用保留 SparseConfig 默认参数及入口。直接决策和[延后派发](../../codex-rs/hepta-neuron/src/cell_population_staged.rs)使用同一内核类型，当前观察证据与评价单据都必须回到该作用域、操作和语义请求的当前见证检查点。旧记录可以有历史价值，不能代替新状态的评价。

|职责|本轮执行角色|外部仍需核对的事实|
|---|---|---|
|PERC 感知|Representation|来源、缺失程度、编码代价|
|MEM 记忆|MemoryRead|实际消费与版本、保留期、压缩误差|
|PRED 预测|Predictor|延迟标签、概率校准与尾部|
|CTRL 控制|Decision|可选行动、资源暴露与弃权|
|ACT 执行|ActionProposal|效果所有者、实际操作与回读|
|VERIFY 核验|Evaluator|独立评价、误判率和资源|
|LEARN 学习|Plasticity|后续任务增益、回滚和遗忘|

这张表是一个七分区的运行实例。此前定义层接受十个专属组合和七种具名通信组合。含同一个动作名的七个分区各有自己的请求与回执，共用一个见证序列。重开后得到相同的版本、结果与评价主体，七次模型入口调用，无二次派发。互换登记顺序无法重开，跨分区指标和更新后的旧操作均不能提交为当前评价。延后派发用例在发出后重开，尚未完成时不能产生评价主体。共一次执行和一次查询，恢复出的排队耗时为 13 微秒，来自测试输入时钟。

[Agentd 入口](../../codex-rs/hepta-agentd/src/intelligence_cell.rs) 将当前角色和已见证的稀疏检查点交给评分端。只有 Control/Decision 能占用带角色的最终决策位置。Planner、Value、Router 和 Communication 都在模型执行前被拒绝。兼容入口保留旧的无角色表。两次开启同一决策得到相同检查点，只执行一次。两种受控观测分别选中不同候选，经过实际的签名评价路径。错误候选、旧上下文及评价拒绝均返回失败。这里验证了选中的行动与实际评价所用的身份，并未给提案授予执行权限。

## 测试记录

|目标|运行|通过|跳过|测试秒数|
|---|---:|---:|---:|---:|
|Neuron 新增定向|2|2|447|0.023|
|Neuron 整包|449|449|0|8.329|
|Agentd 原版|411|411|13|32.481|
|Agentd 改后|414|414|13|32.745|

- Neuron 执行 `just test -p codex-hepta-neuron --locked --retries 0 --test-threads 4`。Agentd 执行 `just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --retries 0 --test-threads 4`，两次各覆盖 25 个测试二进制。构建使用研究工作区的 signedcheck 配置与相同的固定 CLI。原版首次使用移动过的构建目录发生 CMake 路径不一致。另建目标目录后基准和改后均完整执行，不将构建失败算成测试。
- 单机完成编译和测试。独立副本执行两包的 Clippy、`just fix` 和 `just fmt`，仍有原有警告。两个无关自动改动未提交。Rust 1.96.0 单文件格式化结果与已测源文件重排后逐字节一致，十文件差异空白检查通过。两台 Linux 节点各自从 Git 取回十份源码，确认父树和两个目标包子树。
- 仓库包含该提交及父提交时在本目录执行 `python3 -B -S cell_population_check.py`，在执行端可用 `--logs DIR` 加查九份本地日志。完整编译日志含设备路径，仓库只保留计数与摘要。

## 验收范围

七个分区此次使用同一类稀疏数值内核，分区间没有互相授权。评分视图仍要求 SparseCheckpoint。外部控制端和计量数值由测试夹具提供。角色进入真实执行接口的路径已有回归证据，常驻服务下七类独立所有者、异构检查点互操作、真实请求和端到端学习仍然开放。即使角色分开时表现有效，也要按[记忆的覆盖结果](LOWERFLOW_RESULTS.md)同时检查实际覆盖和单个谱系的复用。
