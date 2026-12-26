# main 原生 Cell 增量审计：投影、Stem 绑定、Worker 与日志读回

## 结论与固定边界

**本次 main 增量增加了可复用的 Q24 投影、完整 Stem 特征身份检查、兼容模型索引退休、已确认日志的只读观察接口，并强化了 Worker 与代际边界的回归测试。它尚未提供仓库内非测试的 `CellInputEncoderV1` / `CellUpdatePortV1` 实现，也没有把这些部件接成 Agentd 启动后的完整生产 Cell 学习回路。** 因而，初审关于这两个具体端口仍只有测试实现的结论保持成立；“项目完全没有学习实现”则仍是不成立的扩大解释。[端口定义][ports]、[更新端口][update]、[Agentd 启动边界][agentd]

本报告比较固定初审提交 `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6` 与固定 main 提交 **`7f467abbd6d64bf4c939010d2f0863499f3fd09c`**。根审计取得的完整比较为前进 145 个提交、58 个变化文件；这里负责其中下表的 20 个文件及判断真实调用关系所需的邻接源码，不把局部审查写成对全部 58 个文件的重新验证。[完整固定比较][compare]

方法是从已有 Git 对象执行 `git show <固定 SHA>:<path>`、固定提交间的 `git diff`，并对固定树全部 `*.rs` 检索具体类型、trait 和调用点；没有切换分支，没有修改生产源码。**本轮没有编译 main，没有运行新 Rust 测试，也没有执行下面列出的测试函数。** 下文“测试覆盖”指源码中新增的断言和场景，不代表本轮取得了执行通过记录；既有研究分支的 HIA 实验也不能替代这次 main 的运行验证。

## 1. 本次实际变化清单

下列路径均相对于 `codex-rs/`；增删行数来自固定两提交的 `git diff --numstat`，包含测试和注释。

| 文件 | 增 / 删 | 本次变化的性质 |
| --- | ---: | --- |
| [hepta-infer-core/src/cell_worker.rs][index] | 41 / 4 | 兼容模型索引计数、按 Cell 注销、按模型失效 |
| [hepta-infer-core/src/cell_worker_tests.rs][index-tests] | 67 / 0 | 索引退休幂等性、容量释放与重复注册 |
| [hepta-infer-core/src/lib.rs][core-lib] | 11 / 0 | 新模块与 Stem 绑定类型的导出 |
| [hepta-infer-core/src/native_control_tests.rs][native-tests] | 7 / 0 | 已结算用量不得退回到缺失用量 |
| [hepta-infer-core/src/pinned_projection_v1.rs][projection] | 423 / 0 | 完整 Q24 投影实现及同文件测试 |
| [hepta-infer-core/src/stem_feature_binding.rs][stem] | 260 / 0 | 纯特征一致性检查与现有请求构造 |
| [hepta-infer-core/src/stem_feature_binding_tests.rs][stem-tests] | 200 / 0 | 身份、代际、租约、字节、宽度及 Head 不兼容拒绝 |
| [hepta-infer-worker-host/src/model_worker_gated.rs][gated-tests] | 19 / 0 | 修改全部在测试段：错误代际 / authority epoch |
| [hepta-infer-worker-host/src/model_worker_shared_v2.rs][shared-tests] | 36 / 5 | 修改全部在测试段：不同 Arc 分配与真实共享内存 |
| [hepta-infer-worker-host/src/neuron_microbatch_tests.rs][microbatch-tests] | 40 / 11 | 重开 authority 和 Worker 后拒绝重复工作 |
| [hepta-neuron/src/cell_journal.rs][journal] | 107 / 69 | 抽取无副作用回放，供原写者与新读回入口共用 |
| [hepta-neuron/src/cell_journal_readback.rs][readback] | 104 / 0 | 已确认日志的只读共享锁观察器 |
| [hepta-neuron/src/cell_journal_readback_tests.rs][readback-tests] | 143 / 0 | 共享读者、写者互斥、外部锚变化、不完整尾部拒绝 |
| [hepta-neuron/src/cell_journal_tests.rs][journal-tests] | 2 / 0 | 引入读回测试模块 |
| [hepta-neuron/src/journal_lock.rs][lock] | 12 / 1 | 新增共享文件锁并复用普通文件检查 |
| [hepta-neuron/src/lib.rs][neuron-lib] | 1 / 0 | 导出只读观察器 |
| [hepta-operator-acceptance/src/cell_split_production_runtime.rs][split-runtime] | 1 / 1 | 诊断中的下一代计算改为检查溢出 |
| [hepta-operator-acceptance/src/cell_split_production_runtime_tests.rs][split-tests] | 32 / 0 | 代际最大值边界回归场景 |
| [hepta-operator-acceptance/src/cell_split_production_steps.rs][split-steps] | 3 / 1 | 执行前代际检查拒绝溢出 |
| [hepta-operator-acceptance/src/cell_split_target_host_evidence.rs][split-evidence] | 2 / 2 | 记录和回放证据时使用相同代际检查 |

