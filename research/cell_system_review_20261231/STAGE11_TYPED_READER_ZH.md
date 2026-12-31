# Stage11：真实 Reader 到 typed Cell / split child 的接线

状态：源码与八项回归已编写，尚未编译或运行。固定来源为 `b648eab6a6f50d3cd557733480c1595c17cb6bdb`。本阶段没有派发科学任务、没有执行模型、没有改动正在构建的工作区。

## 为什么单纯增加泛型仍不够

原 `CellPopulationRunV1<W,K>`、pending 和 checkpoint 已支持 sealed kernel，但原 Reader 的 Cell encoder/bridge 使用 Sparse 默认类型。另一个直接断点是模型身份：原 split codec 强制子代 `native.model_digest` 等于父代，而原 `CellSequenceReadoutV1` 的 head 同时绑定本地 width/axis。把父宽 10 直接换成子宽 5 会得到不同 head，不能用伪父 digest 或重贴旧 receipt 越过该条件。

本阶段保留旧 scalar Reader/input/bridge 原文件及 Sparse source/ACK wrappers。新增明确的 typed profile 和入口；不把新能力静默塞进旧 V1 解释。原 V1 head 继续由真实固定全局 readout（global width/axis）产生。新 projection 记录完整有序、无重复、越界拒绝的 indices，进入新的 projection digest、模型 manifest、runtime 和 source-use binding。实际 backend 在原 FinalUse 检查、双 WAL intent 和真实 queue 采样之后计算 scalar，然后按这些 indices 输出局部向量，最后才由原 worker 记录完整 feature receipt。

因此，子代保留的是同一个真实全局 head，而不是假定两个不同局部模型相同。projection 的差异仍完整进入请求所用的 frozen definition/runtime、实际 plan、source-use binding 和真实数值输出。原持久化 Cell/genesis 编码没有变化；新 binary 的 executable/runtime 身份按原机制变化，不能把这一点描述为跨 binary 的所有 receipt 字节相同。

## 原 owner 核验 projection

原 genesis 验证路径在构造 Q61 子 checkpoint 时，保存同一次完整解码得到的 source model、source width、逐子有序 indices。它们是有界的内存元数据，没有新增磁盘格式、writer 或 public 证据构造器。fresh 与 cold reopen 都经过原验证路径，冷数据不从 Q24 反推。

`CellPopulationRunV1::check_split_projection` 借用原已打开 owner，检查当前独立 witness、完整原 target、原全局模型/宽度和精确 indices，返回原 genesis identity。它只是来源观察；不是新使用许可。普通 epoch/frontier/pending/fence 的检查仍由原 prepare/admit/commit 执行。

`CellSequenceProjectedProfileV1::bind_split_owner` 首先检查真实 provider generation、完整 runtime tuple、encoder、normalizer、feature/state shape 和 source frontier，然后调用上述原 owner API。取得的 typed reader 持有私有 genesis/scope 绑定。split dispatch 和 split recovery 再核对该原 run 的 genesis identity 与目标 scope。source-use binding 也纳入该 genesis 和 scope，原 inference.control/FinalUse plan 因而实际消费这一关系。

全坐标 Global reader 不能替代 split child。除私有 reader 绑定区分外，原 split 必须含至少两个非空子集、全坐标互斥覆盖，因此每个 child 都严格窄于 global；完整 runtime/state-width 检查会在任何新 pending/worker/control 写入前拒绝相同 global head 但不符合局部 shape 的输入。不能把这一性质缩写成只靠一个 enum 防护。

## 新接口与原状态流程

- `CellSequenceTypedReaderV1::global`：完整坐标、明确 fixed profile，可与 sealed K 的 typed encoder 配合。
- `CellSequenceProjectedProfileV1::bind`：构造数据 profile，用于先形成完整目标定义；它本身没有执行入口。
- `bind_split_owner`：从原 TemporalV2 split owner 核验局部投影，随后得到可供 typed bridge 使用的 reader。
- `dispatch_prepared_typed_cell`：Global profile 的 generic 路径。
- `dispatch_prepared_split_cell`：显式 TemporalV2 原 genesis 路径。
- `recover_typed_cell_step` / `recover_split_cell_step`：仅借用原 control/worker facts，复用原 Cell recovery/decision/commit。

新桥的执行尾部保持原语义：完整 source/runtime/encoded input 校验 → 原 Assigned/control/worker/attempt 查重 → 原 Cell pending → 原 Unix acquisition → 原 backend 边界 queue 采样 → 原 numerical/metrics durability → 原 queue 落盘 → 原 readback/commit。没有新 owner、第二 writer、隐式预约、补发 grant 或第二次模型 dispatch。

