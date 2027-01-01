# thread_enrichment.rs — 全文语义审阅
固定 85f，79 行完整；当前 main 57c7 的原文、Git OID、bytes 完全相同。

enrich_loaded_threads 先一次取得被请求 thread IDs 的 watch statuses，随后 join_all 对每个响应 Thread 作补充。已知 watched status 先覆盖响应。只有 ThreadSpawn subagent 且 watch 未明确 NotLoaded 才继续读取 ThreadManager；非法 ID 或 get_thread 失败按 best-effort 返回，不伪造已加载实例。

AgentStatus::Running/PendingInit/Interrupted/Completed 仅在没有 watch status 时设运行/Idle；Errored 显式 SystemError；Shutdown/NotFound 显式 NotLoaded 并结束。仍存活对象的 config_snapshot 与 multi_agent_version 进入 can_accept_direct_input。实际作用是面向用户的响应状态/准入可见性，不写 goal、费用或 NDU 目标。

反证与边界：join_all 并不证明全机并发有全局上限；此函数输入是 caller 提供的 slice，没有自行限制页长。watch、get_thread、agent_status、config_snapshot 是多个 await 观察，不能称线性化一致快照。这里没有生产泄漏或取消后效果的独立定案；无运行验证。
# thread_fork_goal.rs — 全文语义审阅
固定 85f，28 行完整；当前 main 57c7 完全同字。

inherit_thread_goal_snapshot 从 StateRuntime.thread_goals().get_thread_goal(source) 读一个 snapshot；不存在则 Ok(false)。已有 objective 经 validate_thread_goal_objective，非法则 warn 并跳过。合法 snapshot 仅把 thread_id 改为 target，调用 replace_thread_goal_snapshot 后返回 true，数据库错误原样经 anyhow 传播。

这是真实数据库 snapshot 继承，非重新推导一个新预算/目标。调用函数本身不 flush source runtime，也不让 get/replace 两次 await 成为联合事务；支撑 GoalService::flush_thread_goal_progress_for_fork 另有 goal-state permit/prepare，需要由 fork caller 正确顺序接合。已读支撑 api.rs 第 113–129 行确有该独立入口，但本批未重新全文读取整个 thread_fork caller，故不声称此函数独自解决所有同时写入。没有新增可达 P1 定案；真实并发/取消测试未运行。
# thread_goal_processor.rs — 全文语义审阅
固定 85f，523 行完整；当前 main 57c7 完全同字。完整 api.rs 支撑 361 行同样双提交同字，但已覆盖 support 不计新信用。

set/get/clear 均先检查 Goals feature 和 ThreadId。set/clear 的 state_db_for_materialized_thread 走 Mutate：已加载线程调用 ensure_direct_input_allowed；ephemeral无rollout路径拒绝；未加载线程从实际rollout验证header ID，对ThreadSpawn另读完整历史的最新multi-agent version决定是否可直接输入。Read模式不以Mutate权限冒充读限制。

set先reconcile rollout metadata，再由loaded config或fallback config取 max_goal_token_budget，把 objective/status/token_budget 转成 GoalSetRequest。GoalService负责实际写入。成功后本地线程追加goal事件；goal-first materialization还写settings snapshot并检查变化后补写一次。append失败显式warn，不撤回已经成功的StateRuntime写入。随后send_response、按listener有序通道或fallback notification发goal更新，最后调用outcome.apply_runtime_effects。不能把RPC成功说成rollout已持久写入，也不能把有序enqueue说成消费者已处理。

clear的GoalService路径先删除state goal并处理runtime clear后返回；外层再response和通知。snapshot与ordered通知优先unbounded listener command sender；closed才fallback outgoing。这里只是沿既有队列合同，不虚报新增全局队列上限。

关键反证：支撑api.rs中set在runtime存在时持goal_state_permit穿过prepare/write窗口，update使用expected_goal_id，clear亦同；注册/注销runtime使用Weak和ptr_eq避免旧实例删除新实例。不能仅凭外层await便宣称没有串行机制。

保留审计义务：set的runtime效果在response/notification之后，且api.rs将runtime错误warn。源码明确有多个await，但是否可被外部取消、prepare的后续恢复/下一轮读取如何收敛，需要继续完整runtime与request lifecycle接合，本批不把未闭合可能性记成P1或实际事故。reconcile_rollout无Result返回后的Ok也不能视为数据库成功证明。没有修改费用、预算、权限或运行测试。
# thread-store/in_memory.rs — 全文语义审阅
固定85f，1134行完整（包含原四个测试函数及fixture）。当前main57c7完全同字。

