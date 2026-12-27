# 本地仓库非交易 RSI 事件数据可用性审计

日期：2026-12-27。目标是寻找 tool / plan / memory / router 的实际事件、反馈与 outcome，区分真实运行、合成资格样本、仅有源码入口。本次只读已有本地 Git 树、审计导出及相关 schema/数量/来源说明；未下载数据、未用 GPU、未读私人对话正文、未改冻结模型或训练器。

## 结论

**本地确有真实实现、非交易资格执行证据的来源说明与接入 schema；本次没有拿到并核验一组真实非交易任务的完整 observation→independent outcome 数据字节。** 本次已核验、可直接准入为真实通用 RSI 训练集的任务对计数为 0。这个 0 只描述本地检查的已核验范围，不能外推成授权主机没有真实数据。

最明确的候选是 Memory Cell V6：有真实写入、MLP 训练、读取、进程生命周期及路由实验，但输入是受控 typed records 与 assistant 合成语言家族，不能当作真实用户跨任务行为语料。其他 router、TaskFlow、operator、capture 入口要继续核验原始工件及 owner 授权，不能凭路径补出样本或独立 outcome。

## 1. 检查范围与实际拥有的字节

现有 sparse clone 为 `/tmp/hcsn_stem49878/delivery`，树快照固定 `9f1ae4287ce04762858634d5551618aa94c6cfb4`。通过 `GIT_NO_LAZY_FETCH=1 git ls-tree` 读取已有树，按 qualification/evidence 与 memory/router/taskflow/learning-ledger 等路径筛出 **1,297 个候选路径**；它们不是 1,297 份训练数据。

仅 **19 个路径**的 Git blob 已在本地对象库：18 个零字节输出，1 个 `qualification/memory-cell-v6/RESULTS.md`（24,688 bytes），对应两个不同 Git 对象。其余 blob 尚未物化，不能宣称已读原始日志、数据库或归档。候选集合没有已 checkout 文件。

另核对已有 `/tmp/hcsn_stem49878/audit_repos/stem_requirements/SOURCE_MANIFEST.json` 的 **35 个源码/文档文件 SHA256**，全部匹配。这批文件绑定较早 commit `bf0c17bac93e3cabe991dc5b399316f579554117`，不是上述新树的完整快照；保持两种身份分开。导出提供实际 schema、实现和报告，没有真实任务 SQLite / JSONL 语料。

逐路径证据：`repo_event_candidate_paths.json`。分类、字节、文档报告计数及后续入口：`repo_event_data_inventory.json`。未加载的原始记录数用 `null`，不从标题推断。

## 2. 主要候选

| 候选 | 本地证据 | 语料 / outcome 判定 |
|---|---|---|
| `qualification/memory-cell-v6/` | 160 个树路径；README、RESULTS、native INTEGRATION 有导出字节 | 实际执行的受控合成资格任务。原始 25,920 行位于未物化归档 |
| `qualification/cell_circuit_route_20261208/` | 30 个路径，含 export/fit protocol 与 native evidence archive | 有 router 数据入口；来源、数量、独立 outcome 未核验 |
| `qualification/dense-calibrated-router-results-20261201/` | 78 个路径，含 readback、saved-predictions review、CI archive/log | calibrated/independent 命名不证明真实用户来源；非空字节未取得 |
| `qualification/decision-replay-binding-20261130/` | 25 个路径；已有 reconstructed source map 文档 | 文档区分 fixture 协议测试、真实组件和生产闭环；重建文档不冒充原始 70 文件报告 |
| `qualification/agentd-shared-terminal-bound-training-20261130/` | 8 个 source identity、测试/格式化结果路径 | terminal 绑定资格；没有核验用户任务轨迹 |
| `qualification/ledger-historical-receipts-20261130/` | 14 个历史 ACK、测试与 manifest 路径 | ACK / append 不等于有用任务结果；未加载独立 outcome |
| `qualification/module-execution-dossiers/` | 67 个模块 dossier 路径 | 运行/测试证据线索，不等于自然分布 tool/task 语料 |
| `codex-rs/hepta-learning-ledger/` | 54 个路径；model/production 源码已拥有 | 已有 Decision / RetrievalAssignment / Outcome schema 与导出函数；实际记录数未知 |
| TaskFlow / operator acceptance / CognitiveStore | migration、history、execution boundary、operator evidence、memory owner 路径 | 已有代码入口；没有打开主机数据库，不能从 schema 推断已有数据 |

计数指此次匹配到的候选路径，不是样本量，也不总是整个 crate 的文件数。

## 3. Memory V6：真实运行与合成输入同时成立

已核读报告给出：5 seeds × 3 domains × 6 arms × 288 templates，共 **25,920 条执行记录**；只有 **288 个语言模板、36 个语言家族**，五个 seed 的 selected-router 权重只有一个不同摘要。报告明确称语言家族为 assistant 合成；held 作者与 router 作者不同，但仍参与同一团队，不能称独立第三方评测。

记录逻辑位置为 `memory-run/evaluation/records.jsonl`，报告 SHA256 为 `29b82275adb010bbca2c466b51e399f7ae58927c56f8406a4dc21da3e14cbab7`。树中能定位 `qualification/memory-cell-v6/evidence/ARCHIVE.json` 和 **48 个 evidence 分片**；报告称归档 23,993,596 bytes、1,971 个文件。这些是**文档报告值**，本次没有解包复算，不能写成已拥有 25,920 条原始轨迹。

样本有实际 SQLite typed source、模型读取、来源核验和预定义操作结果，可作明确标注的 MemoryRead 机械任务、路由/撤销/隔离对照。它不提供真实用户 task success 的独立 Observer。报告也明确生产 CognitiveStore、learning owner、organ/TaskFlow 尚未完整接通。重复呈现不能补成独立自然任务，来源审计通过也不能抹去质量门槛失败。

