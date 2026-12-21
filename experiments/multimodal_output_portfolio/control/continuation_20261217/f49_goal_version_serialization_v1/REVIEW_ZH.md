# F49-02：goal 生命周期身份、共享锁与返回行一致性

## 交付状态

本包提供可应用的最小功能修复与普通回归源码。固定前像为 9b849ab60cb26677831b3fcac409317093e9585e。另对 ROOT 指定的 7e6060e2290d126527565933ba74a50836990ed0 逐目标读取全部原文字节：七个既有目标与固定前像完全一致，新测试路径不存在。这只说明本包八个路径的适用性，不迁移全仓审计覆盖。

作者仅做源码全文阅读、静态编辑、文本/哈希/补丁验算、正常不可变 Git create/fullfetch。没有执行 Rust、SQLite、fmt、clippy、项目测试或 H，也没有改工作树、分支、远端 ref。135 项元数据检查正常；它们不是编译或生命周期测试通过。P 已取得全部候选做独立审阅，其结论另存，不预填通过。

五个生产文件、两个既有测试文件的附加接线/回归、一个新测试模块，共八个目标；473 行新增、78 行删除，合计 551 行。所有旧测试正文及断言保留。为使审阅单位清楚，另外提供三个按顺序可应用的补丁，变更行数分别为 76、115、360；这是当前未运行 rustfmt 的精确文本数，格式化后的实际差分需 ROOT 另存。

## 原代码的具体功能缺口

原 tool.rs 的更新先调用 usage 记账 helper，再以 expected_goal_id=None 写终态。原 helper 只有在 progress_snapshot 返回正 token/time 增量时才取得 snapshot.expected_goal_id；零增量、无当前 turn 或 Plan mode 可以没有 snapshot。因此不能把 usage snapshot 当成 update_goal 的目标身份来源。

此外，helper 自己持有 progress-accounting permit，但返回后该 permit 已释放；工具也没有与 GoalService 共享 goal_state_lock。终态写入、metrics 前状态读取和当前记账清理之间缺少同一目标 ID 的完整约束。GoalService 和 runtime 的既有对应路径则已经使用 goal-state → accounting 顺序，且持久层已经支持 expected_goal_id。

state/runtime/goals.rs 的四个 update_thread_goal 分支及 update_active_thread_goal_status 原来用 UPDATE.execute、检查 rows_affected，再单独 get_thread_goal。即使 UPDATE 已有目标 predicate，第二个 SELECT 也不是“该次 UPDATE 实际写入的行”。返回值必须来自同一 SQL statement，才能把回复、事件及 metrics 指向准确的写入结果。

原 accounting 完成回执会不检查生命周期 ID 就重设 per-turn baseline、清 wall clock 或 budget-report marker；apply_external_goal_clear 也无条件清当前记账。正常 clear/new 后，旧目标的完成记录不应清除新目标拥有的状态。本修复只处理这类普通生命周期所有权，不引入权限、owner、sandbox、fence 或状态准入的变化。

原件依据：tool f15a5e90fbb4c870a30a5087f0cf354436aa58f3；API 149c95d0a1b1ddeaeea6fd6f735c441a71682da5；runtime 4f6547aca71ae4ad63cc7f1b5578f02bbb0c2971；accounting ea942ea15847310ac33cfef3d104e7e76a650491；state goals 59415536d35eba2b303c20ad5358df7633cfe7b3。全部已全文阅读，完整字节/SHA/Git 绑定见 READSET.json。

## 修改后的调用链

### 1. 从写入语句返回实际行

五个 UPDATE 语句增加原有九个持久字段的 RETURNING，改用 fetch_optional，再直接 thread_goal_from_row。全部 WHERE、SET、参数 bind 顺序和 budget/status CASE 逐字保持；无更新参数的只读分支也保持原样。

