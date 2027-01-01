# Memory next-RunStart candidate004：独立增量静态审阅

## 结论与固定身份

**003 独审提出的偏置槽位、端口重入、完整 legal-set 绑定三个具体问题，均已在 004 源码中修正。** 本次未发现新增的阻断性源码逻辑缺陷。候选仍为 **HOLD_SOURCE_ONLY**：没有编译、测试、原生数值或生产采用资格。

固定 baseline：2448f2b538120938a0441955357dc4666dc6ae40。
004 bundle：d7f2d8d4c350299ae7d3a8ecbc908ee300eaee25，391,920 B，SHA256 ac73b6d47b439428ef68089f2299c198fc71b633bcde25fb8454254c17f3a2d6。

本轮独立核对全部 22 件的 UTF-8 字节数/SHA256，均匹配包内记录；全文读取 25,187 B 的 003→004 delta、DESIGN、SPLIT_PLAN、MANIFEST，重新全文读取 binding/run/control、8 个方法及支持文件，并核对原调用上下文和两份 BUILD。15 个沿用源码中 8 件与已审 003 逐字相同、7 件变化，另加两件 BUILD，共 17 源件。没有把文件枚举或哈希核对称为全仓代码审阅，也没有声称本次运行过 git apply 或原生构建。

原 003 独审 f88ea440a4c26379df4499d7c693bd41dc43f5b8、原 bundle 53b3c730c6b2770ec00bca68dd74a810193504a9 保留。003 从未执行，旧 fixture 错配仍是静态发现，不能改记为实际测试失败。

本轮 0 科学/模型执行、0 编译、0 测试、0 formatter/parser、0 native、0 owner 写入、0 ref 更新；原 UNKNOWN preparation 未重启。

## 1. F1：HMCELL3 第六参数的偏置修正

memory_cell_run_test_support.rs 将七参数从

[4096, 0, 0, 4096, bias, 0, 0]

改为

[4096, 0, 0, 4096, 0, bias, 0]。

原 HMCELL3 2-input/1-hidden/2-output 布局中，前三项是输入层权重及偏置，后四项依次为两个输出权重、两个输出偏置。bias=1024 现在位于 bit0 bias，即完整向量第六项，不再是 hidden→bit1 权重。

按原 Q12 布局，对此固定正输入，bit0 应从 Q24 变为 Q24+Q24/4；原两个 bit0 断言保持，与新地址一致。没有修改阈值、候选顺序或模型实现来迁就断言。旧向量仍在 003。

涉及该数值的新 run/retry 方法和 canonical runner 方法均未执行；这里只确认预期与源布局一致，不能称已取得实际 Q24 数值结果。

## 2. F2：失败后端口保留同一 Memory Arc

intelligence_product.rs 的 collect_neural_signal 把 memory_cells.take() 改为 memory_cells.as_ref()。Arc 保留在端口中，CURRENT/collect 失败后的同端口第二次调用仍进入同一 Memory run，不能因为 Option 被消耗而落到尚未使用的 Sparse slots。

原 run 状态机没有被放宽：通过静态输入检查后取得 run-state 锁，先将 unavailable 置 true，再进入原 journal；只有全部 Cell 处理、读回、CURRENT 和存活检查成功才清回 false。中途失败保留闭合状态，恢复旧 CURRENT 本身不能复活 run。这里说的是 CURRENT/collect 失败；不把外层 budget/receipt 处理的每类错误一概改述为新的永久关闭合同。

新增 selected_memory_port_failure_stays_closed_without_sparse_fallback 确实直接调用原 AgentdOwnerPortsV1 的 collect_neural_signal 两次。第一次 CURRENT 缺失，第二次恢复原 CURRENT；要求两次失败、encoder 计数为 0，并且三个 Sparse slots 仍是 Some。最后一项能区分旧 fallback 自己失败的情形，避免仅以“二次仍 Err”误判已禁用 fallback。

该分支通过共享 &Arc 调用 &self collect，随后预算和 receipt 均为关联函数；静态未见新增可变借用冲突。实际 rustc 仍未运行。

## 3. F3：完整 canonical legal-set 来源与调用绑定

canonical_candidates_digest 新增进入：

