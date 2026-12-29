# HIA 执行范围与下一项接线

审计基线：`a8119162d689c9b5ee950ff85bad29226a501c78`，2026-12-29。
本文件区分当前源码、仓库保留的历史运行证据，以及本次工具实测。

## 当前可确认的三个数值范围

| 范围 | 源码与已有证据 | 仍缺少的证据 |
|---|---|---|
| 归一化 Q24 插值 | `tools/hcsn/foundation_20261227/hia_field_operator.py` 从固定字节加载 HIA shared ELF，经有界整数输入检查后调用；已有研究执行记录 | 全域独立机器语义证明；表构造、坐标和隐式相位求解仍由 Python/NumPy 承担 |
| 有界 Q24 phase | `hia_phase_operator.py` 的 HIA image 执行场查表、边界松弛、32次隐式二分、恢复更新和有类型输出；wrapper承担量化、buffer和FFI | 独立 native refinement；canonical浮点MovingImplicit替换资格；普通持久Cell消费者 |
| TemporalTrace V2 完整状态 | `temporal_v2/hia/` 保留 Core admission、shared ELF emit 与 encoding-check 回执 | 冻结 objective 所需 lowering_refinement 返回 unsupported，evaluate 被拒；512条准备向量的 native workload 执行数为0 |

前两项不能因 Python wrapper 的存在被归为纯数值模拟；它们的 `describe()`
也都明确返回 `independent_native_refinement_proved=false`。第三项不能因 emit 成功被计为运行通过。
三者均不能自动推成七族普通请求已完成 HIA 执行。

直接依据：

- [插值源码](../../../tools/hcsn/foundation_20261227/hia_field_operator.py)
- [phase源码](../../../tools/hcsn/foundation_20261227/hia_phase_operator.py)
- [Temporal V2执行原件](../temporal_v2/hia/EXECUTION.md)
- [插值历史资格](../../../research/hcsn_foundation_20261227/hia/README.md)
- [phase历史资格](../../../research/hcsn_foundation_20261227/hia_phase/README.md)

## 持久 Cell 与研究数值核

当前 sealed `CellKernelV1` 的具体内核实现是 Sparse、TemporalTrace V1、TemporalTrace V2。
`CellRoleKernelV1<K>` 将角色身份附着在内核上；`CellMixedKernelV1` 提供已声明类型的分区分派。
这两个包装本身不是新的 HCSN 动力学。
HCSN phase 尚未成为此 sealed 集合中具有完整 checkpoint、逐步提交、冷恢复及更新迁移合同的内核。

源码：`codex-rs/hepta-neuron/src/{cell_kernel.rs,cell_role.rs,cell_mixed.rs,temporal_trace.rs,temporal_trace_v2.rs}`。
因此后续重构宜保留现有 owner/journal，新增受控 HCSN kernel 和有类型状态适配，
随后让普通 Agentd 消费者采用相同绑定。研究脚本数值正确、持久化正确和生产调用正确各自验收。

## 本次运行能力实测

通过 HeptaRuntime 的 `host_list`、`effective_config`、`host_health` 和
`hia_describe(manifest)` 实测：ROG、desktop、x230 SSH认证均成功；HIA worker配置为x230，
manifest请求实际完成，catalog为
`e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。
配置 projection 显示 native_helpers=true，而 selfhost_compiler/delivery/execution=false。
配置标志不是安装身份验证，也不构成整条worker自举原生的证据。

ROG上的初次 `hepta-compute evaluate --accelerator cpu --timeout 120 --json` 观察到：
Colab两个账户ready，另一个账户已有runtime需显式绑定；Kaggle三个账户返回HTTP_ERROR。
初次readiness不是分配保证。随后对qiqian和sunfo的具体任务计划均返回
`NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`，没有云端执行；Kaggle再探测仍为HTTP_ERROR。
未接管已有runtime，也未修改凭据。相同冻结源码转由ROG实际执行，11项测试通过，
32条合成图轨迹、13,440次转移、53,760次坐标更新完成；这不是HIA原生或生产细胞实测。
初次观察见 [资源观察](rust_validation/RESOURCE_OBSERVATION.json)，
完整计划拒绝、实际执行与全量轨迹验证见 [graph任务证据](cloud_graph/README.md)。

## 下一步最小可评审出口

1. 固定Cell数值ABI、参数/状态schema和真实成本，保持checkpoint低位、合法动作域和失败语义。
2. 将已有native HCSN phase接到有类型kernel的隔离资格入口，逐步比较完整状态、输出和失败路径。
3. 对Temporal V2的精确borrowed-buffer、固定循环和limb算术发布独立验证支持；保持冻结required claims。
4. 在同一个owner中验收提案、独立评价、条件采用、后继消费和冷恢复，再开展跨代学习收益比较。

取消所需claim、将encoding重派生等同独立语义证明、或把历史算子的通过结果转记给新kernel，
都不能关闭上述接线和验证缺口。
