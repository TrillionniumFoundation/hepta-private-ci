# 独立补丁设计：把 HCSN renewal 纳入生产 sealed Cell kernel

本文是**未实施的生产补丁设计**。本轮已经执行的研究适配器使用现有开放 `SharedEncoderDriver`、`SharedEncoderOwnerV1`、`CellHeadV1` 和 `FileAnchorWitnessStore`；它没有实现新的 `CellKernelV1`，也没有注册 `CellOwnerJournalV1` 或 Agentd。

## 1. 已确认的接口边界

固定源码：`hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`。

| 真实文件 / 接口 | 当前约束 | 对生产补丁的意义 |
|---|---|---|
| `codex-rs/hepta-neuron/src/cell_kernel.rs::CellKernelV1` | 继承 `pub(crate) sealed::Kernel`；checkpoint 同样 sealed | crate 外部不能合法实现并注册 HCSN kernel；不能通过研究 adapter 宣称完成这一层 |
| `cell_kernel.rs::CellKernelFrontierV1` | 私有 scope、objective、body、sequence、monotonic_micros | 新 kernel 必须在 crate 内验证完整 frontier，不应通过公开字段绕过检查 |
| `cell_kernel.rs::CellKernelTickV1` | 当前是 `SparseTick` alias | 新模型的事件或系数编码必须有明确、版本化的契约，不能无标记地重新解释既有 Sparse drive |
| `shared_encoder.rs::SharedEncoderDriver` | 公开、未 sealed，`encode(&mut self, &SharedEncoderRequestV1)` | 本轮可合法实施的 host/model 接入边界 |
| `shared_encoder.rs::SharedEncoderOwnerV1::encode_for_cells` | 校验输入 digest、encoder digest、generation、数值范围、cell membership；每个 request 调一次 driver | 本轮真实复用此 owner，无需削弱现有校验 |
| `cell_head.rs::CellHeadV1::new/evaluate` | canonical parameter digest、encoder/generation 绑定，checked i128 Q24 readout | 原参数矩阵可以构造新组合 head，但新 encoder 绑定必须计算新的 head digest |
| `witness.rs::FileAnchorWitnessStore` | 独立 scope/objective/generation header、文件锁、持久 CAS、严格 sequence successor | 本轮外层 checkpoint 可复用真实 ACK witness；它本身不证明新 sealed checkpoint 类型被生产 journal 认可 |
| `cell_journal.rs::CellOwnerJournalV1::open/recover` | 冻结 partition definition；replay 重算 checkpoint，不执行模型；验证独立 witness 后才允许修复日志尾部 | 生产 kernel 的 replay 必须是可重演的纯数值函数，不能在恢复时调用任意 Python/model 服务 |

当前内置 kernel 是 Sparse、TemporalTrace V1、TemporalTrace V2，以及相应 Mixed/Role 包装。TemporalTrace 不等于本轮四通道 `b/ready` 三角更新和 4×3 多时间尺度 memory；不能用重命名或 checkpoint 格式转换替代 HCSN 的真实语义。

## 2. 提议的最小类型和模块变化

所有下列名称均为设计建议，尚未加入生产 crate。

1. 新增 `codex-rs/hepta-neuron/src/hcsn_renewal.rs`，定义 `HcsnRenewalConfigV1`、`HcsnRenewalCheckpointV1`、明确版本的 tick 解码和纯整数 transition。配置摘要绑定 model、normalization、generation、channel/rate profile、HIA core/profile 与完整 readout contract。
2. 在该模块实现 `sealed::Kernel`、`CellKernelV1`、`sealed::Checkpoint`、`CellCheckpointV1`。`into_sparse_checkpoint` 保持拒绝，不能把 HCSN 状态伪装成 Sparse 状态。
3. 在 `cell_mixed.rs` 的 `CellMixedKernelV1` / `CellMixedCheckpointV1` 中新增明确 variant；更新 `validate_runtime`、`validate_frontier`、`step`、digest、sequence、encoded-byte 计算的全部 match 分支。
4. 在 `lib.rs` 仅导出经过审计的 HCSN 配置、tick codec 和 read-only checkpoint projection。checkpoint 的私有状态、校验器和 sealed marker 仍留在 crate 内。
5. 检查 `cell_journal_codec.rs`、`cell_journal_export.rs`、`cell_journal_readback.rs`、`cell_journal_history.rs` 的具体 typed 边界。现有 generic replay 可以复用的部分保留；需要新 checkpoint export/seed codec 的部分采用独立版本，不能调用 Sparse 专用转换。
6. `cell_population.rs::CellPopulationRunV1` 继续冻结 run/partition 表。新增 kernel 只进入新建、显式绑定的 run，不能原地改变既有 journal 的 definitions。

## 3. Checkpoint 契约

至少绑定以下内容：

- 配置及 normalization 摘要、model/generation、scope/objective/body。
- 单调 sequence、明确时间单位的 clock、前驱 checkpoint 摘要、当前输入摘要。
- 四个 `b`、四个 `ready`、十二个 memory 的精确整数状态；不以展示用 float 值作为下一状态的权威来源。
- HCSN state schema / transition profile 的 domain separator，以及有界 canonical 编码。

