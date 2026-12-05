# E1 full-cut-01 三条测试增量独立审查

## 结论与精确范围

固定 full manifest 为 7,024 B、SHA256 `174a150c13245034950e294053f97eeeab47ccc84f39524b89f43420786e95f7`；完整六路径 patch 为 30,006 B、SHA256 `5fb765d45408d89bc5445f177dd08437337666533375299b5e5857be905cdbe8`。三件生产 after 全字节等于先前 production-cut-01，本审沿用已经完成的生产独审，不重算其资格。

全文读了新的 8,189 B persistence helper、完整 12,910 B transport test、完整 14,505 B memory test 与 NOTES；并核对实际父模块、原真实 Memory Fixture、原 production pause/save/ACK 路径。未发现新的确定静态阻断。所有测试仍 NOT_RUN；没有 Cargo、formatter、模型、工具或 SQL 执行。没有新增 test 函数，增加的是已有实际测试的可达 helper 与断言，不能将 helper 数记成 PASS 数。

从四件完整 before 独立重生 full diff，与冻结 patch 全等；在独立目录按零 fuzz、零 offset 重构六件 after，全部 hash/blob/size 匹配。三测试增量单独保存为 `TEST_DELTA.patch`，12,552 B、SHA256 `eb990edfae585442ee00e59337bfe0e766ffa58b0334d59e43086e791d80ae79`。

## 1. 真实可达路径，而不是未调用 helper

实际源码声明链为：`native_app_server` 的 cfg(test) 子模块 `tests` → `native_local_label_tests.rs` 的 `local_label` → `native_local_training_transport_tests.rs` 的 `fit_transport`。既有测试 `actual_two_local_states_reach_original_dual_fit_with_exact_source_and_model_use` 调用新 `memory_tests::persistence::PersistenceFixture`；`native_local_memory_tests.rs` 只增加两行 `#[path]` 与 `pub(super) mod persistence`，移去它们即逐字恢复整个原件。

`persistence` 是原 Memory fixture 模块的子模块，因此能够复用该真实 fixture 的 private fields、new、writer、capability 和 revoked verifier。`AfterPreparePause` 与 `persist_staged` 仅可从实际 `native_app_server` 后代范围调用；这与真实模块树吻合。`use super::*` 和明确类型导出使所读符号可达；这仍是源码可见性审查，不是 compiler/nextest 已发现该测试的证据。

transport 文件在 test attribute 之前的全部 bytes（原 parent head 和真实工具 helper）与 before 相同。整个文件仅有两条原代码行被替换：旧 `run_local_state_label` 调用名及其参数行；其它原行按原顺序保留。因而原 Native 结算、source/current、parent、teacher answer、输入 DTO、DENY_ALL、两次 provider 总数和 `exercise_distinct_training(&joins)` 的完整断言未被削弱。测试 body 不是整体字节相等，报告已明确这一点。

## 2. 两次真实路径与不同 owner 的提前拒绝

原循环仍只有 Primary/Backup 两个 episode。实际学生 ThreadStart 继续使用原 local environment、ReadOnly sandbox 与 real Agentd control；读取的是各自真实临时文件。原 helper 验实际 execution thread/action/exit、Observed state 与不同 digest，之后由 Agentd 返回 private source。标签仍来自两次明确 mock provider 的 final-answer stop，不是从答案反推候选权重。

新增 foreign writer 使用不同 AgentId 的独立实际 Memory fixture。它只在第一个实际 source 上尝试一次新库方法，预期在 reserve 的 owner 比对中拒绝，并检查没有 Native journal record。随后原 provider count 断言仍须为 case，结尾总数仍须为 2。该调用没有新增 FinalUse claim；原独立 issuer 参数仍为 2。其可执行行为尚待原生测试，不以源码期待冒充已经观察到零请求。

两个成功调用改为 `run_local_state_label_and_save`，显式提供同一个 cap=2 owner。原 teacher outcome 从保存 wrapper 的 Arc 取出；丢弃 wrapper 后原全部 Native/join/DTO 断言继续运行。保存 helper 还检查实际 Memory 文档中的完整 output JSON 与原 Native output 相等、teacher action 来自真实 join、query 给出原 ACK，并以 `Arc::ptr_eq` 核对 resident 持有的是同一原对象。

## 3. ACK 与 cancellation 的优先级

`committed()` 先检查真实成功写入的 source/query/Memory/ACK，再记下 writer recovery anchor。随后对同一已提交 source 使用预先取消的 token，走真实内部保存封装。生产 select 的取消分支先就绪，但同 Entry 锁下能够读到已观察 ACK，测试要求返回 CommitObserved 和原 ACK，anchor 不变。

