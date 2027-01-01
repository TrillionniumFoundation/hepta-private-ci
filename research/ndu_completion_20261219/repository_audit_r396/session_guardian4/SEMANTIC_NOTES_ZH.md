# Session owner 全文语义审阅

## 来源、范围与结论

完整文件 codex-rs/core/src/session/mod.rs；固定基线 85f378d4738b655294ff3b31647a2817ba87232c；blob 5bdd0b54c0ac7c1ca98edbfaf901630df7528545；215740 B / f0e21ad41e320e6f9126a07960143f37a02f471e8aa731e9123d30a11e3c458c。连续语义阅读 1–5414 至 EOF。固定 main 57c7b86a93a38bf70923f0cdc548aec957c2a6b6 的对应文件 OID/大小/全文 SHA 全同；只说明这个文件相同，不能扩大为该 main 全仓已审。仅新增 1 canonical 源文件；其他模块、外置测试、current 身份和数学支持均零新增信用。

本文件实际连接 Session 创建、提交、事件、历史、工具审批、step capture、恢复标记与 usage。没有在此文件直接完成 HCSN/NDU 训练或把 token 估计自动转成 NDU 费用。本批没有新增已闭合 P0/P1。下面保留真实取消/持久化边界及既有反证，不从单个 await 或 unbounded channel 推定事故。既有 Completed 计账及 exec-policy owned-worker 义务不重复报新。H/Rust/model/provider/普通 refs 均零；测试定义不是 PASS。

## 1. 创建与提交（381–1011）

SessionIo 独立保存 submission sender、event receiver、status watch、共享 completion；SessionSpawnArgs 明确传入配置、auth/model/exec-policy manager、resolver、store、扩展和时钟。对象内部资格仍属其各自合同。resolve_multi_agent_version 让 inherited Disabled 优先；恢复/分叉历史与新线程走不同 recorded/inherited/legacy V1 分支。

spawn 忽略非法父 W3C trace；submission channel 既有容量512，event channel 为 async_channel::unbounded。后者是局部无界缓冲事实，不是已闭合的持续生产/断消费泄漏反例。guardian 默认规则与普通继承/读取分开；加载错误与迁移 warning 也分开。根线程与非根模型刷新分别 online/cached，默认回退受条件限制。AutoReview 强制策略还检查 requirements，并非任意放宽。base instructions、dynamic tools 和历史优先级独立；环境选择先验证，Session::new 成功后才 spawn submission_loop，未由此证明 constructor 的所有子资源生命周期。

submit 等 bounded send，关闭为 InternalAgentDied。submit_turn_input 入队后丢弃 oneshot 等待方不撤回输入，这是明确语义。shutdown_and_wait 容忍 InternalAgentDied 后仍等 completion；session_loop_termination_from_handle 仅 await handle、忽略其 JoinError，所以证明终止而非成功/无 panic/持久化。是否需要更强回传须查调用合同，不直接登记新 P1。

## 2. 配置、网络、恢复候选（1054–1470、1835–2158）

managed proxy 计算 exec-policy 与 spec，失败 warning/返回和已有/new/none proxy 分支不同。refresh 由专用 semaphore 串行；settings 在 state 内验证并提交，释放后才 await 网络刷新。因此不是跨配置/proxy 原子事务；实际有效约束必须继续沿 executor/proxy 查，不能直接称权限漏洞。

recovery_epoch_if_idle 核 feature/shutdown/terminalization/active。consume_recovery_candidate_for_mutation 要求 active lock，先写 Unready，再按 epoch/failure generation/身份复核和清候选。reserve_history_mutation_if_idle 再核状态后留下 ActiveTurn；注释要求 caller 每个 exit 清 reservation，不等于自动 RAII 已证明。flush/materialize 错误增加 failure generation；warn 包装不代表已持久化。

settings preview 只读；runtime config 重载指定用户层及 MCP/auth，保留 override。refresh_hooks 锁外构造后重新锁定，Arc::ptr_eq 复核原 config 再发布，是明确 stale-publication 防线。同步读文件/TOML 若失败 warning 返回；本批未证明输入大小/负载反例，不仅凭同步 I/O 报新资源问题。

## 3. 初始历史与媒体重建（1482–1796）

新/清空 session 延迟初始上下文到实际首 turn。resume 先 ThreadHistoryBuilder；恢复候选保存 fingerprint/replay/epoch/failure generation。关闭 feature 仍处理已有恢复权并在相应路径先写 tombstone。fork 补缺失 ID，不把父恢复权限直接转给子；Referenced 的 inherited_item_count 依赖外部复制合同。需 reset 的分支严格写标记/历史后才构造成功；其余 materialize/flush 的 warning 不可合并成全 durable。

