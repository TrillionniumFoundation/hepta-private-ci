# Hepta Neuron / Cell 基座干细胞需求复核

日期：2026-12-28，America/New_York。固定主线：`hepta-private-ci@a09f6a410113eea200c5d4651d1c61d8dc7e0fea`（branch API 提交时间 2026-12-27T22:38:28Z）。另读最新材料输入分支 `fix/hcsn-material-inputs-20261228@55cbc64fe18be113759c03a875c8c4f9d48c2348`。

本次只读审计接口、源码及既有记录，未执行 Rust、训练、GPU 或生产激活。所有源码按完整 SHA 获取。下文规范门槛与历史实验不是本次新执行结果。

## 1. 架构建议

优先研发：**输入条件化的共享 HCSN 事件/状态基座 + organ adapter + 独立 Cell head + scope 隔离状态 + 显式可寻址记忆**。当前 Cell 接口需要消费有来源、时序、NDU 条件和合法动作集合的观测，再给出有类型的表示与建议，因此无需固定为 AR 或 BERT。共享 encoder、inference control、journal、Cell lifecycle、Memory 和 learning owners 已存在，应该复用。

这是最贴合当前接口的研发起点，不是全任务全局最优的证明。规范要求在相同端口对照 affine/residual、GRU/SSM 和 HCSN。当前主线的 `BRANCH_FOLLOWUP.md` 已纠正早期只看 main 的范围遗漏：未合并 RSI HCSNStem 事件架构比四标量大参数场更接近完整共享基座。新 CPU 解析赋权变体不能继承历史数据学习权重的成绩。[S1][S2][S3]

## 2. 七 family 与十一种真实 role

`CellRoleV1` 枚举实际为十一项；七族是研究组织方式，Communication 为横切契约。

| family | 源码 role | 基座输出/服务 | 必要功能验收 |
|---|---|---|---|
| PERC | Representation | 带来源、event/availability time、missingness 的特征 | 噪声、缺模态、跨领域迁移；共享/独立 encoder 同预算比较 |
| MEM | MemoryRead | 短期状态、summary、受约束持久记忆 query、精确记忆旁路 | 延迟 recall、纠错、撤销、未见表达与总查询成本 |
| PRED | Predictor | 条件状态/分布预测与 uncertainty | 不规则时间、reset、多步与 action-conditioned loss、calibration |
| CTRL | Value, Decision, Planner, Router | NDU 条件 value、合法动作排序、路由、停止 | 固定/条件/planning 策略；包含等待通信与全部计算的净效用 |
| VERIFY | Evaluator | critic、数值残差、OOD/abstention 建议 | 误接收/误拒绝和未来任务；独立 observer/evaluator 保留 |
| ACT | ActionProposal | 全 legal set 下的 typed proposal | 真实完成、部分/重复效果、超时、冷恢复 |
| LEARN | Plasticity | 可编辑子空间、候选、保留条件与版本 | 旧任务保持、未来学习效率、cold next-use、无更新与 rollback |
| 横切 | Communication | 有界 typed message、scope、termination 和成本 | 实际电路效益、排队、通信成本和隔离 |

`CellDefinitionV2` 位于 hepta-types，是描述型语义契约；当前可执行 `CellDefinitionV1` 仍携带 `SparseConfig`，无 role 字段。同一个函数贴七个标签不能证明七类能力；role metadata 不自动更换实际 kernel。[S1][S2][S4]

## 3. 真实 ABI 和状态要求

### 输入

`CellStepInputV1` 包含 operation_id、agent/cell/run/principal scope、source_frontier、objective_digest、ndu_snapshot_digest、monotonic_micros、deadline_micros、原 observation bytes、完整 candidate mask。`CellInputEncoderV1` 读取观测和可选的已归属 checkpoint，返回 encoder_digest、Q24 features、实际 consumed/truncated bytes。`prepare_from_snapshot` 校验 scope、时间、前沿、完整候选集合、输入上限、配置与数值范围。[S4][S5]

Neuron V1 的 `MAX_INPUT_FEATURES=512`。`SharedEncoderOwnerV1` 支持最多 4,096 cells/4,096 维共享特征，但不能据此扩大旧 feature wire。`SequenceReaderProviderV1::bind` 保留**完整 sequence 的 values 总数≤512**，拒绝静默 pool/truncate/widen。内部 1024/2048/2560 latent 应通过明确身份绑定的投影接到 V1，或实现新版本完整 latent/sequence consumer。[S6][S7][S8]

### 输出

