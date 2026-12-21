# Batch 30：50 个完整原文件的语义审阅矩阵

固定 main 9b849ab60cb26677831b3fcac409317093e9585e；仅静态全文件阅读。每条来源的精确 bytes / SHA / blob / 连续分段见 SOURCE_IDENTITIES.json。表内测试只表示原定义，未运行。

## 01. codex-rs/hepta-matrixd/src/bin/hepta-agent-chat-host.rs

Git 9f8e25a86978f7cee86b3e779a459719d0a92c45；2244 B / 62 行；1 个完整段；分类 implementation_candidate。

完整62行。私有stdio host只接受6个固定host参数，连接exact-generation AgentChatSession；输入逐行最多MAX_CHAT_FRAME_BYTES+1且必须换行结尾，正常JSON分派，错误只返回固定摘要和reconcileMutation标志。未开网络listener或读取/发放新凭据。同步stdio仍由main任务串行处理。

研究消费者边界：文字AppServer入口，不执行plan-gated数值模型/NDU训练。

普通功能 / 证据缺口：通用错误标志对所有dispatch错误均要求reconcile；Create无显式operation_id的恢复语义需要结合UI调用者确认，本文件不足以判实际缺陷。

引用：14–31 host参数与连接scope；32–60 有界输入帧、dispatch和固定错误输出。

限制：完整静态源码，未执行host或测试 不将stdout异常等价于远端mutation未发生

## 02. codex-rs/hepta-matrixd/src/bin/hepta-matrix-send-observer.rs

Git 88f66390e04b68f80a4781acd6aa3e5f8de435c1；215 B / 7 行；1 个完整段；分类 implementation_candidate。

完整7行。仅提示使用真正拥有durable inbox/outbox与SDK transport的hepta-matrixd并退出64；不是可运行的独立生产observer。

研究消费者边界：占位/退役入口不构成发送观察或数值推理实现。

引用：1–7 明确禁用独立host。

限制：未执行exit路径

## 03. codex-rs/hepta-matrixd/src/chat.rs

Git f17f6778230181146cf600cb1642753966a89149；15586 B / 420 行；3 个完整段；分类 implementation_candidate。

完整420行。Generic AppServer chat以trusted project/workspace/session/generation建立transport并持有notification task；spawn后直接构造owner，Drop请求abort。每次dispatch校原session/generation/connected并以10秒deadline执行，实际execute再核agentd ready/notfenced；list/read/resume/timeline均保project/workspace/source限定。Send与Reconcile沿原同operation_id/payload identity分别用AllowIfAbsent/ReconcileOnly，Cancel仅回CancelRequested。当前只映射文本UserInput和文本消息；响应验证后再核序列化总帧界；显示字符串按UTF8边界截断且保留标记。审批请求主动拒绝，不自动批准；lag/disconnect置失联。

研究消费者边界：源显式不调用plan-gated Hepta worker；这条chat是generic AppServer文字交互，不是encoder→NDU→weights训练链。

普通功能 / 证据缺口：Create调用ThreadStart但无显式operation_id；外层统一timeout/reconcile提示的调用者恢复方式尚需实际UI链确认，当前仅列阅读问题。

引用：39–109 初始化、task所有权、通知与审批处理；113–141 当前连接与deadline/完整响应帧校验；160–321 真实AppServer调用及mutation原身份；323–405 Drop、显示边界与真实scope。

限制：所有代码仅静态；abort请求不等于已等待后台资源终态 未对既有摘要/签名算法做密码分析

## 04. codex-rs/hepta-matrixd/src/chat_http.rs

Git 18ba03b6c9ad7664ac26c7a4fb32f2ddd29ab403；4627 B / 140 行；1 个完整段；分类 implementation_candidate。

完整140行。仅为既有same-origin已认证HTTP服务提供可选组合，不创建listener或默认cookie verifier；部署注入authenticator并固定principal/origin/CSRF/session/generation，每次请求重验。请求容量8个try_acquire，固定POST/media/body上限后才JSON解析并dispatch；generation和scope不来自请求外的新owner。仅审既有比较API正常功能，不评价密码学或侧信道。

研究消费者边界：HTTP接入外壳，尚非独立部署服务、模型encoder或训练实现。

引用：10–67 部署责任与单principal绑定；69–126 有界handle与逐请求验证。

限制：未执行HTTP请求或认证测试 部署authenticator实现不在此文件

## 05. codex-rs/hepta-matrixd/src/chat_http_tests.rs

Git 1e57bf8a6a8d6f71141f74618d32afd8f372334c；3604 B / 135 行；1 个完整段；分类 test_or_test_support_source。

完整135行。FixtureAuth控制本地合同样例，三项测试定义覆盖不同principal/过期身份、origin/CSRF/method/media/body界及session/generation/不接受额外authority字段。只审已有普通边界断言，不进行网络复现。

研究消费者边界：是接入边界测试源码，非实际部署认证或模型质量证据。

引用：1–32 本地fixture；34–135 三项合同断言定义。

限制：测试未执行；不将assert内容当通过 不外推FixtureAuth可用于生产

## 06. codex-rs/hepta-matrixd/src/chat_live.rs

Git 26b157d99b967ea5ca56470f175d752cee031f43；5226 B / 155 行；1 个完整段；分类 implementation_candidate。

完整155行。连接本地有界VecDeque接收assistant delta及文本item start/complete，按thread/item匹配，delta另核turn；缓存总数MAX_CHAT_PAGE，显示由上层UTF8边界限制。merge只在完整有界active-turn membership窗口、同thread/active和未被durable/raw集合覆盖时填剩余容量，绝不挤掉authority rows。membership对有next_cursor、数量过大、跨turn、坏ID或重复ID返回Incomplete。它不是durable history owner。

研究消费者边界：文本UI增量投影，不执行模型forward、训练或checkpoint。

引用：16–81 有界通知缓存与更新；82–146 完整active窗口下的保守merge。

限制：仅静态阅读，不证明事件源实际运行 缓存完整性不可替代durable history

## 07. codex-rs/hepta-matrixd/src/chat_live_tests.rs

Git f6e4db665401f05b35017fb640a5562b3a86f762；5966 B / 170 行；1 个完整段；分类 test_or_test_support_source。

完整170行。七项本地普通测试定义覆盖thread隔离、Unicode/缓存界、durable final优先、完成消息替换截断prefix、满页不挤掉原行、raw item membership/partial窗口拒绝和已有final不可回退。包含四字节emoji正常显示样例但无执行。

研究消费者边界：文本显示一致性测试，不是数值模型训练/推理性能证据。

引用：19–170 七项live显示与authority优先回归定义。

限制：完整源码，所有测试未运行

## 08. codex-rs/hepta-matrixd/src/chat_tests.rs

Git 1650089895940a2920c5636220eae9d57f96abae；5242 B / 132 行；1 个完整段；分类 test_or_test_support_source。