取消发生在 issuer 请求之后而 queue 还未知时，原 pending 和 durable attempt 仍保留，恢复返回 `UnmeasuredQueueCost`，reset 继续拒绝 pending。模型已落盘而 Cell 未完成时，恢复读取原双 WAL 的实际投影结果；过期后提交真实 late-abstain。已经完成的 Cell 操作精确重试返回原 receipt，不重新采时或调用模型。普通原 source/ACK wrappers 未被修改；本阶段也不扩大这些 Sparse opaque source token 的 kernel 范围。

## 回归范围

八项新测试目前全部是 `authored_not_compiled`：

| 测试 | 实际检查 |
|---|---|
| portable 原 target/indices 核验 | fresh/cold 相同原 genesis；错 model/width/order/完整 target 拒绝；journal/witness 字节不变；Q61 低位保留 |
| portable 子代推进 | 子代普通步骤后仍观察原 genesis，不把新 shared head 当作原 migration identity |
| Linux 真实 TemporalV2 split | 原实际 Reader 产生可达低位；父 10 → 子 5+5；真实 generation-2 source/assignment/worker；原 Unix issuer 与 Reader backend；局部顺序、零驱动子代、原 A 在 B 推进后的冷精确重试 |
| Linux durable model → cold Cell recovery | 原数值 fact 已落盘、后续 Cell clock 拒绝；冷恢复读取原 projection 和 queue=20，late-abstain；无新 issuer/model/WAL 数值写入 |
| Linux profile/encoder 负例 | 空/重复/越界/过大 indices；相同全局 head 的不同顺序有不同 runtime；原 canonical observation 字段突变、frontier、encoder 和长度预算拒绝 |
| Linux pre-write 绑定负例 | 同 head 换顺序/另一 child、native/provider generation 不同、codec indices 与 runtime projection 不同、Global reader 冒充 child、同 scope 另一 genesis；Cell/witness/control/metrics/attempt 字节保持 |
| Linux 七族 RoleSparse | 七个现有 family 的角色 wrapper 真正经过同一 Reader/Unix/Cell owner，冷重开后原 partition receipt 保持；不把共享 Sparse 机制当作七种已学算法 |
| Linux typed cancellation | 实际 issuer 已收到请求、调用取消；原 queue=None pending 与 attempt 保留；冷恢复不重新联系 issuer、不填零、不清 pending |

Linux Reader 的实际 executable pin 和 RSS 观察依赖原 Linux 实现。这些测试位于现有 `#[cfg(target_os="linux")]` 树，不能把 Mac 上未运行的测试计作通过。两个新 `include_bytes!` 源在 `hepta-infer-worker-host/BUILD.bazel` 的 `compile_data` 显式列入；原 `defs.bzl` 的 library/unit srcs 使用 `src/**/*.rs`。Cargo/Bazel 的真实门测仍待执行。

## 明确的资格边界

此切片证明目标是“原 state/ordered projection/dispatch/recovery 的可实现接线”，不证明 RSI、任务收益、七种学习算法、NDU 行为等价或普通 ObjectiveStart 已默认安装 typed Cell registry。

Q61 的逐坐标演化和精确 split 可以与相同输入下的坐标投影对应，但 prediction-error/active-fraction 先各子取整再聚合可能丢余数；不能据此宣布全局 policy/calibration/NDU 行为等价。当前 Reader prediction=0 的特定形式不应泛化到非零 prediction 的模型。本阶段不实现指标聚合协议。

默认 registry 仍需要真实已认证原输入、原 Cell/Witness/clock 生命周期、完整模型与校准配置、原 Assigned/control/FinalUse/metrics、后置 Generator/原 learning writer，以及实际 effect-clock 关系。对应机器可读要求见 `CELL_REGISTRY_REQUIRED_INPUTS_V1.json`；该文件是缺项合同，不是可直接加载的生产配置，也不制造活 owner。旧 Cell tick、Unix deadline、control 或签名时间都没有被冒充物理 action clock。

与 Stage1–10 的关系：本阶段新增实现只依赖固定 b648 已有接口及同包内的投影只读增量；它不调用未发布 Stage1–9 的 API，也不依赖 Stage10。原 bridge 文件没有覆盖，因此可以独立按完整父文件 Git blob guard 做增量合并，再与前阶段统一回归。
