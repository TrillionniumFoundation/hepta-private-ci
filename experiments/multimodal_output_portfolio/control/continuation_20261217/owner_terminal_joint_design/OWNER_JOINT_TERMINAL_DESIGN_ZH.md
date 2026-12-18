# Owner Decision/Outcome → 经验 terminal CE：最小接线设计与 main 窄差分复核

状态：只读源码设计；无生产代码修改、编译、测试、H 或 Git ref 写入。
工程基准固定为 e8732f21ade84a250128a8cf9a8cb3cf168d1da7。
新 main 复核固定为 009f20254945e6a3b7220c9f43a22a0522d35940。
本件不把源码存在、静态通过或新的 evidence 查询 API 记作生产闭环执行通过。

## 1. 结论及审阅范围

当前已有真正的 owner terminal learner：目标和 action 从 LedgerWriter 当前有效的已认证事件导出，随后经共享来源、artifact owner 和加载时复核。
因此缺口不能继续描述为“没有真实 owner learner”。
缺口是该真实路径仍接既有 terminal 均值模型；已新增的 joint model/count-N CE API 尚未由此路径导出并消费。
最小下一阶段应接“已完成 terminal 的观测值经验 CE”，先将 continuation 固定为内部 terminal 边界0。
非终态转移、任意 caller continuation、一般 NDU 和真实动作部署不在这一窄阶段冒领完成。

本轮7个文件全文、1个文件部分阅读；逐文件 commit、完整 blob、bytes 与行范围见同目录 OWNER_JOINT_TERMINAL_DESIGN_SOURCES.json。
其中 production.rs 只读1–470及576–706，不能记为1251行全文。
旧全仓目录盘点与旧55文件语义阅读范围保持原账；本轮仅增记实际阅读，不升级为全仓语义通过。

| 实际源 | Git blob | bytes | 本轮范围 |
|---|---|---:|---|
| bellman-operator/owner_terminal.rs | 66563aa4ca9758d6f1d9491ece8eaef6d07f75c4 | 8500 | 全222行 |
| bellman-operator/dataset_bound.rs | 7ae41bc0310d08ebb7bfb2913c4da60f805b3615 | 5509 | 全160行 |
| agentd/shared_terminal_cell.rs | cf41ee70b14473f8c590e3b593b0021642268709 | 21017 | 全541行 |
| learning-ledger/model.rs | ebdec3db9e6c28a7abacffc332d37c0fd6e2e22d | 12595 | 全348行 |
| learning-ledger/production.rs | 9b45e099134fb06df367fd13eac87f06f26f4980 | 48424 | 指定601行 |
| evidence/lib.rs | 9dea47129776232bc866177194e7721be13bc9df | 5562 | 全152行 |
| evidence/provider_store.rs | f516a916e8486e9a85ddf80c89a3905ff2cfd95f | 16434 | 全415行 |
| evidence/provider_turn_tests.rs | f44f48890725ec5789e95b3e9bd5337733f6d253 | 14978 | 全432行 |

以上简称的完整路径均以 codex-rs/hepta- 开始；manifest 保存无歧义全路径。
已审 joint model a4b7e67d330c5b0c62de3119c84c524de6514177、CE c674248f084d67d5691dde8d0e8f4042ca377ee7 为现有依赖，未重新执行。

## 2. 已存在的真实所有权链

LedgerWriter.append_decision 验真实 Generator 凭据、完整候选及目标；append_outcome 验独立 Observer、真实 decision、时间和单位相关字段。
read_dataset_records 经真实 receipt/当前 active event 复核，按原序列返回，原 source cap 为4096。
revalidate_dataset_snapshot 会拒绝冻结后被 correction、withdrawal 或 unlearning 改变的来源；摘要相等不能替代这一步。