完整132行。三项普通unit定义检查trusted project/workspace/source/ephemeral scope、Unicode显示界及仅user/assistant文本映射；另Unix本地socket fixture验证connect在agent/generation不符或fenced/notready时止于AppServer连接之前。这里是测试定义，非真实Agent/Core运行证据。

研究消费者边界：验证generic文字接入合同，不执行神经数值模型。

引用：12–67 三项显示/scope普通断言；69–132 本地Agentd协议fixture。

限制：所有测试未执行；不外推fixture为真实产品运行

## 09. codex-rs/hepta-matrixd/src/chat_timeline.rs

Git f90d7c4c62903a1c836c009e71aa10d837d07ca9；3358 B / 84 行；1 个完整段；分类 implementation_candidate。

完整84行。timeline先核threadscope，读取最新turn识别InProgress；latest page有active时给live留一个有界slot但至少取1原行。持久item分页用原cursor/limit，超量拒绝，文本行转正序。只在最新页且active存在时另取MAX_CHAT_PAGE大小的完整active raw membership窗口，让live cache补剩余容量；返回原durable next_cursor，不删/挤原行。

研究消费者边界：真实AppServer分页显示消费者，没有数值encoder或NDU训练接线。

引用：11–56 真实thread/turn/items分页与边界；57–82 完整active窗口后live补位及原cursor。

限制：完整静态；latest/active是多次RPC观察，不称原子全局snapshot

## 10. codex-rs/hepta-matrixd/src/chat_uds_tests.rs

Git 4e3e9124df691ae4f85bec53dcef15e19317a355；17251 B / 409 行；3 个完整段；分类 test_or_test_support_source。

完整409行。真实production adapter/client在本地UDS+初始化WebSocket上传输，但Agentd/AppServer对端是脚本fixture，不是Core或模型。5项测试定义：fixture响应匹配实际协议、list/create/resume/send/timeline/cancel正常往返及scope/health重验、丢ACK后同operation reconnect reconcile无第二admission、初始化home不符提前拒绝、审批显式拒绝并可见。Fixture持有两个spawn handle并Drop abort，固定2秒观察poll仅测试定义，未执行。

研究消费者边界：真实客户端序列化/调用接线证据，仍不是live模型/account/homeserver或数值NDU运行。

普通功能 / 证据缺口：测试loss-ACK专门覆盖Send/Reconcile；Create只做正常返回，不解释Create超时后的owner恢复，保留跨UI阅读问题。

引用：1–8 源码显式声明fixture与真实Core边界；65–226 本地协议peer和持有任务；243–409 5项已有正常交互/恢复测试定义。

限制：测试和socket未执行 不把脚本fixture admissions计数当生产训练或真实Core调用结果

## 11. codex-rs/hepta-matrixd/src/config.rs

Git 601296ef8443015937eec4a3681a2c94c25c1c2a；20650 B / 551 行；4 个完整段；分类 implementation_candidate。

完整551行。显式分开agent spawn generation、运行registry generation和Matrix plane epoch；配置要求registry当前Running且generation=spawn+1，非零epoch、原binding字段及既有library identity一致。env或有界公开binding文件构造配置，sync窗口1..256、timeout1–30秒；credentials不序列化且Debug遮盖，文件读取限regular/owner-only/64KiB并去尾CRLF，环境分支只作为进程配置。所有操作这里只读源，没有读实际环境或秘密。

研究消费者边界：真实服务启动配置与身份绑定，不是numeric模型checkpoint/encoder初始化。

引用：60–145 process identity/secret类型与Debug；148–312 两个入口归一的配置边界；320–380 真实registry generation与binding；383–535 配置解析和文件合同。

限制：未执行from_environment/文件secret读取 既有hash只核功能接线，不开展密码分析 静态时点校验不代表后续registry永远不变，后续runner仍须重验

## 12. codex-rs/hepta-matrixd/src/config/tests.rs

Git 14cc8ce6aa955912dc9a876ee1077edf302e9121；4084 B / 109 行；1 个完整段；分类 test_or_test_support_source。

完整109行。临时fleet按Registered→Starting→Running形成真实registry类型fixture，两项测试定义核spawn1对应running2配置并Debug不输出测试secret、以及错误spawn2被GenerationFenced拒绝。测试数据为静态dummy，未操作实际credential或运行fixture。

研究消费者边界：启动配置普通回归定义，无模型训练证据。

引用：14–65 正常registry/binding fixture；67–109 两项配置与代际断言。

限制：未执行测试或创建fleet

## 13. codex-rs/hepta-matrixd/src/control.rs

Git 9a9c213802234aed2a82b4bceeaa1d64b292b56a；36311 B / 983 行；11 个完整段；分类 implementation_candidate。

本地 Matrix 控制端以身份/fence、持久队列与 AppServer transport 组成 health/snapshot/events/cancel/approval 服务。mutations 由单许可串行；approval 先持久 resolving，再送既有 transport，再 complete，并处理权威 resolved 事件先完成的竞态。UDS 限 32 连接、每连接 2 秒，读取和序列化后发送均核整帧字节上界。

研究消费者边界：读取持久控制状态并调用通用 AppServer 取消/审批；没有 encoder、NDU 求值、数值权重训练或 checkpoint 加载。

普通功能 / 证据缺口：B29 的最大 ASCII fixture 问题在真实 sender 处得到边界限定：响应实际 JSON+newline 过大即返回错误而不发送；现有测试未穷尽所有合法转义内容页的成功可交付性，本审阅不把此描述为已复现故障。 run 的 listener cancellation 不等待已生成连接任务；每任务另有固定 2 秒 timeout。这里只能说明该所有权/超时合同，不能称取消时所有连接已立即终止。

引用：98–145 连接事实决定 Ready/Degraded/Fenced/Draining，非模型推理健康证明。；201–302 请求身份、fence、当前 active pair、允许决策及持久 resolving/complete 路径。；333–417 owner-peer UDS、并发/超时、输入帧及真实序列化输出帧大小检查。；691–982 六个本地功能测试定义，涵盖身份、重复取消、决策重试、权威事件竞态和 UDS 健康；本次未运行。。

限制：固定 9b849 源静态全文；未执行 UDS、权限操作、测试或真实模型。 原 b30r020–022 被输出上下文截断，零信用；仅以 b30r165–171 精确连续补读获得相应覆盖。 签名/摘要相关类型仅按已有接口集成理解，未进行密码学强度分析。

## 14. codex-rs/hepta-matrixd/src/final_use.rs

Git 5146bd97725079a7b2b943bd19d1487c77f781b5；17731 B / 491 行；3 个完整段；分类 implementation_candidate。

Matrix 出站最终使用授权适配器按私有宿主配置建立现有 authority 和独立撤销 feed。Unix 路径在启动时 probe，逐请求刷新撤销视图并以固定 100–10000ms timeout 请求既有 broker；响应 schema 和 binding 必须与请求相同。未配置返回 None；非 Unix 已配置明确 UnsupportedPlatform。