## 2. Encoder / UpdatePort 的原结论是否改变

没有改变。固定树中具名 trait 的具体实现如下；其他命中是声明、导出或接受调用者传入端口的泛型函数。

| trait | 固定树中发现的具体实现 | 位置与含义 |
| --- | --- | --- |
| `CellInputEncoderV1` | `CountingEncoder` | [cell_preflight_tests.rs][encoder-counting]，测试调用计数 |
| `CellInputEncoderV1` | `Encoder` | [cell_test_support.rs][encoder-support]，测试支撑 |
| `CellInputEncoderV1` | `ForbiddenEncoder` | [cell_tests.rs][encoder-forbidden]，测试不应触发编码的路径 |
| `CellUpdatePortV1` | `Learner` | [cell_tests.rs][learner-test]，更新提案测试 |

`PinnedQ24ProjectionV1` 操作的是已经取得的特征数组；`bind_stem_feature_request_v1` 构造的是既有 `NeuronFeatureRequestV1`。两者都没有实现上述编码 trait。`propose_cell_update` 仍调用传入的 `learner.propose`，检查候选的 lineage、参数掩码和所报告资源边界；它自身没有产生一个生产学习器，也不承担独立评价及候选接纳。[投影入口][projection-exec]、[Stem 请求构造][stem-bind]、[候选更新流程][update]

这是**固定仓库内实现与调用图**的判断，不排除仓库外使用方实现公开 trait。没有仓库内的调用证据时，不能用公开导出或类型名推断已经部署。

## 3. `hepta-infer-core`：哪些是新的实际能力

### 3.1 完整投影使高维 Stem 与有界 Cell 特征具备明确的数学接口

投影器接受至多 1,024 维源特征，输出至多 512 维；权重、偏置、输入及最终输出均受 Q24 的 ±8 数值域约束。构造器检查完整矩阵与偏置形状，并把**全部实际张量字节**、源 encoder / tokenizer / preprocessor / normalizer / quantization 身份和维度纳入投影摘要。每个输出采用 i128 点积累加后统一 ties-to-even 舍入，再加 Q24 偏置；输出超域则拒绝，不以静默截断或饱和代替有效投影。[构造与摘要][projection-construction]、[实际数值路径][projection-exec]

输出进入既有 `SharedFeatureCacheV2`，使用不可变 Arc 快照；保留源 principal、purpose、代际、authority epoch 等身份，同时把 normalizer 改为绑定本次投影的派生摘要。因此，不同投影不应被当成同一缓存表示。新增测试涉及全宽 768 维输入、共享快照、不同输入身份、错误源 pin、带符号舍入、输出超域和权重变化；768 维案例使用人工 pin 与选取首尾坐标的构造权重，**没有加载或评估真实 ModernBERT 模型**。[缓存身份][projection-exec]、[测试夹具与场景][projection-tests]

