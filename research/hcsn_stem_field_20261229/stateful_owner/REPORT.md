# HCSN 原始 Event、有状态 HIA、冷恢复与真实 CellHead 接入资格

## 结论

**最终资格通过。** 在不改生产 Rust 源码、不改冻结的 17 个 v3 Python 文件、不伪造 dataset 或训练步数的前提下，实现并执行了以下路径：

原始六字段 Event → 真实开放 `SharedEncoderDriver` → HIA renewal / 多尺度 memory / readout → 真实 `SharedEncoderOwnerV1` → 真实 `CellHeadV1` → 状态持久化 → 真实 `FileAnchorWitnessStore` durable CAS → 新进程冷恢复 → 下一原始 Event。

两个权重 profile、54 个独立 scope 共执行 108 次事件推进。冷恢复与随后独立运行的不中断 HIA 参考，在**完整状态、26 个 feature、全部 44 个 HIA readout 上逐位一致**。真实生产 CellHead 的 **648 个 Q24 整数输出全部一致，最大整数误差 0**。

这里闭合的是**研究外层 checkpoint owner 与开放 SharedEncoderDriver 的真实接入**。没有新增生产 sealed `CellKernelV1` / `CellCheckpointV1`，没有接入 `CellOwnerJournalV1`，没有采用到 Agentd 或执行设备动作。

## 1. 实际接口审计

固定生产源码为 `hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`。

| 真实接口 | 审计结论 | 本轮使用方式 |
|---|---|---|
| `cell_kernel.rs::CellKernelV1 / CellCheckpointV1` | 依赖 crate 内 sealed marker，外部无法合法实现 | 保持原样；另附生产补丁设计 |
| `shared_encoder.rs::SharedEncoderDriver` | 开放 trait，允许具体 host/model backend | 独立研究 `HiaDriver` 实现，真实执行 HIA |
| `SharedEncoderOwnerV1::encode_for_cells` | 输入、encoder、generation、feature digest 与 membership 校验；一次 driver call | 每事件调用一次，未绕过校验 |
| `cell_head.rs::CellHeadV1::new/evaluate` | canonical head digest 和 encoder/generation 绑定；checked i128 Q24 readout | 从真实冷加载 Population 提取原矩阵，显式绑定新 HIA encoder |
| `witness.rs::FileAnchorWitnessStore` | 独立 scope/objective/generation、文件锁、持久 CAS、strict successor | 每个 scope 独立 witness，状态对象持久化之后才 ACK |
| `model.py::StemCell.load_state/save_state/_check_state` | 已有 model/arithmetic/generation/scope、状态域、clock 和 content digest 约束 | 冷进程直接复用冻结方法，不另造宽松 state decoder |

生产当前内置 Sparse、TemporalTrace V1/V2、Mixed/Role 包装，不包含本轮四通道三角 renewal 加十二个 memory 的新 sealed kernel。详细设计见 `SEALED_KERNEL_PATCH_DESIGN.md`。

## 2. 数据与身份

`RAW_INPUTS.json` 只包含根 `qualification_v3` 的实际权重和原始结构化 Event；**没有复制其 `reference`、预计算 features、states 或 heads**。每套 27 个场景，每场景两个事件，两套共有 54 个独立状态分区。

实际 source model ID：

- before：`726c509a24cb3f0da0523e95f22ef9a12794a452290a90dc026316166584b4eb`。
- after：`4b05deb1f1babdd4f7cb06c2ddcbca160cbf4e7636df0870d9751d7a84d3558e`。

`MODEL_BINDINGS.json` 同时固定 CPU source model、实际 HIA model、stem generation、runtime generation、完整权重摘要、HIA Core/ELF、输入 codec 和 source hash 集合。新增 encoder digest 为：

- before：`761c4879b4f07f142345262c7a7fea9c8788138eae6b2dfe0656ae0fd37dd20d`。
- after：`eec353f3ad3104684b27ca639748a54a06fed5e8acccfbe5f82ec355c5ef8fdc`。

这些是新研究组合的身份。生产 CellHead 的数值系数来自原 Population，没有改变；其 encoder 绑定改变后，canonical head digest 按真实 API 重新计算。没有把新组合冒称原 identity encoder。

## 3. 原始 Event 怎样进入真实 encoder owner

六个字段为 `risk/evidence/progress/uncertainty/budget/dt`。为通过既有 `SharedEncoderRequestV1.input_features_q24` 的范围边界，并完整保留 f64 值，每个字段使用 IEEE-754 little-endian 的四个 u16 limb，每个 limb 左移八位，组成 24 个位于 Q24 单位范围的编码值。

这些值是**原始 Event 的无损位编码**，不是预计算 HCSN features。真实 shared owner 校验此向量的 canonical input digest 后，driver 才解码出 Event 并执行模型。最终验证逐个比较了实际解码 Event 与原始 Event 的 f64 hex 值。

