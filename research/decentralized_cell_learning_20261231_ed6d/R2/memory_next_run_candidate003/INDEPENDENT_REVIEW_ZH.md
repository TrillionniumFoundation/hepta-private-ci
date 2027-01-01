# Candidate003：下一 RunStart Memory Cell 消费路径独立静审

结论：**需要小范围修订后再冻结执行源**。有一项确定的数值 fixture 错配、一项端口失效后重复进入会转回 Sparse 的窄行为，以及 canonical legal candidate-set 未绑定到本次选择的缺口。当前 canonical driver 在首次失败后退出，因此后者不是已验证的生产绕过；但它与“失效后不 fallback”的端口合同不一致，宜直接闭合。原 candidate003 保留，不能把未来修订的结果写回本版。

## 身份与审阅范围

- 基线：`2448f2b538120938a0441955357dc4666dc6ae40`。
- 完整原 bundle：Git blob `53b3c730c6b2770ec00bca68dd74a810193504a9`，339690 B，SHA256 `8273b38a10dbdb8e80d975ab2f3371eb7e78387d3e03cb975547b1e7ae0d43b6`。
- 独立复算 15 份源码的 UTF-8 字节数与 SHA256，全部等于原 MANIFEST。逐项读了全部新增源码、全部 15 路径 diff、六个新测试及其 fixture、State/runner/NeuralSignal 的受影响调用链。没有把这称为整个旧基线全代码重审。
- 仅标准软件功能、状态机与资源/时钟合同静审；0 编译、0 测试、0 模型求值、0 原生任务、0 源码修改、0 ref 修改。Git 搜索只作路径定位，依赖正文均重新读取固定 2448 ref。

## F1：输出 bias 的数组位置与两个断言不符

`memory_cell_run_test_support.rs:269–270` 的模型形状是 input=2、hidden=1、output_bits=2，参数依次为 `[4096,0,0,4096,bias,0,0]`，version2 令 bias=1024。原 `memory_model.rs::predict_q12` 明确采用 C 行序和最后一行 bias：前 3 个参数为输入层，后 4 个参数的次序是 hidden→bit0、hidden→bit1、bias→bit0、bias→bit1。

对 fixture 的 [Q24,Q24/2] 输入，隐藏值为 Q12=4096。由静态索引直接得到 version2 logits `[4096×4096, 4096×1024] = [Q24,Q24/4]`；第一维没有增加。而 `memory_cell_run_tests.rs:36` 与 `:162` 断言第一维等于 Q24+Q24/4。因此这两处成功预期无法由当前冻结权重支持。

最小选择：若意图增加第一输出的 bias，将数组改成 `[4096,0,0,4096,0,bias,0]`；若意图改变第二输出，则修改相应断言验证第二维变化。两者都需要新冻结版本和新模型/manifest身份，不能改旧 blob 或沿用旧数值结论。本审阅没有执行这些矩阵计算代码，以上是按原索引的代数核对。

## F2：端口清空选择后，重复调用可走 Sparse

`intelligence_product.rs:419` 在调用 `cells.collect` 前执行 `self.memory_cells.take()`。CURRENT 缺失、撤销或其他 collect 失败时，Memory run 自身正确设置 unavailable，且原 RevalidatingCandidate 关闭缓存；但外层 ports 的 memory_cells 已成为 None，其 neural_config/tick/previous 仍是 Some。对同一 ports 再调用 collect_neural_signal，会跳过 Memory 分支并进入原 Sparse 计算。

现有 `canonical_continuation.rs`（固定 blob `91a5172d41ccb264aaaadb3875d64cc8a82ede9f`）每一阶段只调用一次，错误通过 `?` 立即退出；本次 worker 随后丢弃 ports，所以没有证据表明当前标准路径自动重复并接受了该 fallback。缺口是端口自身的失效语义，不能描述为现实中已发生的越权。

建议将选中分支保留为 as_ref/Arc 引用，或者保存明确的 Selected/SelectedUnavailable 状态，而不是用 None 同时表示“默认未启用”和“刚失败已取走”。增加同一 ports 上连续两次调用的控制：第一次 CURRENT 失效，恢复旧 view 后第二次仍拒绝，Memory encoder 与 Sparse 分支均不执行。现有六方法只重复 `run.collect`，不能覆盖这个端口入口。

## F3：Cell 表已冻结，canonical legal candidate-set 尚未绑定

本地 Cell 的 definition.candidates 与 input.candidates 长度、顺序和 IDs 相等；allowed masks 进入原 semantic request digest，完整有序表进入 support/frontier。这一部分闭合。