`CellRepresentationV1` 的 drive_q24 与 prediction_q24 等宽，每个通道 1..256，signed Q24、范围 [-8,8]；它们不是 action probability。`CellPolicyEntryV1` 单独给 candidate_id、allowed、probability_ppm。最终 receipt 记录选中候选、confidence、OOD、前后 checkpoint、实际 model output、deadline 与成本。Action、Abstain、SlowPath 都是显式 candidate。[S4]

运行时需绑定 model、manifest、weights、tokenizer、preprocessor、quantization、backend、runtime、device 身份及实际 latency/resident bytes。`stem_encoder_pipeline_digest_v1` 把 tokenizer/preprocessing/weights/projection/width/generation 统一绑定；只有 weight SHA 不足以定义 encoder。[S6][S9]

### 状态

共享不可变参数可物理去重，agent/cell/scope 的 recurrent state 不可共享写入。`CellPopulationRunV1` 每 run 固定完整 host-selected definition table（最多1024 Cells）；恢复必须是原表、原 journal、原 witness，新参数采用只对新 run 明确可见。完整已提交 retry 返回原 receipt，无重新 encode/forward；pending 只对账原推理。`runtime_prepared.rs` 校验 live owner incarnation、config、input 与 anchor，防止跨 owner 提交 preparation。[S2][S10][S11]

## 4. 源码组件与生产接线的区别

| 项目 | 已有源码事实 | 尚不构成的证据 |
|---|---|---|
| Shared encoder | 单次 driver.encode 后 Arc 共享，并绑定请求身份 | 任意请求缓存、端到端零拷贝性能 |
| Cell lifecycle | prepare→inference control→legal policy→owner commit，pending/replay/recovery | 三档 HCSN stem 已进入普通生产请求 |
| Sequence provider/bridge | 不可变序列、reader/profile、资源观测、现有 control/readback | 普通 source admission/reservation/startup |
| Scalar pen adapter | 有类型 load/predict、Memory/current registry/原件绑定 | 完整 foundation stem consumer |
| HCSN shadow readout | 七特征 ridge head，固定 graph/base/origin/support，8个FP64 head值 | 特征生成、candidate adoption 或 full model |
| Role contracts | 11 role/V2描述/receipt schemas | 11种实际学习能力或 runtime kernel |
| Plasticity owner | 长生命周期 owner、bounded producer、generation/readiness fence | 普通任务 outcome 自动到下一代权重 |

主线 `main.rs` 只装 `with_intelligence_product_runner`；`state.rs` 的 canonical 要 runner/provider 同在，半组合报 `canonical_composition_required`。本轮固定 main search 未见 invocation provider 的生产实现/installer 调用。`submit_parameter_plasticity_v1` 返回 state 定义和 lifecycle test 调用，未发现 ordinary completion 调用。描述为该固定主线的证据范围，不应扩展为所有历史分支绝对不存在。[S12][S13][S14]

### 12月28日新增材料输入分支

直接读 `55cbc64f` 的 HCSN_MATERIAL_PINS.md、compaction_checkpoint_host.rs、config.rs、main.rs。该分支提供 durable material pins 和 exact CURRENT snapshot File handoff。文档记录11新+4 original CURRENT-reader=15 selected component cases通过，无selected失败/跳过/retry；原wrapper后检失败保留，read-only postcheck随后完成。它明确**未增加 ordinary Agentd/AppServer route、startup config、publication、Replay grant、model selection 或 persistent activation**，combined build仍未qualified；该分支 main.rs与固定main内容一致。因此它闭合材料恢复输入前置组件，不闭合canonical provider或ordinary learning。[S19]

## 5. PFT 发布与直接赋权的真实限制

`pft_parameter_shards.rs` V1 只许2..16 logical owners、每owner恰好一shard、每shard≤64 MiB、仅F32LE/F64LE，并复核完整参数数和字节流。F32上限268,435,456 scalars；F64上限134,217,728。因此0.1B可分片，完整0.5B/1B F32不适配V1。不能扩大常数后静默重新解释旧持久协议。需要把logical owner与physical tensor chunks分离的版本化native admission/reader；研究chunk写出不等于native owner采用。[S15]

`pft_boundary_candidate.rs` 还要求 terminal=Converged、完整accounted parameters，以及独立solver/linear/actual-forward/worker原件；manifest provenance必须DatasetDerived。纯知识/规则赋权要有明确construction provenance和新适配，不能制造未执行的FBSDE/solver/训练回执。PFT可提供chart/layout/metric/boundary/可达性与minimum-change编辑框架；少量端点不会自行确定全部神经参数或缺失语义知识。[S16]