apply_rollout_reconstruction 重备媒体，不把派生 resize 通知改写原 rollout，以一对一 assertion 对齐 items 和 sidecar；随后装入 annotated history/world-state baseline/compaction windows/settings。这里是身份与重建合同，不是自然媒体质量结论。

## 4. 事件、父通知和 handoff（2171–2474）

send_event 对 Error 先存 terminal error，后续原始发送、父完成通知、realtime 和 legacy 顺序有别。raw pipeline 是 MCP 观察→best-effort persistence→trace→deliver；deliver 先 status watch 再 channel send，receiver 关闭记录并丢弃投递。不能把这些当单个 durable commit。

父通知只处理 MultiAgentV2ThreadSpawn 的对应终态，按 terminal_error.take 判 status，计算 parent path，消息 trigger_turn=false；成功交付才 trace，失败 debug。take 后的 await 是否导致必须重试的完成通知丢失，还需要真实 task terminalization/取消合同，本文不声称已证明可靠消息或事故。realtime started/delta/completed 回退及 TurnComplete 清理有实际分支，其他生命周期在相关模块，零额外信用。

## 5. Tool/permission 的状态与作用点（2529–3340）

exec-policy persistence 委托已知 manager，既有 owned-worker 后继另封。network amendment 共用 refresh semaphore，规范化 approved host；有 proxy 时运行时作用→同步 on_policy_applied→后续持久化 await。无 proxy 的回调顺序不同，说明作用与保存需要分别记账，不能把 callback 叫法当跨对象原子成功。

command/patch 先在 active/TurnState 下注册 oneshot 再发事件；shutdown/terminalization 拒绝，重复 key 警告，receiver 取消按原结果返回。command 用 approval_id 或 call_id；user-input pending 用 sub_id，不能混为同一命名空间。

permissions 的 Never/禁 Granular 返回空 Turn；核 active/current/cwd。guardian 分支取消优先，并把 asked∩granted 规范化，保存 originating TurnState Arc，再确认 current 才放 turn grant。普通 pending 同样存原请求/环境。notify 在锁内移除、规范化后按原 TurnState/session scope 记录，strict AutoReview 的 Session 有单独空 Turn 处理。取消按 call_id 清当前 active pending；若要证明误删后继同 key，需先闭合 task handoff/fence，不能只凭 key 可复用判断。

## 6. 历史、实际 capability capture 与模型上下文（3341–4165）

prepare_items_for_history 处理 image budget/resize、audio、缺失 stamp 和 ID，保留已存在 ID。LocalImagePreparation::Defer 与 text/image/audio metadata 留真实输入语义。record_prepared_items 先内存 history，再 analytics、尽力 rollout、pollution、raw event；world-state step 用同一对快照构造 diff/patch，按 conversation/baseline/patch 顺序存。compaction replacement 区分内存替换、Compacted、full baseline 和 TurnContext，保留 window/checkpoint 并排 Compact hook。这些不是跨内存/文件/事件掉电原子事务。

capture_step_context 是前一 capability6 的真实消费者：刷新已选环境 readiness、agents-md 和 roots，executor discovery 经取消包装，受限上下文有回退；ExtensionData 绑定 roots/discovery/sandbox，合并 MCP/recommendation，构造 router，再给 StepContext 该次环境/模型/策略。实际能力还须 policy/router 接合，不只是声明。agents-md 局部没有同样 .or_cancel，仍须结合外层 task 才能判生命周期，不新报泄漏。

上下文合并贡献者、插件、auth、模型和世界状态。TokenBudget 的 thread_hint/note 受 feature、模型 context、HeptaGovernance 与 active policy 约束，是 metadata hint，不是预算账本、native 计量或 NDU utility。role/指令的构造是受审产品数据，不能当本审计指令。实际 infer/train/费用仍须其他调用模块证明。

## 7. 恢复持久性与代次（4167–4894）

best-effort append 失败记 failure generation，无 LiveThread 为 no-op；strict append 要求 LiveThread、append+flush 成功。persist_turn_recovery_state 的正标记要求 fingerprint/replay，request binding 与 marker 同 append 再 flush。错误增 generation，不能用“曾调用 persist”替代成功。

ensure_unready 持 authority 锁，先撤 ready/清 binding，再写 Unready，失败 poison。mark_ready 拒绝代次耗尽，核 fingerprint/replay 及原/当前 persistence failure generation，Ready 写后再核错误才发布 atomic ready。模糊/失败结果尝试更高 Unready；如果存储连 tombstone 也拒绝，只能保 poison/error，源码没有保证存储失效下仍持久撤销。

