# 8c1456 差量：27 项独立源码审阅

## 结论与边界

本片已完整读完分配的 27 份 old→new 差分（69,283 B），并全文读取 12 个 new 源/合同（132,352 B）。另有 5 个新增文件的全部正文位于已读差分中；去重后，16 个文件的整个 new 正文已读，11 个只主张完整差分审阅。27 个 new 原文件共 463,584 B，其实际大小/SHA 均与原 export 清单一致。覆盖细目见 READING_COVERAGE_V1.json，不能把完整差分扩大成每个未变文件正文均已审。

在这 27 项范围内，没有发现新的确定产品算法或调用接线阻断。新增内容主要是持锁原件读取、历史 publication 回执、检索数值等价/稳定排序与错误传播测试、HIA 合同及资格输入身份更新。它们支持可恢复、可核对的检索消费；这批差分本身没有增加参数训练、版本信用或七谱系联合执行闭环。

本片没有 Cargo、Python 候选导入、模型、native、资格执行、源码修改或 Git refs 操作。没有读取 assignment 中 15 条撤回路径的内容，也没有据历史资格数值为当前源背书。

## 精确版本与一个元数据错误

- new：`8c1456bad6b6169c68591fece26f2da111d82b06`，tree `0eee3be764888bb671106e596637bb9e5044f2e7`。
- 正确 old：`2855028ae10a302f6a0a193601bb501bdbdbd4ef`，tree `fc388ca4395b8d14f375023fb3a8a6b2af58374f`。
- 权威来源：原 `inventory-once-v2/INVENTORY_RESULT.json`，3,913 B，SHA `4a2562d0c4e1dbbc5ad7fa40517f2f6e1e3f0a0c6edb9e2e44467a40fa2fb589`。
- `audit-followup-v2/READING_ASSIGNMENTS_V2.json` 的 old 字符串为 `2855028ae10a302f6a0a193601bb501bdbbd4ef`，只有 39 字符，不能作精确 Git ref。本片保留这个原值，并采用上项原 inventory 的完整 40 字符身份；没有改写原清单。后续合并阅读索引宜明确更正来源，不必重取源码。
- assignment 在本轮开始时记为 133/261 focus 已读、128 待读；本片为其中独占 27 项。若 cell_research 没有并行完成其他项，集合覆盖可增加到 160/261；这不是此刻全团队最终总数。

所有下述相对路径均在本片原始投影根：
`/home/alex/work/cell-fcf2-hia-8667-delta-audit-20261224-v1/source-export-v1/source/new/`。
差分根为同目录的 `diffs/old_to_new/`。完整绝对路径、source SHA、Git blob、diff SHA、实际回读版本见 JSON。

## 1. 恢复、版本与来源：实际加强的是什么

### 持锁句柄读取，未改写结果

`hepta-infer-core/src/neuron_feature_journal_tests.rs::journal_bytes` 与 `hepta-neuron/src/metrics_recovery_tests.rs::metric_bytes` 都从当前 owner 的原 File 读取完整物理字节，并恢复原 cursor。原第二句柄 `fs::read` 改为这个测试 helper，保留 exclusive lock；既有 numeric receipt、pending、重复 intent、cold replay 和旧 completion 断言没有放宽。Neuron 的这次差分只是测试读取方式，未新增神经动力学或 plasticity。

infer-core 的 `observation` 是人工夹具：drive 为输入的一半、prediction 为零。该夹具证明原 journal 完整保留给定数值与身份；不能把它描述为实际模型推理或预测学习。metrics 中故意 read-only 写失败的案例仍限 `cfg(unix)`；本次没有 Windows 执行证据。

Learning ledger 的 `production_tests.rs::durable_bytes_for_test` 将 ledger/witness 两份字节交给持有者读取；segmented backend 明确拒绝该 fixture。dataset/outcome 支撑相应改为通过两个实际 writer 取四份字节。它们没有解除锁，也没有通过只比较内存摘要替代字节断言。

### 先恢复并同步，再注入后续失败

`retrieval_dataset_history_tests.rs`、`retrieval_dataset_lineage_tests.rs`、`retrieval_outcome_relation_tests.rs` 与 `witness_history_tests.rs` 都先用可写原 owner 恢复 witness，再将后续 append 替换为 read-only file。这样失败落在被测追加步骤，而不是在恢复的同步步骤提前退出。