freeze_terminal_cell_from_owner_v1 从上述真实记录按 episode 配对，拒绝重复 decision、多 active outcome heads、孤儿或不完整来源。
它要求 Terminal、有 value、observed/finalized/latest-observable 不在未来，以及统一 objective/run snapshot/unit/action set。
每条样本的 sample_id、action、target、evidence 分别取原 outcome.record_id、原 selected_candidate、原 value、原 outcome event digest。
sensor_id 是此窄 profile 声明的常量状态投影，并非重新证明原过程 Markov 或所有输入相同。
其他因果事实留在完整 dataset 中，不被改造成数值标签。
FrozenTerminalCellV1 的 plan/dataset/frozen_at 私有，fit 前再次验 owner 当前来源。
注意 freeze 只验证 minimum_samples_per_action 的边界；逐 action 样本门由旧严格均值 fitter 检查，改接 joint 时必须显式保留。

SharedReplayHost 已持 CognitiveStore 和 FederationConsumerAccess，以 Replay purpose 读取真实共享源。
它检查 Decision 的原 support 绑定、真实 source relation，并在训练/发布/加载/预测边界复核共享源和 ledger。
发布使用真实 artifact owner，成功 ACK 不因之后 source 失效被抹去；失效后仍不得给出可用 handle。
新 API 不能绕开这些现有规则，也不能让一个“有非零 digest 的 caller map”获得 owner 合法性。
dataset_bound 的证据集合匹配只证明所给行的 membership；其 public row 数值和 next_state 仍由 caller 给定，不是本任务所需的 owner 导出接口。

## 3. 可安全实施的第一窄阶段

建议增加 owner_terminal 的小子模块，以公开的 owner-bound freeze/fit/evaluate 函数导出不透明结果；旧均值 API 不变。
子模块可读取父模块私有 FrozenTerminalCellV1 的实际冻结 plan/dataset/frozen_at，避免公开“可信 row”构造器或复制一套 episode/auth 校验。
Rust 子模块可访问父模块私有项的规则见官方 Reference；这是模块布局依据，不是本轮编译结果。[1]

入口只收真实 &LedgerWriter、实际 DatasetSnapshotReceiptV3、现有 terminal profile、明确固定的 η/目标语义和 now。
复用原 freeze，再逐 action 检查 minimum 样本数量、原 source cap、joint K≤1024 与 N≤16384；不扩大4096原事件限额。
同时保留当前 joint fit 的 |outcome.raw|≤2^32；原单位值超界须拒绝，不能为通过而缩放或截断原观测。
同一 episode 的 Decision/Outcome 真实来源关系必须随不透明 wrapper 保留。
joint source 当前单个 evidence_digest 指 outcome；wrapper 应另存原 Decision+Outcome 的 episode/两个 event digest 配对及完整 dataset。
若计算 pair digest，它是新派生身份，不能标成某条原始事件的 digest。

只把上述已导出的 target 作为观测 terminal 值；action 保持原 selected action。
next_state 可在这一明确 terminal 特例内部设为确定的 absorbing marker，continuation 内部固定为0。
该 marker 是终态边界的表示，不是声称 ledger 观察到了原 next_state。
必须排除尚有 completion payoff、未结费用或后续决策的输入，不能用0填补未知项。
原 Outcome.value 若没有“净 payoff”单位合同，不命名为含所有费用的 net reward；可直接命名为“固定η的观测 terminal 值经验 CE”。

内部调用真正 immutable joint fitter 和 count/N evaluator，保持样本原 count、reward、source 和 target η 位字。
η、unit/objective/run snapshot、终态边界规则、model/target/dataset 来源应有独立域标签并完整入身份。
既有 DENY_ALL、数值误差 None、总体误差 None 及 synthetic/qualification 含义不被 wrapper 自动提升。
fit/evaluate 均用实际 owner 再验冻结来源，并拒绝 now 早于 freeze。
生产入口不收 public prediction、任意外部 continuation map 或 detached estimate 作为 owner 批准依据。