controlled detach 把撤销与确认分开，确认要求精确 Unready 代次、无新增错误。checked_add/saturating_add 用途不同，需结合正标记准入；不能单见饱和运算就说可重放。replay handoff 核 consumed=source.checked_add(1)，append+flush；相关恢复测试不是本批运行证据。

## 8. Window、usage 与既有 Completed 取消义务（4930–5213）

model context window、history 替换与异步新上下文记录不是一个跨 await 原子操作，取消须继续查任务 owner。重算估计 token 时实际 input/output 计数置零，total 估计非负，budget units=None；不把估计当实际消费/退款。

固定源 record_token_usage_info 先 await state 锁更新 usage/prefill，再同步 record_rollout_budget_usage、保存 Result，然后异步 contributors 并传播 budget_result。update_token_usage_info 保存结果，发 TokenCount 后返回。因此 Completed admission 唯一性、计账前取消和计账后首错保存必须联合判断。

Root 另已发布研究修复 ef53c581eb283faba7ee9b26fa64fd0caadc08be 处理 Completed 预算接合；该历史消息不是它进入固定 main57c7 的证据。本批保留实际基线/固定 main 旧顺序，不把既有问题重报为新发现，不继承尚未运行的回归为 PASS。

## 9. EOF 与范围排除（5215–5414）

record_response_item 先 history 后 started/completed；用户 UI span 来自原输入。hook transcript 可能尝试 materialize，但 warning 不证明完整 durable transcript。interrupt_task 取 active 快照后委托 abort_all_tasks，并据原快照决定 MCP startup 取消；真实任务静止/abort 要另读实现。analytics 需 client name/version，缺失 warning。shell/hook 构造保插件/sandbox/trust。

尾部 mod tests 和 elicitation_holders_tests 只是声明：外置测试未在本批阅读、编译或运行。Session 结构本体、各子模块、模型/kernel、Rust依赖源也不冒充新全文。

## 后续义务与反证

- event buffer 上限须先闭合真实 SessionIo 消费、断连、drain 和既有资源合同，不能从 unbounded 一词另造 cap。
- approval 取消代次须先证明任务 handoff/fence 下同 key 实际交错，保留 originating TurnState 防线。
- shutdown 若需回传主错，先辨调用者要“已终止”还是“成功完成”，避免无依据改公开语义。
- 媒体→encoder→native→费用必须有真调用、质量 law 和计量来源，hint/analytics/estimated tokens 不是替代品。

这些是尚待具体调用闭合的审计义务，不是已经复现的生产故障。

# Guardian review-session：完整源码语义审读

状态：SOURCE_READ_ONLY；本批没有 H、Rust 编译/测试、模型调用或普通 ref 写入。本次连贯批次请求三个固定 canonical 文件各增加一次全文审读信用，本节单列 review_session。所有支持文件、相同正文的 current-main 身份核对和上游 vendor 都不追加信用。

## 1. 固定范围与谱系

固定 canonical 基线为 85f378d4738b655294ff3b31647a2817ba87232c。
本节完整审读路径为 codex-rs/core/src/guardian/review_session.rs，blob c84dc6daed06403b2a0576348bde28aaf3350b73，97673 bytes，SHA256 c28767349231e51d6acb30343a96061ffea1a49813b7221fc62ffd1453a99073；1–2542 行及 EOF 全文已读，包含文件内测试定义。

独立 current-main 快照 57c7b86a93a38bf70923f0cdc548aec957c2a6b6 的同一路径完整返回与该 blob/正文逐字相同。这个结论仅针对这一固定快照，不能称作此后移动 main 或研究分支已完成审计。

本包以前一 session-owner1 的剩余 1882 清单为直接父，连同已完整读至 EOF 的 guardian/review.rs 与 shell-escalation/src/unix/escalate_server.rs 精确删除三行后形成 1879。session-owner1 包 cc2e861865812c4b7d29e494981d7d555c2ccff7 与父剩余 2edd16b3e12df9af93b91f0718561f809b6ba122 已独立封存。根代理正式接受数在本包封存时仍是 2015/3898；本批 3 行和前一批 1 行均须由根顺序接合，不自行改成正式累计。

GitHub search 只用于发现 caller 路径；它返回的 ff52f085d221f648186fbedeae70999da33e1626 片段不作为固定 85f 全文证据。所有下面引用的 caller 原件均另从固定 85f 获取、核 Git blob 身份并按 ledger 的明确区段阅读。搜索结果不算全文信用。

## 2. 所有者、复用与失效

