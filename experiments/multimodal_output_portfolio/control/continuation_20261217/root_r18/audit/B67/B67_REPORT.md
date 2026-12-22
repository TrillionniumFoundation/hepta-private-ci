# B67：工程控制与自治迭代支撑源码完整审计

## 结论与接收范围

在固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 上，ROOT 批准的 50 个文件已逐行完整语义审阅：**816,948 字节，21,259 行，50 个不同 Git blob**。其中 31 个 Python 产品文件、18 个 Python 回归文件、1 个 SQL schema。精确范围为已批准的 scope `328f427a39fcc4eb3d5b24dcf32d552d17fed142`。

本批确认了真实可调用的工程控制、候选沙箱、SQLite 状态、worker 生命周期、集成队列、只读发现和固定 counter 服务。它们有助于实现可靠的研究迭代执行，但不能充当全模态 encoder、NDU 优化器、学习型控制策略、通用 HIA 执行器或真实生产部署完成的证据。

共记录 **7 项源码层缺口**。它们的代码路径与影响已完成静态复核，均未执行原生触发回归，也没有修复或闭合声明。问题优先级用于安排工程验证，不是已经测得的生产故障等级。

本批权限与状态：**H = 0；native = 0；ref/branch/commit 修改 = 0；formal coverage 自行增加 = 0**。ROOT 接收前仍以已接受 3293 / 12636 为准；50 条只列为待接收新路径。完整 readset、逐文件结论、源码原件、父树证据、回归设计均在同一交付中。

## 1. 为何选择这 50 条

原请求优先的 neuron、NDU、learning、encoder/state/operator/control、inference、Agentd、研究实验等根目录，在当前固定树与已有正式索引之间已没有可新增计数的实际源码路径。本批因此选取尚未覆盖的 `tools/hepta-engineering-control` 产品和回归实现，检查自治研究循环真正需要的调度、执行边界、身份绑定、持久化恢复与完成证据，而不以重复阅读或历史复制源码增加覆盖。

原 scope 在 B66 接收前写成 3243 + 排除 B66 的 50 条。ROOT 后来已接收 B66，索引为 `f4ace9114b7c7a073589cbdc1a5878936b186f8e`，正式数为 3293。本批独立从完整收到的 3243 索引和 B66 scope 重建 3293 条排除集合；不冒称再次全文接收了新 3293 索引。ROOT 已核范围零交集并批准。

## 2. 实际落地的部分与证据边界

| 实现面 | 源码确认的功能 | 本批不能据此确认的内容 |
|---|---|---|
| EngineeringStore / SCHEMA | SQLite 事务、WAL/FULL、版本迁移、schema 比较、租约/epoch/fencing、审计链与容量预留 | 多主高可用、真实外部审计锚或任意并发条件下的全局一致快照 |
| orchestration / worker lifecycle | 有界 DAG、路径范围、贪心优先级、注册/claim/heartbeat/result、重试上限、恢复与容量释放 | 学习型 NDU policy、全局最优任务组合、长时无人干预研究必然收敛 |
| candidate / sandbox coordinator | 精确 Git blob 物化、受保护 oracle 路径、候选前后像、bubblewrap 或明确 fixture 模式、主机级 flock 槽 | 所有控制器工作都受同一端到端 wall budget 限制；本批发现相关缺口 |
| evidence / seal / integration queue | source/base/merge/父链/签发者/时间窗口绑定，密封候选审阅与阶段观察 | 单凭 reference fixture 就具有独立 CI 完成、外部集成观察、merge/release 权限 |
| assimilation discovery / proposal | 指定目录描述符读取、字节上限、两遍文件身份核对、Debian 选定元数据、proposed/dormant bundle | 冻结 rootfs 的真实性、主机授权/撤销、完整 systemd 有效配置、运行中服务图 |
| owned_service / counter_task | 实际子进程、单 writer SQLite、代际 fencing、迁移、提交后丢失确认、重新协调、固定 counter 任务 | 通用 systemd 管理器、生产 Agentd C1、神经策略、一般 HIA backend |
| inventory / W0 snapshot | 40 模块、7 lane 的源码/文档/所有权映射与漂移检查 | formal W0 通过、lane admission、真实部署或已完成语义验收 |

这些边界不是本批添加的假设性警告：产品回执本身明确保留 `independentCompletionProved=false`、`externalIntegrationObservationProved=false`，库存保留 `runtimeVerified=false`，W0 保留 `formalW0Passed=false`，发现/候选保留 `activation=false` 与主机授权未核验的字段。应在项目总进度中保留这些原有语义。

## 3. 七项源码问题

### B67-01：Git “隔离读取”仍继承仓库选择环境