研究消费者边界：供真实 Matrix SDK final-use authorizer 消费；是现有授权与撤销合同的实现接线，非生成、训练、NDU 或数值 checkpoint。

引用：27–118 固定配置/撤销/帧上限、现有 verifier/authority API 初始化、probe 后才返回 broker。；132–200 每次请求先刷新撤销再做有界 broker RPC，响应绑定和版本一致性检查。；214–304 SDK authorizer 接口连接和平台/私有 socket 合同。；424–490 五个配置/撤销更新/可用性功能测试定义，未运行。。

限制：只读已有安全接口以核功能与兼容；未研究密码学、未访问配置或凭据、未调用 broker。 源码中的测试使用固定本地 fixture，不能视为实际授权配置或运行证据。

## 15. codex-rs/hepta-matrixd/src/final_use/revocation_file.rs

Git 91fad7b567bd8877017745bcf7c9dd874733a2f1；7560 B / 240 行；2 个完整段；分类 implementation_candidate。

独立撤销发布读取器缓存已接受文件身份与有效期。每次 refresh 仍重新验证文件身份与私有元数据；同一身份未变走不重解析快路，文件替换后由调用者接受原语义才更新缓存。时间倒退拒绝，未变化发布到期拒绝，同 inode 改写不作为新发布接纳。

研究消费者边界：final_use broker 的撤销视图缓存；不进行模型、NDU、训练或权重加载。

引用：32–82 open/refresh 的接受后缓存、有效期及观察时间单调合同。；126–163 changed/unchanged 分支与有界 JSON 读。；166–235 现有文件身份和私有读合同的功能核对，不改权限。。

限制：仅静态实现及调用合同，未读取真实撤销文件或运行接口。 不评估签名数学或研究安全保护的绕过。

## 16. codex-rs/hepta-matrixd/src/final_use/revocation_file_tests.rs

Git 18b7f425c0385b88cc4393c2a607e9e53b03f8fa；5686 B / 180 行；1 个完整段；分类 test_or_test_support_source。

五个本地 fixture 测试分别约束 unchanged 快路、原子替换一次应用、同 inode 改写拒绝、拒绝发布不缓存及过期后时间倒退不复活；回调仅测试读取器状态机，不等同端到端 verifier 测试。

研究消费者边界：用于既有 broker 文件缓存单元回归；与 encoder/NDU 无数值消费关系。

引用：50–64 fixture 的接受回调/原子 replacement，非实际 distributor。；66–180 五种正常缓存/发布生命周期边界的测试定义。。

限制：本次未执行测试、未生成签名或读真实文件，源码 fixture 不计运行成功。

## 17. codex-rs/hepta-matrixd/src/lib.rs

Git 5f1141699b15e6eceaded0e8bf0d408d69fc61d1；41933 B / 1146 行；8 个完整段；分类 implementation_candidate。

Matrix-to-AppServer 桥显式限制输入为非空 Text，按 Agent/room 稳定 project 和 exact thread binding 调用原 ThreadQueueReconcile 原子接口。AllowIfAbsent 与 ReconcileOnly 保持区分；失去既有 Core 记录不授权再入队。只有在 durable thread id 已存在时允许空列表恢复该 exact id。连接经 exact-generation Agentd health/ingress 与 AppServer home 一致性。

研究消费者边界：文字 Matrix事件→通用 AppServer/Core 队列 admission；本文件既无全模态 encoder，也无 NDU forward/adjoint、数值权重更新或 checkpoint loader。

普通功能 / 证据缺口：ThreadStart 初建 API 没有 operation id；已保存 durable thread id 的恢复保障不能自动覆盖首次 start 的应答未知窗口。这里只记录接口边界，待完整 runtime/测试链核对，不提前声称出现重复模型执行。

引用：120–159 声明的最强保证仅 stable client message 的 persisted Core admission，明确排除 Matrix delivery/任意外部效果。；336–516 单进程串行、text-only 输入、队列响应和完整 ordered input 的既有 canonical identity 一致。；518–613 分页有界/重复 cursor 拒绝、已有 durable exact thread 恢复与初建 thread 分开。；704–769 Agentd generation、就绪/隔离、session ingress 与 home 绑定。；929–1106 真实 AppServer create/list/start/reconcile 参数映射；仅调用既有摘要 API。。

限制：源码能证明调用与数据合同，不能据此声称实际 Core/model 运行成功。 既有 SHA/签名接口只核一致性接线，未分析或尝试削弱其保护。 原固定树中的代码与后来 ROOT PR gate 结果分别记账。

## 18. codex-rs/hepta-matrixd/src/main.rs

Git c002f3128405199c6eb6e8198b14f33b23343810；215 B / 8 行；1 个完整段；分类 implementation_candidate。

8 行默认二进制入口从现有环境配置构造 MatrixdConfig，并 await 本库 run。

研究消费者边界：启动 Matrix sidecar 文字/队列通路；入口本身不载入模型或数值 checkpoint。

引用：3–7 实际产品入口连接 config 与 runner，无替代 stub。。

限制：未启动二进制或读取进程环境。

## 19. codex-rs/hepta-matrixd/src/runner.rs

Git 88cd3d50487494028e755343b79f336bb3c147e2；40890 B / 1105 行；7 个完整段；分类 implementation_candidate。

实际 sidecar 入口先进程锁后 store、final-use 和房间绑定，再连 exact Agentd、构造 runtime，并调用 SDK login_or_restore。完整首次 durable sync 先于恢复快照、逐已有 exact thread resume 与 recovery；之后才暴露控制端和任务。Matrix-plane generation 恒为 1，与替换 Agentd spawn lease 分离。可选 final-use 缺失只禁用出站，不伪造送达。

研究消费者边界：Matrix SDK durable sync→SQLite inbox→AppServer/Core admission→通知projector→outbox→已有final-use授权→SDK送出；所有处理是文字事件/控制面，并无 encoder、NDU、梯度或数值 checkpoint 消费。

普通功能 / 证据缺口：B29 对单独 public restore 的 timeout 问题不能投射到本 runner：这里实际只调用 login_or_restore（105–112）；后者与 public restore 是不同入口。 首次 thread/start 应答未知窗口仍需与 runtime 恢复分支合看；本文件保存/恢复的权威仅是已经入持久 store 的 thread id。

引用：70–155 真实初始化/SDK 恢复及首次 sync→resume→recover→控制就绪顺序。；156–258 JoinSet 中 sync/inbox/projector/可选outbox/health 的所有权；首任务/信号触发统一取消、5秒grace、abort、close。；261–328 冷启动同步先行与 exact current owner/revision/generation 的线程订阅。；372–448 房间重绑定一致性、每100ms持久恢复与遥测。；459–633 真实 AppServer 事件和 owner-local审批入持久存储，未知 request拒绝。；878–910 每秒监测原 Agentd generation，不就绪/fenced使全sidecar退出。；1010–1104 四项本地 source-order/summary合同测试定义，未运行。。