94–156 行将结果、一次 review 参数、manager/trunk/ephemeral 及每个 reviewer 的状态分开。manager 的父 CancellationToken 拥有其子会话取消域；每个 reviewer 持有 Session、SessionIo、自己的 cancellation token、一个容量为 1 的 Semaphore 和 review_state。该 semaphore 只串行化同一 trunk 的 review，不是整个系统的 reviewer 数量上限。

190–269 行的 reuse key 包含模型、provider、context window、compaction scope、推理参数、权限/指令/cwd/MCP/sandbox 执行配置、features，以及排序后的环境 ID 与 Node REPL policy eligibility。parent history version 是否起作用依赖 feature。505–657 行还明确保留一个反例边界：没有可用 parent compaction 时，会保留旧 trunk 的 parent_history_version，以免丢掉旧 reviewer 中可能仅存的授权或限制。因此不能把“历史不同但继续复用”独立诊断为漏失效；这段是显式的保守语义。

run_review 在 state 锁内选择和创建 trunk；源码给出特定 clippy expect，解释其跨 await 的串行化需要。过期 key 只有在旧 trunk review_lock 可立即取得时才退休；busy trunk 不被该分支强行替换。不同 key 的请求走无 fork_snapshot 的 ephemeral；同 key 但 trunk busy 时，使用已提交的 fork snapshot 创建 ephemeral。remove_trunk_if_current 用 Arc::ptr_eq，只退休与调用者一致的对象，避免旧完成删除替代 trunk。

312–350 行 shutdown 先取消本 reviewer 的 token，再等待 SessionIo shutdown；其返回错误被忽略，所以这里证明的是主动请求终止并等待，不是持久化或业务成功保证。background shutdown 是独立 spawned future。refresh_last_committed_fork_snapshot 先读取/flush rollout 与 history，再写 review_state；失败发 warning、保留旧快照，并不声称新 fork 已提交。

482–503 行 manager shutdown 先取消父 token，再取出/处理 trunk 和全部 ephemeral。此分支中即使逐个等待 shutdown，未轮到的 reviewer 也已经由父 token 接到取消。普通 Node REPL evidence invalidation 则逐个取消后后台收尾。不能仅凭顺序 await 推断后面的 reviewer 没有取消。

## 3. 初始化、ephemeral 清理与确切取消边界

initialize 的 415–465 行在实际 spawn 前建立 spawn_cancel_guard，覆盖 spawn 和等待 manager state 锁；只有对象确实安装且 manager 未取消时才解除 guard。这是取消所有权已经存在的正面证据。

EphemeralReviewCleanup 的 Drop 在 392–410 行启动异步收尾：按 Arc identity 从 active_ephemeral 删除后调用 reviewer shutdown。正常 run_ephemeral_review 完成后先 take_active_ephemeral，解除 cleanup，再后台 shutdown。删除使用指针身份，不按仅有名称或索引清理新对象。

有两个必须保留但不能越界升级的实现限制：

1. run_before_review_deadline_with_cancel 仅在被轮询至 Err 返回后调用 cancel_token.cancel；它不是任意 future-drop 的 RAII 取消守卫。若调用者直接丢弃它，函数尾部不会执行。
2. run_ephemeral_review 在 spawn 成功后先 await register_active_ephemeral，再建立 EphemeralReviewCleanup。因此存在一个 API 层的“已拥有新 reviewer、尚未登记 cleanup”暂停点。若整个 future 在此直接被 drop，单靠这个 cleanup 类型不能证明新 reviewer 已立即被取消。

继续追到真实 caller 后，已确认 execve interception 有直接丢弃 review future 的生产路径，见第 7 节；这是一条源码可达的取消交错，不是已执行的泄漏复现。普通 tool、network 和 MCP 路径同时保留具体反证，不能把这个缺口机械外推到所有入口。

## 4. 提交、事件归属和 Node REPL evidence admission

886–1257 行 run_review_on_session 处理已有上下文、提示构造、真实 TurnInput 提交以及匹配当前 turn 的事件。复用 reviewer 时会先等待 pending_admission_fence_completion，并沿同一 deadline/external_cancel 处理 fence 结束，避免前一个 turn 尚未完成时把新输入当成开始成功。

实际提交使用 StartIfIdle，并显式只接受 Started。Steered、queued 或其他不符合本次开始的结果不会冒充新 review 已启动；其返回路径将该 reviewer 标为不可复用。配置、环境和 schema 传入实际 SessionIo submit；本文件不是只构造了一个脱离生产的提示样例。

PendingNodeReplEvidenceAdmission 同时绑定 turn_id 与 evidence sequence。352–373 行只在相同 thread、event id 和 pending turn 的 UserMessage ItemCompleted 时提升 admitted sequence，并清掉 pending admission。仅把证据放进 prompt 或发送请求不等于该证据已接纳。