可复用部分是完整、可追踪的有限算术和缓存入口。仍缺真实上游编码器、独立模型制品加载、tokenizer / normalization 契约、特征生产计量，以及接入实际 Head 的调用者。固定树内 `PinnedQ24ProjectionV1` 的实例化只出现在其自身测试。源码也明确把 pretrained 权重加载、签名和执行授权留在上游 / 下游 owner。[模块声明][projection]

**数值迁移约束。** 若固定投影实数权重就是其 Q24 表示值，原始特征到 Q24 的每坐标误差不超过 `1/(2Q)`，且投影结果在可接受域内，那么同一权重下，第 i 个输出相对实数点积的误差至多 `(||w_i||₁ + 1)/(2Q)`，其中最后一项来自一次输出舍入，`Q=2²⁴`。这是对实现的直接误差推导；它不包含未知预训练权重量化误差，也不证明任务性能。原四维 cue 的误差界不能直接搬到 768 维或 512 维管线。

### 3.2 Stem 绑定把表示身份检查具体化，但保持无执行权

新绑定检查 scope、principal、Stem generation、authority epoch、租约、调用者的撤销观察值，以及完整特征字节 / 宽度。Head 必须匹配 model、generation、完整 encoder pipeline、tokenizer、preprocessor、projection 和宽度。完整 pipeline 摘要包含模型标识、代际、维度与各上游摘要，避免把“权重相同”误当作“编码语义相同”。成功结果明确携带 `AuthorityPosture::DENY_ALL`。[完整表示身份][stem-pipeline]、[绑定检查与结果][stem-bind]

这些检查使用调用者提供的上下文，未认证调用者所声称的权限或撤销状态。owner 仍须完成真实 final-use admission、dispatch、terminal result 验证和 checkpoint CAS。固定树中的调用仅在 `stem_feature_binding_tests.rs`；以 `jina-v5-text-nano` 命名的夹具同样不是模型接入证据。[模块职责与类型][stem]、[测试场景][stem-tests]

**合流时不能混用两种 encoder 摘要语义。** 投影缓存保留源 `encoder_digest`，通过派生 `normalizer_digest` 绑定投影；Stem 请求的 `encoder_digest` 则是包含投影和代际的完整 pipeline 摘要。两者各自一致，但没有现成适配器证明它们代表同一实际特征管线。新适配器必须明确绑定投影制品、派生 normalizer、完整 pipeline 和 Worker manifest，并对同一真实字节验证各处身份；不能直接复制同名字段来宣称完成接线。[投影身份转换][projection-exec]、[Stem 摘要构造][stem-pipeline]

### 3.3 兼容索引退休是控制平面可利用的部件

索引新增缓存的 `entry_count`，避免每次注册重复遍历全部集合求总数；重复注册不占额外容量。`unregister` 幂等删除单个 Cell 条目，`invalidate_model` 删除同一 model digest 的所有键及条目，返回实际删除数。新增测试覆盖容量 16,384 的满载、释放后再注册和重复失效。[索引实现][index]、[索引测试][index-tests]

这改善索引的容量管理和退休能力；generation watermark / 特征缓存失效等其他机制在初审提交已经存在，不能归为本次新增。固定树只发现索引测试调用，没有生产路由切换方调用新失效方法。`invalidate_model` 的注释也明确：writer fencing 与 CNS route retirement 仍由 Control 负责。删除兼容索引不能撤销已在队列、已获准或正在运行的请求。[索引职责][index]

## 4. 两份 Worker：新增的是回归覆盖，没有新增生产分发实现

`model_worker_gated.rs` 本次 19 行修改全部位于测试段，重新计算带错误 generation 或 authority epoch 的请求摘要后，要求在 driver 被调用前拒绝。更关键的是，整个 `gated_cpu` 模块在 `model_worker.rs` 中以 `#[cfg(test)]` 引入。即使其中存在真实 Q24 gate / dense readout 算术，也不能据此声称非测试构建已经提供该 Driver。[新增断言][gated-tests]、[模块编译边界][worker-modules]