`validate_frontier` 必须拒绝 scope、objective、body、配置、generation、shape 或 schema 漂移；必须验证 checkpoint 摘要、sequence successor、声明的 clock 规则和数值域。header 或 manifest 自称正确不能替代这些检查。

当前研究模型允许 `dt=0`，而现有 TemporalTrace frontier 要求严格增加的 `monotonic_micros`。生产设计必须明确选择：把零时长事件作为只读 inference，或为该 kernel 设计清楚的观察序号 / 物理时间双时钟规则。不能默默截断任意 f64 秒数为微秒后声称与现模型逐位相同。

## 4. 可重演 transition 与 HIA 的位置

本轮实际结构为 host 计算 channels/rates，HIA 执行 Q24 renewal、lowpass 和 dense readout。生产 journal 恢复禁止任意模型执行，因此有两个必须分开证明的关系：

1. **Q24 transition 的精确重演。** 一个纯、checked Rust 整数实现重演经版本化 tick 提供的系数。对于四通道状态，renewal 各行非负且预算不超过 Q24；memory decay 位于 `[0,Q24]`；使用明确的乘加、overflow 和 toward-zero 规则。它应与固定 HIA Core 的输出逐位一致。
2. **原始 Event 到系数的语义。** 原始 Event、时间单位、rate/channel 算法、量化方向以及 model adapter 的身份必须由配置/tick/owner 边界绑定。若 tick 携带预计算系数，仅检查系数范围只能证明状态域约束，不能证明这些系数确由指定 Event 产生。需要经过审计的系数生成实现或现有可信 encoder 证据链，不能省略这层后宣称 Event 语义已证明。

为避免重解释既有 Sparse wire，建议定义独立 `HcsnRenewalTickV1` canonical codec，再明确嵌入当前 journal tick 的版本化 profile，或给 journal 引入明确 tagged tick 版本。是否保持旧 wire，须由现有 codec/replay 限界验证决定；不能只为了少改文件而混用字段。

HIA ELF、Core、host coefficient implementation、浮点/整数桥接 codec 都应进入完整 encoder artifact 身份。本轮曾实际发现 JSON 默认 float 解析造成 1 ULP 回执漂移；最终研究 harness 使用真实 `serde_json/float_roundtrip`。生产 tick/state 应优先持久化明确整数或原始 bit 编码，避免由显示用 JSON float 控制 replay。

## 5. Readout、角色与 adoption

本轮验证的是 source Population 的六行系数，在新 HIA encoder digest 下重新构造真实 `CellHeadV1`；重新绑定后的 head digest 必须改变。原 identity-encoder Population 的六个输出一致，不表示 encoder 语义或 artifact identity 仍是原值。

生产集成还需：

- 为 HCSN `CellKernelSignalV1` 定义可解释的 activation、active_fraction、prediction_error、projection_count。不能填常数来满足 Sparse calibration 或快速路径条件。
- 对新 profile 使用真实、适合其数值域的 role metrics 与 calibration。未通过前保留 slow path / abstention 行为，不能修改全局阈值绕过门槛。
- 用 `DatasetIndependent` 发布完整组合 artifact：HIA encoder、host/codec、state schema、readout 参数和兼容性摘要。该现存 publication 路径已经被上一项资格验证；但它本身不授予 runtime adoption 或 effect authority。
- 对 `CellCompatibilityBundleV1` / constructed lifecycle 的生产接入保留明确 construction profile。不要填写虚假 dataset digest、optimizer 或 executed_steps 去通过旧训练接口。
- 显式定义同 core、同算术、同 scope 的 readout-only migration；kernel/state-schema 改变需要单独迁移或明确 reset。保持前驱、rollback、in-flight request 和 journal floor 的约束。

## 6. 分阶段接入判据

| 阶段 | 必须得到的证据 | 不足时的处理 |
|---|---|---|
| A：纯 transition | 实际 HIA 与 Rust 参考逐位一致；明确 overflow、row-budget、dt 边界和 state domain | 保持研究 adapter，不注册 kernel |
| B：typed checkpoint / replay | 冷恢复、scope/model/generation 错绑、损坏、回退、序号/时钟错误均被真实 owner 拒绝；恢复不调用模型 | 不接生产 journal |
| C：role / readout | 完整信号语义、实际 calibration、canonical head/encoder binding、资源上限 | 不开放快速路径或 effects |
| D：新 run 与 artifact adoption | DatasetIndependent 完整组合 artifact、明确 constructed provenance、真实 cutover/rollback 和旧请求保持 | 不替换 live run 或 Agentd |

本轮研究适配器解决了原始 Event 到真实 SharedEncoderOwner/CellHead，以及独立 witness 约束下的跨进程续算。上述生产 sealed kernel、CellOwnerJournal 和 Agentd 变化均未执行，不能从研究资格自动推定完成。
