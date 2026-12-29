# Hepta 干细胞、分化与 HIA 接口审计

日期：2026-12-29。固定主线：`hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`。源码审读与本轮执行结果分开记录；历史测试和规范门槛不是本轮通用能力成绩。

## 1. 当前主线的实质进展：纠正旧口径

旧 `research/hcsn_stem_20261228/CELL_REQUIREMENTS_ZH.md` 的部分结论已过时：

- `CellDefinitionV1<K: CellKernelV1 = SparseConfig>` 已泛型化；encoder、owner snapshot、prepared step、journal 随具体 checkpoint 类型运行。
- `CellFamilyV1` 已有七项真实源码枚举：Perception、Memory、Prediction、Control、Action、Verification、Learning。
- `CellRoleKernelV1<K>` 与 `bind_role` 将 family、V2 role 描述、scope、generation、bundle、state schema、objective、evaluation profile 绑定到现有状态机。
- `CellMixedKernelV1` 可让一个分区表使用 Sparse、TemporalTrace V1、TemporalTrace V2 三种内置 kernel；分区内不能临时切换状态语义。
- 当前 HEAD 在调用 learner 前拒绝 `InferenceOnly` role，保留另外三个 update mode。

这些是可执行结构进展；`CellRoleKernelV1::step` 仍委托底层 kernel，角色名称本身不产生视觉、规划或通用学习能力。[R1][R2][R3][R4]

GitHub code search 曾返回旧索引 `a8119162...`，同时 branch API 已给出 `4d328bcb...`，所以必须固定 SHA 读原文。另一个本地 checkout `97c297db...` 有 `CellHeadArtifactV1`，但当前固定 main 没有该文件；它只能列作其它分支的候选组件，不能当已合并能力。

## 2. 七族与十一角色的实际需求

| family | CellRoleV1 | 干细胞应提供 | 功能验收 |
|---|---|---|---|
| Perception | Representation | 来源、时序、missingness 与编码身份明确的共享表示 | 噪声、缺模态、未见输入的信息保留 |
| Memory | MemoryRead | 独立状态、scope 隔离的持久记忆 | 延迟回忆、撤销、纠错、未见表达、查询成本 |
| Prediction | Predictor | 事件/动作条件预测与 uncertainty | 不规则时间、多步、reset 与校准 |
| Control | Value、Decision、Planner、Router | NDU 条件价值、合法候选评分、路由与停止 | 外部任务结果和计算/等待/通信总成本 |
| Action | ActionProposal | 当前观测绑定的类型化动作建议 | 实际工具消费、部分/重复效果、超时与恢复 |
| Verification | Evaluator | 数值残差、置信度、OOD 建议 | 误接收/误拒绝、独立结果观察 |
| Learning | Plasticity | 可编辑子空间、候选、保持约束与版本 | 编辑→重载→下一请求采用、回滚和未来任务收益 |

Communication 是第十一 role，可绑定七个 family 中明确的一个；replay 时不能成为 wildcard。测试源码明确列出 17 个合法 family-role 组合：十个非通信组合，加七个通信组合。[R1][R5]

推荐共享稳定事件核、可寻址记忆、可编辑表示/读出与独立 adapter。分化必须改变实际任务目标、输出语义或参数增量；同一个函数复制七份并改名不能证明七类能力。

## 3. ABI、状态与分裂

输入 `CellStepInputV1` 包含 operation_id、agent/cell/run/principal scope、source_frontier、objective_digest、ndu_snapshot_digest、monotonic/deadline、原 observation bytes 和完整 candidate mask。encoder 返回 digest、Q24 features、实际 consumed/truncated bytes。[R2]

`NeuronRuntimeConfigV1` 输入上限仍为 512 features；共享 encoder 的 4096 features/4096 cells 容量不会扩大旧 Neuron wire。1024/2048/2560 latent 需要身份明确的投影或新版本完整 consumer。[R6][R7]