限制：本次仅静态读取，不登录、发消息、发审批或运行任何task/test。 固定源码自带 source字符串测试仅能约束写法，不能代替实际行为门。 已有 ROOT 其他PR执行结果未计作这份9b849 runner实际运行。

## 20. codex-rs/hepta-matrixd/src/runner_startup_tests.rs

Git 4e8f284ff2e3bbf5bccdf0c8dbcf90915151aa90；10649 B / 318 行；2 个完整段；分类 test_or_test_support_source。

两个 controlled fixture 回归验证首次 sync 未结束/失败时不 resume 或处理旧 inbox，以及原子 redaction batch 完成后先 resume 再仅处理 survivor。真实 MatrixDurableStore 与模拟 StartupBridge 共同验证启动排序。

研究消费者边界：支持 runner durable sync→recovery 的正常冷恢复合同；无 encoder/NDU 数值执行。

引用：33–75 AppServer bridge 使用 trace fixture，未运行真实 Core。；164–225 同步 pending/failure 保持 inbox 与调用轨迹不变。；228–318 V2 redaction durable commit 先于 resume/ensure/submit，deleted 不创建 dispatch。。

限制：只有测试定义及静态逻辑审阅，未执行 SQLite、fixture 或模型。

## 21. codex-rs/hepta-matrixd/src/runtime/input.rs

Git 03378e7016018af2a21d9b246e671649cd1e1100；2098 B / 69 行；1 个完整段；分类 implementation_candidate。

运行时只接收 m.room.message/m.text 非空 plain body；已知 mentions 按类型解析但不赋予权威，presentation 字段忽略，replacement/annotation 不成为新命令，plain reply 和 m.thread 保留原 body。

研究消费者边界：Matrix 文本规范化/类型筛选，不是多模态 encoder 或向量化初值；没有声音、图片、视频处理。

引用：16–41 plain body 与 typed critical fields，未知展示扩展不复制进输入。；43–69 唯一实际输出为 UserInput::Text，text_elements 为空。。

限制：静态全文件，无输入复现或运行。

## 22. codex-rs/hepta-matrixd/src/runtime/recovery.rs

Git a1e9da3f2d97aaf5167f14f2c6d820072f1e9c49；8173 B / 219 行；2 个完整段；分类 implementation_candidate。

恢复按持久 due 集合和 max64 batch 调度，250ms 为安全事件边界上的合作预算；只 semaphore 等待可被预算取消，一旦获得 admission gate 则等待当前事件完成并持久化 disposition。dependency 故障退避，身份/绑定/输入问题隔离，store/owner/lifecycle 失败继续向上使 owner 停止。

研究消费者边界：持久事件/Core队列的恢复调度，不是NDU动态规划；不能将250ms合作预算声称为每RPC硬时限。

引用：13–82 bounded due menu、budget、cancel-safe 等待和当前事件完整完成。；84–127 begin attempt→process→finish disposition，失败回写不被吞掉。；129–185 projection两次查现有 dispatch，必要时恢复当前线程候选，仍无法关联则 ProjectionPending，绝不伪造输出归属。；189–218 明确 retry/quarantine/必须上抛错误分类。。

限制：未执行恢复、故障或计时测试；只核源码中的状态转换。

## 23. codex-rs/hepta-matrixd/src/runtime/recovery_clock_tests.rs

Git 91237805726065a2eb8543f9e28b987baf171b06；1947 B / 56 行；1 个完整段；分类 test_or_test_support_source。

单个持久 due-time 功能回归定义固定49ms与50ms，核调度前不 admission，到期只处理一次。

研究消费者边界：证明意图是恢复时钟资格；非模型或NDU质量测试。

引用：16–56 真实store+FakeRuntimeBridge的due-time边界、调用计数与正常close。。

限制：测试仅静态已读，未运行。

## 24. codex-rs/hepta-matrixd/src/runtime/recovery_tests.rs

Git e781b47196638c9a24670812f7f6f68edd2d3dd7；12357 B / 359 行；3 个完整段；分类 test_or_test_support_source。

六个 fixture 回归定义约束 plain-text 规范化、持久退避与后续事件进展、合作预算不取消已取得资格的 admission、已有 turn 的 projection 不等待另一个 admission、仅当前线程恢复，以及缺失 Core 身份时不再 admission 或静默伪造 output。

研究消费者边界：测试文字事件排队和输出关联；没有实际模型、权重或训练。

引用：5–60 故障/慢等待均为本地可控 FakeRuntimeBridge，非第三方复现。；62–228 输入、durable due/重开、预算安全边界与身份顺序。；230–359 admission/projection分离、缺失关联的显式失败与无重复准入。。

限制：本次未执行测试、sleep、spawns或故障路径；只读现有定义。 测试中的budget可因单个事件而超出，不能从名字推导硬wall上界。

## 25. codex-rs/hepta-matrixd/src/runtime/telemetry.rs

Git 2069e753d437bd4e4d4b9578c51c9235e883f2a6；4010 B / 132 行；1 个完整段；分类 implementation_candidate。

进程内纯数值遥测记录 admission/projection semaphore 完成获取后的等待与持有时间 sum/max，以及输入拒绝类别；RAII guard drop 更新 hold。所有累加饱和、poison取旧值，不参与排程或授权。

研究消费者边界：队列运行观测；不是 NDU utility、奖励、梯度或训练指标。

引用：58–84 真正 acquire 后计数，guard持有许可。；86–113 固定类别与明确 process lifetime 非percentile/无authority schema。；116–132 drop记录hold，时间转换饱和。。

限制：静态读取，无实际性能采样；不能将sum/max作分位数。

## 26. codex-rs/hepta-matrixd/src/runtime/tests.rs

Git b65c4c9ecc906154555f9e38dfb60ac1787e97fd；22984 B / 655 行；4 个完整段；分类 test_or_test_support_source。

四个主要单元回归定义使用 FakeRuntimeBridge 与真实 durable store：已成功记录的 queue/turn 重开恢复且不重建thread；SDK mentions 的 typed text 一次入队；不支持消息与 lagged 明确失败；缺失既有 Core 记录隔离而不重建。输出采用手工 AgentMessage/Turn 通知，测试root/final/terminal和后续replacement的持久投影。

研究消费者边界：验证文字控制/存储合同的 fixture 定义；不是实际 Core、encoder、NDU 或权重训练实测。

普通功能 / 证据缺口：现有 restart 测试在 process_event 返回成功并持久 thread/queue 后才 close；不覆盖首次 thread/start 响应尚未知的窗口。

引用：46–186 桥内核为内存 fixture，admit/lose_core_record 是测试方法，不是真实模型。；291–493 正常 cold reopen、queue→turn、去重、final合并/replacement及change日志。；495–648 SDK输入互操作、unsupported/lagged和缺失Core identity边界。。

限制：本次未运行；函数名 exactly_once 的范围受 FakeRuntimeBridge 与已持久边界限定。

## 27. codex-rs/hepta-matrixd/src/send_observer.rs