`model_worker_shared_v2.rs` 本次修改也全部位于测试段：不同 Arc 分配即使内容相同，仍分别计入物理持有内存；真正复用同一 Arc 才能在紧预算下通过。公开请求 / 结果类型与规范摘要可供其他模块使用，但该文件的 shared batch driver trait、验证及执行辅助路径有 `#[cfg(test)]` 边界。源码注释里的 “production batch” 不能取代实际编译可见性与调用证据。[内存边界测试][shared-tests]、[共享执行代码的条件编译][shared-execution]、[模块导出][worker-modules]

同组两个测试变化值得保留：native-control 不允许把已经确定的 terminal usage 再退成缺失；microbatch 测试重开 authority 与 Worker，要求已消费授权仍为 `AlreadyClaimed`、旧计划为 `PlanReplayed`，并断言重开后的 backend 调用数为零。这是更贴近恢复语义的回归场景，仍不是本轮的 Rust 执行结果。[用量单调性测试][native-tests]、[恢复后重放测试][microbatch-tests]

也不应因此写成“所有 Worker 都只有测试”。既有 `NeuronMicrobatchWorkerV1` 有 `run_authorized` 泛型后端入口，要求独立签名 claim 与执行期撤销约束；另外存在可运行的 qualification binary。但后者实际构造 `ReferenceNeuronBatchBackendV1`，其实现是复制特征到 drive、prediction 置零的确定性夹具，并明确不是 learned encoder/head。本次 diff 没有把 gated/shared 实验路径或真实 pretrained encoder 接到该公开后端。[实际 microbatch 后端契约][microbatch-backend]、[qualification 调用者][microbatch-bin]

## 5. `hepta-neuron`：只读日志观察的能力与严格限制

原 writer 的回放逻辑抽成 `replay_journal`。它检查有界文件、固定 header、帧长度、记录数、哈希链和已确认 anchor 是否真的出现在历史中，然后返回重建 owner、末端 anchor、接受长度与尾部是否完整。原 writer 的恢复路径才有权在确认历史存在后截去不完整尾部、同步文件，或通过独立 witness 的 CAS 确认完整新尾部。journal magic 仍是 `HPTACJ03`；本次不是日志格式迁移。[写者恢复][journal]、[抽取后的纯回放][journal-replay]

新 `CellOwnerJournalReadbackV1` 要求既有普通文件、独立提供的已确认 witness 和相同分区定义，持有共享文件锁后回放。它拒绝空 witness、不完整尾部、完整但尚未被 witness 确认的后缀；返回的 snapshot、decision receipt 和 pending inference 还会检查 witness 仍停留在该观察的 head。它不创建日志、不裁剪、不推进 anchor，也没有写 owner trait 的实现。[只读实现][readback]

新测试用会在 CAS 时直接失败的 witness 检查只读性，并覆盖多个读者、读者在场时 writer 拒绝、外部 anchor 变化、完整未确认后缀和残缺后缀。新增底层共享锁与既有独占锁共用普通文件检查和非阻塞锁申请；Drop 的解锁不能代替持久化确认。[测试定义][readback-tests]、[文件锁实现][lock]

**共享锁在观察器整个生命周期排斥写者。** 因此这是对已经稳定、完全确认的日志做停写观察的入口，不是 MVCC，也不是持续写入同时无阻塞读取的新能力。实际集成需先结束观察器、重新取得原写 owner，再以当前 generation / anchor 检查决定是否接纳；不能沿用观察时快照直接提交。固定树中这个新类型的具体构造只出现在读回测试，未发现生产服务的安装调用。[生命周期契约][readback]

## 6. Cell Split：确实修好了有限整数边界，仍需外部 owner

