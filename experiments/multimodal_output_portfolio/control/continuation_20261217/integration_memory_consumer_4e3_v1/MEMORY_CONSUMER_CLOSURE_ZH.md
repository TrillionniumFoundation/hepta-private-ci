# integration 4e3e：Memory population 与真实消费者闭合审计

## 1. 结论与固定范围

本次固定 `4e3e0a4c5e1f6cd481772679565df464804b27e5`，以前一已审 integration `3377c65d771bacc304499ae422c1574b91d3f985` 作增量参照。正常 compare 报告 ahead 2、behind 0、46 个变更路径；包装字段 `too_large` 实际为 null，未把它改写成 false。此前 research `230a08cd` / main `47601b7` / integration `3377c65` 的三源报告保持原固定身份，本报告不替换它，也不把 4e3 全仓称为已全文审计。

**在本次逐段核过的真实 Agentd MemoryCell、普通 CognitiveContext、durable memory owner 和新接口测试路径中，新 `MemoryCellPopulationV2` 与 `realize_memory_cell_evidence_v1` 尚未形成一条被这些生产入口调用的闭合链。** 这是精确到所列源和调用体的结论；不是用默认分支搜索、目录名或全仓“零命中”推导出的不存在证明。

新代码已经提供可调用的参数分片预测、独立费用观测和有界不可信 evidence realization；不能据此声称默认 Agentd 已采用 population backend、当前 context 已消费其 readout，或四模态质量约束已进入生产 NDU。也不能把既有 Agentd 的真实 native decoder、owner 准入和普通 retrieval/ranker 链抹掉。

ROOT 已全文读六个新增生产文件共 1163 行；本次不重复那份数值/缓存实现审阅，只重取身份并读必要接口、调用与费用片段。32 个固定源完整原字已取得并核 Git blob 身份；只有覆盖账标为 full 的文件、明确范围及新增测试行计入本次语义阅读。

## 2. 新增 284 行实际验证的是什么

`hepta-memory/src/production_cognitive_source_target_tests.rs`：
旧 453 行 blob `3b32b51dfe2a73383d3548412e61cb5a7e4e6acc` → 新 737 行 blob `1a91f7a96fc3fec9604b46dfab2c97d7c25a41fa`，精确 +284/-0；五段全部读取并正反纯文本重建。

- +2 atomic import、+1 FinalUseError import。
- +98 行 PausedTarget / CountingTarget，只包装既有 CognitiveSourceOutboxTarget。
- +12 行 source terminal-proof 行数断言。
- +171 行两叶：`revocation_before_async_effect_entry_keeps_target_entry_count_zero` 与 `active_async_effect_blocks_revocation_and_absence_cannot_terminalize_it`。

这些新增内容检验 durable outbox、终态和异步 final-use 生命周期；没有调用 population、associative model port 或 evidence realizer。这里只阅读修复后测试文本，没有执行测试或旧行为复现。

对应真实 destination `production_cognitive_source_target.rs` blob `aff6e123d403d9a7cb153e5d1e0a467f6da68580` 的 dispatch 380–560 行，实际对 source_ledger 做一致性/前驱检查，调用 `append_source_tx`，同事务记录 terminal proof；563–594 行适配终态观测。它生产的是 durable source 记录，不是参数分片预测或 MemoryReadout。

## 3. 新能力的三个层级

| 层级 | 固定源码与实际调用 | 能确认的范围 |
|---|---|---|
| 函数/类型导出 | neuron lib `1c347120150845489f26c9afa25df3b3b11d658b` 导出 MemoryCellPopulationV2、MemoryPopulationCostV2 与 AssociativeMemoryModelPortV1；context lib `c0ed1bfc59a4705bdfad2012b6b06f3ff74d11d6` 导出 realizer | 这些 API 可供其他代码调用，导出本身不启动模型、不注册 owner、不附加 context |
| population 数值测试 caller | `memory_population_tests.rs` `729ccd5e86f15be3284dcd8f1bb8803c2852e7cb`，141 行全文 | 由已保存 fixture 建 population，predict/cost、睡眠/预算淘汰及单 payload 兼容；三个测试没有 realizer 调用，未运行 |
| evidence 测试 caller | `memory_cell_tests.rs` `6699ed2235099a818ec67a586f91a55f3f3e87e6`，117 行全文 | 手工构造 MemoryRequestV1/MemoryReadoutV1，检验 UntrustedEvidence、768-byte 限、身份与归一化；没有建立 population 或 durable owner，也未调用实际 compiler delivery |
| 既有生产消费者 | 第 4–5 节的 Agentd 请求、owner、decoder、retrieval 链 | 源码中存在真实调用；本次未运行，不把它们改称新 population 的消费者 |