Git b55bd89ccd87af9345754870f523165438b4361f；457 B / 9 行；1 个完整段；分类 implementation_candidate。

九行 compatibility re-export，将 dispatch authority/record/state 与容量常量统一到 MatrixDurableStore，显式没有第二份内存ledger或sender。

研究消费者边界：出站dispatch类型兼容面，不作模型执行。

引用：1–9 唯一send truth归属 store，无实现隐藏在本模块。。

限制：静态全文件；不把export视为新sender或运行证据。

## 28. codex-rs/hepta-matrixd/src/tests.rs

Git ca4cc29b6e20808e8820b0fbcadebf4283ac7b8c；16937 B / 494 行；3 个完整段；分类 test_or_test_support_source。

八个 FakeTransport 回归定义约束稳定 room project、已知 durable thread 重开恢复、空列表下exact id、单个atomic reconcile RPC、两种admission mode、全部typed outcomes和payload/identity一致性。fake thread/start成功返回后才模拟restart。

研究消费者边界：文字AppServer协议fixture；未触及实际多模态encoder或NDU训练。

普通功能 / 证据缺口：首次 thread/start 应答未知且未取得 durable id 的场景没有本文件测试覆盖；现有 first_message_crash 名称不应外推到该窗口。

引用：14–154 纯内存脚本transport，list可显式隐藏thread，reconcile响应人工排列。；226–301 已有成功thread id的恢复/冲突范围。；303–493 原子reconcile映射和不重建Missing/Cancelled边界。。

限制：静态阅读全文，测试均未执行；未生成密码学数据或分析摘要强度。

## 29. codex-rs/hepta-matrixd/tests/fixtures/real_synapse_process_diagnostics.rs

Git 93b2df70a987608954a2c46747f24cd533bfab2f；596 B / 19 行；1 个完整段；分类 data_fixture_or_saved_output。

19行共享fixture诊断把原始字节作UTF-8 lossy文本，并在8192字节含标记范围内按字符边界截断。

研究消费者边界：测试故障诊断帮助函数，无模型/队列权威。

引用：1–19 仅日志展示界限及对应测试模块。。

限制：保留原inventory类别data_fixture_or_saved_output；实际内容为Rustfixture，本次完整读源码但不改分类或运行。

## 30. codex-rs/hepta-matrixd/tests/fixtures/real_synapse_process_diagnostics_tests.rs

Git 935a0d5dd8358446df95358ced8a5fbb99bf5393；1668 B / 41 行；1 个完整段；分类 data_fixture_or_saved_output。

三个 fixture 测试覆盖8192字节边界、2/3/4字节字符及非法UTF8 lossy后截断，确保marker计入最终上界。

研究消费者边界：测试诊断展示，无模型或队列权威。

引用：5–41 普通日志字节/字符边界回归定义。。

限制：保留原inventory data_fixture_or_saved_output分类；本次仅静态读，未运行。

## 31. codex-rs/hepta-matrixd/tests/real_synapse_e2e.rs

Git 6368e2df9f45441fbd4336e6a32152bd8e588a42；247242 B / 6424 行；42 个完整段；分类 test_or_test_support_source。

6424行 opt-in Unix qualification harness 全文已读。它要求固定本地 Synapse/真实配对 Agentd+Matrixd 二进制及完整fixture manifest，测试正常密文互操作、稳定事务重试、冷恢复/代际替换、peer隔离与显式进程清理；模型端则明确用两份脚本SSE provider（A5/B3）。九项测试定义含主资格场景与本地HTTP捕获/parser helper。没有运行证据。

研究消费者边界：定义完整文字Matrix SDK→真实pairedprocess→通用AppServer/Core→脚本provider→durableoutbox的资格场景；不接研究NDU、实际多模态encoder、数值weights或梯度训练。

普通功能 / 证据缺口：名为 real_synapse 的范围是传输/产品进程真实，provider响应仍为固定fixture；任何质量、encoder、NDU或训练成功推断均不成立。 该资格入口含/opt/homebrew/python与Apple SDK/Xcode原前提；不能只因cfg(unix)就称Linux/Colab/Kaggle可直接跑同合同。 现有初建thread未知应答覆盖问题并未由该main场景解决：这里先正常完成首个turn再触发后续恢复。

引用：1–157 Unix/feature gate和固定本地fixture/超时/版本。；441–513 主入口没有runtime skip；unconditionalshutdown后completion仍要求runner复核且不可promote。；527–564 模型端MockResponsesConfig和预置SSE序列，不能视为真实模型质量或训练。；669–1270 真实进程调用意图、固定事务恢复、代际/peer边界、冻结计数与exact用户输入断言。；2298–3162 manifest schema8、source/build/依赖/工具/paired binaries/proxy/私有fixture身份准入；含明确macOS工具链前提。；3233–3297 completion明确runner_revalidation_required=true/promotable=false/execve_atomic_binding=false。；3994–4951 仅loopback的完整已写请求捕获、同txn完整target计数和fixture解析回归；未执行网络故障。；4959–6052 Supervisor进程所有权、历史PID/incarnation记录、先shutdown再cleanup；Drop为保底而不是成功回执。；6079–6424 既有Matrix SDK加密互操作与原始timeline比对，非密码学算法研究。。

限制：固定源码静态阅读42完整段；未运行测试、fixture、网络、签名、进程/编译器或密码学分析。 所有PASS字样都是源代码未来成功分支，不是本次实际结果。 文件不存在runtime skip不表示默认测试会启用real-synapse-e2e feature。 读取的环境/credential相关内容都是代码，未读取任何实际凭据。

## 32. codex-rs/hepta-agentd/examples/h4_persistent_writer.rs

Git 72d7262b40fe7970ae0cead431aae5d32f68295f；28856 B / 800 行；5 个完整段；分类 example_source。

800行 opt-in prepare/recover 示例，明确不接默认Agentd startup，也没有provider target。prepare用本地qualification verifier打开真实ProductionWriterHost、持久admit一次并等待操作员gate；recover重开同store核exactreceipt、Queued→Indeterminate→rollback→release，输出仍external_effect/production_caller/kg_write_authority/physical_power_loss_claim=false。

研究消费者边界：独立耐久写入资格示例；所谓checkpoint/replay是store事件恢复，非数值weights loader或NDU训练。

引用：7–16 原作者限定非默认、无外部效果或断电证明。；239–293 prepare空根、atomic marker文件与目录sync，失败不产成功见证。；365–438 独立只读SQLite连接观察PRAGMA/行数/完整性与本机cache元数据；不等同物理存储耐久证明。；460–627 真实writer API 的 prepare/recover 生命周期与明确假声明字段。；684–799 两个本地冷开/旧receipt拒绝及fresh-root回归定义，未运行。。

限制：未执行示例、SQL、状态转换、sysfs读取、断电或测试。 示例拥有固定本地qualification authority；不外推产品已接外部authority/实际云端。 DEFAULT_WAIT_SECONDS=0表示示例可无限等待显式gate，不将其算有限科学实验预算。