真实角色在488–492行明示：tests/debug configs可按id选用的InMemoryThreadStore，用于非本地存储接口测试，无需真实gRPC。它不是上面GoalService的StateRuntime.thread_goals存储实现；不能把此stub的行为归为生产SQLite保证。

全局OnceLock+std Mutex保存id→Arc注册，poison恢复；每store用tokio Mutex保护calls/created_threads/histories/metadata/section/name/rollout path。create拒绝Paginated模式并同步写SessionMeta和created参数；resume可替换history并登记path；append先按history mode筛选persisted_rollout_items，空写不增计数。读取history对Paginated拒绝，metadata read/resume允许；load_latest_model_context直接克隆保存items。所有实际state修改在取得单锁后的同步片段完成，没有在持state锁时再await外部I/O。

metadata merge及返回materialized thread处于同锁，测试开关可返回None但不改变写入。section移动验证自身/目标section，重算稳定position并保持进入时间；delete同锁移除所有相关映射。list先复制全部metadata再做直接孩子/后代闭包与section筛选；visited HashSet使循环关系不会无限发现，SectionPosition才执行指定排序。page_size/cursor、其它filters、archive state等并非完整仿真实现；persist/flush/shutdown/discard/archive只增计数并Ok，unarchive返回metadata，hard-delete fence固定false。它们是debug/test adapter边界，不应把Ok解释成磁盘持久性、隔离或删除安全证明。

已有四测试分别覆盖默认分页Unsupported、spawn关系/section过滤、paginated metadata/legacy history边界、metadata返回值，全部仅定义未运行。stored_thread_from_state即使include_history=false仍先clone完整history，说明此测试backend元数据读取可能有不必要复制；尚非生产性能P1。没有新代码修复或实际事故主张。
# capability_discovery.rs 全文语义审阅

固定 baseline 85f378d4738b655294ff3b31647a2817ba87232c；完整 1–512 行。固定当前 57c7b86a93a38bf70923f0cdc548aec957c2a6b6 同字。

## 有界发现与内容准入

discover_capability_roots 在开始根任务前拒绝超过 128 根的请求，再以 buffered(8) 保持响应顺序（47–61）。每根 walk 请求深度 6、目录 2000、条目 20000，跟随目录符号链接、不裁掉隐藏目录（104–136）。这些是传给 ExecutorFileSystem 的参数；本批不把它们误写为已重新证明所有文件系统实现的预算。

文件选择只接受 walk 的 File，识别 SKILL.md 和已列 plugin.json 路径；排序、去重 namespace 根后读取 root manifest、最近祖先 manifest、声明的 MCP/apps 文件及 skill metadata（138–286）。祖先搜索是逐 parent 到根，不使用 MAX_SCAN_DEPTH 截断该独立路径（309–325）。每文件 1 MiB、每根累计接受内容 16 MiB 的预算在 metadata 后、分配前检查，并在每个实际 stream chunk 扩展前 checked_add 再检查（328–397），所以仅“stat 后文件增长”不能绕过当前 contents 缓冲上限。底层 stream 已构造单个 chunk 的内存开销不由这里限制。

预算只在完整 UTF-8 文件接受时累加。它不是总 I/O、所有失败前缀、警告字符串或序列化响应大小的统一 cap。root manifest 可同时出现在 namespace_manifests 和 plugin.manifest，前者 clone；不能把 16 MiB 宣称为所有响应字段不重复后的绝对上限。

declared_file_path 要求 ./、拒空值及斜线/反斜线分隔中的 ..，join 后验证 starts_with(root)（477–512）。这是路径语法约束，符号链接/实际文件访问仍交给传入的 sandbox 和 ExecutorFileSystem；不冒称消除了文件系统 TOCTOU。Windows 受限沙箱 Disabled 会生成明确 discovery.error（79–87）。

## 调用与权限反证

固定当前 server/file_system_handler.rs 77–120：相同有效 sandbox 可以一次 helper 批处理；失败后回退调用仍使用原 params，原每根 sandbox 未被移除。不能将 fallback 描述为无沙箱重试。environment.rs 933–986 对远端受限发现先核 capability_discovery_sandbox；本地调用同一发现入口。实际产品解析与政策仍是 caller 职责，本入口不是模型/NDU/费用计算。

本批未发现需立即修复的 P0/P1。没有运行遍历、文件读取或 Rust 测试；全文代码与 caller 仅静态审阅。

# capability_discovery_cache.rs 全文语义审阅

