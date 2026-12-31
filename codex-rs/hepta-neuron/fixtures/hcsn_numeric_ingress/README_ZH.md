# HCSN registered numeric32 ingress V1

本增量补齐注册数值输入到真实 Cell 只读准备流程的契约。它不是完整推理 provider，也没有启用 Agentd 中的生产 owner。`NumericControl` 仍只存在于上一阶段测试；本次六项资格不构造它，也不生成模型回执或虚构资源用量。

## 输入与注册表

`HcsnNumeric32ProfileV1::bind` 消费产品宿主明确提供的不可变 `ContractRegistryV1`。注册表必须包含精确的目标 schema、归一化定义，以及 `SignedQ24NearestTiesEven` 数值 profile。输入源可以是已注册的 PPM、Q24 或 Q32 profile；每种源都必须声明 dimensionless、shape `[32]`、精确范围 `[-scale, scale]` 和相同归一化 digest。单位转换、改变归一化、压缩维度、截断及 clipping 均不会发生。

转换实际调用 `platform.types` 的 `rescale_signal_registered`，输出采用目标 Q24 的 nearest-ties-even 规则。源值在其已声明的缩放下是精确整数；转换凭据保存来源、结果和最大绝对误差的有理数界。这里的舍入规则只描述输入转换，原 HCSN probe 输出量化和 F64 动力学不被改写。

`schema_definition` 生成的是可供宿主审查和注册的数据。此调用并不修改权威协议注册表，也不证明某个 registry generation 当前已获生产接纳。注册表认证、新鲜度、source fact 真实性、来源访问权以及 Cell/Circuit lease 仍由已有宿主负责。

事件字节严格为 361 bytes：

| 字段 | 字节数 |
|---|---:|
| `HNR32001` 版本标签 | 8 |
| 输入 profile digest（包含完整 registry identity） | 32 |
| 来源 fact digest | 32 |
| 源数值 profile 标签 | 1 |
| 原始32个 signed i64 big-endian 数值 | 256 |
| 原转换 evidence digest | 32 |

解码先核对完整长度、版本、profile 与非零来源，再分配固定上限数值向量。它从原始数值重建规范 schema、重新执行注册转换，并核对原转换凭据。未知标签、缺失注册、溢出、域外值、尾部字节、截断或凭据错配均拒绝。

保留原始数值很关键：两个 Q32 数值可能舍入为同一个 Q24 值。若只保存转换后的向量，原始输入可能被混同。新的 `observation` 同时保存原始数值与来源 fact；现有 Cell operation digest 继续绑定完整 observation、scope、source frontier、目标、NDU、时钟、candidate mask、snapshot 和 definition。原 `operation_id` 原样保留，所以修改事件内容不会自动获得新的重试身份。

## 与原 HCSN kernel 的关系

`HcsnRegisteredNumeric32KernelV1::bind_definition` 创建一个显式候选 definition。encoder identity 绑定新的输入封套及 registry；native identity 绑定原 HCSN config 与输入 profile；bundle identity 绑定完整原 definition 和新 profile。它不会在旧 encoder identity 下解释新字节。宿主原本选择的 `max_input_bytes` 必须已经覆盖361 bytes，函数不会擅自增大预算。其他 runtime/calibration/resource 字段保留原值。

wrapper 的 `step` 与 `validate_frontier` 直接调用已冻结 HCSN kernel，沿用原 typed checkpoint、双时钟、F32参数和F64递归。checkpoint 仍是原 `HLSC0001` 编码；它的 body 与 input digest 通过现有 owner 流程绑定新候选定义及事件。不能把旧 bundle 的 state 直接当成新 profile 的 state：frontier 的 body 检查会拒绝这种恢复。checksum 或 profile digest 均不是 owner-adoption 权限。

## 实际只读 staging 与 readiness gate

`profile.stage(&run, &event, now_micros)` 验证完整封套，然后调用原 `CellPopulationRunV1::prepare_deferred_step`。这实际执行已绑定 definition、scope、source frontier、deadline、candidate mask、kernel frontier 与 encoder 检查，产生原 owner 的 opaque preparation。返回包装只提供请求及输入证据的只读视图；它不暴露可交给 `admit_deferred_step` 的 token。

`require_dispatch_ready()` 明确返回 `BackendContractMissing`。这个增量不调用 control port、不建立 Cell pending、不修改 journal/witness、不执行模型、不生成 model cost。下层 Cell API 继续保持原宿主责任；这里的 gate 不宣称替代其授权边界。已有完成操作可以经原 `enter_cell_step` 返回存量回执，但本轮没有通过造回执来制造这种历史。

测试中的 pending 场景会显式调用现有 owner 的 admission API，以建立真实、未执行的历史，然后验证相同请求仍为 pending、改变来源仍为 operation conflict，冷 reopen 后事实不变。这个测试入口不是 ingress 的派发功能，未构造任何 backend。

## 仍需闭合的实际接口

1. 原 `HcsnLeasedConfigV1` 把 feature request 的 weights/head 绑定为 HCSN 模型；递归 forward 却在本地 Cell kernel 中执行。现有 `NeuronFeatureRequestV1` 不携带递归 checkpoint。把 numeric32 透传函数命名为这个模型的执行，会误标执行身份。
2. 完整 provider 需要明确的两模型契约（真实输入投影/推理与本地递归 HCSN 分别绑定），或另一套经审查的本地数值事件执行路径。其 source admission、Assigned control owner、FinalUse、worker WAL、readback 和 Cell pending 必须保留。不能凭此 ingress adapter 视为已具备这些接口。
3. 现有 `CellExecutionCostV1` 的 model latency 来自外部 feature receipt。本地 HCSN forward 及 commit/replay 中的重复递归计算尚未形成独立实际计量；本次没有把它们记作零，也没有擅自改写 receipt 语义。
4. `hepta-agentd/src/runtime.rs::run` 尚未启动 Cell/neuron owner。`AgentdNeuronOwner` 的现有说明也明确构造实例不代表 daemon startup 激活。需要具体 source/profile/provider/lease 与完整恢复材料之后，再接入产品启动和事件路由。

因此本次完成的是可绑定、可拒绝、可恢复检查的注册输入准备切片。六项测试的实际运行状态和日志应以本目录后续 `RUST_RESULTS.json` 为准；协议冻结时尚未执行。
