# F21-01 CognitiveTestHost 启动任务持有者修复

## 结论与范围

固定基线 `9b849ab60cb26677831b3fcac409317093e9585e`，原 `test_support.rs` 为 Git `ac7ba596d49ed5fad98f7a33a9066e71a6ffddef`、12749 字节、351 行。本候选把同一个 CognitiveTestHost 提前到第一次 spawn 之前构造，并将两个 handle 在 spawn 返回后立即登记。普通错误通过统一的有限 join 观察路径退出；构造 future 被取消时，现有 Drop 机制也能看到已登记的全部 handle。

改动仅为该 doc-hidden qualification helper 与一个单独的普通回归文件。源后像 460 行，新测试 280 行，共 +448/-59，未新增依赖或 feature。没有修改正式 RuntimeTasks、authority/CAS/lease、memory 业务方法、运行资源、两处 READY_TIMEOUT=10 秒、control admission/readiness 条件、model config 或已有 home override。该文件本来在 lib.rs 中无 feature 门地编译；候选没有新增 authority 开关。

这是静态修复包，未执行 Rust/SQLite/项目测试、AST/import、H 或科学，未移动 refs。实际原 crate formatter、编译和回归仍由 ROOT 验证，本包不宣称 blocker 已运行闭合。

## 原失败区间与新持有关系

原函数先 spawn control、App Server，再经过 socket、mark_app_server_ready、client 构造和 control health 等错误/await 路径，最后才建立 Self。构造尚未成功时发生普通错误或调用者取消，原 Self::drop 无对象可供调用；局部 JoinHandle 丢弃也不是显式 abort。

现在 root 路径、store 强引用、token 和两个初始 None 字段先属于 host。control bind 仍在原条件下执行；每次 spawn 返回立即赋给对应字段，两次登记间不插入 await。成功只返回这个 host，没有第二套 token、重复 spawn 或脱离持有者的 handle。启动前的完整准备段 3018 字节、认知读写辅助方法段 3307 字节、配置辅助段 940 字节均做了逐字相等检查。

原 App Server 的 is_finished 分支只在已经完成的 handle 上 take 并 await；随后原退出原因进入统一错误清理。None 被诊断为“没有保留的 handle”，没有偷换成“从未启动”。

## 普通错误清理与取消要区分

finish_startup 对成功结果不做停止操作。对错误，先保存原 Box error，然后 request_stop 同时取消 token 并向两个已登记任务发 abort，再用同一个 Tokio deadline 观察两个 JoinHandle：

| 观察 | 对外错误诊断 |
| --- | --- |
| 没有保留 handle | NoHandle，不猜测是否曾启动 |
| Join 返回 Ok(Ok(())) | Finished |
| Join 返回 Ok(Err(...)) | 保留 worker error 文本 |
| JoinError 为 cancellation | 已观察 cancellation |
| 其他 JoinError | 保留 join failure |
| 观察 deadline 到期 | TimedOut，明确终态未观察 |

额外观察预算是一个共享的 1 秒 Tokio timer，不是每个任务各等 1 秒。这个预算只属于失败清理，不放宽原 readiness 判定或测试 watchdog。它依赖 runtime 能调度计时器，不能强制非协作代码停止，也不是 OS 级硬墙钟保证。

join 使用字段中 handle 的可变借用；只有已取得 join 结果才 take。超时时 handle 仍留在 host，随后 Drop 可再次请求 abort。清理 future 自身被取消时也没有先 take 掉一个仍未观察的 handle。资源字段在显式观察期间仍属于 host；其中 _root 本来就是 PathBuf，本修复不把它说成拥有外部 TempDir 的删除权。

新私有 StartupFailure 通过 StdError::source 保留原错误对象与类型，并在 Display 附带两个任务的独立结果。worker/join 失败不替换原启动原因；超时不被显示成成功回滚。普通 bind 前后错误可能在外层多一个 error context，调用方可沿 source 取得原错误。

Drop 本身不能 await；它只请求 cancel/abort。已返回 host 的 public shutdown 仍消费 self、await 两个 handle；只将两次 abort 提前到任何等待之前。Drop 的再次请求是幂等停止请求，不会重复 spawn 或重新消费 handle。并未声称这些操作验证了所有传递子任务或外部进程终止。

## 回归源码

新 `test_support_startup_tests.rs` 使用私有 host、普通临时 CognitiveStore 和受控 Tokio futures。没有调用真实 App Server、provider 或 Agentd 进程启动，也没有故障网络、阻塞线程或进程泄漏复现。它直接覆盖真实 finish_startup、observe_startup_task、Drop 与 shutdown；public start 的具体系统集成仍需要原 crate/native gate，不能把这些单元夹具写成真实进程集成已通过。

1. 普通 readiness 错误：保留 typed 原因；control cancellation 与已完成 App Server Err 分别被观察；任务 Drop probe 证明显式清理期间 host store 仍有强引用。
2. 构造 future 取消：分别登记一个、两个任务后在受控 readiness await 处取消；先确认 token 收到停止请求，再独立等待 task-future Drop 的 observation。后一观察与 Drop 本身的承诺明确分开。
3. 成功转交：readiness success 不停止任务，原 owner 被移动到 accepted host；消费式 shutdown 观察两任务结束，之后 host store 强引用释放。
4. 观察过期：只对协作 pending 夹具使用已到期的 deadline，确认没有 take 掉未观察 handle；随后普通错误清理正常 abort/join。没有制造长时间阻塞或放宽时限。
5. join failure：受控 task panic 只作为 Tokio JoinError 的普通单元结果；原 startup cause 与单独 JoinFailed 诊断都保留，不能返回启动成功。

这五项尚未运行。私有 helper 只供当前生产路径与同模块测试使用，没有新公开可绕过接口。没有为了测试改 HOME/CODEX_HOME，也没有执行原 home override。

## 静态验证与集成条件

已全文读取原 351 行、候选全部变化及新 280 行测试，检查 task 类型、scope、source error 生存期、共享 deadline、错误前后 Drop 顺序和取消期间的字段借用。两路径差分正反回放均与完整前后像相等。Cargo.toml 的 Tokio time/sync/macros/runtime 功能、tempfile 开发依赖和 BUILD 的源 glob 已读取，故不新增配置或依赖。

ROOT 应先核对目标前像，再独立审 PRODUCTION.diff 与 PATCH.diff，采用原 just fmt/just test 路径。源码正常编译、测试是否发现其他相邻语义问题、实际观察时间均仍是运行门禁，不能用这里的 metadata 检查代替。P 的最小设计作为发现来源保留；若独立 peer 尚未返回，不能声称 peer 已通过。