固定 baseline 85f378d4738b655294ff3b31647a2817ba87232c；完整 1–246 行。当前身份额外固定为 57c7b86a93a38bf70923f0cdc548aec957c2a6b6，全文原字相同。源码身份见 FULL_TEXT_LEDGER.json。

## 实际行为

ExecutorCapabilityDiscoveryCache::discover 在 entries 的 Tokio Mutex 下找缺件，判断同时包含 SelectedCapabilityRoot 全值、FileSystemSandboxContext 和 retryable=false（65–86）。实际环境发现发生在锁外，随后再次加锁提交（87–103），最后按请求原顺序取同 root、同 sandbox 的结果（104–120）。因此没有持 entries guard 跨环境 I/O 的路径，也不能说一次 discover 对所有远端文件建立事务快照。

缓存是线程作用域。相同 selected_root 只保留一条记录；sandbox 变更会替换该条，而同 sandbox 已成功结果保持。并发不同 sandbox 的发现可能替换彼此，但返回时还会重新匹配 sandbox，不能把此实现概括为跨 sandbox 返回错误内容。缺少匹配时返回明确 String 错误。该实现没有全局容量/生命周期上限；本批不据 Vec 本身认定生产泄漏。

discover_missing 按 environment_id 排序分组，再按 MAX_ROOTS_PER_REQUEST=128 分批；各批用 join_all 同时驱动（136–158）。环境不存在作为 retryable=true；真实传输错误用 is_retryable_recovery_error 分类（159–202）。响应个数、逐槽 id/path 均验证（203–239）。服务端 CapabilityRootDiscovery 内部的 error 字段与外层 Result 不是同一层：外层匹配成功会保存 Ok(Arc<discovery>)，本文件不会把 discovery.error 重新分类为 retryable。永久失败缓存及源文件后续变化的刷新策略需要上层合同，不在本批冒称已经复现故障。

take_recovered_discovery 是 AtomicBool swap；仅从缓存外层 Err 到 Ok 时置位。snapshot 冻结当前 roots 结果和 sandbox map（123–134），不授予工具执行权限。

## 真实 caller 反证与范围

固定 57c7 的 core/src/session/mcp.rs，executor_capability_discovery_for_step（371–458）实际构造沙箱上下文、跳过受限但缺上下文的根、用 thread_extension_data.get_or_init 共享本缓存，发现恢复后 mark_mcp_runtime_dirty。resolve_selected_capability_roots_for_step（461–513）还做 root ID 去重和动态环境根上限。上述 caller 是本批支持范围读取，0 新 canonical 信用，不声称整个 mcp.rs 再次全文审阅。

本批没有确认新的 P0/P1；未运行任何 Rust 测试。取消发生在发现期间时已取得的远端结果可能不入缓存，不能据此推断远端工作是否终止。

# environment_bootstrap.rs 全文语义审阅

完整 1–66 行；固定 baseline 85f378d4738b655294ff3b31647a2817ba87232c，当前固定 57c7b86a93a38bf70923f0cdc548aec957c2a6b6 同字。

PreparedEnvironmentSource 分为 Noise 配置与 provider Snapshot，PreparedEnvironmentManager 在 build 前只保存发现结果。default_environment_is_remote：Noise 为 true；Snapshot 的 Disabled 为 false；否则只检查默认 ID 是否在 snapshot 的远端 transport 列表里（26–39）。本方法不是实时连通性、认证、配额或资源资格检测。

build 消费 self，并把明确传入的 local_runtime_paths 与 HttpClientFactory 原样交给 EnvironmentManager::from_noise_environment_config 或 from_snapshot（41–60）。这里只是策略确定后启动连接的接口；没有模型调用、执行授权改变或费用操作。两个实际构造函数的完整实现不在本文件，不能仅凭本包装器声称启动全部失败分支已审计。

文件最后仅声明 environment_bootstrap_tests.rs 测试模块；外置测试没有本批全文审阅或运行。没有确认 P0/P1。Noise 只作既有入口/生命周期识别，没有密码学研究。

# environment_config.rs 全文语义审阅

完整 1–188 行；固定 85f baseline 与固定当前 57c7 全文一致。

read_environment_config 先拒绝 config_paths 与 requirements_paths 同时为空、或任一 TOML key 路径为空；cwd 必须 to_abs_path 成功。它从 executor 本机 codex_home/cwd 加载层，然后投影请求字段并序列化源名、base_dir、cloud_insertion_index（32–63、145–188）。文件不自己实施调用者认证，也不处理完整层加载器的所有上限，因此本批不扩大到 RPC 授权审计。