两个新测试文件各自闭合自己的接口，**没有一个本次已读 fixture 把 population.predict 的实际返回值，经真实 memory owner 形成 Readout，再传 realizer，最后经当前 context-owner 交付**。这不是要求本轮补写测试；只是准确划定已有证据。

新 `MemoryCellPopulationV2::predict(&self,key:&str)` 返回 `AssociativeMemoryPredictionV1`；新 realizer 接收的是 `&MemoryRequestV1` 和 `&MemoryReadoutV1`。两端的类型不同，不能将 source/hash、query、owner、generation、snapshot、operation 和完成状态靠名称相似自动补齐。

## 4. 既有 Agentd Native Memory 生产链

固定 4e3 的实际调用顺序如下（箭头表示已读到的源码调用，不表示本次执行）：

`FullControlProfile::response` → `AgentdState::response_with_execution` → `MemoryCellReadStart` 分支 → `native_memory_control` → 已注册 owner.start → durable writer.admit_memory_cell → `AgentdNativeMemoryCell::execute` → **具体构造 NativeMemoryModelPort** → `NeuronModelPort::execute` → `native_memory_process::execute` → 校验 execution → writer.finish_memory_cell → MemoryCellReadSnapshot。

关键固定 pins：

| 路径（均在 codex-rs/） | Blob | 本次实际阅读范围 |
|---|---|---|
| hepta-agentd/src/control.rs | `95425aae899471fed2730912295b44f0314b3ffc` | 1–120，真实 FullControlProfile 委派 |
| hepta-agentd/src/state_control.rs | `6c68509e428f27ad0505cb20f5b271c8046a97f0` | 66–132；388–465 |
| hepta-agentd/src/native_memory_control.rs | `fe7b7ebabe87d46f0ba9b1a680117994f59c6f47` | 全 52 行 |
| hepta-agentd/src/native_memory.rs | `cd30ee1343676e7502ea392682ea7dce5c1d876e` | 278–415 |
| hepta-agentd/src/native_memory_model.rs | `ee03dbc10a25c564bad76278b1bdb5cb26d88626` | 147–258 |
| hepta-memory/src/memory_cell_source.rs | `9883bc737774678b8d8e4da69ae6de47410a390a` | 全 250 行 |
| hepta-memory/src/memory_cell_invocation.rs | `68887fbc1e9ad0d643fbaf3c45edae5ddd0c5334` | 全 249 行 |

真实 owner 检查当前 durable source/revision、typed key、scope、provenance、generation/lease 与请求截止；准入、重验和 finish 路径保留。执行结果包含 text、drive_q24、prediction_q24 和实际 runtime receipt；Agentd 没有在这个具体构造点换成新 AssociativeMemoryModelPort 或 population，也没有将 execution 自动转成新 MemoryReadout/context evidence。

启用条件同样不是默认推断：config blob `9bab5dfc1bda0741a9eeddd200176bdf7de7c6e5` 的 295–296 行两个 native 选项初值均 None；`with_native_memory_cell` 在 qualification-cognitive-write feature 下要求同一 recovered writer；`with_native_memory_registration` 是显式安装入口。runtime blob `16eab96ece23398f78460df24ecdb41f8f52d663` 的 97–108、190–197、393–418 行只安装已提供的 cell/registration，registration 需要 Objective 与 recovered writer。registration blob `0751cb376dc0136b0b9a32dadb58d6bfb5fd135e` 的 92–211 行继续以当前 owner/clock/read 绑定开立既有 native shadow owner，没有 new population 参数入口。

这说明“已有实际 decoder 链”与“新 population 尚未在所读入口被选中”可以同时成立；不能因为两者都实现/使用 NeuronModelPort 就声称二者已互换。

## 5. 普通 CognitiveContext 真实生产链

state_control 388–465 行按当前 lifecycle/owner 取 store，调用 `cognitive_context::read_with_retrieval_context_and_learning_and_execution`；await 后重读 generation/ready 状态并返回 snapshot。

`cognitive_context_core.rs` blob `515697fed304994a0bc0a1370210e577f53c2061` 的完整主 read 函数 109–484 行：

