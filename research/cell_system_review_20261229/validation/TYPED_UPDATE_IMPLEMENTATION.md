# Typed Cell update：最小泛型入口与 durable journal 回归

## 1. 交付状态与作用

**泛型化成立，最小源码变更已完成；本子任务未运行 Rust 编译、tests、fix 或 fmt，尚无本 patch 的执行通过声明。** root 将在 ROG 的隔离候选源上完成实际验证。旧阶段的 361／363 项结果不转记为本 patch 的通过证据。

生产改动仅在 `codex-rs/hepta-neuron/src/cell_update.rs`：导入 `CellKernelV1`，使函数参数共享 `K: CellKernelV1`：

```rust
pub fn propose_cell_update<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    owner: &impl CellStateOwnerV1<K>,
    learner: &mut impl CellUpdatePortV1,
    request: &CellUpdateRequestV1,
) -> Result<CellUpdateOutcomeV1, CellExecutionError>
```

这解除默认类型参数隐式固定 Sparse 的入口限制：TemporalV2、role-bound TemporalV2、Mixed definition/owner 可通过原有提案协议进入 learning port；普通 Sparse 调用仍可由参数推断 `K=SparseConfig`。**它没有实现 Temporal 参数训练、生成权重 artifact、发布、采用或下一代 owner 迁移。**

## 2. 为什么不需要改变已有检查

函数体只调用 `definition.semantic_digest()`、`owner.snapshot()` 并比较共有 metadata，不读取或投影 checkpoint，不调用任何 Sparse 数值方法。两者的泛型定义和实现已经存在于 `cell_types.rs`、`cell_binding.rs`、`cell_journal.rs`。同一个 `K` 将 definition 与 owner 的关联 checkpoint 类型连接起来；没有引入 trait object、数值转换或默认 Sparse 回退。

`semantic_digest()` 仍先执行具体 kernel 的 `validate_runtime()`，并保留 native config/runtime 及 role seal 的身份绑定。Mixed 沿已冻结的分区 definition 选择具体 kernel；role wrapper 的 checkpoint 仍为底层 `K::Checkpoint`。对应依据为 `cell_kernel.rs`、`cell_mixed.rs` 与 `cell_role.rs` 的既有实现。

以下生产逻辑逐字节保留：scope/definition identity、bundle、from generation 与严格下一代、source frontier、dataset/credit/mask identity、唯一且有界的 trainable list、dataset/steps/time/memory budget、learner 调用后的 scope/definition/frontier/writer-epoch 比较，以及候选 identity、changed set、成本和 authority 检查。返回的错误类型、顺序和 `NoUpdate` 语义均未调整。

本次静态比较确认，修改后的整份生产文件恰等于原文件加上述 import／signature 替换。函数体从首条 `let definition_digest` 到文件末尾的前后字节一致，SHA-256 为：

`374909126f709346391e439a8bc6b668400a542ed91a1618b80dac00f6a3c69c`

没有加强或假称加强原先的并发检查：原函数没有把 revision/full checkpoint 纳入调用后的冲突判定，本 patch 也没有新增此项。完整 checkpoint 不变是下面真实 journal 场景的回归断言，不是对任意带内部可变性的自定义 owner／learner 的新并发保证。

## 3. 新回归的真实 durable 路径

新增 sibling 文件 `cell_update_typed_journal_tests.rs`，仅在既有 `cell_temporal_v2_mixed_tests.rs` 末尾加入三行 path 挂载。复用 root 已有的临时文件 fixture、`FileAnchorWitnessStore`、真实 `CellOwnerJournalV1`、类型化 encoder 和 recorded inference port。每个 fixture 都走 prepare → infer → decide → durable commit，随后调用提案 API，最后 drop/reopen 原 journal 与独立 witness 文件。learner 是记录请求的测试替身，不训练参数；state owner 与磁盘／witness 不是内存替身。

三个 `#[test]` 定义如下，名称便于 root 定向执行：

|测试|实际覆盖的 checkpoint／分区|
|---|---|
|`temporal_v2_update_proposals_preserve_fractional_durable_state`|单独 TemporalTraceConfigV2 owner|
|`role_bound_v2_update_proposals_preserve_seal_generation_and_durable_state`|Prediction/Predictor，OutcomeProposal profile，role-bound TemporalV2|
|`mixed_update_proposals_preserve_every_partition_and_reopen_without_adoption`|同一 journal 中 Temporal V1、Temporal V2、Sparse 三个分区，分别提案并检查全部同伴|

两次初始提交在 time 10／20、observation 0／1 建立状态。TemporalV2 断言完整 Q61 值非零且 `% 2^37 != 0`，同时 Q24 投影仍为 `[0,0]`；因此后续的全对象比较确实覆盖隐藏低位，而不只是相等的读出投影。

每次提案成功或拒绝后，`DurableImage<K>` 深度比较完整 specs（含 native/runtime generation 与 role seal）、全部分区 snapshots（含完整 checkpoint、revision、frontier、writer epoch）、header、journal head、独立 witness anchor、长度与 healthy 状态、journal 全字节及 witness 全字节；所有分区还必须没有 pending inference。reopen 后再次比较同一组数据。Mixed 另外将一个真实同伴的 scope 与另一个 definition 交叉配对，要求 ScopeMismatch 且 learner 零调用。

## 4. 准入、候选、调用次数和权限的准确口径