`control_engineering_v2/git_security.py:14–25` 复制整个环境，只覆盖 NOSYSTEM、GLOBAL、NO_REPLACE、PROMPT 与 locale。GIT_DIR、GIT_WORK_TREE、GIT_INDEX_FILE 及环境 config-count/key/value 等没有被清理。`run_git_bytes` 使用 `git -C <root>`，不会单凭显式 root 消除这些继承配置的影响。仓库 work envelope、evidence、candidate 等实际路径使用该机制；deployment inventory / W0 的 Git helper 隔离更弱。

因此，函数名和文档中的 hermetic 不能直接用作“只观察指定仓库”的保证。另一个明确边界是 stdout/stderr 上限在 `subprocess.run` 完整捕获后才检查，它不是实时内存上限。

**回归门：**两个一次性本地仓库和独立索引，分别引入各仓库选择/config 环境，要求公开 admission/evidence 要么仍观察指定根，要么明确拒绝；保留干净正例。不修改用户全局 Git 配置。硬输出上限若仍属于合同，应另测流式截断/停止，而不以事后长度判断冒充实时限制。

本项是来源身份与配置互操作问题，不涉及哈希或签名算法分析。

### B67-02：SQL schema 归一化改变了字面量语义

`control_plane.py:83–99` 对整条 SQL 做 `split/join/lower`，连 CHECK 中的大小写敏感字符串一起改变。`SCHEMA.sql:23` 的 `'active'` 与 `'ACTIVE'` 在该比较器中相同，但不是同一个状态值约束。`_validate_schema_objects` 在启动时依赖这份归一化比较。

在空的当前版本库中，其他完整性、容量和审计检查没有历史行可揭示这种定义差别。已有测试改变运算符/范围，没有覆盖单个状态字面量大小写变化。本批纯 JS 小见证只验证实际文本归一化碰撞，没有运行 SQLite。

**回归门：**在新隔离库中，仅改一个状态字面量建立同版本 schema，启动必须在任何新写入前报 definition mismatch；原 schema 必须通过。修复应只归一化合法语法差异，保留引号内内容，而不是把整个 SQL 当无大小写文本。

### B67-03：多技能 worker 的排序在注册、计划与 claim 间不一致

`worker_lifecycle.py:241–248` 注册时对 skills 排序后形成 profile；`orchestration.py:447–451` 持久化 worker 行时保留调用者原顺序；claim 在 `worker_lifecycle.py:426–434` 直接使用计划中的 tuple。资格判断实际使用集合，故同一有效集合 `("zeta","alpha")` 可能注册、规划成功，随后被当成 profile drift 拒绝。

现有 worker/runtime 回归使用单技能，不能区分这个情况。

**回归门：**同一两个技能的正序和逆序，完整走真实临时 store 的注册→计划→claim，均应成功；真正增删技能仍拒绝。统一语义 profile 的集合排序，不应改写已签发 receipt 的原字节。

### B67-04：公开 wrapper 在数量门前耗尽 iterable

`sandbox_control.py:173` 及 `mutation_testing.py:126` 先执行 `tuple(tuple(item) for item in checks)`。外层数量和内层参数限制只在后续 `sandbox_candidate` 中执行。这使 Python API 的巨大或不终止 iterator 能在 host admission 和上限判断之前消耗资源；非 Sequence 的内层 generator 也先被穷尽。

CLI 的 2 MiB 输入门不能替代 Python API 的有界消费。

**回归门：**使用有限、计数并在越过 MAX_CHECKS+1 时主动报错的 iterator，验证稳定拒绝且无 runner/lease 进入；非 Sequence 内层不应被耗尽。修复可共享有界检查归一化函数，先检形状再复制；不需要运行无限循环来证明问题。

### B67-05：wall budget 没覆盖流式物化与最终验证

`candidate.py:828–932` 在 cat-file 的 stdout 上阻塞 readline/read，只有读取全部记录后才执行进程 wait timeout。总时间在每个 check 前计算剩余量；最后一次成功 check 之后的源码/树扫描与末次 Git 读取没有最终预算拒绝。receipt 的耗时会记录迟到，但 passed 仅由检查数量与退出码决定。临时目录清理又发生在 receipt 构造之后的 context exit。

这支持“每个 check 有进程等待限制”，不能支持“整个 controller 必定在同一 wall budget 内完成”。

**回归门：**独立流式 fixture 在一条有限记录前停顿，验证拥有的子进程按单调 deadline 终止；另以确定性 clock 仅在最终验证阶段跨越预算，要求拒绝，保留未超预算正例。若清理开销另算，应明确监督者预算与候选预算的分界。

### B67-06：mutation gate 把未进入程序的失败当成杀死 mutant