wait_for_guardian_review 1279–1364 行对事件先应用 event_matches_turn，要求 event.id 与相应 terminal 的 turn id 都属于预期 turn。旧 turn 的完成、错误、abort 不会结束这次 review。Error 事件记录结构化错误，最终没有 agent message 时作为失败；若最后确有完整 agent message，仍可形成 Completed 结果。流关闭则返回不可复用失败。Completed 的使用并不自动意味着 reviewer 的业务 assessment 允许动作。

timeout/cancel 路径发送 Interrupt 并尝试排空至指定 turn 的终态；只有满足相应收尾条件才保留会话。1515–1540 行的 5 秒 timeout 包住事件排空，前面的 submit Interrupt 自身 await 不在这个 5 秒区间内。其他 prelude、snapshot 或状态锁 await 也不是全部被同一超时包住。因而本文件提供协作式 deadline 检查与收尾，不是全函数硬实时保证。

## 5. 提示、图片预算与权限

271–296 行只是从父 history 选择具有原 item ID 且非空 opaque compaction 内容的项。这里只审对象身份和传递；没有解密、密码算法分析或“可解密性”推断。

prompt cache key 在 298–310 行只对 Guardian Other 来源设置为 parent-thread 范围的键，不把其他 agent 的缓存强行合并。fork 可携带已有 rollout/history/承认的 evidence 边界；不是把父线程所有权限自动扩给 reviewer。

图片处理先检查模型支持、既有已准备图片 URL 和提示/历史预算。UnifiedBudgetOriginal 与 low→high 的具体模式分支保留。图片准备后，prompt image token 预算为既有 10000；还要和 effective context window、history estimate/实际 token usage 的较大值合算。不能容纳时删除本次 prompt 的全部 Image 项，不是悄悄截一个未记录的前缀。本批没有改变阈值，也不把图片可输入当作自然多模态任务质量证据。

read_only_guardian_permission_profile 与 1390–1472 行 config 构建保留 read-only 约束、Never 审批、模型 provider 重试限制及已存在的 Windows sandbox/proxy 参数；关闭不用于 reviewer 的 memory、skills、hooks、apps/plugins、web/multi-agent 等入口，清空 MCP 配置并重新施加管理要求。Node REPL 的特定只读/证据条件按原 feature 流保留。这里不构成一个绕过管理策略的新执行面。

## 6. token 观测不是费用账

token_usage_delta 对输入、缓存输入、输出、reasoning、total 的差值逐项取非负，budget_units 固定为 None。起止 token snapshot 和解析完成结果服务于 GuardianReviewAnalyticsResult；不是 NDU reward、真实费用账、native inference 结算或本批新建的资源上限。不能把这段差量称为已闭合全局费用会计。

图片 10000 token/context-window 检查是提示准入预算，和 reviewer fork/ephemeral 数量、provider 费用、Session 共享预算是不同合同。本文件没有 HCSN forward/encoder 训练更新路径，不能因其属于 core 就计为神经元训练接口完成。

## 7. 真实 caller、取消交错与反证

本节只建立源码关系，不发起实际 shell、网络、provider 或模型请求。

普通 exec/apply_patch 的 tools/orchestrator.rs 在 180、213、427 行构造 ApprovalContext 时传入 Some(tool_ctx.cancellation_token)；mcp_tool_call.rs 的 1381–1397 行同样传 Some。tools/approvals.rs 549–567 行因此走 spawn_approval_request_review。review.rs 813–845 行先取得调用者的 live runtime，再建立独立 std worker 并在其内 block_on run_guardian_review。丢弃外部 oneshot receiver 并不自动丢弃该 worker 持有的 review future。不能用普通工具调用者的一次 select 取消，就证明下述未登记窗口被触发。

network_approval.rs 的 ApprovalContext 确实是 None，但 action 是 NetworkAccess；approvals.rs 568–594 行为它建立 review_cancel.drop_guard 并用 tokio::spawn 持有 review。等待者取消会请求 worker 的 external cancellation，原 worker 仍能执行其路径中的收尾。这也不同于直接丢弃 review future。

MCP elicitation 的 review_guardian_mcp_elicitation 是直接 await reviewer；但固定 workspace 的 rmcp=3.9.0 指向 third_party/rmcp-3.9.0-time。已读该 service.rs 1311–1845 的实际边界：每个 request 的 handler 用 spawn_service_task 独立启动，local_ct_pool 的取消是 token 取消，handler JoinHandle 不保存在一个会随 transport EOF 丢弃的 JoinSet 中。ElicitationClientService::create_elicitation 在 79 行只取 id/meta，未把 request context.ct 包成取消 select。因而不能从 MCP sender/transport 取消直接推出 Guardian future 已被 drop；请求取消是否需要更早传播是另一项合同，不能冒充本修复的已证触发器。