1. 建 owner access/cut，调用 `observe_memory_retrieval`，对候选做 read_ids/current identity 检查。
2. 有 current retrieval context 时调用既有 owner observation；否则按 reciprocal-rank 排序。可选 ranker 只重排已准入集合。
3. 重验候选后才把 durable memory.content 写入 CognitiveContextItem，实施完整 JSON 预算。
4. 调用既有 `plan_observed_context`，再重验 ranker/retrieval/owner cut；可选记录 learning delivery。
5. 外层 `cognitive_context.rs` blob `88c7d93c300ada5e3c94134e18d00a57e3f989e8` 的 158–262 行据该 snapshot 生成 authenticated plan、重验原 cut 并登记 publication lease。

这个主函数与 wrapper 都没有新 population/realizer 调用。当前返回的是 CognitiveContextSnapshot，而新 realizer 返回包含 ContextRealizedItemV2 的 MemoryCellEvidenceV1；不能直接把新 item 当当前已认证 snapshot、owner cut 或 publication lease。固定 compare 的 46 个列表路径中没有上述生产 caller，故本增量也未显示把它们替换。

本次没有全面遍历每个 downstream caller；未声称所有其他 binary、外部消费者或后继分支都不存在集成。

## 6. 成本、时间与数值边界

- 新 context realizer blob `cf7afba5702388e1dfce69fa23c1b49c78cc286a` 的 128–141 行先绑定 request，再 clone readout 并把 elapsed_seconds 置 0 进入稳定 host_binding。这是语义身份归一化，**不是实测耗时为零或可以免计费用**。
- 原 `population.cost()` 是独立费用读口：cache blob `a6c07ee9c8b03f9189740510c49cab1ec8b496ce` 的 78–118 行保留 read/wake 计数与累计 wall_ns，predict 实际计时累计。需要费用的 owner 必须保留这个原观测及其覆盖区间；不能从 normalized evidence 恢复 elapsed 或把累计数误当单次增量。
- cost blob `b552fbdebf54950f165dafa244f2c29ee79c8a1f` 的 19–40 行 resident 预算为 F32 参数字节加 encoded catalog/support/lineage。serialized/raw/metadata 项有重叠，不能盲目相加；这些不是进程 RSS、完整 allocator 或全系统成本。
- port blob `0a3754fff541c48fc30d82d2d835675f371e11e8` 明确 generic NeuronModelPort 接收调用者量化后的 Q24 feature，再除 2^24 送 f64 logits，并把输出 clamp/round 回 Q24。它不承诺与 direct typed f64 feature 路径逐字等价。
- population/readout 的 source、参数与路由身份不构成四模态质量 law、完整 chance 分支、32 floor 或 critic 误差证明。此次消费者审计没有发现一个可据单次 memory prediction 自动填满这些字段的现有路径；也没有创建这样的适配器。

## 7. 实际 CI 证据边界

正常 GET 固定 head=4e3 的 all-events 列表返回 10 个 runs，本次快照全部 queued、conclusion=null；其中 neuron-model-trials 为 50564854199，public-initial-v2 为 50564854264，architecture-convergence 为 50564854242。单独 push 查询为空只说明该查询，不作为全局无 CI 证据。

本次未取该固定源的完成 JUnit/receipt/artifact，故测试总数、通过数、实际 producer 行为均 unknown。提交信息的“642 tests”不作为本报告实测结果。旧 3377 CI、研究分支的已完成 NDU/Agentd gate 也不移植成 4e3 的测试结果。

## 8. 交付与停止边界

交付包含报告、32 源身份/精确阅读范围、284 行新增测试原文、其正反可重建 diff、正常 Git compare/runs 原响应以及 180 项纯文字/JSON/hash 核。源不改、无新 bridge、无新测试、无 H/编译/模型/CI/ref。

本次 reader 有两项已纠正元数据错误并保留：neuron Cargo.toml 初记阅读上界 31 而实际 29 行；compare 的 too_large 初按 false 期待而原值为 null。两者是 reader 范围/包装理解错误，不是产品阻断。最终 180 核无失败，但该数字不是工程测试数。

后继若要真正闭合，先由现有 memory owner 明确选择 population backend，保存实际 predict 与独立 cost 的同次观测，再形成带真实 query/current source/generation/snapshot 的 Readout，交现有 context owner 经其 admission/delivery 接口消费。当前类型仍需这项 owner 选择与事实映射；本次只定位断点，不写未被消费的 shadow、不重排 canonical utility/neural 顺序，也不扩张默认权限。