## 33. codex-rs/hepta-agentd/src/config_tests.rs

Git e1f3fa191bd46090380a338134ffd84c0a44a5e3；4964 B / 140 行；1 个完整段；分类 test_or_test_support_source。

两个配置单元回归定义核 registered roots/workspace、manifest turn_queue_capacity=37实际传到AppServer runtime选项、默认不制造production operation authority、writer锁与当前profile。HNMF检索模式只允许 compatibility（默认）或显式 hnmf-required。

研究消费者边界：资源和检索模式配置；不说明HNMF已有数值权重训练或encoder接入。

引用：16–115 真实配置/registryfixture及runtime options传递的测试意图。；117–140 精确profile字符串，不接受auto。。

限制：未执行配置加载、锁、测试或当前环境profile读取。

## 34. codex-rs/hepta-agentd/tests/authbus_text_product.rs

Git 8f67e11b6a1b25a59a042cb005c915cecdbbc9f1；14645 B / 414 行；3 个完整段；分类 test_or_test_support_source。

两个 Unix 产品集成回归定义通过真实FleetHarness/Agentd控制和AppServer/Core队列提交既有签名文本协议。模型transport是wiremock；成功需既有QueueAccepted receipt、persisted Completed turn中的exact text及物理provider请求计数同时一致。显式当前trust缺失/撤销/范围不符的原拒绝行为保持。

研究消费者边界：独立既有签名producer→当前owner trust→真实队列→脚本provider；没有本文件数值encoder/NDU/梯度/weights训练。

引用：50–183 真实进程/持久队列+mockprovider的正常签名text互操作、duplicate与当前trust合同。；186–214 默认无trust不进入provider。；243–266 checkpoint是AuthBus replay frontier文档，不是数值weights。；309–403 两条20秒bounded等待分别观察queue和真实rollout，provider是wiremock计数。；412–414 frozen-credit-preview仅feature-gated测试模块引用，不等于默认训练消费者已接通。。

限制：只核既有协议功能与互操作，不研究签名安全性或重现拒绝/攻击流程。 未执行测试或接触实际trust文件/凭据；来源中的real model transport指向mock HTTP边界。

## 35. codex-rs/hepta-agentd/tests/five_agent_rolling_upgrade.rs

Git 634da2d536b046f3884de82755df61426137109d；32673 B / 867 行；10 个完整段；分类 test_or_test_support_source。

两个Unix真实进程生命周期回归定义分别使用五/六代理，检验目标停止、重启、升级、失败回滚及其它代理的进程/代次/健康/一次性自动化前沿保持。实际模型响应来自MockResponsesConfig和脚本SSE；不可算新模型训练。

研究消费者边界：真实Agentd/supervisor/registry与AppServer文本消费；provider脚本响应，升级fixture不是模型参数升级，持久前沿不是数值weights。

普通功能 / 证据缺口：现有raw健康诊断没有局部截止；可用有限的诊断deadline保留原主测试deadline和错误原因。静态缺口不能归因为此前任何历史timeout。

引用：71–74 进程内共享Semaphore表达串行fixture意图；ROOT后续nextest跨进程配置修复是独立新版本，不在此固定旧blob中。；328–334 进程内共享Semaphore表达串行fixture意图；ROOT后续nextest跨进程配置修复是独立新版本，不在此固定旧blob中。；321–498 六代理仅qualification扩展，正常停止目标后其余五个真实队列请求到达mock provider；然后目标升级/显式回滚。；580–606 不可变包装器启动同一真实Agentd binary，失败包装器只返回42；避免重复复制大debugbinary。；630–703 同一peer当前pid/spawn/runtime代次与readiness、session ingress一致性。；705–715 失败路径raw_health_response直接connect/write/read_line无局部timeout，诊断本身缺少明确独立截止。；740–763 next_run_at_ms消耗仅证明occurrence materialized，显式不等于队列admission或TaskFlowterminality。；766–853 等待停止同时要求supervisor inactive与registry Stopped；等待release必须健康、匹配release且pending结束。。

限制：未执行任何子进程、测试、信号或provider调用。 固定旧source中的串行边界不计新重复发现；ROOT后续真实测试/配置结果另行引用。

## 36. codex-rs/hepta-agentd/tests/fleet_harness_diagnostics.rs

Git 95a936a5f0b44af10f5329017eac99ff46968c8b；3872 B / 114 行；1 个完整段；分类 test_or_test_support_source。

一个Unix正常子进程失败诊断回归定义：控制fixture输出两流后才放行退出17，要求readiness在外层5秒内报告终态失败并限制lossy UTF8尾部长度。

研究消费者边界：诊断测试不涉及模型、训练或checkpoint；它验证FleetHarness错误报告，不为five_agent中单独raw_health_response增加timeout。

引用：19–75 控制fixture通过文件gate协调输出捕获，避免pipe reader和child exit竞态。；77–112 外层5秒等待、code17、last_health、每流4096字节尾部和registry Failed均需一致。。

限制：只读定义，未运行shell/进程/测试。

## 37. codex-rs/hepta-agentd/tests/kernel_evidence_product.rs

Git 9f01a7ba6375e8e14b9b99bf844d1062434baeba；30341 B / 903 行；6 个完整段；分类 test_or_test_support_source。

三个Unix产品回归定义检验Agentd正常证据写入/查询/验证和精确当前数据库恢复；fixture为人工candidate/source/tree与已知测试密钥，模型仍是mock。静态审阅仅确认既有库API和恢复合同，不分析或重现密码学弱点。

研究消费者边界：证据数据库与外部恢复frontier的产品集成，不是数值模型checkpoint、梯度或NDU训练证明。

引用：56–509 正常产品API的候选/角色/当前trust绑定、独立decision与terminal-observer证据存储；原正/拒绝分支属于测试定义。；512–585 已关闭store的current recovery snapshot配独立外部frontier，正常启动后查询相同candidate。；588–671 既有旧数据库镜像拒绝恢复回归定义；本审未执行或构造恢复流程。；674–903 typed测试辅助件通过既有sign/serialize APIs、私有临时文件原子persist构建fixture；人工MandatoryTests passed等payload不是任何真实科研/CI成功回执。。

限制：不评价密码基础、安全强度或攻击方法；未运行签名/数据库/网络/测试。 source中的Supported/passed/terminal completed均为测试数据与断言预期，不能记成本轮真实运行。

## 38. codex-rs/hepta-agentd/tests/optional_module_restart.rs

Git 3daf4a52df206121125d8218a72582cc6ee3e352；21700 B / 575 行；4 个完整段；分类 test_or_test_support_source。

一个父回归与一个明确ignored的子进程入口定义，在Agentd同一RuntimeTasks及真实AutomationStore上测试可选服务隔离、替换、durable drain、退休和冷开恢复。四十个兄弟是echo任务，文件头明确不代表四十真实Codex会话或provider效果。

研究消费者边界：Automation任务receipt/epoch恢复；不读取数值weights、encoder或NDU，不能当作模型checkpoint恢复实验。