共同矩阵在五个上下文运行：独立 V2、role-bound V2，以及 Mixed 的三个分区。下面是**已写入源码的期望断言数量，不是已执行结果**：

|每个上下文|构造的 cases|每次期望 learner 调用|期望结果|
|---|---:|---:|---|
|合法 NoUpdate／Candidate|2|1|逐对象返回预期结果；候选是严格下一代、变更为允许集合的真子集，各项资源可恰等预算上限|
|错误请求|18|0|ScopeMismatch、IncompatibleBundle、StaleSource 或 InvalidInput，与具体先行检查一致|
|改动已冻结 definition metadata|1|0|IncompatibleBundle；role seal 仍有效约束原 definition|
|错误候选|14|1|InvalidInput；完整 learner request 必须等于准入请求|
|权限 wire ingress／learner 错误|8|1|八个单独 grant bits 全拒绝；错误原样通过提案入口返回|

18 个错误请求覆盖 run/principal scope、bundle、from/candidate generation、错误／零 frontier、dataset/credit identity、mask identity/order/duplicate/empty、空 dataset、dataset 超预算、零 steps/time/memory budget。14 个错误候选覆盖 proposal/bundle/dataset/credit/mask identity、generation、零 artifact、空／未列名／重复 changed set、零 steps，以及 steps/time/memory 超预算。

权限边界必须准确描述：`codex-hepta-types/src/identity.rs` 将 `AuthorityPosture` 封闭为 deny-all；安全 Rust 不能构造 granting posture，`grants_any()` 对所有可构造值恒为 false。因此测试没有伪造不可能的 typed candidate，也没有用 unsafe 绕过类型。它逐一核验真实 `try_from_wire_bytes()` 返回 `AuthorityPostureError::GrantRequested`，并在已准入 learner 中调用同一入口、映射为 InvalidInput，验证错误透传和 journal 不变。**这不是声称触发了生产 candidate 的 `authority.grants_any()` 真分支。** 该既有检查仍原样保留。

若全部新测试成功，矩阵合计将调用提案 API 216 次，其中 120 次进入 learner，96 次在进入 learner 前拒绝；后者包含一次 Mixed 同伴交叉 scope。计数来自源码矩阵，不计作实验样本或当前通过数。构建 fixture 的模型执行期望为单 V2／role V2 各 2 次；Mixed 的 trace 4 次、Sparse 2 次；提案与 reopen 不新增 model/encoder 执行或 readback。

## 5. 保留边界与 root 验证入口

本实现只扩展已有 immutable proposal API 的类型覆盖。它不验证实际 dataset 内容、不证明 mask 是某 kernel 的真实可训练参数目录、不实现优化器，不授权 candidate 的 artifact 发布或采用，也不改 owner 的 generation、CJ03 格式、数值规则或已有校准／预算检查。

role 的 `update_mode` 是既有 identity/profile 数据；当前函数并不据此新增 cadence 调度策略，本 patch 也没有改变这一点。新增 role 回归明确使用 `OutcomeProposal`，不能据此宣称 `InferenceOnly` 等不同模式的宿主调度已闭合。

按任务分工，本子任务只做静态源码与 hash 核查，未执行本地 tests/fix/fmt。root 可在其已准备的 ROG 隔离源上按仓库习惯执行 `just test -p codex-hepta-neuron --locked --retries 0`；新测试路径为 `cell_journal::tests::temporal::v2::mixed::update::`。编译／测试／格式化的实际结果与格式化后 SHA 应由 root 的执行收据另行记录，不以此文预先宣称通过。

## 6. 交付范围与源码身份

本工程子任务仅修改／新增以下三个 Rust 文件及本说明。生产 diff 为 **4 additions / 3 deletions**，新 sibling **358 行**，path 挂载 **3 行**，源码总计 **368 changed lines**，低于 500；这是相对开始本子任务时文件的增量，不把 root 已存在但尚未 tracked 的 fixture 全文误计为本任务新增。

|文件（相对仓库根）|交付 SHA-256|
|---|---|
|`codex-rs/hepta-neuron/src/cell_update.rs`|`47e79513b1e5cec9770ed9904c5c72da420efc2ce0b92aef94cf732822c5daf4`|
|`codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs`|`b2fdf9bdbc4aa0d7d491f3fe9ce9a07f204bb5b212fb404319e8308abe63ae5f`|
|`codex-rs/hepta-neuron/src/cell_temporal_v2_mixed_tests.rs`|`18fc11e0827aaeaa16ce6eda81229f0beb1d28fe651c3ab1e384b61c8ef70d3a`|

生产文件修改前 SHA 为 `046d541e513435ed010194920a25cba8919d1862562361776ce2eacb7dd1349a`。挂载文件移除本任务新增三行后的 SHA 为 `79f8353815c300d02baf15f09c538454728950f2f1aa77db449c926ea8664be3`，与修改前完全一致。

只读复用的 fixture 身份：`cell_temporal_v2_journal_tests.rs` 为 `a39c8502103c03ffabc36ce228d2e7b7bd82309f14d053f08319b32dcf742de1`；`cell_temporal_journal_tests.rs` 为 `b8f5015dcc8023e42849d758d21353fe636c3e2aa3a5d8817a0673d8a39dc197`；`cell_role_journal_tests.rs` 为 `91f8409e423b909e00ad6ed847da98eab37615e7df11c1cc089dda98e109381f`。未修改这些文件、`lib.rs`、生产 owner、其他 root 报告或已冻结 HIA 文件。