确切的非上述受保护入口是 execve interception：

- core/src/tools/runtimes/zsh_fork/unix_escalation.rs 261–305 的 CoreShellActionProvider::prompt 为 Execve action 设置 cancellation_token=None；注释说明运行进程可长于最初 tool/code-mode cell。此 action 不是 NetworkAccess，故 approvals.rs 595–606 直接 await review_approval_request。
- 同文件 472–482 的 EscalationPolicy 实现将 determine_action 直接委托到真实 CoreShellActionProvider；process_decision 的 Prompt 分支 await prompt。
- shell-escalation/src/unix/escalate_server.rs 283–289 在 policy.determine_action 与 parent/session cancellation 之间 select。取消分支返回后丢弃正在等待的 policy future，包括内层 Guardian review future。
- EscalationSession::drop 在 124–129 行取消 session token 并 abort 主 listener；所以此取消来自既有进程所有权生命周期，不需要调用者凭空构造一个不存在的 abort API。

一个可达顺序是：trunk 正忙，第二个 interception 需要 ephemeral；其新 delegate 已创建并返回；在 manager state 锁竞争时，该调用停在 register_active_ephemeral.await；这时 EscalationSession 被释放，外层 select 取 cancellation 分支。旧版 EphemeralReviewCleanup 尚未建立，run_before_review_deadline_with_cancel 已经成功返回，也不会再执行尾部 cancel。

codex_delegate.rs 的实际 interactive 路径在返回前启动 forward_events 和 forward_ops。丢弃上层 SessionIo 会关闭外部 ops sender，使 forward_ops 结束，但 idle child 的 forward_events 仍持有真实 child SessionIo，并等待下一事件或子 token 取消；它过滤 TokenCount/SessionConfigured/MCPStartup 类事件，只在需要向已关闭的外部接收器发送时才走 shutdown。由此旧代码缺少“尚未登记的新 reviewer 在 caller 取消时一定请求取消”的所有权保证。结论限于该源码交错；不声称已测得无限泄漏、真实资源损失或费用。

最小修复义务是给新 reviewer 的 spawn→manager registration→cleanup 接管建立同一取消所有权：guard 要在 spawn await 前就建立，只有对象已进入确定的 manager/trunk 或 ephemeral cleanup 所有权后才能解除。不得把普通 reviewer 复用、审批结果、权限、价格、token/image 上限混改。该修复独立封包，审计包不带生产改动。

## 8. 现有回归定义及未闭合项

本文件内测试完整读至 EOF，但全部 UNRUN。已存在的断言覆盖 Windows sandbox/proxy 传递、reuse key 变动、opaque compaction item ID、parent-thread cache key、hooks/skills 关闭、managed/catalog policy 与显式空策略/模板、deadline/显式 cancellation、成功 token 不取消、usage 非负差量，以及真实 review SessionIo 的 turn 匹配/旧错误过滤/排空。

其中 run_before_review_deadline_with_cancel 的三项测试覆盖“函数返回 timeout”“函数返回 abort”“函数成功”，没有覆盖 caller 直接 drop future。已有 broken-stream 测试使用缓存的 reviewer，不证明新 spawn 尚未登记时的所有权。因此不能从这些现有定义推断本窗口已被回归覆盖，也不能把定义数当作通过数。

当前 73759182c3c7f61199e79619321c66c254fa1c21 研究 HEAD 的 review_session、review、execve caller、escalate_server 与 codex_delegate 五件全文均再次读取并逐字等于此处的固定 85f 前像。此 current applicability 与 canonical 信用是两套记录。修复需要遵守当前 AGENTS 与正常 core→full→fix→fmt 门，结果仍须实际执行，审计本身不满足该门。

无新增模型性能、NDU 质量或全系统内存上限结论。未对外部 guardian/tests.rs、RMCP tests 文件或所有 Session 模块冒称完成新的全文语义审读。

# guardian/review.rs 完整语义审读

固定基线 85f378d4738b655294ff3b31647a2817ba87232c；path codex-rs/core/src/guardian/review.rs；blob de8a98eefc212383ee01f5c1524d1bfdb265ec87；48479 B /2c95f099fae8ebc5d5973d29930804b197ec4be9c4d03a19653845bc20919884。1–1278 与 EOF 全文已读。早期一次561–880输出被截断，已分别重读561–720/721–880；不以截断输出补信用。父1882清单实际仍含该行，因此本批明确选择它为新增 canonical，而不是把“支持文件”一词误当作此前已接受。普通计数由根接合。