Environment::discover_http_mcp_servers 用同一 10 秒 timeout 覆盖 info 和 config read（71–88）。没有 environment_config_read 能力返回空集合。远端层的 requirements 按返回 hostname 组合；配置逐层 merge。只留下含 url 的 HTTP server，若不支持 http_header_env_vars，则不接受声明 bearer_token_env_var 的 server（109–118）。反序列化错误或无效 requirements/config 都转明确 Protocol 错误。

requirements 存在时，不匹配某名字/约束的服务器保留为 enabled=false 并写 Requirements disabled_reason（125–141），不是默默授予授权或直接执行。这里不发送 MCP 工作请求，也不计算输出价格或 NDU。10 秒只约束发现 future，不是底层远端 I/O 已实际停止的证明。

实际 Environment::read_environment_config 包装器在固定当前 environment.rs 920–929 分流远端与本地。仅按所读范围接合，0 额外 canonical 信用。没有确认新的 P0/P1；Rust/网络/配置执行均 UNRUN。

# environment_provider.rs 全文语义审阅

完整 1–211 行，包含原 5 个测试定义。固定 85f 与当前 57c7 原字相同；这些测试本轮均未执行。

EnvironmentProvider 返回 async startup snapshot，内容是有序远端 transport 列表、EnvironmentDefault 和 include_local，不代表已经连接。Snapshot 的 Debug 只列 environment IDs/default/include_local；不打印 transport 细节（33–42）。

DefaultEnvironmentProvider::from_env 读取 CODEX_EXEC_SERVER_URL，normalize_exec_server_url 去首尾空白：缺值/空串选择本地；大小写不敏感 none 禁用；其它字符串保留为远端 URL（56–113）。远端存在时 include_local=false，默认 REMOTE_ENVIRONMENT_ID；无远端且未禁用时默认 LOCAL_ENVIRONMENT_ID。snapshot_inner 只构造 ExecServerTransportParams::websocket_url，仍使用既定连接 timeout；不是在此校验 URL、发网络请求或建立会话。

五个测试定义分别覆盖缺 URL、空 URL、none、websocket URL 和空白规范化。测试使用 HashMap 只是断言存在性，不改变生产有序 Vec 合同。未知环境变量非 UTF-8 被 std::env::var(...).ok() 变成缺值是代码事实；本批没有证据把此标准 fallback 定为生产故障。

没有新增 P0/P1；没有改默认环境、权限、阈值或账号。与 bootstrap 的关系仅为传输描述 → 有效 HTTP policy 后构造 manager。

# resolved_capability.rs 全文语义审阅

完整 1–187 行；固定 85f baseline 和当前 57c7 全文同字。

ResolvedSelectedCapabilityRoot 持 SelectedCapabilityRoot 与 Arc<Environment>，明确是进程内一 model step 的句柄，不可持久化。inspect_selected_capability_roots 在 registry read lock 内复制 root 和 Arc，释放锁后按 environment ID 读 readiness_result；缺环境/终态错误产生 warnings，starting/recovering 被省略（41–108）。这是被动观察，不能证明返回后连接永远存活。

resolve_selected_capability_roots 在 registry read lock 内构造候选，然后释放锁再 await（117–147）。captured_environments 的 Some(Some(handle)) 使用精确已捕获 Arc 并标记已 ready；Some(None) 省略；缺 key 才查当前 registry。这样 readiness/execution 可以沿同一个捕获句柄，但该“already_ready”是 caller 快照合同，不是本方法重新联网认证。

对未捕获候选，startup_finished 后 wait_until_ready，否则触发 start_connecting_for_use 并留到后续 step（149–176）。每 environment ID 只读 readiness 一次，最后保留原候选顺序。std registry guard 没有跨任何 await。不能把等待/取消本 future 推断为整个连接 owner 已被取消，也不能把 Arc 句柄当全局资源许可。

实际 Session::resolve_selected_capability_roots_for_step（固定当前 mcp.rs 461–513）先合并配置根、按 root ID 去重、限制新增动态根，并传入 TurnEnvironmentSnapshot::captured_environments。此 caller 反证避免把公开低层接口无根数 cap 直接诊断为生产无界队列。完整 registry 插入/稳定 ID 合同不在本文件；不声称同 ID 更换全生命周期已审。

本批没有确认新的 P0/P1；没有新增 H/Rust/model/ref 操作。只是执行环境与能力目录的接线，不是 NDU 费用或训练闭环。