`witness_history_tests.rs` 仍断言失败追加返回 Indeterminate，当前实例随后 Poisoned；冷恢复只承认已同步的 first，不承认 second，文件字节不变。补读 `witness.rs::has_acknowledged_frontier` 的相关块后确认，这个 API 检查的是当前句柄恢复/同步过的历史集合；注释明确不做每次磁盘扫描，也不从 causal ledger 反推确认。历史 acknowledgment 不能解释成当前 head 或当前使用权限。

### 历史 publication 不能重新发布

`run_start_tests.rs` 新增两个测试：

1. first 后已有 second 时，first 的 publication_receipt 仍返回 first 原 sequence/record_digest/chain_digest；当前 head 保持 second，读取前后字节不变；reopen 后亦同。
2. missing、conflict-only 不制造 publication；poisoned 拒绝，仍不改原文件。

`durable_definition_regression_tests.rs` 新增相同 definition 的 replay 不 Appended、sequence/snapshot/完整字节不变，重开仍相同。这里 fixture 的 update_mode 是 InferenceOnly。它覆盖定义持久性，不覆盖新参数的效用选择或采用。

## 2. Memory 数值路径：等价、顺序与错误边界

### Coverage 比例与完整输出

新增 `engram_coverage_tests.rs` 检查全部合法 0..MAX_GENERATION_BOUND_CANDIDATES 分子/分母对，比较新 coverage::probability 与旧 ratio_probability；对超界 count，断言在实际 owner 算术前拒绝。随后对 0/1/2/3/7/31/64/65/127/128/511/512 候选等夹具比较完整 settle/recall 对象、selected_support、资源与真实 digest，并保留 DENY_ALL。

这些测试的完整 receipt reference 与生产组件有共享部分，不能把整条 receipt 比较称为完全独立数值 oracle。独立的旧 ratio 比较、完整 packet 比较和重算 digest 后仍拒绝错误 coverage，各自承担不同断言；本次没有运行这些测试。

### 稳定排序没有把 learned 标签变成训练

新增 `generation_bound_order_tests.rs::original_union` 明确复制原 Rust comparator，并从合法 weight-one channel 独立构造完整 union。断言包含：

- 空集、单例至 512 边界；
- 同分时 record ID 前缀、128 字符最大 ID、完整 u64 revision（含 MAX）；
- 不同输入排列得到相同完整条目，而不是只比索引；
- evidence、OOD、contradiction 与 DENY_ALL 随完整条目移动；
- hia-native 私有 adapter 对非升序身份、重复身份和超界拒绝。

`cognitive_learned_order.buffer_contract.json` 的 HIA source SHA/ABI 没变。新增说明复用同一个 signed-i64 score/index 稳定排序核，Memory 仍限 512，先由 BTreeMap 建立 ID/revision 顺序以保证 ties 语义。它没有更新模型参数；不能因为名称 learned_order 就当作本次新增学习。

### 原生失败不能退回另一条算法

`generator_tests.rs` 新测试在真实 generator admission 后调用一次注入 closure，验证 NativeBoundary 保留到 GeneratorError；tampered receipt 必须在 closure 前失败。

`cognitive_retrieval_adapter_tests.rs` 新测试实际建立 CognitiveStore、remember、durable cut 和合法执行 context，再注入 NativeBoundary/其他 engram 错误。它断言 NativeBoundary 和 Conflict 区分、回调一次、cut frontiers/snapshot 不变。这个范围是 owner 与错误映射；该 closure 返回的是人工 Err，没有真正触发 native 故障，不能记为本次 HIA 负例调用。

## 3. HIA 合同与资格源码：确切限制

`memory_engram_resource_budget.buffer_contract.json`、`memory_engram_sparse_select.buffer_contract.json`、`prompt_portfolio_step.buffer_contract.json` 本次完整差分只刷新 qualification_sources 的 bytes/SHA。kernel 源、ABI、算术、选择规则、原始 reference 身份与限额未变。三个合同仍保留 SOURCE_ONLY/NOT_RUN 及 historical_qualification_transferred=false；源码引用刷新不能转写为当前 aggregate qualification 成功。

