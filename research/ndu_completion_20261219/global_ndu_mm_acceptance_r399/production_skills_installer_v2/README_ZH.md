# Bundled skills 安装串行化：异步真实调用后继 V2（SOURCE_ONLY）

固定前像：production 1dcf16b1e5c05787ab189c563d4bf74d0392bbef。HostSkillsService 前像是已发布 CWD 单一 config+FS OnceCell 后像，不能把本包套回旧双 map。原同步锁草稿 17dd84c7ea05667e1224fe776e85e4125e7c2c23 全部保留；其中两个 Rust 后像逐字复用，不覆盖原包。

## 要解决的实际问题

原 install_system_skills 在 marker miss 后删除 .system 并重写。两个同版本安装者可同时 miss，后一个删除刚写完的目录。V1 用 CODEX_HOME/skills/.codex-system-skills.lock 串行化写入，并在锁内重读 marker；成功命中的原快路径不新增锁文件访问。

但把同步 File::lock 直接加到原 HostSkillsService 会在真实 async 路径阻塞 Tokio worker：ThreadManager::new 的同步构造链来自 app-server、MCP、prompt_debug 和 sample；已有两个 async root/snapshot 方法也同步调用安装器。本 V2 完成这个调用接合，不把 WouldBlock 视作安装成功、cache miss 或静默跳过系统技能。

## 最小变更

五个 Rust 文件，总 source diff 422 行（本包静态 diff 算法；Git 对齐可能不同）：
1. codex-skills lib 与新 184 行 installer 测试，完全复用 V1：37/1 与184/0。
2. HostSkillsService：新增显式 new_for_async_loading；已有 new/new_with_restriction_product 保留 eager 同步语义。两个真实 async 安装点 await spawn_blocking，闭包只拥有 codex_home，原 SystemSkillsError 仍按已有 best-effort 合同记录；任务 panic 恢复原 panic，未启动任务取消另行明确记录。
3. ThreadManager::new：唯一普通 constructor 改用 deferred service，不再在构造时等待跨进程锁。其余 State、插件、MCP、能力、spawn 行为不动。
4. 新 host_service_installation_tests.rs：两条真实 current-thread runtime/文件锁回归与一条 eager constructor 兼容回归。

已检查旧 933 行 host_service_tests 全字不变，CWD invalidation 测试及 io_test_support 不变，原 codex-skills inline fingerprint test 不变。未改 Cargo.toml/Cargo.lock/features/retries/安全设置/生产 deadline。

## 调用语义与选择理由

Session::new 的 warm_plugins_and_skills_for_session_init 在返回启动结果前 join 真实 snapshot_for_config；系统 root 读以前已 await 安装。catalog 的请求快照、watchable_skill_root_paths 同样走这两个 await 点。SkillsWatcher::new 只记录系统路径并启动事件循环，注册 roots 会 await；detached review 只拼 review-agent 路径，真正 skill 内容仍经快照读取。PluginSkillRoot 的 trait loader 是独立插件根路径，不因 deferred constructor 假装安装系统技能。

所有本轮搜索得到的普通 constructor 路径已逐件固定源码/阅读相邻调用段。plugins_manager_for_config 原本明确 bundled=false，不等待同步安装；其他直接 HostSkillsService constructors 与第二个 ThreadManager helper 是测试/明确 for_tests 的合同，保留原同步行为。搜索仅用于 default-branch 定位，不能把搜索默认分支当固定 production；包中分别保存原搜索与固定文件身份，READ_SCOPE 不把大型支持文件的局部调用段冒充全文语义审读。

没有把整个 MessageProcessor 或 ThreadManager 对象移入 blocking task。app-server 原 runtime-owner 注释要求 embedded capabilities 不因外层丢弃而留在 detached task；本修复只移动缓存目录安装工作。也不使用 current-thread 不支持的 block_in_place。

## 新回归的辨别力

Config/Cwd 两例先由测试主线程持有真实安装 File lock；单独 OS thread 内建立 current-thread Tokio runtime，构造 deferred service，然后显式 poll 一次真实 snapshot future。持锁期间必须返回 Pending，并且真实 Tokio timer 要推进。测试主线程在收到计时器事件后释放锁，再 join 并断言出现 System scope skill。外部5秒 recv_timeout 只负责让旧同步实现的失败路径能释放锁，不能当生产超时；没有用 yield_now 推断别的任务已进入某条指令。它不声称观察到了精确 flock syscall 等待点。

若 async 安装点回退同步，则 runtime 在首次 poll 被锁阻塞，外部超时先释放锁，回归失败但可 join；若静默跳过安装，则 System skill 断言失败。三条 V1 fixture 另覆盖真实 WouldBlock 后 marker 重读、锁打开失败保持原目录、替换失败释放锁。全部六个新测试均未执行，不能把定义当 PASS。

## 保留边界与性能代价

- blocking pool 中已开始的安装不会因外层 future 丢弃而被中断；它继续仅持有目录值/文件句柄，按同一同步锁完成或失败。没有 hard cancellation、锁等待时限、runtime shutdown 完成上限的保证。等待其他进程无限持锁仍可能占一个 blocking thread，Tokio 自身 pool 上限/队列不变。
- 每次启用系统技能的 root 请求增加一次 blocking-pool 调度/JoinHandle await，包括 marker 命中的请求；原 marker fingerprint/文件工作本来就在该请求路径。不同请求可排队于同一文件锁，没有新增自造并发/重试帽。
- 普通 ThreadManager 构造的物理安装从 eager startup 改为首次真实 async root 请求；从未读取系统技能的 manager 不再仅因构造写缓存。保留公开 eager service constructors，兼容明确需要构造即安装的同步调用者。
- 原 I/O 错误是 best-effort 记录然后继续发现其他 roots，本后继不扩大为所有安装错误必定 fail-closed。锁冲突是等待，不走错误/缺技能分支。runtime 拒绝尚未开始的 blocking task 是另行记录的失败，不等价安装成功。
- 同版本合作写者串行化，不保证跨版本 reader snapshot、旧未修补 writer 合作、目录替换崩溃原子性、fsync 持久性或失败保留旧树。
- 原 CWD 单一 map、config+FS key、TTL/权限/费用没有改动。此修复不新增 canonical 覆盖信用。

状态：源码文本构造、全文件 SHA/Git OID、前像/新增缺席、diff 正向重建可做；AST/import/Rust/测试/H/CI/模型/普通 ref 全部0。正常门见 NORMAL_GATE_PLAN.md。