每次 HIA 推进实际执行：

1. host 的冻结 `dynamics.py` 计算 Call/Put/Hit、renewal 系数和真实 elapsed-time memory decay。
2. HIA native `renewal_step` 推进四个 `b` 和四个 `ready`。
3. 十二次 HIA `lowpass_q24` 推进 4×3 memory。
4. HIA `dense_readout` 计算十一角色的 44 个 readout。
5. 真实 `SharedEncoderOwnerV1` 接收新产生的 26 维 feature artifact，真实 `CellHeadV1` 计算 Decision 四行、Value 第一行、原始 uncertainty 共六个输出。

HIA Core 摘要为 `ef71c1b374e1e209e573d9c8e163a08dc4b1c1775ca6d274b53f5a0670279041`，ELF SHA-256 为 `7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529`，与冻结 v3 的真实 HIA artifact 相同。每个 worker 冷加载经摘要验证的 ELF，并直接复用冻结 `NativeHCSN` 的实际调用方法。

这仍是 host coefficient computation 加 native state/readout 的明确边界；不声称整个 channels/rates 计算已经移入 HIA。

## 4. Checkpoint 与真实 ACK

独立 scope 的格式为 `scope:hcsn:{profile}:case-{index}`。每个分区使用真实 `FileAnchorWitnessStore`，其 header 固定 scope、objective、runtime generation；事件 sequence 从 1 增加至 2。原 stem generation 为 before=0、after=2，runtime encoder generation=1，事件 sequence=1→2，三者含义不同。

每次成功步骤按以下顺序执行：

- 按上一项真实 `DatasetIndependent` 发布留下的独立 manifest/receipt 冷加载原 Population，并取得真实 authenticated CURRENT view。
- 在 `RevalidatingCandidate::with_current` 内完成 HIA driver 与真实 CellHead 调用。
- 校验原生调用数、模型/scope/clock、新 feature 与原生 readout 的一致性。
- 写入实际 `StemCell.save_state` 产生的不可变 state bytes，并同步文件。
- 写入外层 checkpoint envelope，绑定 scope、模型、encoder、generation、sequence、前驱 anchor、输入/feature/head 摘要和内部 state 摘要，并同步文件。
- 最后调用真实 `FileAnchorWitnessStore::compare_and_swap`，成功后才返回新的 anchor。

第一阶段处理 54 个初始事件后，进程退出。第二阶段是新进程，接收第一阶段结果文件的独立摘要，从每个 witness 和其对应不可变 checkpoint/state 文件恢复，再消费第二个原始 Event。第二阶段没有从旧结果提取 feature 作为模型输入。

旧 anchor 与当前 witness 不相符会在 HIA 前被拒绝。文件锁覆盖本地分区的此次推进。此研究适配器尚未提供生产 CellOwnerJournal 的完整 lost-ACK reconciliation、torn-write repair 或分布式 effect fence，不能从两进程续算测试推定这些故障模型已闭合。

## 5. 最终测试结果

| 项目 | 最终结果 |
|---|---:|
| 独立 scope / 冷续算分区 | 54 |
| 从原始 Event 实际推进 | 108 |
| 真实 SharedEncoderOwner driver 调用 | 108 |
| 真实 CellHead evaluate | 108 |
| 真实 FileAnchorWitnessStore CAS ACK | 108 |
| HIA renewal 调用 | 108 |
| HIA lowpass 调用 | 1,296 |
| HIA dense readout 调用 | 108 |
| 实际状态推进阶段 HIA 调用合计 | 1,512 |
| 生产 CellHead 整数输出比较 | 648，全部一致 |
| 最大整数误差 | 0 |
| 完整状态、26 features、44 HIA outputs，冷续算对不中断参考 | 逐位一致 |
| 续算结果与“第二事件从初态重新开始”不同的分区 | 54 / 54 |
| 对新算 float64 参考的最大 feature 误差 | `1.9501874398697439e-7`，预算 `3e-6` |
| 对新算 float64 参考的最大 head 误差 | `1.56072507390137e-7`，预算 `2e-5` |

不中断 HIA、float64 和任意精度整数 readout 参考在两阶段执行之后重新计算。不中断参考加 fresh-state 对照合计另外执行 162 次 renewal、1,944 次 lowpass、162 次 dense readout；这些与上表真实接入的 108 次事件分别记录，不能混为一组样本数。

第一阶段约 43.19 秒，第二阶段约 47.19 秒，是这次进程实际耗时，不是性能基准。没有 GPU 或 optimizer 调用。

## 6. 七个真实拒绝案例