四处逻辑把 `parent.saturating_add(1)` 改成 `parent.checked_add(1) == Some(child)` 或对应拒绝条件，分别覆盖 blocked-packet 诊断、执行前绑定检查、证据记录与回放。新测试要求 `u64::MAX-1 → u64::MAX` 可表示的代际关系有效，而最大值不能被视为自己的下一代；失败时 lifecycle 不前进。这是明确的防御性正确性修复。[运行诊断][split-runtime]、[执行前检查][split-steps]、[证据记录和回放][split-evidence]、[边界测试][split-tests]

这没有安装 artifact / route / telemetry / evaluator / signing 等外部 owner，也没有取得 target-host 的真实运行证据。`ProductionTargetHostRuntime::blocked_packet` 仍逐一列出缺失绑定并设置 `production_evidence: false`；Agentd 对应模块仍明确说明启动时没有安装 production ports。已有强制拒绝语义应保留。[外部绑定状态][split-runtime]、[Agentd 声明][agentd]

## 7. 与本轮 HIA / owner 成果的具体合流路径

研究分支已经有实际 HIA 候选参数学习进入原 Python Cell owner 的限定证据：在原 1,024 步预算内执行 7,168 次训练原生调用，经独立学习规则迁移、模型接纳及显式状态重绑，由新进程消费，并验证回执重放不增做工作。该结果来自独立固定提交与证据，**不属于本次 main 增量**；host sigmoid / softmax、Python owner、原四 cue 输入及任务域仍是实际边界。[研究分支固定结果][native-result]

下一步应复用 main 新增部件，补上实际 owner 与端口，不另建一套平行控制权。具体接点如下。

| 接点 | 可复用的已存在能力 | 仍需实施与验证的桥接 |
| --- | --- | --- |
| 真正的输入编码端口 | main 投影、Stem 绑定；既有 `CellInputEncoderV1` 契约 | 实现接收实际 observation 的非测试 encoder；核实输入处理、真实模型制品、全量特征、截断报告、缓存及资源计量；把组合管线摘要绑定到具体 Cell 定义与 Worker manifest |
| 候选学习端口 | HIA raw score、参数更新、原预算下的候选制品；main `CellUpdatePortV1` | 在固定 frontier / dataset / trainable mask / budget 下调用实际 native learner，返回候选与可核对计量；独立评价、策略迁移和模型接纳继续分开，不能由 `propose` 自行授予执行权 |
| 表示与维度 | main 源维度≤1,024、Cell维度≤512；HIA raw-score ABI≤256，当前接受的监督 Head 固定五参数 | 明确选择和冻结新维度、参数布局、bias、输出和误差域；不得把五参数实验改名为 512 维 Head。改变 encoder / projection 属于表示变化，不能伪装成仅学习规则迁移 |
| 持久快速状态 | HIA 已验证 source / machine / version / cursor / eligibility 与接受 cohort 绑定；main journal 有独立 witness 和读回 | Python SQLite 辅助表不能直接冒充 Rust `SparseCheckpoint`。定义版本化编码、模型 / 表示绑定、原子提交和明确 reset / migration；只保留一个状态写者，确认恢复不重新调用 native producer |
| 参数代际与索引 | 原 owner 的旧写者隔离；main 索引注销 / 失效 | 接纳新模型时先完成真正 owner / route 的代际隔离，协调队列和在途请求，再维护索引与缓存；索引删除只负责查找面 |
| 物理 Worker | main 已有带 final-use 的后端契约；gated/shared 的算术和测试 | 提供实际被非测试构建采用的模型加载及 native backend，满足独立授权与 terminal 结果核对；不能把移除 `cfg(test)` 单独当作接线完成 |
| 可观察恢复 | main 只读已确认 journal | 为实际部署选择停写观察窗口或另行设计有证据的快照接口；确认读回与最终接纳之间的代际检查，且不依赖临时自造 witness |

