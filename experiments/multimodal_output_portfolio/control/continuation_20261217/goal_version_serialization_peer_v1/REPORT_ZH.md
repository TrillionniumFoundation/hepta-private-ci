# F49-02：目标身份、锁顺序与返回行的独立静态复核

## 结论与适用范围

对作者包 `7c81ebff942afd4ce822035b186b91d2bd8203f2` 的八个目标、三个有序补丁及实际调用链完成独立静态复核。就本次明确修改的目标捕获、同行 SQL 返回、Updated accounting 收据和 clear 回执而言，未发现要求撤回八个候选源的阻断。ROOT 可以继续原生编译和原测试门；本报告不是这些门已经通过的回执。

必须保留两条未闭合边界：外部 set 的后置效果没有按当前数据库 revision 重新验收；idle accounting 的 `Unchanged` 分支仍可无条件清除当前 wall-clock owner。不能将本次修复概括为“所有旧收据和所有迟到回调均已隔离”。

本复核没有运行 Rust、SQLite、项目测试、科学代码、H 或 Git ref 操作。独立纯文本元数据验证正常完成 **3,595 项检查**，只核完整字节身份、正反补丁、构造闭包、SQL 文本和测试接线；作者原有 135 项元数据检查没有被当作测试成功。所有交付为正常 Git 不可变对象；本地精确文件尚未落盘。新增全仓覆盖信用为 **0**，不改变 ROOT 已正式接受的 B36 覆盖。

## 输入与阅读边界

固定源码前像为 `9b849ab60cb26677831b3fcac409317093e9585e`，全树清单 `dd2065c4d76fe919e0f649046336ae1fd76b380a`。作者另声明在 `7e6060e2290d126527565933ba74a50836990ed0` 核过七个同字前像和一个新路径缺席；本次元数据对固定全树前像独立复核，不将该声明扩成当前 main 的整体覆盖迁移。

八目标 postimage、全部七前像和三份补丁都已正常完整 Git 读取并校验。阅读覆盖四个生产模块 tool、extension、accounting、runtime 全文；state/goals 的全部生产实现、原相关正常回归；新测试全文、accounting 测试全文；原 backend 测试的模块声明、实际 harness、事件观察器与相关旧回归。不把未重读的其他旧测试正文声称为本轮新增全文审阅。三份补丁全文已读，因此全部变更行都在复核内。

另完整读完固定 goal crate 的其余八个源码文件、原 app-server thread_goal_processor、GoalService API、idle continuation、行转换及两个当前 goals migrations；Bazel macro 按真实相关完整段阅读。READSET.json 给出精确范围。accounting 181–360 的一次显示截断保留为零信用，后以 181–270 和 271–380 两段补足；没有复造原工具回执。

## 1. 三个实际构造共享同一 runtime

固定 `codex-rs/ext/goal/src/` 一共十二个源码 blob。完整文本检索和对应语义阅读确认，GoalToolExecutor 的三个实际工厂调用都在 extension.rs 430、437、445 行；分别为 get、create、update，第一实参全部是从 thread_store 取得的同一个 `Arc::clone(&runtime)`。[S1][S2]

tool.rs 78–138 三个工厂将该 Arc 保存在 executor，同时从该 handle 取得 thread_id 和 accounting_state。没有为 Tool 新建第二个 semaphore 或第二份 accounting。GoalService 注册表保存该 runtime 的 Weak；注销按指针身份比对，原注册/注销行为未改。GoalToolExecutor 是 crate-private，tool 模块私有；十二源没有可执行 include!，没有漏掉另一个公开构造器。Clone 保留共享 Arc，不产生独立锁。

这证明的是同一个已注册 runtime 实例内的接线。没有证明跨进程、被替换的 runtime 实例或直接访问 GoalStore 的所有调用者都服从同一锁。runtime 仅持有 Weak<ThreadManager>，本改动也没有建立 runtime→tool 的反向强引用。

## 2. 写路径保持 goal-state → accounting 顺序

create 先获取 runtime.goal_state_permit，再获取 progress_accounting_permit，随后执行原 insert、preview、accounting 标记和同步事件构造。update 在零 usage 也可能发生的情况下，先独立从数据库捕获目标 goal_id；再按同一顺序拿两个 permit，锁内重新核该 ID，调用不再重复拿 accounting permit 的私有 helper，最后以同一 expected_goal_id 写状态。[S1:187–369]

update 的 turn_id 在 helper 可能清理 active state 之前捕获，因而最终正常事件仍保留该调用的 turn 归属。未把零 usage 解读为“没有目标身份”；无匹配目标仍按原错误返回，不改预算或状态准入。

GoalService set/clear/flush 先拿 goal-state，再由 prepare_external_goal_mutation 进入 accounting。runtime 的普通 accounting 路径只拿 accounting，不在该持有范围内反向拿 goal-state；stop_active_goal_for_turn 先拿 goal-state 后调用 accounting。新 Tool helper 本身不再 acquire accounting，避免重复获取自己已持有的单许可 semaphore。[S3][S4]

