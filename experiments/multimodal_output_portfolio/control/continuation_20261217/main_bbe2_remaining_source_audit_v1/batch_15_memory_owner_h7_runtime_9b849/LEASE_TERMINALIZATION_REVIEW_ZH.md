# 跨代恢复后普通租约终结：最小静态修复审阅

## 身份、状态与前提

固定 source commit：`9b849ab60cb26677831b3fcac409317093e9585e`。本文件是静态代码审阅和功能修复建议；没有复现、执行项目或运行测试。两个原文件均已全文读完并保留在 sources/，候选完整镜像位于 PROPOSED/。

| 文件 | 固定原 Git blob | 原字节 / SHA-256 |
| --- | --- | --- |
| codex-rs/hepta-memory/src/local_lease_outbox.rs | d03eba4c798aca46e143877ec2888d616b86f0d7 | 207567 / 259da5a1511f832352a911c6e89e986574b7ab9afcc0921dc257c411ea47f75e |
| codex-rs/hepta-memory/src/production_writer.rs | 589d2106f2706c6e9f1f23e624838c9396f63e95 | 158411 / de0ee572ffe173db402bac7856b77966fa688a3fc40f82bf5314f0285aba3299 |

当前部署或 ROOT 工作分支若这两个 preimage 不同，应先审实际差异再整合；不能盲目套用行号。补丁没有 Cargo/SQL/feature/profile 变更。

## 1. 精确正常调用链与失败原因

1. production writer 的 open 可在 predecessor lease 已过期时显式 terminalize 后接 successor（production_writer.rs:598–634）。
2. 普通未知结果恢复：successor.reconcile → local lease reconcile_with_payload。该方法要求当前 active fence，寻找原 admission；旧 admission 可以属于已 terminal 的 predecessor，随后写入当前 generation/token 的 reconcile 事件（local_lease_outbox.rs:2338–2537）。
3. inherited queued 路径：recover_inherited_queued 保留原 event/outbox identity；final-use 认证后才把 occurrence 标记为当前 fence 的 indeterminate，再进行一次目标 dispatch/observation，终结事件仍属于当前 fence（production_writer.rs:897–912,1328–1361,1457–1525）。
4. 正常 release 经 transition_lease，在同一个 BEGIN IMMEDIATE 中先 ensure_current_active，verify_event_chain，verify_outbox_chain，verify_event_outbox_pairing，然后 ensure_no_unresolved_outcomes（local_lease_outbox.rs:1297–1351）。
5. 原 guard 先删除旧 generation/token 事件（4325–4327），却用需要初始 admitted 的状态机重放剩余事件（4233–4237）。因此出现原 admission 已获完整链验证、局部 guard 却看不见它的矛盾。

这不是要求允许未经 admission 的事件。恰恰相反，修复必须让本来存在的 admission 继续参与校验。

## 2. 候选算法及不变量

设 E 是 caller 已完整校验、按链顺序给出的事件序列，G/T 是当前 generation/token。

- 对 E 的每个事件继续调用原 `advance_outcome_state`，得到各 occurrence 的最终状态 S；原 duplicate kind、缺 admission、terminal 后再追加等拒绝规则全部保留。
- 同时构造 H：E 中存在至少一个 generation=G 且 token=T 的事件的 occurrence 集合。
- 原有 excluded_occurrence 记为 X；只在 H\X 上检查 S 是否为 Queued 或 Indeterminate。若存在则维持原 IllegalTransition，普通 release/rollback 不进行。
- H 之外的纯历史 occurrence 继续沿用原资格范围；本补丁不让 successor 获得其处置权，也不把 untouched predecessor unknown 转为当前责任。

对无跨代事件的当前 occurrence，过滤前后参与重放的事件一致，结果不变。对含跨代事件的 occurrence，完整重放保留了合法前置状态；是否阻止终结仍由最终状态和当前 fence 是否实际触及它决定。对当前继承且仍 Indeterminate 的 occurrence，H 包含它，故仍拒绝普通终结。对已经 Committed/Rejected/RolledBack 的当前责任，S 是终态，故不被误判为 non-admitted 起始。