这些桥接的首个端到端目标应保持小而具体：一个固定真实输入契约，生成一个有明确来源的共享特征；两个独立 Cell Head 消费该特征；一个有真实预算的 candidate-only native 更新被独立评价；旧代际在 owner 边界失效，新进程从原 journal 恢复并消费已接受版本。只有实际执行覆盖这条路径后，才能关闭“生产端口 / 状态接线”这一具体 blocker。它仍不能自动证明七类 Cell 的全局信用分配、优于平坦同预算系统，或开放式 RSI。

## 8. 审计判定与防御性建议

本轮静态审查没有确认这些新增实现中一个需要立即修改生产代码的新正确性缺陷。已明确的整数代际边界在 main 本次 delta 中得到修正；其余重点是**尚未接线或尚未取得运行证据的边界**，不是已复现故障。

建议后续集成把以下性质作为实际执行的验收条件：完整表示身份在 projection / cache / Stem / manifest 四处一致；宽度、域、预算在 native 构造前被原 owner 拒绝；native 参数候选与 bounded trace 的语义分离；模型 / 表示切换显式迁移或重置状态；读回句柄释放后重新检查权威状态；恢复后旧授权、旧代际与已完成 producer 不再产生额外工作。新增 Rust 测试应在相应真实适配器完成后运行并保留工具链、平台、固定源码与原始结果。本报告没有把这些未来验收条件标成已通过。

### 固定来源

[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6...7f467abbd6d64bf4c939010d2f0863499f3fd09c
[index]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/cell_worker.rs#L199-L278
[index-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/cell_worker_tests.rs#L562-L628
[core-lib]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/lib.rs#L1-L50
[native-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/native_control_tests.rs#L218-L255
[projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs#L1-L76
[projection-construction]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs#L77-L143
[projection-exec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs#L161-L242
[projection-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs#L245-L423
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/stem_feature_binding.rs#L1-L117
[stem-pipeline]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/stem_feature_binding.rs#L119-L146
[stem-bind]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/stem_feature_binding.rs#L148-L255
[stem-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-core/src/stem_feature_binding_tests.rs#L1-L200
[gated-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs#L1017-L1059
[shared-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/model_worker_shared_v2.rs#L1026-L1142
[shared-execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/model_worker_shared_v2.rs#L98-L107
[worker-modules]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/model_worker.rs#L961-L989
[microbatch-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/neuron_microbatch_tests.rs#L270-L410
[microbatch-backend]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs#L266-L402
[microbatch-bin]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-infer-worker-host/src/bin/hepta-neuron-microbatch-qualification.rs#L72-L143
[journal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_journal.rs#L38-L153
[journal-replay]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_journal.rs#L253-L341
[readback]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_journal_readback.rs#L23-L104
[readback-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_journal_readback_tests.rs#L1-L143
[journal-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_journal_tests.rs#L1-L30
[lock]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/journal_lock.rs#L1-L74
[neuron-lib]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/lib.rs#L78-L114
[split-runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-operator-acceptance/src/cell_split_production_runtime.rs#L77-L155
[split-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-operator-acceptance/src/cell_split_production_runtime_tests.rs#L124-L155
[split-steps]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-operator-acceptance/src/cell_split_production_steps.rs#L23-L102
[split-evidence]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-operator-acceptance/src/cell_split_target_host_evidence.rs#L340-L527
[ports]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_types.rs#L75-L98
[update]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_update.rs#L22-L147
[encoder-counting]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_preflight_tests.rs#L21-L45
[encoder-support]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_test_support.rs#L157-L179
[encoder-forbidden]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_tests.rs#L497-L511
[learner-test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_tests.rs#L424-L459
[agentd]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/cell_split_owner.rs#L1-L10
[native-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0dcdc9f6e24b51c979ac546c45f883e0343cfe51/qualification/cell-native-policy-integration/RESULTS.md