`CellRepresentationV1` 的 drive/prediction 等宽，1..256 通道，signed Q24 范围 [-8,8]；它们不是动作概率。`CellPolicyEntryV1` 单独表达 candidate_id、allowed、probability_ppm；Action/Abstain/SlowPath 是显式候选。[R2]

共享不可变权重可以去重；可变 state 必须按 agent/cell/scope 隔离。`CellKernelV1` 是 sealed trait，只接纳纳入源码、能回放的内置状态实现，不能用 research Python callback 冒充普通 owner。[R3]

TemporalTrace V2 使用 Q61 内部状态、Q24 输出。源码中的 <1.629 Q24 LSB 界针对同驱动/同 clock/同初始化的未量化 implicit Euler；它不是连续时间过程误差，也不是完整 HCSN cascade 界，V1 checkpoint 不会悄悄转为 V2。[R8]

`cell_split.rs` 已实现 2..64 children 状态分区：父子 generation 相邻，child IDs/scopes 唯一，每个 temporal/activation index 恰好属于一个子分区。当前执行要求 recurrent/eligibility 为 Partition、optimizer 为 Reset，并验证映射摘要。它输出 migration payload；artifact 发布、writer handoff 与最终 CAS 仍归现有 owner。[R9]

## 4. 参数组成、发布与权重编辑要求

`CellBundleComponentsV1` 绑定 base、organ_adapter、cell_adapter、heads、composition、encoder、tokenizer、normalizer、calibration、numeric profile、output/state schema 与 state semantics；composition 包括层名/shape/rank/scale/顺序。`CellParameterBundleV1` 另绑定 cell identity、parent、shared base/adapter/head、optimizer lineage、manifest 与 rollback predecessor；manifest 必须对应真实三个引用。[R10][R11]

cutover 有 Preserve/Reset/Migrate。Preserve 要求全部 components 相等；权重或状态语义变化后，不能只凭 shape 相同保留状态。Migrate 需 transform、源/目标 checkpoint 与 qualification。[R10]

`propose_cell_update` 仍要求非空 dataset、非零执行步数、预算和真实候选；纯知识直接赋权应使用诚实的 construction provenance，不能制造未执行的 optimizer/training steps。新版 InferenceOnly gate 应保留。[R4]

PFT 已有非 BP boundary handoff，但要求 Converged、完整参数计数、solver/linear/actual-forward/worker 原件和 DatasetDerived provenance。它不是任意人工赋权的通用发布格式。PFT shard V1 有 2..16 owners、每 owner 一 shard、每 shard ≤64 MiB，F32 总上限为 268435456 标量，完整 0.5B/1B 不适配；需版本化分离 logical owner 与 physical chunks。[R15][R16]

## 5. 多模态和普通产品链

`ModalityProjectorV1` 已实现带身份的 Q24 affine 投影、固定顺序拼接与 missing mask，每模态上限 4096 输入/1024 输出/262144 参数，总 features ≤4096。这证明数值传输与投影能力，不证明原始图像/声音/视频语义理解或生成。`LoadedTaskHeadV1` 可消费固定 feature identity 与 text/image/audio/video/ui_event presence mask，仍需外部语义编码来源。[R12]

设备操作闭合需要：当前屏幕/可访问性/事件源→观测绑定 ActionProposal→现有执行 owner→独立外部结果→取消/超时/部分效果与冷恢复。正确候选回显、角色标签和模拟 plant 不替代真实 desktop/phone 结果。

本次固定 main 的 `hepta-agentd/src/main.rs` 只安装可选 `with_intelligence_product_runner`；`state.rs` 仍同时要求 runner/provider，半组合返回 `canonical_composition_required`。该 CLI 没有显示安装当前 HCSN provider；此结论不排除仓外宿主另行注入 provider。[R13][R14]

## 6. 本轮已执行 HIA 增量

新增 `tools/hcsn/stem_cell_20261229/native.py` 与 `test_native.py`，由 root 统一集成、提交。三个真实 HIA kernel：borrowed-buffer `renewal_step`、dense `W x+bias` 的 `dense_readout`、signed Q24 `lowpass_q24`。