这一用例检查已知 commit 不被 cancellation 文案覆盖；没有构造 fake ACK，也没有要求重新写入。它不覆盖“DB 已提交但 ACK 尚未到达”的情形，后者仍只能保留 SubmittedUnknown 并等待原 query。

## 4. 预留与旧 stage 混用的状态推演

新 helper 使用原两份已取得的私有 join 和同一实际 writer，但创建独立 cap=2 SourceOwner 来隔离 resident 计数。顺序为：

1. 两个 reservation 占满，旧 stage 新 row 被拒绝。
2. 只 Drop 第一份未消费 reservation，旧 stage 可放第一条 row，native_outcome 仍 None。
3. 另一份 reservation 仍占额度，旧 stage 第二条 row 被拒绝。
4. 第二份 reservation stage 第一条已有 row：附加原 Native Arc、返回同 row，不另占 Entry。
5. 再次预留后 stage 第一条仍返回同 row、保留第一个 Arc；随后只可再容纳第二条 row。
6. 满容量后新 reserve 拒绝，旧 stage 同 row 仍可读取，最终 Entry 数恰为 2。

这与生产不变量 `entries+reserved≤2` 的各转换相符，没有用人工拼造 join 或绕过原 private source。测试没有宣称跨多个 SourceOwner 的全局上限；这一点与生产合同一致。

## 5. Future drop 的确切 cut

drop 用例另建一份真实 Memory store，避免与先前两个已提交 row 或原 training fixture 相互干扰。它先以真实 reserve.stage 保存原 Native Arc，随后把 `persist_staged(..., source, ...)` 放进真正 `Box::pin` future。cfg(test) Notify 只位于原 `source.prepare().await` 成功之后、原 `source.save().await` 之前。

测试必须实际 poll 该 future 并观察 entered 通知；如果保存提前完成，分支直接返回错误。随后 Drop boxed future 和其 move 进去的 source 参数，从持有的 SourceOwner 的 entries 重新找同 row，并检查 Native `Arc::ptr_eq` 与 phase=Prepared。这确实检查 await/drop 后 resident 的强引用保留，不是只丢一个 `Pin<&mut Future>` 而留下原 future 活着。

与此同时，外层仍持有原 Native Arc 用于比较，这不损害测试目标：Entry 的 `native_outcome()` 必须返回该对象，source 也必须从 owner 列表找回。这个控制不模拟进程崩溃、任务 panic、SQL late commit 或原 teacher 方法未返回 join 的取消；这些没有被算入覆盖。

## 6. SubmittedUnknown、query(None) 与没有重发

经过上述 pause 后 query 已经固定、save 尚未运行。测试重新从 owner 取 source、记录 query 和 recovery anchor，然后让真实测试 verifier 拒绝。再次调用原保存封装时，prepare 使用原保留 query，save 设置 Submitted 后进入真实 sealed writer，后者当前权限检查拒绝；预期结果为 `Interrupted(SubmittedUnknown, Rejected)`，原 Native 仍 succeeded、同 Arc、无 committed。

随后恢复该明确 test verifier，原 query 必须返回 None，phase 仍 SubmittedUnknown。再次 save 必须拒绝，prepare 必须给出原 query，writer anchor 必须保持未写前值。这组断言证明该明确权限错误路径的“不因查无记录而重发”合同；它不证明未来没有晚到提交，也不将 query(None) 当作重新取得执行权。

辅助保存生命周期测试没有再次调用 teacher 或工具，也不提供新 training row。原 `exercise_distinct_training` 仍使用其原独立 Memory/Replay/ModelUpdate fixture；因此不能说新 E1 保存自动授予了 Replay，或同一实际存储实例已经被默认产品安装为 trainer 输入。

## 7. 仍需组合验证的边界

真实 transport 场景继续依赖 Agentd spawn/current-generation 的独立修正和全部 L1/L2a/L2b/L2c/D 层；E1 不包含那条 generation 修复，也不能从本次源码审继承全组合 native 结果。原另一个四 episode/三回复场景没有在 E1 覆写。默认 CLI、live capability 的跨进程 bootstrap、实际 production ModelUpdate issuer 和无限 resident 回收仍 OPEN。

原 Data/FinalUse/Memory 权限 fixture 是测试专有来源，不是生产授权服务。两次 mock stop 标签与 retention 数值改善不能证明任务效用、teacher competence 或实际用户任务成功。

**审结：三测试增量与固定生产片的实际接口和声明预算相符，所读范围无新确定静态阻断；源定义可进入 sole 原资格流程，所有实际执行与 nextest discovery 仍 NOT_RUN。**
