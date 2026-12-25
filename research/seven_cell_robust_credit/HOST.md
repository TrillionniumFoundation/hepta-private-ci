# 七类职责怎样进入普通任务

[总报告](README.md) · [源文件交集](surface.json) · [实际加载](ARTIFACTS.md) · [验证器的偏差](CROSS.md)

本页保留 2399047 与初始主干的对比。后续增加了按配置接入的 [Agentd 训练与连续运行](AGENTD.md)，两个场景均已在子进程复核两轮。下表仅针对所列历史版本。

## 当时的服务能走到哪里

[扫描脚本](surface.py)分别以 [main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026) 与 [联合 Rust 树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2399047e1810b88adcb018b7ec5642539c46a1c2) 为输入。仅算 codex-rs 下的普通 Rust 文件，分别为 6,633 和 6,702。总报告中的 6,970 是整个主干。下表按路径排除测试、示例、固定样例等文件，再数 src 下出现该字面量的文件。内联测试、导入、重导出、注释都可能被计入，间接分派不一定显式出现。每一项另核对入口用途。

| 符号 | main | 候选 | 其中 Agentd | 实际含义 |
|---|---:|---:|---:|---|
| SharedEncoderOwnerV1 | 3 | 3 | 0 | [种群 CLI](../../codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)可使用共享表征 |
| MultimodalStemRequestV1 | 2 | 2 | 0 | [类型和投影](../../codex-rs/hepta-neuron/src/multimodal_stem.rs)可用，普通任务模态采集尚需接入 |
| CellKernelV1 | 0 | 12 | 0 | [内部转移与回放](../../codex-rs/hepta-neuron/src/cell_kernel.rs)已经类型化 |
| TemporalTraceConfigV1 | 0 | 2 | 0 | [时间核](../../codex-rs/hepta-neuron/src/temporal_trace.rs)及其导出，默认路径仍为 Sparse |
| CellMemCreditOwnerV1 | 0 | 6 | 0 | [持久信用](../../codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs)在 Neuron 内执行 |
| LearningIterationCoordinatorV1 | 3 | 4 | 1 | [协调器](../../codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)由新增的 Agentd 学习所有者使用 |
| AgentdLearningOwnerV1 | 0 | 2 | 2 | 仅 [定义](../../codex-rs/hepta-agentd/src/learning_owner.rs)与[导出](../../codex-rs/hepta-agentd/src/lib.rs)。另有受控进程测试 |
| load_plasticity_process_bootstrap_v1 | 3 | 3 | 3 | [main](../../codex-rs/hepta-agentd/src/main.rs)接收可选描述符并检查对应摘要 |
| compose_plasticity_runtime_v1 | 2 | 2 | 2 | [runtime](../../codex-rs/hepta-agentd/src/runtime.rs)按配置组合长期服务 |
| submit_parameter_plasticity_v1 / submit_topology_plasticity_v1 | 各 1 | 各 1 | 各 1 | [state](../../codex-rs/hepta-agentd/src/state.rs)有提交方法，普通请求中尚未找到直接调用 |

[塑性服务](../../codex-rs/hepta-agentd/src/plasticity_runtime.rs)受理参数或拓扑提案。[产品侧生产者](../../codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)把请求交给它处理。[AgentdNeuronOwner](../../codex-rs/hepta-agentd/src/neuron_runtime.rs)要求推理控制端口提供特征。上述边界各有用途。把学习对象挂在启动函数只解决实例化，真实数据、独立判断和发布生命周期仍要另外连接。

## 优先实现一个普通请求的完整路径

下图是根据[现有阶段类型](../../codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs)设计的接入顺序。两个分支均保留选择和后续消费证明。图中的独立性是待实测的要求。