上述依据是已拥有的 `qualification/memory-cell-v6/RESULTS.md`“正式实验身份与有效样本量”“验证、可复算性与生产接线边界”及 `native/INTEGRATION.md`，机器清单保留其 SHA。

## 4. 已有事件 schema 与导出边界

`hepta-learning-ledger/src/model.rs` 定义以下事实；类型存在不证明已有记录：

| 事实 | 关键字段 |
|---|---|
| `AuthenticatedDecisionRecordV2` | record/episode、run snapshot、objective/policy、Generator 身份、完整 candidate IDs、selected candidate / propensity、support / authentication |
| `RetrievalAssignmentFact` | cue/policy、source completeness、enumerated/legal/selected/delivered candidates、context_exposed、published_context、assignment/delivery propensity |
| `AuthenticatedOutcomeRecordV2` | episode/outcome、Observer、observed_at、可空 value、units/support、latest_observable、delay profile、pending/censored/terminal、correction predecessor、finalized_at |

`production.rs::append_outcome` 实际验证 Observer evidence、目标、时点，并检查相对 Generator 的独立性。它不能把同控制器“工具退出成功”自动替代任务价值。`read_dataset_records` 从冻结且当前有效的 receipt 解析真实记录、按 sequence 排序；单 receipt 当前上限为 4096 个 source record digests，并核对修正/撤销。这个 4096 是 ledger materialization 上限，**不能据此推断另一个 delivery SQLite 的保留上限**。应经已有 owner 导出，不编造签名、scope 或权限。

`hepta-agentd/src/cognitive_retrieval_learning.rs::append_with_delivery_policy` 将候选、投递、上下文曝光写到配置好的同一个 `LedgerWriter`。源码接收已有授权的 writer handle，本次没有证明固定主机文件路径。需要确认主机是否启用 sink、实际 ledger 位置与 variant 计数。

## 5. 主机审计的路径线索

1. **CognitiveStore：** 已核对 integration 文档指向 `hepta-memory/src/cognitive_retrieval_adapter.rs::execute_owner_observation`。找实际数据库、source cut、revision/revocation 和 Replay purpose；README 的 `$V6_WORK/personal/source.sqlite` 只是示例，不是已发现生产库。
2. **Learning ledger：** 聚合实际 Decision / RetrievalAssignment / Outcome variants、活动 episode join、units、待决/删失/终值、水印、Observer 身份。使用原 writer/owner，先报告 schema、计数、缺失率即可判断可用性。
3. **TaskFlow：** 树有 `hepta-automation/migrations/0002_dispatch_outcomes.sql`、`0003_taskflow_kernel.sql`、`taskflow_history.rs`、`taskflow_execution_boundary.rs`。需要实际表与 caller；migration 不等于已执行任务。旧 integration 的未接通结论只绑定旧快照，不能替代当前主机核验。
4. **Native terminal/tool：** 树有 `hepta-agentd/src/native_terminal_capture*.rs` 与 driver tests。保留失败/中断/未知及稳定 event ID，检查轨迹、候选、结果是否按 episode 对齐；physical completion 与独立有用 outcome 继续区分。
5. **学习目标：** 从真实可见 observation、合法动作、已投递上下文、独立结果或可核对来源事实构造目标。缺 action/uncertainty 标签时保持 abstain，不能把 registry 自动变成训练任务。

切分须按任务、源家族、时间，保留重复、修正与撤销。8→4/4/1 quote checkpoint 不会因为入口说明而自动获得工具规划或记忆语义；新领域需要新的特征与目标合同。

## 6. 新增 owner 名称与七 family 核对

收到主机审计发现 `hepta-agent-os/audit.sqlite`、`hepta-runtime-delivery/delivery.sqlite3` 的信息后，在已有主仓树、导出源码、缓存 `hepta-runtime` 完整路径树查找 producer 线索。**未找到能确认这两个具体文件 producer/字段语义的已拥有源码字节。** 不从常见 SQLite 名字推断表、任务类型或用途。主机侧宜只检查配置引用、schema、表计数、写入模块相关片段，不读凭据和无关原文。

缓存 `hepta-runtime` 树绑定 `ba4ff924efcf02d166394bf6da010631de2f4eac`，11,667 个路径；含 `src/mcp/runtime/request_audit.rs` 与 `hia/authoring/public_hia_service_current/hepta/hia_native_delivery.py`，但两个相应 blob 在本地库均未物化，不能建立与上述 SQLite 的对应关系。本次没有触发 lazy fetch。

主机协作者报告 delivery 中存在 `result_observed` / `outcome_unknown`、4096 行和重复 rpc digest。这些是另一审计的聚合线索，本报告没有重新读取数据库。`result_observed` 不应默认是任务成功；行数恰为 4096 不证明 retention cap；重复 rpc digest 不应在 producer 语义明确前直接去重或解释为重试。需要对应状态转换、写入/淘汰规则、digest 输入语义及事件 ID，才能确定可训练目标和独立样本数。

另核读已有 `baseline_reads/latest_cell_system/SEVEN_CELLS.md`、`ARCHITECTURE.md`、`METHOD.md`，确认七职责 **PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN** 与 11-role 是独立轴，Communication 横跨职责。清单应分别保留 family、role、kernel、owner、目标；不能把标签数解释成能力数。T 系列 known-model / 合成机制实验可提供数值与学习机制证据，不计入本次真实非交易任务对。T6 方法明确不解决未知模型 credit、独立数据 custody 或生产 owner。