三个机制分别是：

| 合同 | 已定义的可执行子问题 | 仍由宿主承担 |
|---|---|---|
| resource_budget | 原 5 条资源检查的优先次序；语义拒绝仍是 16 B 完整 reply | digest、完整 receipt、持久性与实际资源观测 |
| sparse_select | 正激活、每 population 截断、抑制、全局截断与按原 ordinal scatter | snapshot/图/recurrence/receipt/存储/学习 |
| prompt_portfolio_step | 原 optimize 循环的一次算术状态转移与拒绝优先序 | 真实 gain 的来源、图、身份、publication、实际效用 |

特别是 sparse_select 的 `population=0..6` 与 max_active=448 不是七谱系执行证明。补读实际 `engram.rs::EngramPopulationV1`，七值为 SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory；它们是检索节点的竞争分组。标签 PredictiveWorld 也不构成未来 outcome 配对或可塑模型。

本片对三个合同的 qualification_sources 加两个 fixture pin 和 framing source pin，做了已有 export 元数据的交叉比较：68 个引用条目中 38 条有 new 投影可直接比较，全部一致；余 30 条未在该选择性投影中找到 new 行，记录为未覆盖，不解释为源丢失或核验通过。重复引用按条目计，不冒称 38 个独立文件。

## 4. 新 context framing 与运行范围

新增 framing 合同定义 32..160 B source、167 B 最大 framing，输出仅为 canonical text 的 header/item 框架。角色仅 trusted-instruction/schema/untrusted-evidence；StableId 先由宿主准入、原字节复制；UTF-8、全 payload 大小/令牌预算、排序和外部 effect 仍在宿主。

`test_context_text_framing_abi.py` 的新增完整正文已读。按固定循环静态计数，若完整运行，名册为 130 valid +47 invalid=177 source cases，输出容量/fill/workspace 组合共 2,644 次 native 调用。这里是源级名册推导，本次实际调用为 0。它比较返回值、完整 source/output/workspace 与 red zones，覆盖短/错帧、容量、decimal 临界值；不是 parser/模型/学习收益试验。

这份 leaf harness 的可观测性边界也必须保留：`exercise` 在 f0 返回之后才追加 calls 行，整轮结束才赋 native_calls，最终由 finally 写一个 report。若进程在 FFI 内消失，仅本文件无法提供持久 BEGIN 或精确未知调用区间；需要真实外层原进程证据支持，不能从缺报告推断 0 调用。本片未审其外层完整执行协议，因此将此列为报告解释限制，不推断已经发生缺失，也不要求新增试验。

新增 `test_consumer_manifest_routes.py` 的 6 个方法构造人工 Cargo.toml/build.rs，检查 direct/bridged consumer、feature/optional dependency、唯一 owner/link_site 和 duplicate rejection。它是声明路由测试，没有实际运行 Cargo 或模型。

`app_server_fixture_policy.py` 本次将六个 Objective Memory turn 测试强制纳入既有 baseline/kernel 集合；baseline 的 1,345 项身份 SHA、两 parent-controlled worker 排除、实际 JUnit 唯一性/失败与重试拒绝均保留。选择清单不能代替六个测试已成功的原件。

`core_test_support.py` 全文已读；本次唯一变化是 nextest.toml 的期望 SHA。原八个真实 Cargo helper、复制后固定 executable、完整 test inventory/runtime 对账逻辑未变。它提供当前构建支持绑定；不应套用本任务历史 CLI 或把其脚本存在说成当前已构建。

## 5. 27 项逐文件增量分类