这不是所有异步生命周期的全局串行化证明。on_turn_start、restore_after_resume 及延迟 apply_external_goal_set 还有原来的独立责任范围。API set 的 accounting permit 在 prepare 返回后释放，goal-state permit 持续到 set 返回；数据库调用、当前 goal ID 与后置效果之间的不同生命周期必须分别说明。

## 3. RETURNING 的精确作用

state/goals.rs 的 update_thread_goal 四个有写入分支和 update_active_thread_goal_status 共五个 UPDATE，均从 execute 后另行 get 改为同一条 UPDATE 的 RETURNING，使用原 ThreadGoalRow 转换器。独立文本检查确认五个 SQL 的 SET、WHERE、状态条件和全部 bind 行保持原字；仅追加相同九列返回投影。[S5:271–511][S6]

因此函数返回的是该次匹配写入所产生的行，而不是一个稍后 SELECT 可能观察到的另一行。目标不匹配时 fetch_optional 返回 None。没有字段变更的 update 分支仍只读取，但新增 expected_goal_id 过滤；这不是声称读取分支执行了 UPDATE。

当前 goals schema 以 thread_id 为唯一主键，拥有返回投影的全部九个字段；本仓原 insert/replace/delete/account_usage 已经使用 RETURNING。本次没有新增 schema、迁移或 SQL 方言依赖，也没有删除原预算逻辑。例如 BudgetLimited 收到 paused/blocked 请求仍保持 BudgetLimited，原增量记账和 expected_goal_id 条件不变。旧 state 单元测试正文逐字不变。

RETURNING 只解决“返回哪个写入行”。它不承诺该行返回之后不会再次变化，不提供 goal objective/status revision CAS，也不把数据库提交和外部事件发送变成同一事务。

## 4. 旧回执所有权：已修内容与保留分支

accounting 的新 clear_active_goal_if_matches 对当前 turn owner、wall-clock owner、budget-report owner 分别核对 supplied goal_id，然后只清除仍匹配的字段。mark_progress_accounted_for_status 在 turn owner 匹配时才改 token baseline，在 wall-clock owner 匹配时才推进/清除时间基线；mark_idle_progress_accounted_for_status 同样保护 wall-clock 和 budget-report owner。runtime 的 apply_external_goal_clear 使用新条件清理。[S7:196–310][S4:235–248]

这修复了“已经完成的旧 clear / Updated usage 收据回到组件后改写替代 goal 状态”的特定路径。精确边界如下：

| 保留事项 | 真实位置与含义 |
|---|---|
| Unchanged idle 分支 | runtime.rs 588–590 仍调用 reset_idle_progress_baseline_and_clear_active_goal；accounting.rs 312–317 无条件重置 wall-clock 并清 budget marker。这个方法不受本次新 owner guard 保护。若已有未按 accounting permit 串行化的生命周期改变 owner，不能宣称旧 Unchanged 收据也隔离。 |
| 延迟外部 set | API set 返回即释放 goal-state；app-server 还要 await rollout 持久化、响应和通知，之后才调用 outcome.apply_runtime_effects。runtime.apply_external_goal_set 使用旧 outcome，未重新验收当前数据库身份/revision。 |
| 同 ID 的后续变化 | goal_id 是目标生命周期身份。修改同一目标的 objective/status/budget 通常不换 ID，故“ID 相同”不能验证后置效果仍最新。重复 Active 效果还会调用当前 turn baseline 重置。 |
| 后继锁修复边界 | 不可直接在 apply_external_goal_set 中持 goal-state 调 continue_if_idle；idle_continuation.rs 118 会进入 continue_on_thread，而该函数再次获取同一个 goal-state semaphore。必须在后继设计中处理释放与再验收。 |
| DB 与事件取消原子性 | await 可能在数据库成功之后、baseline/事件完成之前终止；本批没有持久 outbox、重放或完整取消原子性协议。未把锁守卫等同于事务完成。 |

上述均按源码定位，没有运行并发复现、网络操作或恶意输入。作者已在原 REVIEW 保留延迟 set 的边界；本独立复核补充了 Unchanged idle 具体分支及续行重新拿锁的位置。它们需要后续普通功能任务，不能在本批“闭合全部状态同步”一项下勾选。[S3:144–286][S8:151–219][S9:23–118]

## 5. 五个新增正常回归的准确含义