但新的 binding 只保存 canonical_snapshot_digest，没有 canonical legal candidate_set_digest；require_invocation 也不重新计算 legal set，collect 忽略 CanonicalPortInputV1.candidate_set_digest。固定 2448 canonical.rs（blob c2c55e42fd4045bba7727f4546349aaf8ddc4238）的 snapshot 确实只含 objective、authority/body generation、configuration、revocation 和 owners，不含 legal_candidates。

因此，同一 record/run/snapshot/Cell 表下，改变合法 grammar_digest、candidate support_digest 或 support_floor_ppm，同时保持 candidate IDs 不变，会得到另一 canonical legal digest，却不触发本候选 require_invocation 或 runner 的 IDs 对照。Objective/NDU owner 实际计算参数不读取这些 canonical legal-support 字段，不能把相同 NDU predecessor 作为缺失绑定的替代证明。独立把 stage.candidate_set_digest 换成另一非零值，当前 collect 的条件也完全不读取它。

这不是 wire 调用者取得新权限的证明；provider 是可信 host。它是“这次完整 canonical 调用已被独立 selection 冻结”的合同缺口。建议复用原 build_legal_candidates，将独立 digest 纳入 support/frontier，require_invocation 对实际 request 重算并核对，collect 对实际 stage 比对。不重释原 RunStart 三个 model 相关字段。控制应覆盖只换 grammar/support、IDs 不变，以及直接换 stage digest；不能只测试 Cell 内部 masks。

## 已核对一致的关键接线

1. **原 RunStart 含义保留。** binding 的 support 编码涵盖固定版本全部 authentication、admission、snapshot、runtime/source 正文和摘要；authority 固定 deny-all、disposition 固定 Compiled。model_tuple/prompt_registry/artifact_set 原字段没有被重释为 Cell 表。`source_frontier` 仅规范化输入自身的 frontier 来打破循环，再绑定完整定义、scope、operation、正文、时间、candidate masks、clock 与 writer epoch。原 Cell semantic request 函数确实包含这些输入字段。
2. **使用真实 opaque selection。** load 接口消费原 VerifiedArtifactSelectionV1，逐项核 Model kind/generation/content/objective/support/definition compatibility；内层 Memory port 再核真实 HMCELL3 与 native manifest。新构造器不签 token，数值读取位于原 CURRENT cache closure 内，CURRENT 失败按原 API 永久关闭该 cache。它不新增生产 activation。
3. **实际权威入口保留。** State 原 `require_current_run_start` 在 provider 前、资源取回后、准备结果交接后继续执行，核 AuthBus 当前 trust、generation/fence 与 expiry。原 canonical freshness oracle 在 neural 阶段前后核 neuron owner。公开 prepare_for_composition 仍不传 Memory resource。当前点检查不应被描述成整个计算区间的全局撤销线性化。
4. **原 Cell owner 与部分提交。** run-state unavailable 在取得 journal 前置真，只在全表成功、再次 CURRENT 和 deadline 检查后清除。原 infer_cell_with_clock 先保留完整 pending 请求，实际控制返回后记录 queue cost；本版没有用 NoUpdate/零值清除失败。前一个 Cell 的 commit 保留，后一个 pending 会在下一次 collect 前被拒绝；明确恢复前不重新 encode/dispatch。
5. **稳定 retry 输出。** 成功项按原 lookup/witnessed_checkpoint 取回 receipt，核 revision=1；当前共享 witness head 没有被冒充该旧操作的历史 frame anchor，也没有混进稳定输出摘要。后续 Cell 推进共享 head 不应改变前一个 Cell 的 receipt 摘要。
6. **锁序和调用上下文。** 本片固定 run-state→Cell journal，无 await、无 Learning LedgerWriter。CURRENT 回调与公开 cell_owner 的调用者仍需遵守不反向重入的可信 host 合同；静审不把该约定说成类型系统已证明所有外部实现不会死锁。未见新代码明显的借用/移动冲突，但编译器资格仍完全为空。

## Deadline 与实际 consumer 的精确范围

新派发路径既保留 frozen Cell input 的 monotonic/deadline，也在控制调用前核 host clock epoch、RunStart 绝对 deadline、AuthBus expiry 与本次 stage budget；模型返回后又核 CURRENT 和这些边界，原 decide/commit 继续决定迟到语义。stage 计时从 run-state mutex 之前开始，包含等待；没有在每个 Cell 重置计时。当前 gate 都是检查时的事实，不能称为全区间撤销锁。

