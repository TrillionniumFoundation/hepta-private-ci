# Hepta 全 RSI 干细胞：非交易事件数据可用性审计

本文件记录第一轮来源排查。后续 worker 全量核验已经取得 73,368 条可信未删失成本标签，详见 [WORKER_COST_DATASET_ZH.md](WORKER_COST_DATASET_ZH.md)。下文 49 标签 capacity 集与当时目录计数保持原始口径；它们不代表后续 worker 数据的最终规模。

日期：2026-12-27。目标是为 Hepta neuron / cell 的共享基座寻找真实工具、计划、记忆、路由及 outcome 经验。本次沿用最新设计中的两个独立轴：七个 family 为 **PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN**；11 个 role 是能力契约，Communication 横切多个 family。标签或 head 名称的数量不等于已有能力。

## 1. 已取得的结果

**已找到非交易运行数据，并导出一份可追溯、去重、保留缺失值的执行成本元数据集；尚没有核验到覆盖通用 RSI 的完整语义 observation→action→独立任务 outcome 训练集。** 本次新增数据能支持窄范围服务成本和执行状态研究，不能把报价域的三个 head 自动扩展为全 RSI foundation。

有三个实质发现：

1. Pocket4 既有 GitHub capacity 运行快照含 656 个记录呈现，去重为 **590 个 job、6 个 run**；其中仅 **49 个**有实际执行完成且时间顺序有效的成本标签。按时间和 run 分组并 purge 后是 **16 train、0 development、32 retrospective test，另 1 条被 purge**。独立开发标签为空，是实际的数据缺口。
2. Desktop 的 Agent OS 有 **391 个事件、46 个 task、54 个 tool run**，但工具只包括 `demo.approval_echo` 与 `system.status`；有 smoke 元数据，且 **21 个 tool run 无对应 task 行**。这些不能称作多领域生产任务轨迹。
3. Desktop 的 delivery owner 库有 **4,096 个交付记录**、29 种工具类别；它是可继续核验的运行遥测来源。`result_observed` 不能当作任务成功，重复 RPC digest 也不能在 producer 语义未知时直接等同重试或独立样本。现阶段没有将这批记录填入任务价值监督。

证据与 schema 保存在 [HOST_COUNTS_AND_SCHEMA.json](rsi_data_audit/HOST_COUNTS_AND_SCHEMA.json)。仓库部分的独立核查见 [REPO_EVENT_DATA_AUDIT_ZH.md](rsi_data_audit/REPO_EVENT_DATA_AUDIT_ZH.md)。所有计数均区分实际读取的字节、数据库现场聚合、目录计数与文档报告值。

## 2. 范围、来源与隐私处理

仓库检查使用既有 `hepta-private-ci@9f1ae4287ce04762858634d5551618aa94c6cfb4` 路径树和已经物化的相关文件；没有重新下载大归档。主机检查覆盖已经授权的 Pocket4、Desktop、Main 上 **Hepta 命名的应用状态目录**，再对明确相关的数据库和快照做定向读取。没有全盘扫描个人文件，没有读取凭据、聊天正文、任务标题/描述、命令参数、工具响应正文、语音/便笺内容。

SQLite 全部以 `mode=ro` 与 `PRAGMA query_only=ON` 查询 schema、计数、状态聚合和字段缺失情况；原始数据库未复制。Main 仅取得相关应用目录元数据，未据此宣称已读其请求归档或生产任务库。当前主机访问授权不等于已经具备 canonical learning owner 的 Replay receipt；两者在清单中分开。

新增 exporter 只提取既有 provider job 的有限状态和时间字段，剔除 job/workflow 名称、step 正文、日志、账号/runner 名称与原始 job/run ID。ID 改用稳定摘要以保留分组。数据和 manifest 位于任务独立目录，没有修改冻结的 8 维报价数据、模型、runner 或权重，也没有启动新的 GPU 训练。

## 3. 主机上实际存在什么

| 来源 | 现场数量与字段 | 来源性质 | 本轮可用程度 |
|---|---|---|---|
| Pocket4 `hepta-actions-capacity` 的 8 个 JSON 快照 | 656 呈现、590 job、6 run；created/started/completed、状态、结论、runner labels、run attempt | 真实 provider 执行的受控容量实验 | 已导出；49 条有效成本记录，缺独立开发标签 |
| Desktop `hepta-agent-os/audit.sqlite` | events 391、tasks 46、approvals 38、tool_runs 54、approval_grants 0 | 已存储的应用运行；大量 demo/status/smoke | 可做执行生命周期资格；不能作为通用任务语义集 |
| Desktop `hepta-runtime-delivery/delivery.sqlite3` | deliveries 4096；tool、accepted/completed、state、RPC/session digest、响应字节数等 | 真实保留的交付遥测；原任务域未知 | 待核 producer 语义与会话归因；未生成任务标签 |
| Pocket4 旧 voice migration ledger | requests 57、notes 1 | 既有语音服务迁移记录 | 只读聚合；缺输入/独立语义真值，未导出私人正文 |
| Pocket4 runtime worker jobs | 81,800 个 job 目录，抽样有 start/exit/witness | 运行器持久作业，混合任务域 | 目录数不等于合格非交易 episode；未批读参数/日志 |
| Pocket4 与 Desktop `hepta-compute/router.sqlite3` | `jobs` 表均 0 行 | 已有路由存储 schema | 本轮没有可提取路由训练记录 |
| Main Hepta runtime / native app 状态目录 | 发现请求归档索引、worker 和应用数据库目录 | 路径元数据 | 未打开私人请求归档；不计入已验证训练样本 |

这些来源的完整内部路径、schema 与计数见机读证据。报告中路径是可复查定位，不是将原库公开到 GitHub 的授权。

### 3.1 Agent OS 的关联与标签限制

54 个 tool run 中，`demo.approval_echo` 为 26，`system.status` 为 28；52 为 succeeded，2 等待批准。52 条具有 start/finish 时间，工具表涉及 52 个不同 task ID，但左连接只存在的 task 表时有 21 条 orphan。task 状态为 running 33、failed 2、completed 8、created 2、waiting_for_approval 1。不能把 tool succeeded 复制成 task completed，更不能把 task 缺失补成成功。

事件类型包含 policy evaluation、approval、tool request/start/finish、task created 和一次 DBus ping；这证明有真实记录的生命周期。记录时间为 **2026-05-11 至 2026-05-12 UTC**，明显早于当前 neuron/cell 架构版本。旧 schema 与新角色契约的映射需要明确版本转换。

本轮没有读取 arguments/output、审批原因或 task 标题。仅凭工具名称和结构已足以判断不能把它包装成规划、记忆、跨工具问题求解语料。该源最适合验证 orphan 处理、pending mask、审批/完成顺序与生命周期恢复。

### 3.2 Delivery owner 的 4,096 行

现场状态为 `result_observed` 4090、`outcome_unknown` 6；RPC digest 不同值为 4085，session digest 非空不同值为 0。工具类别包括 process start/read/status、shell、文件读写、硬件/主机查询等，共 29 类。accepted 时间从 2026-10-23 开始，最新 completed 为 2026-11-04 UTC。

这里 **4,096 仅是现场行数**。没有取得对应 producer 的保留/淘汰规则，不能推断它一定是 retention cap；源码另一模块的 4096 ledger materialization 限制也不能拿来解释这个库。重复 RPC digest 的字段输入与生命周期尚未确认，不能立即删除 11 行或把 4085 称作独立任务数。

`result_observed` 至多是待核验的交付状态标签。它不是子进程 exit code，不是工具动作成功，不是最终任务收益。accepted→completed 的差值也需要确认是交付耗时、重连后观察时间还是别的生命周期间隔。故本轮仅保存 schema/聚合，未制造 Value、Evaluator 的成功标签或 Router 最优决策。

### 3.3 语音与运行器记录

旧语音 ledger 的 57 个请求包含：speech done 42、failed 3、interrupted 7、unknown 4，以及 1 个 local_note。它们位于 **2026-10-08 UTC**。result 的结构有 audio_generated、delivery、framework 等字段，但没有读取语音内容或便笺。audio_generated 只说明该服务的输出状态，不能作为语音识别正确、用户满意或目标完成的监督。

81,800 个 runtime job 目录中，定向 schema 抽样确认存在 `started.json`、`exit.json`、`exit.witness.json` 等元数据，包含退出码、超时、取消、日志完整性和 terminal publication 信息。这个目录覆盖混合工作负载，也包含本轮运行器审计作业。未按任务源绑定、去除自审计和重复运行前，不能将目录总数写成训练样本量。

## 4. 已导出的独立成本数据

Exporter：[export_actions_metadata.py](../../tools/hcsn/rsi_stem_20261227/data_export/export_actions_metadata.py)。本地 manifest：[hepta_actions_capacity_metadata_v1.manifest.json](rsi_data_audit/hepta_actions_capacity_metadata_v1.manifest.json)。

Pocket4 上完整数据：

`/home/alex/hcsn_stem49878/rsi_data/hepta_actions_capacity_metadata_v1.jsonl`

大小 **602,135 bytes**，SHA256 **`3289f4cbbc010852cdb490b45d2247f808da29df085a2965b9b39f18073da4cc`**。源 8 文件各自 SHA256 及实际导出器 SHA256 均已记录。

### Schema 与目标

| 类别 | 字段与含义 |
|---|---|
| 身份 | source_kind、source_event_id、source_group_id、source_file_ids、重复快照数 |
| 事前输入 | `workflow_job_created` 事件类型、已请求的 runner labels |
| 时间 | created 事件时间、completed 终结事件时间；快照实际取得时间缺失时保留 null |
| 原始状态 | provider_status、provider_conclusion；不改写为主观效用 |
| 数值标签 | queue_seconds、execution_seconds，单位秒 |
| mask | 只有真实完成、非 skipped 且 created≤started≤completed 时启用时间标签；task_utility 与 counterfactual_routing 始终 false |
| 角色映射 | PRED / VERIFY 的窄范围候选；Predictor / Evaluator 的执行成本与状态研究，不是完整角色能力 |

输入不含 future completion、未来时长、未来 conclusion。没有随机标签，没有假造合法动作集合、选择概率或负奖励。状态为 queued/in_progress 的 524 行、skipped 的 17 行不会变成零成本或失败样本。

### 去重、时间切分和实际失败的验收项

同 `(run_id, run_attempt, job_id)` 的快照归为一组，保留已实际观察到的终结快照；656 个呈现减去 66 个重复快照，得到 590 行。按 6 个 run 的创建时间分为前 4 train、第 5 development、第 6 retrospective test，并将跨后续切分边界才完成的有效标签 purge。

| 分区 | 行数 | 有效执行时间标签 |
|---|---:|---:|
| train | 528 | 16 |
| development | 28 | 0 |
| retrospective test | 33 | 32 |
| 跨边界标签 purge | 1 | 1，不准训练或评价 |

job/run 分组在三分区间无重复。仍有 **1 个代码 head SHA 群跨分区复用**，所以这不是对新任务结构的独立检验。6 个源文件没有原快照 acquisition timestamp；本导出是回顾性的终结状态整理，不能称当时已在线可用的监督。

49 个有效完成记录全部是 provider success。它可以用于描述成本，不能凭它训练失败识别或策略收益；多数行只是排队快照。本数据更适合作为 ABI/成本预测的有限对照。独立 development 标签为 0，意味着当前严格切分还不具备完整的模型选择与独立终评条件。本轮保留这一结果，没有放宽时间规则来制造可用验证集。

## 5. 仓库证据：真实执行与真实自然任务必须分开

既有树筛出 1,297 个相关候选路径，但其中只有 19 个路径的 blob 在本地可用：18 个空文件和一份 Memory V6 结果文档。路径命中数不计作样本。

Memory V6 报告的 25,920 条执行记录来自 5 seeds × 3 domains × 6 arms × 288 templates；仅 288 模板、36 语言家族，语言是 assistant 合成。48 个原始证据归档分片本轮未下载，记录数是已读报告的值，不能说已经重新逐行验过。它可以做 MemoryRead、纠错/撤销、固定路由和生命周期的受控资格；不能替代真实用户跨任务经验。

最新 cell review 的 T4/T5/T6 为 synthetic / known-model，继续作为机制实验。正式 learning-ledger 源码已有认证 Decision、RetrievalAssignment、独立 Observer Outcome 及冻结 receipt 导出；存在实现不等于已有可读取的生产数据。其 source scope、单位、修正和撤销仍须由原 owner 保持。

固定源码链接：[最新 cell review](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9f1ae4287ce04762858634d5551618aa94c6cfb4/research/cell_system_review_20261227)、[learning-ledger model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-learning-ledger/src/model.rs)、[production 导出实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-learning-ledger/src/production.rs)。

## 6. 对七 family / 11 role 的实际覆盖

| family 或横切项 | 本轮实际来源 | 已可监督范围 | 尚缺的核心内容 |
|---|---|---|---|
| PERC / Representation | 未导出私人观测正文 | 仅成本元数据输入 | 获准语义/多模态观测与合法多视图 |
| MEM / MemoryRead | Memory V6 报告 | 合成资格线索，原始行未取得 | 真 source owner 记忆、查询相关性、修订撤销及实际使用 |
| PRED / Predictor | 49 个 job 成本记录 | 有单位的时间目标，严格切分有效 48 个 | 多领域连续观测、失败/删失与独立未来评价 |
| CTRL / Value、Decision、Planner、Router | 空 router jobs 表；demo task 生命周期 | 暂无真 utility / 最优路由监督 | 合法候选、实际选择概率、计划步骤、成本与独立终局 outcome |
| VERIFY / Evaluator | provider status、demo approval 流程 | 窄范围执行/状态资格 | 独立正确性判断、真实正负例、回滚及误接受代价 |
| ACT / ActionProposal | demo/status 工具事件 | 接口生命周期资格 | 前置条件、动作参数 schema、实际效果和 authority 归因 |
| LEARN / Plasticity | 本次训练回执及既有合成机制资料 | 学习过程审计，不能自造收益标签 | 编辑后的独立未来任务净收益与旧任务 retention |
| Communication，横切 | 4096 delivery 元数据候选 | 当前仅现场聚合 | producer 状态定义、会话/任务绑定、重复语义、实际 ACK 与失败归因 |

## 7. 尚未闭合的具体 blocker 与验收

| Blocker | 当前证据 | 可验收的闭合条件 |
|---|---|---|
| 真实跨角色语义经验不足 | 已核验完整自然任务 observation→独立 outcome 对为 0；这一计数只覆盖本轮检查范围 | 从原 owner 按 Replay scope 导出完整 episode，含可见观测、动作、合法集合、来源与独立 outcome；对各角色给 mask 覆盖率 |
| 数据身份与关联不完整 | Agent OS 21 orphan；delivery 无 session ID | 修复可追溯 join，保留缺失/删失状态；不能猜配 task 或 outcome |
| Delivery 状态语义未锁定 | 聚合字段有，producer/淘汰/digest 输入未读到 | 定位确切 producer 版本，核对写入、重试、终结、淘汰语义，再确定去重与标签 |
| 独立切分不足 | 成本数据严格 purge 后 development=0；有代码家族跨分区 | 取得后续独立时间/任务批次；按源家族、episode、事件区间 purge，三分区都有足量有效标签 |
| 价值与策略监督缺失 | 当前非交易集无 utility、counterfactual 或 propensity 标签 | 原 Observer 提供带单位的 terminal outcome；策略评价明确支持域与选择概率，不从退出码生成效用 |
| 生产到学习 owner 的接线未证明 | schema/函数存在，实际 frozen receipt 字节未取得 | 原 owner 冻结并导出当前有效 receipt；认证、修订、撤销、source cut 和样本数逐项匹配 |

本轮关闭的是“没有继续寻找非交易数据”“混淆现场数量与可训练样本”“缺去重/时间切分证据”这些审计项。其结果具体说明了现有运行资料在哪里、能支持哪些窄目标，以及什么还不能用于训练通用干细胞。真正扩展基座能力，需要把已存在的生产 owner 事件转成因果、可归因的经验，而不是把新 role 名称写进训练配置。