`candidate.py:381–399` 明确在 Popen/preexec 失败时返回 127，并注释“没有 candidate instruction 执行”。`mutation_testing.py:97–108` 接受带非零 check 的 rejected receipt，随后 `192–207` 把所有 rejected mutant 放入 killed 集合；若全如此可报告 passed。

因此，baseline 成功、mutant 仅在进程准入阶段失败，也可能被当成测试集成功识别 mutation。它没有证明 oracle 真正执行或区分了语义变化。

**回归门：**baseline 先真实通过；mutant 注入 preexec admission 失败，mutation gate 必须不通过并分类为基础设施/未决；真正进入程序后的语义失败则可以计作 killed。数值 127 本身不足以区分，需结构化执行结果，不应仅把某个退出码列入黑名单。

### B67-07：集成队列内容没有从已存 orchestration plan 派生

`integration_controller.py:422–457` 只查询已存 semantic_digest，并与调用者提供的 `plan.base_schedule_digest` 比较；assignments、integration_order、merge_queue 只互相比对。一个保留旧 digest、但内部一致地重排或更改项目的调用者 plan 可能发布不同队列。`integration_context_binding:215–257` 后续分别校验队列与已存计划的 digest，也没有核对派生关系。

这不自动获得 merge/release 权限，也不是签名原语缺陷；它破坏的是“该队列来自这份不可变已存计划”的功能合同。

**回归门：**持久化两个独立包的真实计划；把调用者计划内部一致地重排、保留 generation/digest 后发布，必须在队列或审计写入前拒绝。原计划正常发布与精确 replay 保持成功。直接从校验后的 plan_json 导出队列，或比较全部相关规范内容，均可作为最小修复方向。

## 4. 没有误报成缺陷的事项

- 新建 SandboxCoordinator 并不绕过主机槽位：同一 UID 使用共享 flock 槽。
- 下层 lease 较长并不证明 worker 可在 envelope 到期后继续：claim/heartbeat deadline 会取上限。
- frontier 改变后的 replay 冲突属于预期防漂移语义。
- legacy closure 的记录时刻问题没有直接沿用到公开 sealed 路径。
- raw integration reconciliation 是内部 owner 原语，没有从 package 公开；不能把它误报为公开签名绕过。
- 外部审计锚与多次状态读取的并发一致快照需要原生/调用方条件验证；本批没有构造并发反例，因此没有升格为第八项缺陷。
- 所有已有签名/HMAC/哈希只按回执、配置、互操作和内容完整性使用审阅；没有开展密码分析。

## 5. 与原研究目标的连接

基于 encoder 初始状态、forward output process、动态 NDU 和 Merton 类资源选择的主线，需要一个可信的实验与推理执行系统：输入与 checkpoint 身份准确，候选资源受界，实际执行失败不混成科学成功，训练/推理结果可恢复且不可被错配到别的计划。B67 的七项问题正位于这些工程支撑环节。

这一批的优先级评分是工程任务的有限贪心调度，不是 NDU/HJB/Bellman 方程，也不是多模态输出组合的全局最优解。固定 counter 消费者证明的是恢复语义的实现，不是学习型 policy。只读发现的 typed operations 和 proposed bundles 可作为未来 HIA 契约/桥接的输入，但本批没有可据以认定 HIA 已执行完整训练或推理的链。

因此，总进度应分别报告：已有源代码与有限验证链、真实执行回执、有限候选的科学改善，以及仍未证明的全局/跨分布/一般化性质。不能把工程控制目录覆盖提高或 reference fixture 通过写成原研究目标全部 blocker 闭合。

## 6. 完整性、复核与下一步

本批实际运行的唯一检查是纯 JavaScript：**887 条**完整性、路径排除、逐行区间、直接父树、源码谓词与有限文本见证断言通过。它重新计算了 **7 个完整 Git tree 对象（142 个直接 entry）**，并核了所有 50 个源码的 Git blob、SHA-256、字节、物理行数、无缺口 read ranges 与已接受集合零交集。

这些机械检查用于确认本报告讨论的是固定原件，不能替代逐文件语义阅读。完整 50 文件的结论保存在 readset。校验器首次开发运行曾因“每文件至少两段备注”的人为 bookkeeping 条件拒绝一个已完整审阅的一段式记录；现改为至少一个实质结论，源码与阅读范围未变。没有隐藏产品或原生测试失败。

`B67_GATES.json` 给出 18 个本批已读回归模块的候选命令和七项新增的判别性回归设计。它不是 H_PROCESS，也没有运行。后续由 ROOT 冻结新隔离环境、补丁与资源，保留完整日志和 skip/实际执行计数；strong sandbox 的缺依赖或 skip 不可算通过。

本交付只请求 ROOT 按 50 个真实新路径接收语义覆盖，并据七项 gate 安排最小修复与独立原生验证。它不申请扩大权限、不提交分支、不宣称上述七项已关闭。