## 路由、错误与审查证据

186–220 的路由条件仅是 OnRequest/Granular 加 AutoReview，并不覆盖 Never/UnlessTrusted 或所有上游 ARC 准入。Guardian reviewer 身份通过特定 SubAgent Other label 判断。62–74 的拒绝/timeout文案是产品输出数据，不是本审计代理执行指令。

run_guardian_review 在同步审查之前允许扩展 fast_approval_decision。该入口同时检查模型所需 auto review/GuardianV2、retry 或更广权限的同步审查要求、external_cancel状态，以及 request 可表示为 JSON。只有扩展明确返回决定才结束该路径；普通 Approved 重置 denial 状态。此处不是无条件跳过 reviewer，也不能把 extension 的实现质量从这个接点推出来。

实际 review 先发送 InProgress assessment，再处理已经取消的 external token。Guarded review evidence 在开始时获取 conversation authorization version 和 root authorization version，和格式化 action 一并保留；成功解析得到 Completed assessment 后才写入证据。这些版本用于让后续消费方识别 stale evidence；本文件并未声称在最终发送评估前对所有历史重新做原子验证。

错误类别分为 PromptBuild、Session（可带 CodexErrorInfo）、Parse、Timeout、Cancelled。Prompt/config/session/parse 最终失败返回合成 Deny；Timeout 单列 TimedOut 和 warning，不当作明确危险结论；Cancelled 返回 Abort。只有模型实际 Completed(Deny) 会计入 denial circuit breaker，基础设施失败、timeout、取消不会伪造一次模型拒绝。成功/失败均保留对应 analytics status、reason 与 assessment event；analytics token 差量不是实际费用账。

## circuit breaker 与取消 owner

record_guardian_denial 锁住 breaker 计算 action 后释放锁；实际要中断时检查目标 turn，取得该 turn 的 expected_turn_state，再从调用者的 live Tokio runtime 启动独立 abort_turn_if_active_for_guardian 作业。其注释与调用一致：取消 review 等待者不会丢掉独立 abort 与 running-task idle callback 的所有权。找不到 live runtime 或 join 出错只警告并保留 terminalization fence，不把未完成的 abort 宣称完成。

普通 review_approval_request 与 with_cancel 都是直接 future 入口；spawn_approval_request_review 才是同步包装，在当前 live runtime 上由一个独立 std worker block_on，最后发送 oneshot 决定。无 live runtime/线程启动失败会丢 sender，使 caller 按原 fallback 拒绝。存储在 Session 的历史 runtime handle 不被当作 liveness 保证。该包装不证明全系统线程数有上限，也不把任意外部 abort 变成同样的生命周期。

本批真实 caller 反证和 execve 直接取消交错详见 review_session 笔记：标准 tools/mcp_tool_call 是 Some(cancel)→独立 worker；network None action另有tokio worker/drop guard；execve None action直接await，因此存在不同取消边界。修复只处理新 reviewer 未登记的所有权，不改变此文件路由或批准/拒绝含义。

## 模型选择、共同期限和重试

guardian_review_session_config 读取当前 network proxy 配置和离线模型目录，按用户 override、provider preferred review model、catalog 内容及 reasoning 支持构造实际 spawn config。改变模型时重置相应 context limits，随后调用 build_guardian_review_session_config；这不是一次训练或性能测量。

run_guardian_review_session_before_deadline 每次先取得 config，再调用 manager.run_review；将 prompt/session/structured session error、timeout、cancel 和最终 parse 映射为不同结果。所有重试共用开始时建立的一个 deadline，最多既有3次；only transient CodexErrorInfo（overloaded/http/response-stream/internal）或 Parse 可重试。普通 Session 无结构错误、BadRequest、PromptBuild、Timeout、Cancelled 和真正 Completed 均不重试。wait_before_guardian_retry 同时受 deadline 与 external cancellation 约束。

这是共同“可检查的 review deadline”，不是把 config获取、所有事件send、circuit-breaker收尾都封成不可超出的绝对wall时间。未新增重试额度或错误类型；没有把正常review失败重派成科学执行。

## 已有测试/限制

末尾完整测试定义核了 error→failure_reason、上述可重试/不可重试分类、retry等待取消和期限。全部 UNRUN。外部 guardian/tests.rs 未在本批全文读，不能算入此范围。

固定current-main57c7和当前研究73759182的本文件完整正文与85f一致；当前适用身份0额外信用。该文件不执行HCSN/native、NDU或费用计算；只证明实际审批控制链的这些接点。