引用：1–5 实际host/store seam与40个required echo sibling，41active仅fixture任务计数。；168–201 实际host/store seam与40个required echo sibling，41active仅fixture任务计数。；64–128 正常已提交操作receipt去重、旧writer fenced、draining必须显式trusted resume且epoch保留；retired不可resume。；203–409 正常已提交操作receipt去重、旧writer fenced、draining必须显式trusted resume且epoch保留；retired不可resume。；445–524 子入口仅由parent exact --ignored调用，ChildGuard负责异常kill/wait，单子进程原60秒截止；非零crash不能发布完成report。；526–575 父回归固定epoch2..9及退休epoch10、两个task不重复，属于未执行的原功能回归定义。。

限制：未执行子进程、故障注入、数据库或测试。 只记录正常生命周期/恢复合同，不外推物理断电、部署性能或独立评测。

## 39. codex-rs/hepta-agentd/tests/queue_capacity_product.rs

Git 5f69f6093946680243d7c9ef4a2bc272a384aa36；12198 B / 355 行；3 个完整段；分类 test_or_test_support_source。

两个Unix回归定义核实际Agentd manifest的turn_queue_capacity=2传递到私有AppServer，并通过两个延迟mock turn保持队列占用，第三pending提交被原typed RPC拒绝；另一回归要求无效storage配置启动失败且不初始化redirected路径。

研究消费者边界：测试证明目标是排队资源配置消费，不是推理算力/权重容量或训练budget。

引用：44–150 真实进程/实验agent-local queue surface、两个线程共享容量、精确队列项目与私有持久路径、物理mock请求恰2。；153–225 当前storage契约拒绝与Failed/inactive有界观察；不修改权限或放宽storage合同。；227–355 wiremock 30秒延迟、10秒有界请求计数，typed Text输入和ThreadStart/Add/List helper。。

限制：未运行进程/网络/数据库/测试；固定旧定义不替代ROOT后续实际回执。

## 40. codex-rs/hepta-agentd/tests/supervised_two_agents.rs

Git 58caeec071839c9f88eda4e80d19e52bd240b203；9066 B / 252 行；2 个完整段；分类 test_or_test_support_source。

一个Unix两真实Agentd进程回归定义，核独立workspace/home/run/control/cognitive根、目标重启代次改变及同伴保持健康、已持久文本memory可重新读取。

研究消费者边界：语义文本memory与队列/进程恢复，不是数值model checkpoint或encoder forward。

引用：33–155 两进程身份/路径隔离、目标重启旧ingress失效、peer pid保持、event游标恢复。；158–212 memory由测试直接append_source/remember_memory构建，retrieve是文本候选检索；不经过模型训练产生。；214–252 5秒supervisor inactive+registry Stopped观察与AppServer initialize home绑定。。

限制：未执行任何生命周期操作或测试。

## 41. codex-rs/hepta-agentd/tests/supervisord_product_e2e.rs

Git 84303f55a7b144115e5e247ab8cccb9b8380de4c；26661 B / 773 行；5 个完整段；分类 test_or_test_support_source。

一个五真实Agentd/独立真实supervisord回归及一个环境门控子入口，核typed当前fence控制、release许可、stop/drain/restart、同fence单赢家、daemon冷重启接管及旧目标回滚；模型配置是mock。

研究消费者边界：控制面接管/发布生命周期，不是新encoder、NDU推理或数值权重发布。

引用：52–72 子入口在普通test invocation下无环境标记直接返回；真正daemon仅parent exact子进程启动。；74–374 5个独立根、真实binary包装、正常代次/状态一致和daemon重启后Agent进程保持；未执行回归。；454–548 15秒daemon、120秒release/stopped合作截止与当前Agentd健康/PID关联。；646–690 跨daemon比较只排除确应变化的supervisor fence；同snapshot其它字段与接受prestate/poststate绑定需一致。；699–773 DaemonChild kill/wait与Drop，AgentProcessGuard记录当前观察到的PID并清理；只述源码语义不外推现实进程全部已停止。。

限制：未启动进程或执行测试；既有ROOT nextest串行修复/真实gates属于单独新版本，不重复记为本批发现。

## 42. codex-rs/hepta-agentd/tests/support/fleet.rs

Git f9ee63660527298ca6a4d59182c6c09d28977f41；15977 B / 462 行；3 个完整段；分类 test_or_test_support_source。

真实进程测试共用FleetHarness，注册全部agent后才允许start，当前registry恢复supervisor、typed代次控制client及持久根绑定。readiness共享原deadline并报告终态/尾日志；Drop为尽力kill及最多3秒观察。

研究消费者边界：参数接线/真实进程与队列测试支持；bootstrap descriptor传参不等于数值模型已加载。

引用：52–131 独立临时root与原registry，start之后禁止新增agent，注册后的recover不会替换已开始任务。；133–254 显式原trust/recovery/plasticity启动参数只传给真实Agentd binary，不在helper执行训练或读取weights。；274–361 restart ack不是新spawn；必须观察spawn_generation递增再绑定client，readiness沿同一deadline继续。；364–404 每流原始与lossy decoded尾均限制4096B，保留last health/exit/状态。；410–462 Drop尽力cleanup而非终止成功receipt；AppServer连接默认experimental=false，可由明确测试选择true。。

限制：未运行真实binary/测试；不把有限Drop观察视为本轮已停止证明。

## 43. codex-rs/hepta-agentd/tests/support/mod.rs

Git 6bf6d12e18304ca7d4c557a47258dda64ac3c1a2；22 B / 1 行；1 个完整段；分类 test_or_test_support_source。

单行将FleetHarness测试支持模块接入integration tests。

研究消费者边界：测试模块声明，不包含训练或模型。

引用：1–1 pub(crate) mod fleet可达性。。

限制：静态阅读，无执行。

## 44. codex-rs/hepta-agentd/tests/support/supervisord_health_diagnostics.rs

Git 55ffa8bde8e8bddca5fa7947b03262fb40049125；2395 B / 67 行；1 个完整段；分类 test_or_test_support_source。

supervisord失败专用诊断helper：1秒typed endpoint观察，加最多32768原始字节日志尾；后续健康不能挽救原unhealthy snapshot。

研究消费者边界：可作为five_agent raw诊断有限deadline的现成局部模式；无模型/训练。

引用：14–52 当前spawn generation的独立1秒health诊断，明确不重新wait readiness或把成功改为PASS。；55–67 先观测length/offset并take固定字节，UTF8lossy显示可能扩展字符字节；所标32768上限属于原始读取。。

限制：只读，无日志/网络/真实端点调用。

## 45. codex-rs/hepta-codex-adapter/examples/hmi_jsonl.rs

Git 920aca0230ac7215610bb4d9cc7fc91d8b9e1cf3；9400 B / 236 行；2 个完整段；分类 example_source。