两个原 schema 与现有 goals schema 都以 thread_id 为主键；该 UPDATE 最多返回一行。当前文件中的 replace、insert、usage 和 delete 本已使用 RETURNING，修复不新增 SQLite 能力要求、不改迁移。

若没有匹配目标，仍返回 None。若匹配，返回的是写入那一行的记录；其后另一合法操作可以改变数据库，但不会把本次返回值换成另一个 goal 的记录。

### 2. 工具复用真实 runtime 的同一锁

三个 GoalToolExecutor 构造函数接收真实 Arc<GoalRuntimeHandle>，从它派生 thread_id 和 accounting_state。extension 的三个调用统一传 Arc::clone(&runtime)，避免以相同 thread ID 另造一把不共享的锁。runtime 本身不持有工具，故这里没有新增 Arc 循环；原 thread-stop unregister 行为不改。

create 与 update 都按既有 goal-state → accounting 顺序取得 permit，持有到本次状态/记账修改、同步事件构造和返回完成。usage helper 改为使用调用者已经取得的 permit，不再重复获取同一把 accounting semaphore。原 runtime 的常规 progress 路径只取 accounting permit，不会在持有它时反向获取 goal-state permit；本变更没有增加反向锁序。

update 在等待共享 permit 前单独读目标 goal_id；此步骤独立于是否有 usage delta。取得 permits 后先确认目标仍在，再只接受同 ID 的 usage snapshot，读取同 ID 的 previous_status，以 Some(expected_goal_id) 写终态。若目标已 clear/replaced，则返回普通 RespondToModel 错误。最终 reply、analytics/metrics 参数和 event 都使用 UPDATE RETURNING 的同一行，turn_id 在清理前捕获。

这些约束绑定的是现有 goal_id 所代表的生命周期身份。正常 objective 编辑通常保留 goal_id，仍可在同一个 goal 上继续更新；本包没有新增 objective/status/updated_at 的 revision CAS，也没有改变请求 wire schema。

### 3. 记账清理只影响仍属该目标的字段

新增 crate-private clear_active_goal_if_matches。per-turn active goal、wall-clock active goal、budget-report marker 分别比较自己的当前 owner ID，只有相符才清理。tool 终态与 external clear 都传入它实际完成的 goal ID。

mark_progress_accounted_for_status 也分别检查 turn 和 wall-clock 的 owner，才应用 snapshot 的 token baseline/time/清理；idle receipt 同样检查 wall-clock 与 marker。已经换成新目标的字段保持原样。Plan-mode 的原主动清理入口不改。

这不依赖“零 usage 不会出错”的假设，也不会将 Unchanged(Some(new_goal)) 当成旧 usage 已成功记到新 goal。旧持久层 expected-ID predicate 保留，helper 仍只对 Updated 分支发布 usage 成功事件。

## 五个普通回归

三个集成测试接在已存在的 goal_extension_backend Cargo/Bazel 测试目标下，复用真实安装的 extension、GoalService、SQLite runtime 与 RecordingEventSink；新模块单独文件，不复制大型 harness。

| 用例 | 验证内容 |
| --- | --- |
| zero_progress_update_returns_and_emits_the_same_goal | 不启动 turn，所以没有 usage snapshot；Complete 更新仍保持持久 goal_id，完整 response 和完整 event 对应同一行。 |
| terminal_tool_update_keeps_the_accounted_goal_and_budget_status | 正常 23 token / 20 budget；Blocked 请求保持原 BudgetLimited 规则，记账、终态回复、两个事件及 turn-stop 后持久行一致。 |
| clear_then_new_goal_keeps_old_receipts_bound_to_the_old_goal | 正常 public clear→set 新目标；旧 ID 的持久更新/usage 不影响替代目标，已完成旧 clear 的再次效果不脱离新记账，后续真实 usage event 属于替代目标。 |
| previous_goal_receipts_preserve_replacement_token_baseline | 已有 accounting.rs 组件测试目标；原正 usage snapshot 后换目标，旧 Active/Complete 完成记录不重置替代目标 baseline，也不清其 active owner。 |
| previous_goal_cleanup_preserves_replacement_budget_report | 合法类型的旧 idle 完成记录与 clear 只作用自身 owner；替代目标的 budget-report 去重标记保持，清替代目标本身仍可正常重置。 |