- binding 构造参数及非零拒绝；
- 完整原 RunStart 的 support 摘要；
- source_frontier 的完整输入/表来源；
- require_invocation 对实际 request.legal_candidates 的重算；
- collect 对原 CanonicalPortInputV1.candidate_set_digest 的相等检查。

support 与 source-frontier 域显式升级为未发布候选自己的 v2。原 RunStart model_tuple、prompt_registry、artifact_set 没有重释。SelectedControl 仍要求 manifest.support_digest 精确匹配完整 binding，旧 v1 token/manifest 不能直接重标为新来源。

固定 2448 canonical.rs（c2c55e42fd4045bba7727f4546349aaf8ddc4238）的原 build_legal_candidates 校验 generator、state/grammar、候选数量和重复、support floor、每项 support，并按 ID 排序；摘要包括 set ID、state、generator、grammar、support floor 与全部 ID/support。004 复用它，没有引入只绑定 IDs 的平行摘要。

新增 legal-support 方法保持 IDs 不变，分别只改 grammar 或某项 support，要求原 builder 产出不同 digest，再要求 invocation 与 run.collect 拒绝，encoder 计数为 0。两个变体是一个方法，不是两项独立方法。

覆盖须精确：这个方法直接调用 run.collect 并使用真实 CanonicalPortInputV1 类型，没有新增一次完整 State→runner→port 执行。实际端口将 input 原样转交的接线已静态核对。输入不匹配的早拒绝位于状态变更前，不会把不匹配值写成原 binding。

## 4. 调用签名与固定类型核对

在候选 17 源件中查找新的 binding 构造、source_frontier、require_invocation 和 prepare_for_run_start 调用。三个显式 binding 构造、两个显式 source_frontier 调用均已传入 canonical digest；内部 Self 调用也更新。State 在 provider 返回资源后先 require_invocation，再重新核原 RunStart 当前性，随后交原 runner。没有遗漏候选内已知调用点。

新 UUID 常量同时用于 Cell scope 和 descriptor。另从固定 2448 实读：

| 类型/API 来源 | Git blob | 核对内容 |
|---|---|---|
| hepta-agentd/src/config.rs | ad160594c32d80025bbeb9fa122b098d2c043aa3 | AgentdIdentity 全部公开字段及 spawn_generation:u64 |
| hepta-fleet/src/model.rs | 0f27a264473039867d32c83f387b6cd0cd2d0d74 | ResourceBudget::local_default 公共入口确实存在 |
| hepta-paths/src/fleet.rs | 30d3a88e199578ace3e2fb0387e86d0c467e3806 | layout/agent 返回拥有型 HeptaAgentLayout，home_root/run_root 为 &Path |
| hepta-intelligence/src/canonical.rs | c2c55e42fd4045bba7727f4546349aaf8ddc4238 | builder、错误类型和完整 legal-set 摘要 |

CanonicalOwnerPortsV1 已在原 product 模块作用域，测试通过父模块导入该 trait；新增端口方法调用未发现明显的 trait 作用域缺失。完整 native 类型检查仍是后续门，不能以此静态核对代替。

新 typed identity 只是合成边界 fixture。其 RunStart 构造不是完整线上 State/AuthBus/Fleet 入站过程；旧 synthetic AuthBus claims 的 subject 与 typed identity 不能被这项控制追认为真实 agent 授权链。设计已将该范围明确排除。

## 5. 八个拟方法的实际覆盖范围

004 相对 baseline 共八个 authored 方法，其中较 003 新增最后两个：

| 方法主题 | 源内意图 | 仍未提供 |
|---|---|---|
| 新旧 run、原 tuple、精确 per-cell retry | 不同完整模型表只进新 run；旧 receipt 不变 | 热迁移或生产采用 |
| 旧 token 与变更 operation/body | 独立 selection 不能重标另一来源 | 任意外部签发系统的实际资格 |
| CURRENT 缺失/撤销 | 编码前拒绝，恢复旧 CURRENT 不复活 | selector 在每次使用时的 expiry 重验 |
| 部分失败 | 第一 commit、第二真实 pending/cost 前缀保留，不重发 | 崩溃后完整模型输出持久读回 |
| clock/predecessor | 输入来源/时钟错误在编码前拒绝 | 全局时钟与物理 deadline 资格 |
| canonical runner | 原七 owner 路径与 stale owner 拒绝；输出进入 NeuralSignal | 完整 live daemon/AuthBus/Fleet |
| 新端口重入 | 两次真实端口调用均保留选中 Memory 分支 | 测试已实际通过 |
| 新 legal support | 同 IDs 下 grammar/support 变更被 invocation/stage 拒绝 | Recover 或真实 MCP 输入 |