```mermaid
flowchart TD
    A["普通请求的完成回执"] --> B["生成可撤回的经验和数据快照"]
    B --> C["训练端生成候选"]
    C --> D{"独立评价端的结果"}
    D -->|"通过"| E["提交给提案所有者"]
    D -->|"保持"| F["保留现有版本"]
    D -->|"超时或未知"| H["查询同一项未决操作"]
    H --> D
    E --> G["选择端核对版本并记录决定"]
    F --> G
    G --> I["新进程按选择记录恢复"]
    I --> J["核对下一任务实际使用的版本和效果"]
```

1. **PERC 与 MEM 先记录真实因果顺序。** 以普通请求完成回执、数据撤回边界、模型与目标版本为输入。记录什么时候看得到、实际用了什么、什么时间产生效果。配对读集使用[现有类型](../../codex-rs/hepta-neuron/src/cell_composite_types.rs)。当历史项被撤回或超过用途范围时，停止后续消费，给尚未结算的使用保留清晰去向。先比较精确检索和固定容量回放。
2. **PRED 与 CTRL 先做无副作用的决策比较。** 同一请求把便宜预测、额外信息的预计增益和实际结果同时记录。不允许在部署时读取用于对照的付费特征。把等待、读取、回答、停止和转人工放在同一预算。PRED 先与简单趋势、在线直方图和校准后的固定阈值比较。CTRL 同时报告未读行数、漏答、迟到与最坏任务族。
3. **ACT 保留宿主的效果所有权。** 数值核只返回选择。执行前按操作 ID 预留，真实工具回查目标、顺序和实际结果。响应丢失时查询同一操作。在未知状态上重发一个写入，可能重复执行，即使两次运行的计划字节完全相同。批量核限于同价、无跨行反馈的读操作。
4. **VERIFY 与 LEARN 权限分开。** A 的训练者不能选择 B 上的分母。独立评价者保有冻结基线、回执及预算。删一核只报告同批评价差额。评价阈值必须在开放新来源之前确定。LEARN 首先只改变一个可撤销参数或一个路由，不同时改变评价方式。保留拒绝、无候选、超时和不确定结果。
5. **从上一个已确认阶段恢复。** [学习所有者](../../codex-rs/hepta-agentd/src/learning_owner.rs)已经区分 Start、ReadBack、Complete。只有首次持久预留返回的 Start 对应首次派发。ReadBack 沿同一主体和操作查询。过期时不再新开工作，但仍允许查询原预留。恢复过程依赖宿主独立见证与真实来源验证。尚需在独立故障范围中实跑。

## 哪些结果可以改变部署决定

| 待验证问题 | 可复核的验收结果 | 尚缺证据的位置 |
|---|---|---|
| 普通请求采用 | 训练、独立通过、提案获确认、选择、下一请求使用和重启后使用均指向同一新版本 | 当前跨进程阶段测试使用受控回执。尚无这一条普通任务的完整真实记录 |
| 正确保持 | 相同流程另一次确实未改善，跳过提案，原版本用于下一请求，训练成本保留 | 现有受控 NoUpdate 路径未证明独立方会作正确判断 |
| 中断与交接 | 在预留、外部完成、落账、采用后分别中断，统计漏做、重做、未决和恢复成本 | 跨日志原子性、独立见证、部分安装和旧请求在途中未全量覆盖 |
| 性能与资源 | 同一安装映像在原资源条件重测冷启动、并发、超时和失效，单列支持的设备 | 当前计时为 Linux 离线进程与数值核，缺普通服务全程实测 |
| 递归改进 | 至少固定两种父代交换改进器，跨后续独立任务继续验证新改进器的子代。比较同样展开的强搜索和已有 Agent | 现有外层选择能由预写的直接枚举复现，未证明内生改进器的跨代优势 |

## 源码复查

本目录所在 Git 仓库需要包含上述两个提交及 codex-rs 文件对象。没有对象时脚本直接停止。它不自动下载其他分支。

```sh
python3 -B "$lab/surface.py" > "$work/surface.json"
cmp "$work/surface.json" "$lab/surface.json"
```