owner操作的JSONL示例，只连接已有认证端点/已有thread，不创建thread/model/history。配置64KiB、输入128KiB、队列固定，单submit并发，presentation写出前再次检查session output许可，interrupt只报告请求不报告终态。

研究消费者边界：HMI text/已有thread queue调度与presentation，未做音视频encoder、NDU或weights加载；replayedAudio:false是展示协议声明。

普通功能 / 证据缺口：正常Stop/EOF收尾分支未向调用者传播writer关闭结果，可能把尾部输出失败/写线程异常或超时记为Ok；仅示例的closeout正确性缺口，不证明默认产品链已受影响。最小设计保持原1秒deadline和revoke顺序，显式匹配三层writer result并保留错误，不重放请求。

引用：1–49 配置不是认证或grant；仅已有Unix/WebSocket端点，未读取任何真实凭据。；82–102 bounded output失效先revoke；单独writer每write/flush 1秒，stdin OS线程与8槽输入队列。；113–173 bounded output失效先revoke；单独writer每write/flush 1秒，stdin OS线程与8槽输入队列。；174–220 select实际event/submit/command生命周期，busy不重发，断连要求reconcile，reconnect不重放音频。；222–235 正常close先revoke/abort+join提交/events shutdown/dropoutput；最后timeout只看outer is_err，忽略及时返回的writer错误/JoinError，timeout也仅abort后返回Ok。。

限制：未执行示例/访问endpoint/token/网络。 只能按现有source说明closeout丢失error，不把它归因到任何历史运行。

## 46. codex-rs/hepta-codex-adapter/src/deadline_digest_tests.rs

Git 9ca777c897a002750bc12ba3cb147d20fdea002c；1319 B / 49 行；1 个完整段；分类 test_or_test_support_source。

三个小typed回归定义核deadline参与请求身份、恰到deadline拒绝、精确重试稳定，以及既有终态事件映射为Succeeded。

研究消费者边界：请求/终态协议边界，不包含模型或NDU。

引用：21–38 只验证既有digest接口绑定/请求相等，不研究hash安全性。；39–49 terminal evidence测试直接调用无当前时钟参数的adapt_observed_event；不应称为运行过时间推进实验。。

限制：未执行测试或密码运算；仅functional API契约。

## 47. codex-rs/hepta-codex-adapter/src/execution_contract_tests.rs

Git 6cd655ff715eb65de134c39410ed8b0869a78509；8302 B / 249 行；2 个完整段；分类 test_or_test_support_source。

九个typed合同回归定义，涵盖operation/generation/finalpayload绑定、Codex turn要求source/session/thread/connection绑定、runtime工具状态与观察结果、重试前准入与同操作reconcile、旧writer及route切换见证。

研究消费者边界：抽象执行receipt兼容层，不执行runtime.exec/Codex模型，不构成全模态forward或adjoint能力。

引用：49–110 digest确定性和代次绑定；Codex intent进入adapter后仍Indeterminate，缺绑定拒绝。；112–169 receipt exact payload/generation；Completed且terminal observed允许无exit-code的泛型tool，Some1不得冒充Completed。；171–213 Rejected+RetryBeforeAdmission与Indeterminate+ReconcileSameOperation两个合法边界，不把partial output当成功。；215–249 fence同时要求old writer和route cutover；typedoutcome digest不等于真实运行回执。。

限制：未执行任何tool或测试；source中的true/Completed只是fixture。

## 48. codex-rs/hepta-codex-adapter/src/hmi_tests.rs

Git d899f09c05b2bec1e620e241e8635102ff05da60；16248 B / 467 行；3 个完整段；分类 test_or_test_support_source。

四个真实loopback WebSocket但脚本peer的HMI回归定义：已有thread resume、同请求reconcile、失败文本保留、取消后迟到turn的处理、等待transport admission时撤销、重连旧handle fenced。

研究消费者边界：text事件/reconcile互操作，不执行音频编码、NDU或训练；real_socket不等于real_model。

普通功能 / 证据缺口：这些库级socket回归未覆盖独立hmi_jsonl示例的writer关闭错误传播；F30示例closeout缺口需独立窄功能用例。

引用：13–34 15秒连接/10秒peer截止，脚本initialize/thread resume fixture；不是实际AppServer或模型进程。；98–162 15秒连接/10秒peer截止，脚本initialize/thread resume fixture；不是实际AppServer或模型进程。；165–275 错误thread delta忽略、中文正确保留、Failed终态不漂白；scope设备/organ/utterance/connection绑定及stop_output限制。；277–403 原取消/撤销普通并发状态回归定义，保留terminal Interrupted与不展示；未执行并发复现。；405–467 重连同thread/client message id仅ReconcileOnly，旧handle失效，显式events shutdown并观察peer结束。。

限制：只读测试源码，未启动listener/连接/网络或取消任务。

## 49. codex-rs/hepta-codex-adapter/src/lib_tests.rs

Git 1ef6d51a091906783b103cb972544b465d69b58f；20028 B / 598 行；4 个完整段；分类 test_or_test_support_source。

十五个纯typed适配器回归定义，人工observed wrapper绑定connection/server/home/turn，保持Completed/Failed/Interrupted区别且DENY_ALL；recovery要求同session、stable client message与完全相同input，InProgress仍无终态。prompt delivery测试绑定submitted bytes与终态声明。

研究消费者边界：人工receipt/文本重放验收，不提供encoder/模型参数、NDU/optimizer或数值checkpoint闭环。

引用：27–143 所有observation由from_test_event/from_test_response与固定文本构建，不是本轮真实provider采集。；145–267 receipt相关性、source/generation/transport绑定与无product binding拒绝；仅既有digest接口正确性。；269–414 prompt terminal绑定及thread-read exact message/input恢复；session drift/duplicate拒绝，InProgress不变成功。；416–481 只有明确observed overload为SafeBeforeAdmission；未知/internal server错误保Indeterminate+ReconcileSameOperation。；483–598 prompt拒绝理由、canonical token positions与实际payload字节接口；没有证明这些人工observed位置由真实tokenizer生产。。

限制：未运行测试/模型/网络，不评估hash密码性质。 测试数来自完整函数定义人工阅读，若metadata计数不同须以精确源码核对，不追加未读credit。

## 50. codex-rs/hepta-codex-adapter/src/wire_tests.rs

Git eb197f712637f86863b93759f72f2f3893f1d4b4；4221 B / 122 行；1 个完整段；分类 test_or_test_support_source。

三个纯typed WireV2回归定义：指定runtime.agentd producer仅生成Indeterminate且无模型/providerauthority的请求，不能在编码时悄丢product binding，原schema/精确payload合同保持。

研究消费者边界：协议转换边界，不是训练/inference实现或HIA计算后端。

引用：31–46 WireV2只是无authority请求适配，不能作为模型执行或终态成功依据。；48–70 完整AppServer binding不能通过不支持该binding的V2编码。；72–122 既有typed schema与producer contract回归；未执行任何拒绝/攻击流程。。

限制：只读测试，未执行/生成wire消息或密码学研究。