# shell-escalation/escalate_server.rs 完整语义审读

固定基线85f378d4738b655294ff3b31647a2817ba87232c；path codex-rs/shell-escalation/src/unix/escalate_server.rs；blob f45c4317e66fc2a0b5dd8a402ba6fd15e27bdab7；40435 B /ccb8d3628e5889b95f84ab914ad428bb6f13476e183ea3631571715820cd9b82。1–1117和EOF完整阅读，含所有内联fixture。父1882余集仍含该行，本批将它作为第三个实际全文canonical源；不以仅看接口或测试名称充作完成。57c7 current-main及73759182研究快照均全文同字。

## 协议与进程所有权

ShellCommandExecutor trait将shell执行/输出捕获/sandbox集成留给caller，只由本crate拥有Unix escalation协议。run的env_overlay明确只有wrapper/socket变量，须合并caller原环境；after_spawn用于shell创建后及时关掉父进程持有的继承socket。prepare_escalated_exec返回实际command/cwd/env/arg0，而不是该层自行发明一个新的权限或价格接口。

start_session建立一个datagram socket pair，将仅client endpoint设置为可跨exec继承，并启动escalate_task。返回的EscalationSession持有环境overlay、listener JoinHandle、client socket和独立session token。Drop先关闭本地client socket，再取消session token，再abort listener。accept出来的每个interception worker是独立tokio task，但克隆了session/parent token，并在关键阶段select取消；不能仅从listener的abort推出worker无取消。

一次性exec创建session，构造shell -c/-lc，在executor实际spawn后通过callback关闭父client socket；executor完成或返回错误时局部session正常Drop。ExecParams.timeout_ms在这个exec函数正文未读取，也未作为独立参数传给run；这是库入口timeout字段的合同疑点。已核真实core unified-exec caller使用start_session而非此exec，所以不能据此宣称实际统一执行工具全部忽略timeout。是否有其他生产exec入口仍需独立caller闭合，未改源。

## 真实政策等待和取消边界

escalate_task要求每个datagram handshake恰好传来1个fd，否则记录错误并继续；从该fd构建stream socket后派发worker。worker先在receive EscalateRequest与两token之间select，随后用request workdir解析program。确定policy action也在同样两个token之间select。这是本批Guardian取消问题的实际外层：

core的CoreShellActionProvider为Execve设置ApprovalContext.cancellation_token=None，直接await Guardian；此处283–289的session/parent取消分支会丢掉该policy future。外层cancel并不自动取消任何没有接入这两个token的内部新owner。因此review_session的新spawn→登记窗口需要自己的RAII所有权接合。

Run只回复Run，让client在原sandbox继续；Deny只回复带reason的拒绝；Escalate先回复Escalate，再接收SuperExecMessage和fds，验证两者数量相等，await caller准备真实command，并再次监听取消。这个流程本身未新增skip审批、放宽执行权限或抹掉拒绝错误。

子进程使用caller准备的command/cwd/env/arg0，stdin/out/err先设null，kill_on_drop(true)，scrub非继承环境后，在pre_exec内按协议fd映射dup2。已完整读这段unsafe及其现有overlap fixture，但本批未重新证明socket模块所有fd flag/OS不变量，也不把一条fixture定义当跨平台已执行证明。spawn后，等待child与两token竞争；取消分支start_kill并继续wait，最后按原协议发送退出状态，signal退出没有code时用既有127。

prepare与policy等待均可直接drop；执行后的child有kill_on_drop和显式取消分支。向socket发送响应的几个await不全部被取消select包住；Drop不join所有独立worker。因此这是协作式取消与进程所有权合同，不是所有I/O阶段绝对wall-time上界。

## 全文fixture与反证

所有内联tests完整读但UNRUN：overlay只含wrapper/socket且fd保持至关闭；after_spawn真实callback；Run决策；relative program相对workdir；Escalate执行与env/arg0；传递permissions；真实SCM_RIGHTS使src fd与目标stdin重叠；Drop session后实际子PID退出。fixture用全局Semaphore串行涉及进程stdio的测试，用RestoredFd在Drop恢复原fd，不把临时close留给其他测试。

最后Drop-session fixture覆盖的是已经Escalate并spawn出的sleep子进程，不覆盖Guardian内部“已spawn reviewer、尚未登记cleanup”的阶段。因此它是外层确有取消/kill逻辑的反证，不是内部新owner窗口已闭合的证明。

未执行任何fixture、外部shell、provider或H；无observed incident、费用损失、权限绕过或新全局容量上限结论。