对于共享来源，后续必须从既有 SharedReplayHost 的真实 read/permission/source-relation 路径调用，并保留其前后复核。
第一阶段只有 owner-bound API 与集成 fixture 时，应记为“owner terminal CE 接口已接”，仍不能记为“真实 daemon 已消费”。
第二阶段再让明确的真实 caller 消费该接口，并用真实拒绝/撤回/来源变更案例验收，避免将两个门合写为一个已完成门。

## 4. 必要集成验证与未解决的信息

下一源码阶段必须有真实 Generator/Observer/Evaluator 的 LedgerWriter fixture，不能手工伪造 receipt 与 numeric row。
成功案例对照从原 episode 得到的 action/value/整数次数，且用有方差终值使 CE 与旧均值不同。
必须捕捉交换 episode、冻结后 correction/撤回、pending/censored/future、不一致 unit/objective/action set，以及逐 action 样本不足。
必须覆盖4096原 source/1024 joint atom边界、fit/evaluate时再次复核、取消/失败不回传部分可信结果。
接 shared caller 时另验权限或来源 revision 变化，不改原 publication ACK 的事实语义。
这些是必要测试计划；本轮没有运行它们，也没有把普通单元 fixture 称为自然任务收益。

现有 Decision/Outcome V2 没有一般 next_state、Brownian innovation W、duration/reset 或逐步费用分解。
一般动态 critic 必须新增真实 observation/owner 合同后才能得到这些量。
非终态 C(S') 还需来自实际 artifact owner 的冻结 payload、确定的 evaluator/值域/单位及全域支持规则；
公开 FrozenJointEntropicTargetV1 构造器接受 map 的事实，只保证之后不可变，不保证 map 是已授权 critic。
现有 terminal policy artifact 不能仅换名称就变成一般 state-value artifact。
同一批样本经真实签名也不自动满足 IID、validation 独立、因果反事实或全局 policy improvement 条件。

## 5. main 009f 的窄差分

Git compare 的 merge base 是1c9bba2f4add855f5f47bde99d340bad3b7ab731，ahead17、behind0。
本轮审的是净差分3文件543新增/0删除，以及这3个当前文件全文；没有声称逐一审过17个 commit。
新增 ProviderTurnEvidenceSnapshot/read_provider_turn_snapshot 是有界、只读、单 SQLite transaction 的 coherent provider attempt 快照。
同一 transaction 读取两表高水位与原 authoritative intent/terminal decoder，精确 thread/turn 查询并按序列排序。
max_attempts 为1..1000，LIMIT max+1 探测超限并整体拒绝；不静默截短。
pending 保持 None；所有原 terminal kind 保留；高水位是诊断信息，不是 durable pagination/lineage token。
测试源码覆盖查询约束、整体超限拒绝、重开 pending、WAL 并发快照及 decoder 拒绝损坏；本轮没有执行测试。

这一增量没有改 owner_terminal/dataset_bound/shared_terminal_cell，也没有增加 learner consumer。
snapshot 的 Completed 不能直接充当 reward=1，pending/空结果不能充当零费用或未执行。
它尚缺 provider attempt→真实学习 episode/outcome/unit 的 owner 关系，因此不关闭 B1/B2 接线门。
可以作为后续真实 provider 观测来源的一项基础，但需显式绑定上节所有权与语义。
它也不改变当前工程 gate 的固定 e873 源身份，不能将新 main 的内容冒称已由那个 gate 测过。

## 6. 下一阶段验收名称

建议把下一任务准确命名为“owner-derived terminal empirical CE adapter”。
关闭条件是：实际 owner 事件导出、固定 terminal continuation、完整来源复核、必要集成测试及真实格式/编译结果均有原件。
daemon caller、总体自然收益、nonterminal joint NDU、CellUpdatePort/IndependentModulator 的实际共享训练更新仍各自保留 open。
本件只完成源码依据、最小设计与 main 窄差分；后续实现应另冻结 source、审阅与实际验证。

[1] Rust Reference, Visibility and privacy，实际读取 private item/descendant 与 re-export 规则：
https://doc.rust-lang.org/reference/visibility-and-privacy.html