| 相对路径 | 本次增量 |
|---|---|
| `codex-rs/hepta-infer-core/src/neuron_feature_journal_tests.rs` | 改为原持锁句柄读完整测试字节，恢复 cursor |
| `codex-rs/hepta-learning-artifacts/src/durable_definition_regression_tests.rs` | 新增同定义 replay 不追加/字节不变 |
| `codex-rs/hepta-learning-ledger/src/append_transition_tests.rs` | 仅去 unused mut |
| `codex-rs/hepta-learning-ledger/src/dataset_ledger_binding_tests.rs` | 改为原持锁句柄读完整测试字节，恢复 cursor |
| `codex-rs/hepta-learning-ledger/src/production_tests.rs` | 增加 durable backend 的测试字节 helper |
| `codex-rs/hepta-learning-ledger/src/retrieval_dataset_history_tests.rs` | 先真实恢复同步，再注入 read-only append |
| `codex-rs/hepta-learning-ledger/src/retrieval_dataset_lineage_tests.rs` | 先真实恢复同步，再注入 read-only append |
| `codex-rs/hepta-learning-ledger/src/retrieval_outcome_relation_test_support.rs` | 改为原持锁句柄读完整测试字节，恢复 cursor |
| `codex-rs/hepta-learning-ledger/src/retrieval_outcome_relation_tests.rs` | 先真实恢复同步，再注入 read-only append |
| `codex-rs/hepta-learning-ledger/src/run_start_tests.rs` | 新增历史 receipt 与 missing/conflict/poison 两测试 |
| `codex-rs/hepta-learning-ledger/src/witness_history_tests.rs` | 调整持锁读取/失败注入，保留历史确认语义 |
| `codex-rs/hepta-memory-retrieval/src/engram_coverage_tests.rs` | 新增 bounded ratio 与完整 recall 比较 |
| `codex-rs/hepta-memory-retrieval/src/engram_tests.rs` | 仅接入新增 child test module |
| `codex-rs/hepta-memory-retrieval/src/generation_bound_order_tests.rs` | 新增原 comparator、ID/revision/tie/完整条目测试 |
| `codex-rs/hepta-memory-retrieval/src/generation_bound_tests.rs` | 仅接入新增 child test module |
| `codex-rs/hepta-memory-retrieval/src/generator_tests.rs` | 新增 generator 错误传播与准入前拒绝 |
| `codex-rs/hepta-memory/src/cognitive_retrieval_adapter_tests.rs` | 新增 durable cut 上的注入错误传播 |
| `codex-rs/hepta-neuron/src/metrics_recovery_tests.rs` | 改为原持锁句柄读完整测试字节，恢复 cursor |
| `hia/app_server_fixture_policy.py` | 纳入六个明确 Objective Memory tests |
| `hia/cognitive_learned_order.buffer_contract.json` | 解释既有 sort 核的 Memory consumer；kernel 未变 |
| `hia/context_text_framing_buffer_contract.json` | 新增有界 canonical text framing ABI |
| `hia/core_test_support.py` | 只更新 nextest.toml 期望 SHA |
| `hia/memory_engram_resource_budget.buffer_contract.json` | 只刷新资格源 pins；原 NOT_RUN 边界保留 |
| `hia/memory_engram_sparse_select.buffer_contract.json` | 只刷新资格源 pins；原 NOT_RUN 边界保留 |
| `hia/prompt_portfolio_step.buffer_contract.json` | 只刷新资格源 pins；原 NOT_RUN 边界保留 |
| `hia/tests/test_consumer_manifest_routes.py` | 新增六个声明路由测试 |
| `hia/tests/test_context_text_framing_abi.py` | 新增 177-case 固定 raw ABI harness；本次 0 调用 |

## 6. 不能从本片推出的结论与最小后续动作

1. 不将七个 EngramPopulation、HIA 模块数或测试数映射成七类细胞均已具有独立执行、状态、可塑性和版本所有权。
2. 不将 historical publication/acknowledgment 用作当前 owner witness、当前授权或新版本采用；不将 retrieval ranking 改进表述为 MEM–LEARN 写入信用闭环。
3. 不继承任何旧资格为当前 8c1456 通过。本片没有复核整体 native build、full suite、Windows 或新效用结果；总审计已有的 tokenizer producer pin 阻断也不由本片解除。
4. 后续最小动作是合并本片精确读集/范围、纠正独立索引中的 old ref、保留合同的当前状态与外层证据边界。没有提出新框架、额外 toy 测试或扩大执行名册。

## 附件

- READING_COVERAGE_V1.json：27 个精确 source/diff/Git blob、阅读方式、逐文件结论、实际回读 pins。
- REVIEW_INPUTS_V1.json：原 assignment/inventory 身份、补读范围、只读约束。
- CONTRACT_PIN_COMPARISON_V1.json：68 个引用条目的有限元数据核对。