ordinary-learning另有Parameters/Model与Policy不兼容：payload kind、support_digest、lineage不同，尚无生产参数delta→可加载Policy codec。不能改标签或放宽检查来接通cold next-use。[S17]

## 6. HIA 承担的实际工作

应实现相同权重/状态含义的bounded event-state/reset/head、明确Q24/Q32/float转换、immutable patch、sequence/buffer ABI、checkpoint和generation。先有真实HIA编译→机器码→输入→输出再主张对应范围。规范中已有Q32 delta真实HIA执行，但forward/credit/evaluation仍是host计算，不支持全HIA foundation forward/training结论。[S2]

## 7. 最小验收矩阵

构造规则、权重、TEST/evaluator在评价前冻结。每档从真实容器重载，报告stored/independent/tied/nonzero scalars、active路径、内存、CPU构造成本、GPU测试成本。紧凑规则展开成大矩阵时，compact evaluator必须作为基线。

1. 数值/ABI：实际dtype后的finite/range/Q24 overflow=0、state/reset/continuation、恢复和identity。
2. 构造功能：时间常数、已知动力学和typed规则对独立reference；只证明写入功能。
3. 编辑：可达/冲突目标、实际patch/reload、保留anchors与完整trajectories、未见query、exact rollback。
4. MEM/PRED：新episode延迟recall/纠错/撤销和未知未来预测；exact-memory/persistence/frozen-head/initial-body/edited-body同输入、同总预算。
5. Cell：完整legal set、abstain/slow path、deadline/cost、cold recovery，真实外部outcome不自填。
6. 跨角色/规模：PERC→MEM→PRED→CTRL transfer；0.1B/0.5B/1B同信息/任务量；同函数换标签不算。
7. 普通学习：原Decision→真实native→独立outcome→守恒credit→dataset→candidate→evaluation→proposal→selection→publication→不同请求cold next-use。
8. RSI：parent/new model×parent/new improver 2×2交换、未来任务、旧任务保持、全成本；固定改进器只能证明适应。

既有**规范门槛**包括 temporal recovery≤2 Q24 units、OOD false acceptance<0.5%、ECE≤0.03、旧任务每slice退化≤2%、overflow=0、当前run参数变异=0、mandatory fault-suite rollback/reopen=100%。它们不是本次或三档模型已通过的结果。sparse tick p95≤3ms/p99≤8ms不包括未测量的大模型forward，不可挪作三档延迟。[S2]

## 8. Blocker与闭合标准

| 优先级 | Blocker | 闭合标准 |
|---|---|---|
| P0 | 新CPU赋权与历史训练artifact混淆 | 新来源/构造规则、真实bytes/count/reload/forward，不继承旧成绩 |
| P0 | 宽latent、11 role与V1执行不兼容 | versioned projection/consumer、role→kernel映射、真实owner消费 |
| P0 | 0.5B/1B超过PFT V1 | native V2 chunks admission/readback与完整payload验证 |
| P0 | canonical invocation provider缺口 | real source/model/Memory/NDU/learning owners与普通RunStart正向回执 |
| P0 | outcome到next-use缺口 | 同一ledger、真credit、parameter-policy codec、独立采用/cold next-use |
| P1 | 长期记忆与语义/多模态前端 | 撤销/纠错/跨领域/跨角色任务，保留exact-memory强基线 |
| P1 | 局部anchor保持不代表全旧任务 | old-task、whole-trajectory、sequential edit独立测试 |
| P1 | 全HIA执行不足 | 对完整forward/state/patch分别取真实native证据 |
| P2 | 真RSI与最优规模未确定 | future tasks、model×improver和全成本净收益 |

ordinary-learning设计列出E0..E15完整链。首个工程切片E0..E8只到outcome→credit→dataset，不能算RSI。软件接线可以推进；实际未来结果与独立净收益必须取得真实证据。[S17][S18]

## 固定来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-types/src/cell_role.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/learning/NEURAL_BIOMIMICRY_SPEC.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell_types.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/runtime_types.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/shared_encoder.rs
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-core/src/stem_feature_binding.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell_population.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/runtime_prepared.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/main.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/state.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/cell_system_review_20261227/review/ordinary_learning_slice/ORDINARY_LEARNING_SLICE_DESIGN.md
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/cell_system_review_20261227/validation/ADMISSION_PROGRESS.zh-CN.md
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/HCSN_MATERIAL_PINS.md