这五项是普通功能源码，没有网络故障、并发攻击或越权复现。idle 测试的时间字段是类型正确的保存回执夹具，不声称测量了真实 elapsed clock。异步集成测试对不可控的时钟字段使用实际持久行时间，验证目标身份、usage、status、budget、完整回复和事件的其余字段；不降低原业务门。

根 AGENTS 已全文读。Bazel defs.bzl 553–669 已核：tests/*.rs 建集成目标，tests/** 是 compile_data；goal/BUILD.bazel 已包含 src/accounting.rs。新嵌套测试由显式 #[path] 引用，无需新增 BUILD、feature 或依赖。测试尚未编译或执行。

## 静态验算与 ROOT 门

135 项文本元数据检查包含：八目标完整前后像、正常 immutable 回读、补丁精确正反重建、7e606 每目标身份/缺席、五个 SQL 的完整 SET/WHERE 和 bind 序列、目标 ID 与锁序文本、旧测试保留、精确模块接线及三个补丁的完整目标并集。此计数不包含科学计算或测试结果。

ROOT 应按 TARGETS.json 对隔离 checkout 做精确前像检查，顺序应用：

1. 01_state_returning.patch：持久更新返回同行。
2. 02_accounting_ownership.patch：旧回执所有权及两个组件回归。
3. 03_tool_goal_version.patch：工具共享锁/目标身份及三个真实集成回归。

可使用总补丁作一次完整应用，结果应与八个 proposed postimage 完全相同。不要覆盖其他已变化文件，也不要触碰当前运行中的工作树。

GATE.json 列出根 AGENTS 的现成 fmt、scoped fix 与 codex-state / codex-goal-extension 原测试命令。原 timeout、重试、skip、线程设置、权限及状态准入均保持。ROOT 独占实际执行，保留原 stdout/stderr、终态、格式化后像和失败；作者没有把相邻 Rust gate 的结果算成本包通过。

## 仍明确保留的边界

- 这是同 goal 生命周期的绑定修复，不是全部 goal 状态机的新原子协议。goal_id 内部 objective/status 版本没有新增 revision 字段。
- 延迟的 apply_external_goal_set 仍是既有后置效果 API；该回调的完整跨版本排序未在本包扩展解决。apply_external_goal_clear 的 owner 清理已收窄，但不声称所有异步外部 set 效果都被序列化。
- SQL UPDATE RETURNING 保证本次返回的是本次写入行，不保证之后数据库永不被其他合法写入改变。未参加共享 runtime semaphore 的直接持久调用也仍可能改变同一 goal 的后续状态；expected-ID predicate 防的是目标身份替换。
- guard 的 Rust RAII 在返回、错误或 future 取消时释放锁。本包未新增 durable outbox，也未证明“已提交 DB 修改与之后事件发送”具有取消原子性或恰好一次通知。编译与运行验证仍是必要门。
- 保留原权限、读取/创建资格、状态与预算规则；不把本地源码修复外推为所有 app-server/远端消费者已经部署。

## 可供 PR 使用的说明

Goal 工具此前将目标身份依赖于非零 usage snapshot，且终态更新未与 GoalService 共用同一状态锁。持久层在 UPDATE 后另查当前行，也可能把回复绑定到另一条后续记录。

该变更让工具从真实 runtime 取得共享 permit，独立捕获并贯穿同一 goal_id；所有相关 UPDATE 直接 RETURNING 写入行。记账与 clear 完成记录仅修改仍属于该 goal 的字段，并添加零 usage、预算状态和正常 clear/new 生命周期回归。ROOT 执行原生门前，验证状态为“静态候选，未执行测试”。