原始 HCSN 为 `b′=db*b+g*a+rb`、`a′=da*a+ra`，其中 rb/ra 是常量项。host 计算 rates/sigmoid/exponential/Call/Put/Hit，HIA 执行状态推进和点积。没有将 host 代码改称 HIA，也没有把旧 memory_match 结论推广到本核。

编译源为 `Hepta@11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc`；direct emitter 直接输出机器码/ELF object，GNU ld 只链接，无 C/LLVM codegen。

| 指标 | 真实结果 |
|---|---:|
| Core SHA-256 | ef71c1b374e1e209e573d9c8e163a08dc4b1c1775ca6d274b53f5a0670279041 |
| ELF SHA-256 | 7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529 |
| renewal/readout/lowpass native calls | 516 / 10 / 257 |
| 任意精度整数 oracle 状态分量 | 15504，全部逐位相同 |
| 单步状态 float64 最大误差 | 2.126829703463784e-7 |
| 原始 HCSN 512 步轨迹最大误差 | 3.2981871320725276e-6 |
| dense readout 最大误差 | 8.870277599104526e-7 |
| lowpass 最大误差 | 8.173462928695585e-8 |

协议在执行前冻结 seed、维度、轨迹、逐位要求和误差预算。轨迹预算递推为 `e_b′≤db*e_b+g*e_a+4/Q24`、`e_a′≤da*e_a+3/Q24`；结果全在预算内。实际编辑一个 head 权重改变真实 native output，输入字节保持不变。七类无效请求在 native dispatch 前拒绝。记录位于 `/tmp/hcsn_85cbbb4d4f72/native_qualification_v1/`。

开发中先发生两次编译器拒绝：function-wide SSA 命名重复、word-memory 需 Core v9。均在 native dispatch 前发生；改为唯一 SSA/v9 后真实编译执行。未宣称独立 ISA refinement 已证明，也未采用到 production owner。

unit-box 条件是非负系数、`db+g+rb≤1`、`da+ra≤1`。系数显式 floor Q24，状态 nearest-even Q24，signed 除法 toward-zero。head 在入场前核对 signed-i64 累加上界；不静默饱和不合格权重。

## 7. 未闭合事项与下一步验收

| 缺口 | 现有基础 | 所需证据 |
|---|---|---|
| 直接赋权后的任务能力 | direct construction、解析编辑、HCSN 状态 | 冻结独立任务、未见输入、强规则/紧凑基线 |
| 七族认知差异 | executable family/role、mixed kernels | 各 role 真实功能及组合任务效果 |
| HCSN 普通 owner | generic sealed kernel/journal | HCSN checkpoint、clock/schema、replay 与 actual consumer |
| 长期与多层精度 | Q61 trace、已测 Q24 renewal | 超长不规则时间、完整 cascade，而非仅同驱动单层 |
| 多模态/设备能力 | projector、typed head/ActionProposal | 自然输入理解/解码、真实工具及外部 outcome |
| 解析编辑发布 | bundle owners、PFT 非 BP 接口 | honest construction schema、实际重载与 next-use |
| 连续编辑保持 | immutable base/adapter/head | 冲突/秩耗尽、完整旧轨迹、batch/sequence 对照 |
| RSI | learning/plasticity/ledger | parent/new model × parent/new improver、未来任务和全成本净收益 |

结构主线应是稳定共享 HCSN 事件核、明确可编辑子空间、独立 adapter/head、可寻址记忆和版本化状态。参数数量、独立自由度和已编码知识量必须分别报告。

## 固定源码

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_role.rs
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_types.rs
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_kernel.rs
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_update.rs
[R5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs
[R6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/runtime_types.rs
[R7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/shared_encoder.rs
[R8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/temporal_trace_v2.rs
[R9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_split.rs
[R10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs
[R11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs
[R12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/multimodal_stem.rs
[R13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/main.rs
[R14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/state.rs
[R15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs
[R16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs
