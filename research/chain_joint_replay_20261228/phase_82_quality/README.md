# B03　独立任务的登记、封存与揭盲核对

**[已验证] 当前是 HOLD，保留父代。** 没有接收实际外部新窗、托管人独立给出的登记摘要或真实成本台账。没有执行训练、推理或基准。第 78 阶段的两组历史投影可以重算，但不能用作新登记。工具只读文件，打印统计和停止原因，始终关闭外部采纳、自动升级和生产激活。

## 可复核范围

[已实现] `review37.py` 是第 37 阶段的完整原版，SHA-256 为 `76a2e8a519dd0f3cc84f3207a45c8213a870fe5208f817f7f84d127020d941e3`。本目录调用其 Audit、plan、reconcile、result、window_id 等原有入口。旧版默认独立清单模式要用原目录的 inventory.json，本目录不需要该文件。原始规则保留三代连续、每窗 20 至 4096 个独立登记组、最多 32768 个新任务、旧账关闭、独立身份声明、按次完整计费和真实代际记录等要求。`selected` 仍只允许 current、best_single、mean_merge、pooled。旧版的 NO_UPDATE 与 NO_SCORE_OR_AUTHORITY_VERIFICATION 原样保留在 legacy。

[已实现] `audit82.py` 在这些元数据检查外增加**独立研究规则**。新的来源约束、强对照、统计界和保留判断仅在本工具适用。支持一个可精确比较正误的离散结果，按独立项目谱系配对。检查器没有签发权，不证明角色真实、来源独立、外部时间戳真实、标签正确、模型确实执行或计费完整。原系统的资格、签收、时间证明和授权不能用本报告替换。

[已验证] Python 3.12.3 标准库两种模式均通过八项内存逻辑测试，默认 HOLD 与历史复核的报告均字节一致。测试使用临时内存编号，每个逻辑组用一个正误位，20 组只为满足既有下限。没有落盘试题、外部交易、授权、模型或模拟签收文件。执行 `--historical` 时，HISTORY 指向离线的第 78 阶段目录，其中 projection.json 和 report.json 各有代码内的精确摘要。仅这一步依赖这两个聚合文件。运行目录为本文所在目录。

```sh
set -eu
sha256sum -c SHA256SUMS
for flags in -IB -IBO
do
  python3 "$flags" test82.py
  python3 "$flags" audit82.py | cmp - hold.json
  python3 "$flags" audit82.py --historical "$HISTORY" | cmp - historical.json
done
```

[已验证] 既定配对顺序为二次核第三代减第三代词法，每格依次为同对、独赢、独输、同错。第 61 轮 784 题、87 个文件得到 639、22、20、103，文件等权差 −1.705235 个百分点。第 63 轮 546 题、85 个文件得到 406、16、23、101，文件等权差 −0.095864 个百分点，六个包等权差 −3.176186 个百分点。历史模式拒绝混入前瞻登记，始终为 HOLD。以上只复核分组计数与精确有理数，不读取原题。

## 正式输入顺序

[已实现] 公开声明与试题分开托管。命令中的 PIN 由外部保管人经既有授权路径给出，统一为文件原始字节 SHA-256。REG、CAT、LOCK 分别是登记、来源、预测锁的独立预封存摘要，由保管人在相应阶段见证、保留并在下一阶段提供。不能揭盲后补算一套摘要作为早期见证。END 为终态清单原始字节摘要。检查器重读所有前序输入，拒绝摘要变化。D1 是第一窗的独立目录，只放下面规定的元数据。首次两步不用读预测记录，前三步均不打开结果或用量。

```sh
set -eu
set -- --prior "$PRIOR" "$PRIOR_PIN" --rules "$DESIGN" "$DESIGN_PIN"
python3 -IBO audit82.py "$@" --declare "$D1"
python3 -IBO audit82.py "$@" --sources "$D1" "$REG1"
python3 -IBO audit82.py "$@" --freeze "$D1" "$REG1" "$CAT1"
python3 -IBO audit82.py "$@" --window "$D1" "$REG1" "$CAT1" "$LOCK1" "$END1"
```

[已实现] 门槛不满足或声明保留父代即停止，后续目录不读取。若第一窗合规且仅余三窗未齐，按顺序为新登记附上已核对窗口。第二窗和第三窗的来源、封存、揭盲参数同上。最后一条核对完整三窗。任何文档都不能代替真实上代消费者的报告。

```sh
set -- "$@" --window "$D1" "$REG1" "$CAT1" "$LOCK1" "$END1"
python3 -IBO audit82.py "$@" --declare "$D2"
set -- "$@" --window "$D2" "$REG2" "$CAT2" "$LOCK2" "$END2"
python3 -IBO audit82.py "$@" --declare "$D3"
python3 -IBO audit82.py "$@" --require-complete --window "$D3" "$REG3" "$CAT3" "$LOCK3" "$END3"
```

[已实现] 未指定 `--require-complete` 时成功完成检查为 0，必须读取 decision。输入缺项或不一致为 2。有 `--require-complete` 时正常核对但仍为 HOLD 返回 3。缺少上一阶段记录、超过任一成本上限、任务非完成、终止、无更新、证据等待或研究统计条件未过均不得推进。三代所有声明一致且研究条件通过只返回 REVIEW_ONLY。公布状态仍以原授权链为准。

## 封闭字段与数据责任

[已实现] 只接收 JSON。除了下面明确规定的字段，额外字段也会被拒绝。所有身份、工件、摘要、任务键、项目键、令牌和收据引用为非零的 64 位小写十六进制。摘要函数 `digest(x)` 计算 `sha256(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()`。这是结构绑定。文件 PIN 仍使用原始字节。时间均为正整数微秒，外部时间源另行审查。没有私钥、题面、答案原文或用户标识输入。

### 1. 先锁定研究设计和候选

[已实现] PRIOR、每窗 plan.json 与 usage.json 分别为 step37 的 b05-prior-usage-1、b05-blind-window-1、b05-blind-usage-1。精确字段由 review37.py 的 Audit 定义。PRIOR 应包括已曝光、失败、反馈、探针、训练、校准等历史与非空旧保留任务。extra_controls 按序至少注册 lexical3 和 mixture3。不能改用已见题作为新的校准或独立评测来源。对外部真实资料应由独立保管人先确认使用许可及历史台账完整性。

[已实现] DESIGN 须在收集新题前锁定，包含以下字段。

| 字段 | 约束 |
| --- | --- |
| schema、prior_sha256 | b03-outer-design-v1 及 PRIOR 的文件摘要 |
| primary、unit、windows | lexical3、independent_lineage、3 |
| metric、training_rule | 逐题计分规则、训练与更新规则的外部摘要 |
| controls | 除 candidate 外全部臂名称排序，含原四个与所有额外对照 |
| control_methods | 每个对照到固定构建或选择方法摘要的映射 |
| strong_artifacts | 所有 extra_controls 的工件摘要，跨三窗固定 |
| alpha_ppm、minimum_gain_ppm、retention_drop_ppm | 家族总单尾概率、最低增益与最大保留损失，单位百万分之一，须事前给定，程序没有默认选择 |

[已实现] intent.json 的 schema 为 b03-intent-v1，其他键是随后原 plan 中 window、preregistration、prior_history_pin、calibration_lock、source_rule、role_policy、budget_contract、generator、observer、evaluator、custodian、frozen_us、minimum_window_us、start_us、end_us、selected、artifacts 的精确投影。原四种角色的声明互异。各臂使用可区分的工件，current 绑定上代，candidate 不能复用已登记候选，强对照始终与规则一致。命令输出 registration。候选及方法按本阶段登记，不根据留出集换臂。

### 2. 冻结不含标签的来源清单

[已实现] plan.json 保持原封存结构，包括原始 sealed_sha256。sources.json 的 schema 为 b03-unlabeled-v1，字段还有 registration、plan_sha256、custodian、stamp_us、rights_receipt、grouping_receipt、no_feedback_receipt、alignment_receipt、custody_receipt、independence_receipt、target_pin、blocked、active。原有五个收据引用与 plan 逐项一致。额外的 independence_receipt 指向外部独立性审查。stamp_us 不早于 plan.sealed_us。target_pin 是独立评价方事先对完整匿名 targets 映射计算的 digest，不放入目标值。

- blocked 以组 ID 为键，值为 [项目来源键, 谱系键]。覆盖全部暴露过的组、本窗训练组与校准组。旧组的来源映射不可漂移。
- active 覆盖本窗评估组，值为 [项目来源键, 谱系键, 取得时间]。只能在原定采集期内取得。组间与历史、校准、训练之间的项目键及谱系键须分别互斥。共享上游、模板、派生仓库、近重复或同一问题族应在入表前合并。每个外层单位对应一个独立训练与评估问题，同源子题、运行种子和重复调用留在该单位内。来源维护方必须实际审查归并依据。

[已实现] 命令输出 catalog。来源锁依次绑定 registration、plan 与来源文件。程序只能检查所声明的键、重叠与时间顺序。若只有同一仓库的函数行，不能由此构造多个独立训练任务。

### 3. 锁定预测和非完成状态

[已实现] commitments.json 的 schema 为 b03-forecasts-v1，字段还有 catalog、observer、stamp_us、seal_receipt、calls。stamp_us 严格晚于来源锁，严格早于揭盲。calls 以臂名再以任务 ID 为键，覆盖新题和全部固定保留题，值采用以下函数。window_id 为 review37.window_id(plan["window"])。命令输出 lock。

```python
digest(["b03-call-v1", window_id, task_id, arm, artifact, state, token])
```

[已实现] 评价方预先分配按题隔离的离散类别令牌。令牌是独立托管的无内容引用，模型运行方在该题的候选类别间作选择，揭盲前不能取得正确令牌映射。completed 要求预测令牌，exit、timeout、aborted、missing 的预测值均为 JSON null。每个状态都随任务、窗、臂和工件共同封存。每条调用含重试成本且只计一次任务分母。若现有工作流无法提供独立托管和封存，不可用事后重新编码代替。

### 4. 揭盲和对账

[已实现] terminal.json 的 schema 为 b03-terminal-v1，字段还有 lock、usage_sha256、scores_sha256、evaluator、observer、release_receipt。两个文件摘要分别绑定原 usage.json 及 scores.json。score 文件的 schema 为 b03-opened-v1，字段还有 lock、evaluator、metric、disclosure_us、targets、predictions。时间与 usage 一致，评价方和规则与冻结登记一致。每题的正确令牌保存在 targets 对象，以任务 ID 为键，须解开来源阶段目标摘要。预测对象 predictions 以臂名再以任务 ID 为键，每项重新计算对应 calls 承诺。新任务的目标令牌不能重复，保留题沿用相同令牌。中止且无可揭盲结果时允许 scores_sha256 为空值，原用量仍需逐题齐全，强制停止。

[已实现] 每代核对原 usage 的每臂固定开销及所有已分配任务开销。计量维度依次为可加墙钟微秒、微焦耳、货币百万分之一，核对每臂和三窗累计上限。缺账不能按零补。逐题成功只取已完成且预测令牌等于目标令牌。非完成保留在分母并触发停止，不能通过让对照缺失获得优势。原终态已报 no_update 时不再使用下一窗。真实领域许可、部署、签名和交易记录仍由原系统核对。

## 研究统计及限制

[理论可行] 每个组求同题候选准确率减对照准确率，范围为 [−1,1]，各组等权。预先固定 K 个对照与三窗，家族概率除以 3K 得每次单尾 α。仅在来源实质独立、评估和反馈隔离、规则事先冻结的条件下，Hoeffding 条件下界为组差平均减 sqrt(2 ln(1/α)/G)，G 为外层组数。向下取整至百万分之一后，每臂都须严格高于预定增益。原有 20 组下限仅用于登记，不能保证统计功效。额外的保留规则要求固定旧题按原组等权的差同时对本窗 current 和首窗 current 不低于负的预设容差。这是重复观测上的描述性约束。

[未解决 / 纯概念] 仍缺真实三窗及其合规的新任务、外部身份与谱系审查、托管时序、完整执行计量、采用与撤销回执。无原始资料时 HOLD 不能改写为通过。测试中完整逻辑分支的可达性也不构成真实收益。