| 负例 | 实际拒绝 | HIA 调用情况 |
|---|---|---|
| request generation 与 owner 不同 | `GenerationMismatch` | shared driver 0 次 |
| request 输入摘要错误 | `InputDigestMismatch` | shared driver 0 次 |
| 已有 sequence=2 后继续使用 sequence=1 的旧 anchor | `retained anchor does not match durable witness` | 推进前拒绝 |
| 使用不同 scope 打开现有 witness | `ContextMismatch` | 推进前拒绝 |
| 将有效 checkpoint 交给另一 scope 的冻结 StemCell | 原 `state belongs to a different model, arithmetic, generation or scope` | 全部 native call count=0 |
| 将 before checkpoint 交给 after 模型 | 同上，模型身份错绑 | 全部 native call count=0 |
| 提供错误的 expected state content digest | 原 `state content mismatch` | 全部 native call count=0 |

负例的完整输入和响应保存在 `CONTINUATION_RESULT.json`。三个冻结 state decoder 负例的真实 HIA 零调用日志导出至 `evidence/negative-*-native-calls.json`。

## 7. 发现并修复的真实封装问题

第一次尝试中，两阶段 108 个实际状态推进与 CellHead 整数结果已经成功，但最后严格比较发现两处返回回执的 memory 小数发生 1 ULP 漂移：`0.42741185426712036` 经 Rust JSON 默认 float 解析后变成 `0.4274118542671203`。

诊断确认：当时真实保存的 state 文件和 Q24 features/readouts 未变，本组原始 Event 也没有漂移；不一致发生在返回回执的 JSON 解码/重新编码过程中。完整失败证据保存在 `development_v1/`，没有把第一次尝试标记为总体通过。

修正仅为独立研究 workspace 启用真实 `serde_json 1.0.157` 的 `float_roundtrip` feature。保留旧 owner 后，在新 owner 命名空间重跑同一协议；没有改动 frozen 模型、权重、生产源码，也没有放宽严格相等要求或浮点误差预算。上文全部最终结果来自这次修正后的完整重跑。

## 8. 构建与保持不变的内容

最终使用真实四个 crate：`hepta-types`、`hepta-infer-core`、`hepta-neuron`、`hepta-learning-artifacts`，以及固定的原 Population decoder 源文件。独立 Cargo adapter manifest 指向已有固定源码，生产文件未修改；没有 stub dependency。最初尝试直接混合两个已有构建的 rlib 未能完成依赖解析，记录于 `LINK_CHECK.json`；最终使用统一 Cargo workspace 成功编译。

最终构建命令使用 `cargo build --locked --offline`，新目标和新 cache 位于 `/home/agent/hcsn_85cbbb4d4f72_build/stateful-owner/`。binary SHA-256 为 `03c0ffc77308f4285d320cde4c413bdf52ddfd4ede6735bf26e7840eb7d20ba8`。

最终验证确认：

- 上一项 constructed artifact 的公开资格文件和实际 owner store 内容未改变。
- 冻结 v3 的全部 17 个 Python 源文件未改变。
- 本次使用的生产 Rust 源文件内容未改变。
- 没有生产 policy 改动、生产模型 adoption、设备 effects 或新增私钥。

## 9. 交付与剩余边界

所有研究源代码、协议、源码绑定、实际输入、两进程回执、独立参考和筛选后的状态/HIA 调用证据都在本目录。`PUBLIC_FILES.json` 是唯一允许打包清单，必须逐项复制，禁止递归打包。

筛选证据包含原始 Event、期望/ACK anchor、外层 checkpoint、实际内部 state bytes、下一事件 features/heads、HIA 全部调用日志和 witness 文件摘要。原始 `owner/`、`development_v1/owner/`、所有 private/seed/key、原始构建 cache/target 均排除。

本轮已实接：原始 Event、有状态 HIA、真实 shared encoder owner、真实 CellHead、独立 durable witness、冷进程续算。

仍未新增：生产 sealed kernel、生产 CellOwnerJournal HCSN codec/replay、完整 role calibration、生产 constructed lifecycle/cutover、Agentd adoption、设备执行或通用 foundation model 能力。`SEALED_KERNEL_PATCH_DESIGN.md` 指定了相关文件、类型、重演规则、时钟和状态 schema 的必要变更及阶段性接入判据。

关键结果 SHA-256：

- `RESULT.json`：`5e239fd7717c45319fcc7ca9ac482e9491f365e0ccdf882ad64c10cfa8d49a9b`。
- `BUILD_RECEIPT.json`：`e77674bee65041f80a1079edf9e526d5a53fe6e00be88515a0c78244ae2e7320`。
- `PROTOCOL.json`：`f462d55ad86e2c6d0b2ce9ae1380833d6f8b70b12205a17f63008471caa67bd0`。
- `CONTINUATION_RESULT.json`：`7a3b82de485cce6c56c499b1371cbfa620aa723577115c7a5dbc5312a2db8ea7`。