原代码已经在 verify_event_chain 中重放全部事件；再次重放不引入新的可信来源。新增 BTreeSet 保存当前触及的 occurrence 引用，大小至多为现有事件数，不添加无界扫描之外的新 I/O。不修改任何 admission、event、outbox、claim、operation、epoch 或 fence 的持久化格式。

## 3. 边界保持

- `ensure_current_active`、完整 event/outbox/pairing 校验和事务位置不变。
- predecessor terminal 条件、cross-generation reconcile 资格、inherited queued 的 claim/final-use 路径不变。
- expiry 仍是独立显式 quarantine 路径；此补丁不把普通 release 偷换为 expiry。
- 原 excluded_occurrence 仅由原 caller 使用，例外范围不扩大。finalize_replayed_occurrence 的 admission/receipt 检查不变。
- 不把 Unknown 转成 Committed/Rejected；不补发目标操作；不修改 authority verifier。
- 原错误类型、schema、序列号和公共 API 不变。新增的完整重放仍可报原 Corrupt；这是既有完整链校验的重复一致性要求。
- 当前 generation 未触及的旧未知结果仍不阻止 successor 的普通终结。这是保留原选择范围，并非新批准这种策略；若产品希望扩大责任集合，应另提政策变更。

## 4. 窄测试修改

`expired_active_writer_is_terminalized_and_successor_reconciles_unknown_effect`：

- 原 predecessor indeterminate 和 expired takeover 路径保留。
- successor 先合法记录 StillIndeterminate；release 必须返回 Local(IllegalTransition)，确认未知责任没有因修复被放行。
- 再记录 Committed；既有 status 断言保留，新增普通 release 成功断言。

`queued_identity_survives_owner_handoff_and_dispatches_once_under_new_final_use`：

- 原 target.calls()==1、原 outbox identity、attempt=2、generation=2 终局 observation 等断言全部保留。
- 在所有既有断言之后新增普通 release 成功断言。

两个测试原本就存在于固定源码；只扩展关键缺失结尾和未知态约束，没有加入外部服务或新的签名/授权路径。本交付没有执行它们。

## 5. ROOT 整合与验证要求

1. 在完整 Rust checkout 中校验两个文件的 preimage；当前 Library 的原件是审计快照，不是完整可构建 workspace。
2. 审查/应用 PROPOSED_LEASE_TERMINALIZATION.patch；由 `just fmt` 按仓库当前 recipe 格式化，记录格式化后的真实 diff。
3. 按当前 AGENTS 与 justfile 支持的方式使用 `just test` 选择上述两个已有测试、local lease 的 release/rollback/current-fence tests 及 production readback tests。不要用直接 cargo test 代替 required gate；具体过滤参数须以实际 justfile 为准。
4. 核对未触及旧代 unknown 的既有选择边界、当前 queued/indeterminate 拒绝、rejected/rolledback 终结、非法 fence/重复 admission/terminal 后事件仍被拒绝。
5. 若当前分支 schema 或跨代 contract 与固定 preimage 不同，先处理该兼容性差异。此补丁本身没有依赖变动，因此不单独触发 bazel lock 更新；ROOT 若同轮合入 Batch14 的 Cargo 变动，仍须在那个范围执行 `just bazel-lock-update` 并提交 MODULE.bazel.lock。
6. 实际执行回执、编译成功、测试结果和部署均由 ROOT 后续记录。本交付只证明字节、覆盖和静态推导完整，不能替代这些 gate。

## 6. 明确分开的另一个合同问题

source-target observer 的空行 → NotApplied 语义需要终止证据审阅，见 REPORT_ZH.md 的 F15-03。本补丁不调整该目标合同，以免局部状态重放修复混入未知结果终结政策变化。