每个方法仍为 0 执行。Case.open 始终使用 Fresh；虽然公开 API 有 Recover，这八个方法没有一个实际测试 Recover。两个变体或两次调用不能另计为新方法。

## 6. 失效、部分前缀与锁序保留

004 除增加 canonical digest 的前置检查外，没有更改 SelectedControl 或原 Cell owner 行为。仍由原 verifier 构造并消费 opaque selection，核 kind/generation/weights/objective/support/compatibility，利用原 RevalidatingCandidate/CURRENT 读取数值。

锁序继续是 run-state→Cell journal，没有新增 Learning LedgerWriter 或跨 await 持锁。公开返回 journal Arc 仍要求其他 host 使用方遵守不得反向持锁回调的原约束；不能据本模块证明所有 host callback 都无死锁。

失败后的 committed/pending 原前缀不删除、不包装为 NoUpdate，也不自动 rerun/recover。精确 receipt 重读的稳定摘要不混入后来变化的共享 witness head。原输入请求、generation、表序、时钟与当前授权检查均保留。

product 模块说明现在正确承认：blocking worker 可在外层取消/超时后留下真实 advisory Cell journal 前缀，取消不是回滚；它仍无权发布 dispatch proposal 或 learning fact。这是准确描述既有实际副作用，不是授予新权力。

## 7. Bazel 与发布门

两处 Agentd library/test compile_data 现在都包含跨包 cell_test_support.rs；neuron 只对 hepta-agentd package 显式 export 该文件，未做全局文件可见性扩展。原 include 路径和导入范围已读取，未发现明显的新路径或符号冲突。实际 Bazel 沙箱/编译尚未验证。

依赖从 dev 提升为 normal 的改动仍需原项目 bazel-lock-update 和实际 MODULE.bazel.lock 结果。不能因已有 Cargo.lock 条目就推断生成锁必定无差异。Cargo locked、完整项目默认测试、scoped fix、fmt、argument-comment lint、git apply check 均未运行；本审阅不将任何一个标为通过。

SPLIT_PLAN 是函数级来源和依赖拆分建议，不是已生成的五个可合入提交。拆分后必须重新核实际字节、完整依赖与 changed-line 门，不能把当前大 patch 的静态可读性等同于满足合入大小规则。

## 8. 仍未关闭的产品/权限边界

- Recover 无新增方法或实测。
- run→journal/witness 的全局唯一 host 映射未强制；已经 opened witness 的 namespace 仍是可信 host 配装条件。
- selection 使用时的 selector expiry 重验、原 pending 模型输出的持久读回仍未闭合。
- Cell observation 仍逐字为原 objective_function_v1_bytes；没有实际 MCP trajectory 输入。
- 新 logits 进入 Cell receipt、NeuralSignal/trace 摘要；原 intuition_request 和 decide_calibrated_v2 未消费这些 logits。绑定全局 legal set 不等于已建立 logits→真实候选评分映射。
- 没有线上 daemon、Fleet/AuthBus 完整授权、独立 operator、真实用户收益、训练或 useful-work 付款资格。

因此“003 三问题源内已修”不能被写成“完整 Memory 采用闭环已完成”。

## 9. 保存与状态

审阅期间 exec runtime 被平台替换并明确报告 store 丢失。上述源码和包身份核对已经完成，全部来源是先前已回读的不可变 Git blobs；没有未知科学 run 或 Git ref 写入。最终评审由本轮保留的完整上下文重新保存为 Git blob，并须逐字回读；不声称离线本地目录已写入。

最终状态：三个既定问题源内修复；未发现额外静态 blocker；候选继续 HOLD_SOURCE_ONLY，等待按原项目合同准备真实可验证切片及原生门。