| 回归 | 实际调用与断言 | 不应外推 |
|---|---|---|
| zero_progress_update_returns_and_emits_the_same_goal | 通过真实 install_with_backend、真实 SQLite、实际 Tool handle；无 turn/no usage snapshot 时仍完成持久目标，核持久行、完整协议响应及事件字段。 | 没有控制一个并发替换窗口，也不证明 app-server 网络链。 |
| terminal_tool_update_keeps_the_accounted_goal_and_budget_status | 实际 turn usage=23、budget=20；blocked 请求仍返回 BudgetLimited，持久行/响应/两事件一致，随后 turn stop 不再改该行。 | 不放宽原预算，不把时间字段动态取值当 elapsed-time 精度验证。 |
| clear_then_new_goal_keeps_old_receipts_bound_to_the_old_goal | 正常 public clear/new，确认新 goal_id；再次消费已完成旧 clear，旧 ID 的数据库 update/usage 不改新行，新正常 usage 仍入替代目标。 | 没有覆盖延迟旧 set；没有证明任意重复事件 exactly-once。 |
| previous_goal_receipts_preserve_replacement_token_baseline | 组件层旧正 usage snapshot，在替代目标建立新 baseline 后分别消费 Active/Complete 旧收据，核新 ID、usage 与 pending delta。 | 不等于全部同 ID revision 或所有 turn 生命周期证明。 |
| previous_goal_cleanup_preserves_replacement_budget_report | 组件层 typed idle receipt 和旧 clear 不清新 budget-report owner；清自己的 ID 仍恢复可报告状态。 | 固定 time_delta=1 是 typed fixture，不是时间测量。 |

这五项全部只做了源码复核，尚无本 peer 自己运行的测试。三个扩展测试使用的 harness 真实注册 contributor 和 GoalService、持有真实 StateRuntime；ThreadManager 为 Weak::new，因此不启动真实 live CodexThread、网络 app-server 或模型。协议 ThreadGoal 不公开 goal_id；测试对持久行检查 ID，对响应/事件检查实际公开字段，不应说协议增加了 ID。[S10][S11]

Cargo 保持原 lib test=false；两个既有 integration targets 仍承载全部新增回归。backend 父文件仅增加一个三行 module 声明，新子模块路径正确。accounting integration 原来就通过 #[path] 读取生产 accounting.rs，BUILD.bazel 的 integration_compile_data_extra 已覆盖它；defs.bzl 的 tests/*.rs 和 tests/** compile_data 已覆盖新嵌套文件。没有 Cargo、锁、feature、BUILD、timeout、retry 或 skip 改动。[S12]

## 6. ROOT 验证与发布建议

八个候选可以按原前像/后像合同继续 ROOT 的 just fmt、scoped fix/Clippy、codex-state 和 codex-goal-extension 原门，保留任何实际失败及格式化后字节。本报告不改 ROOT 已应用的文件、工作树或原 gate。

独立元数据结果为 `PASS_METADATA_ONLY`：八目标正反 patch 全字一致，三份有序 patch 与 combined patch 的逐文件部分相同，七个原前像匹配固定树，新测试路径原来缺席；五处 UPDATE 原 SET/WHERE/bind 不变；旧 state/backend/accounting 测试保留；三实际构造全部共享 runtime。源码语义结论与这些机械检查分别记录。

当前可关闭的是本批有限范围的静态 peer。不能据此关闭延迟 set/revision、Unchanged idle、跨运行实例串行化、DB/event 取消原子性，或将本修复当作 encoder→NDU→数值权重的模型产品接通。

## 精确源码身份

| 编号 | 路径/材料 | Git blob |
|---|---|---|
| S1 | proposed codex-rs/ext/goal/src/tool.rs | e2489424a20b055c1f99701d22bf1199d2d5ca9a |
| S2 | proposed codex-rs/ext/goal/src/extension.rs | 9e6d5aee31e12e05b51ed09b05d1656d7e1e2f70 |
| S3 | original codex-rs/ext/goal/src/api.rs | 149c95d0a1b1ddeaeea6fd6f735c441a71682da5 |
| S4 | proposed codex-rs/ext/goal/src/runtime.rs | 24cdb5f000ab7d8e1152cc697c7ed35741fbe2af |
| S5 | proposed codex-rs/state/src/runtime/goals.rs | 5aea7ad261c23769269b1023ca1444073f60473a |
| S6 | original codex-rs/state/src/model/thread_goal.rs | a785ff8f49092f1440f4b0186a9e4fb8ff9d969e |
| S7 | proposed codex-rs/ext/goal/src/accounting.rs | 45275eecc486b44c817392336084968a0706eda3 |
| S8 | original app-server/src/request_processors/thread_goal_processor.rs | 83b7e414b06a037dadb864afccf95246bfdc0e85 |
| S9 | original ext/goal/src/runtime/idle_continuation.rs | 8e044f5f929215a28d28a447bfb2bb9b06b0557c |
| S10 | proposed goal_extension_backend/goal_version_updates_tests.rs | 93791100d26989c1f3ddcdc4f8f5e55a3e0de33c |
| S11 | proposed backend parent / accounting tests | 54e1948b5d243a5d8a5e368a1157bfaed2742aec / 9190214752b4dc83c9e4492b1d47876628f3d75f |
| S12 | original goal Cargo / BUILD / root defs | 9611565427ae17a4de01e77734842b5547c0cf46 / 42f2d430e953cf4435db29224e369993afe82134 / 2192bc6d945bf42bf02393d4d196ab0817760226 |

所有身份可用正常 GitHub blob API 回读，例如 [S1 完整原始对象](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/e2489424a20b055c1f99701d22bf1199d2d5ca9a)。SOURCE_IDENTITIES.json 保存逐件 bytes/SHA256/Git 和读取性质；READSET.json 不把搜索命中或截断内容当全文阅读。