已有 receipt 分支返回原操作的幂等结果，不重新执行 Cell，也不重新把旧 cost 算成一次新的模型运行。它仍核 RunStart/CURRENT，但没有重跑新派发时的 Cell input deadline 检查。这应解释为原操作回读，而不是迟到后又获得新推理或新收益证据。commit 后的检查失败仍可能留下已持久化前缀；代码保留该事实并关闭 run，不回滚为零工作。

真实新 consumer 是 HMCELL3 数值计算→原 Cell owner commit→receipt 摘要进入 neuron.runtime 的 CanonicalPortReceipt 和最终 envelope。当前返回的是摘要；没有把 Cell representation/logits 接到现有 intuition scoring 参数，decide_intuition 输入路径没有改。冻结 observation 还被要求恰等于原 objective_function_v1_bytes，所以这里不构成通用用户/MCP 轨迹接入。它比 digest-only 假模型更具体，但仍不能据此声称决策收益、自动采用、新模型服务或完整 live AuthBus/Fleet 的执行资格。

## 恢复和唯一性：仍须保持的边界

六个新方法的 Case::open 始终使用 Fresh；没有一个走 Recover，也没有重开原 Cell 文件与原 witness 的控制。因此本版只有恢复接线的源码依据，不能声称该新 wrapper 的重启、空 header、已提交前缀或 pending 状态已测试通过。建议后续有限资格明确加入同文件 Recover 的精确 receipt 回读、改 input/frontier 拒绝和 pending 不重派；这不需要另造全局数据库或新 owner。

固定 `witness.rs`（blob `e9e4e7301a7a244c54afc681befd8796b23e496b`）在 FileAnchorWitnessStore::open 时按 host 传入的 scope/generation 检查文件 header。已打开对象没有公开的 namespace/generation 检查器；其当前结构甚至不单独保存这两个字段，仅保留底层锁文件与当前 anchor。新 wrapper 收到已打开的 witness，只能继续使用原 AnchorWitnessStore 接口。

固定 `cell_journal.rs`（blob `136e316ed1a5053c1e624da5b0427284a7da7d4f`）仍把完整 partition definition/frontier 写进 expected header，Fresh 时拒绝已有 witness head；恢复会验证独立 anchor 与原 log，再修复不完整尾部。因此完整输入/表的 journal 绑定有效，但它不能证明 host 的全局 run→journal/witness 文件映射唯一，也不能核对 host 选择了哪个 witness namespace。DESIGN 已将这项列为可信 host 配装条件，该限定应保留。不要把这种 host 责任写成新 wrapper 已执行的验证。

## 固定辅助来源

| 路径 | 固定 2448 blob | 用途 |
|---|---|---|
| hepta-neuron/src/cell_binding.rs | df9d507befe16f66ead690a7e3cc509e51f1aad7 | 完整 semantic request/definition 字段 |
| hepta-learning-ledger/src/run_start.rs | 850b31715a08f8221c5aab91686a5e44e5e17cd8 | RunStart 结构的全部字段 |
| hepta-intelligence/src/canonical_continuation.rs | 91a5172d41ccb264aaaadb3875d64cc8a82ede9f | 首次 port 失败立即退出，阶段不自动重跑 |
| hepta-neuron/src/cell_inference.rs | b81663a30ba6c5d684a43b7d83589a744bb32402 | pending、实际 queue-cost 与恢复边界 |
| hepta-neuron/src/cell_test_support.rs | c80938fd9c5d3cef972cb1d44ed56b8da99b3926 | 原 fixture 的输入/资源/候选约束 |
| hepta-neuron/src/witness.rs | e9e4e7301a7a244c54afc681befd8796b23e496b | witness header 与公开接口范围 |
| hepta-neuron/src/cell_journal.rs | 136e316ed1a5053c1e624da5b0427284a7da7d4f | 原完整 header/恢复/anchor 契约 |

原 selection/pinned 源的固定接口也已复核：`load_selected_candidate` 消费 opaque token，`with_current_result` 对 CURRENT 获取失败永久关闭 cache；不能仅凭 selection digest 构造同等权限。其选择和 CURRENT 语义按原 API 保留，没有扩展签名、时效或全局撤销的承诺。

本审阅没有修改、执行或重新发布任何候选。原 UNKNOWN preparation/C31 job 未被触碰。修订后应先冻结完整新字节与原负控，再由 root 决定有限原生资格；本报告不提供通过数。
