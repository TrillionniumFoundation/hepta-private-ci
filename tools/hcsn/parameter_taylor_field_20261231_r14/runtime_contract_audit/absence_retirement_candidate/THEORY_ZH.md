# 当前资源缺席退役：历史 UNKNOWN 与未来栅栏分离

## 对象

这是独立的资源退役候选，不是既有 pre-science 关闭的兼容分支。旧 `cpu600_stage_close_v1`、未部署的 `current_v2`、旧 TAIL 语法和原拒绝均不改变。

唯一对象是已固定原 R14 request、账户身份、intent、源代码、私有输入、adapter job、科学 runner、原 notebook/endpoint/kernel/session、原 worker PID/启动时刻。候选明确硬绑定原 request/intent/account/job；其余来源和相互关联沿正常原合同严格核对。

新终态名为 `RETIRED_ABSENT_HISTORY_UNKNOWN`。它只陈述：

1. 原请求在本地正常 router 和 manager 上已有持久未来栅栏。
2. 原 worker 已不存在，或该 PID 已复用为不同启动时刻的进程；不能把同身份僵尸或不可读取状态当作结束。
3. 在两次相隔至少 2 秒的实际观测中，该原 notebook 和原 endpoint 均满足完整类型化缺席判据。
4. 原 source/input/job/history 等证据在上述步骤前后仍相等。

历史科学是否开始、是否部分写入、是否完成仍是 UNKNOWN。当前退役不生成科学收据、不计算科学次数、不改历史错误、不授权重放原请求。

## 旧阻断为何保留

原 phase 链目前 40 行，含后续 provider_open ENTER→RAISE(__main__.IntegrityError)。异常 message 和 traceback 没有被保存，不能唯一重建具体 raise 点，也不能据此推断当前缺席。旧 pre-science 语法拒绝这一尾部是有效结果。

新合同保存并核对原链的来源、绑定、完整链解码、时间顺序和原诊断身份，但完全不产生“科学包装未到达”命题。新 `history()` 返回 `pre_science_asserted=false`、`absence_inferred_from_history=false`。因此它不是将旧失败语法判通过：原命题被保留为未证明，新终态采用独立且更窄的当前资源命题。

## 当前缺席谓词

一次观测由正常授权账户下三个实际只读操作组成：

- 对原 notebook 及原 CPU spec 调用精确 assignment 查询。缺席必须为真实 `GetAssignmentResponse` 类型，notebook 编码、accelerator、variant 逐项相等。
- 读取实际 assignment inventory，严格检查每项类型、endpoint 唯一性、原 endpoint 出现次数；该次数必须与精确查询的 present/absent 一致。
- 读取消费信息并检查实际返回 schema。账户总数量单独不能证明原 endpoint 缺席。

记录包含实际开始/结束时刻、相同原 scope 的散列、账户核验、三次读取和非原子快照声明。两个观测都必须为缺席，第二次开始至少比第一次完成晚 2 秒；每项时效不超过原保留的 300 秒窗口。

这是对所记录观察时刻的命题，不是对提供方未来永远不会分配资源的全局承诺。提供方读失败、类型不符、身份变化、inventory 矛盾、资源仍存在或第二次重新出现时，不能退役。

## 持久未来栅栏

正常 router 在 request/account 锁下完成 plan SHA 审批，先将 `FENCED` envelope 和完整 `future_fence` 写入正常 SQLite 事务，之后才调用 manager。

manager 必须读到这个确切 fence。它在原 manager 锁及原 jobs SQLite writer reservation 下重新检查原证据，先持久化 manager 的同一 fence，之后才进行当前资源观测。manager 不写原科学 jobs/events 内容。

fence 绑定 plan SHA、原 normal snapshot SHA、原 scope SHA、request 和创建时间；正常和 manager 两处一旦存在就不可变。新正常 execute/inspect/collect 和资源自动退役分支识别该 envelope 并只返回保留状态。最外层独立 scoped 入口从激活开始隔离原 R14 的精确 key/job/request：除三个新维护命令外，携带这些标识的原账户 manage/run 请求直接拒绝，不能进入不认识新 phase 的旧 manager。候选 manager 内保留分支只作额外防护，不能替代真实 dispatcher 的隔离。原 adapter 的 submit_attempts=1、state=unknown 及已结束 worker 仍保持，不构造新的 submit key，不写 stage continuation。

若 manager 调用在写入前后成为未知，正常 fence 已存在。后续只有相同 envelope 的 inspect 可以完成本地 manager fence 并只读观察，不重新发起退役请求、更不执行云 mutation。失败和当前资源仍存在时仍保留 reservation/custody。

该保证针对审阅并固定的正常工具入口及其持久状态，不宣称抵御同 UID 或 root 直接修改数据库、配置、旧程序或提供方账户。保留的旧命令和源码不因新合同被改写。

## 终态充分条件及证明

设 S 是完全固定的原证据快照，P 是绑定 S 的已批准计划，F 是绑定 P 的未来 fence。执行序列为：

`normal F durable → manager F durable → observe A → wait → observe B → recheck S/worker/source → proof durable → manager RETIRED → normal RETIRED`。

每个箭头由源代码的顺序、现有 fsync/SQLite commit、写前预算与 CAS 保证；未完成的箭头不由“调用已发出”替代。最终 normal 状态还要求 manager 的独立最终收据存在，并再次验证 proof、F 和 P 的完全相等关系。

由 A 和 B 的真实类型化判据可得记录时刻的当前资源缺席。由 S 的前后相等及 worker 身份检查，原本地已结束执行不能在本序列中复活；由两个持久 F、正常入口保留分支和从激活开始的精确身份入口隔离，本恢复操作也不重放原请求。最终 proof 明确记录 provider_mutation_attempts=0 和历史 UNKNOWN。结论只为当前资源退役。

该论证完全不使用原 IntegrityError 的 message，不使用“本地 PID 消失所以云停止”的推理，也不依赖将旧 TAIL 扩展为成功。

## 云 mutation 为零

新 backend 仅保留账户身份、精确 assignment、inventory、consumption 三类只读接口；没有 unassign、allocate、execute、upload、kernel-delete 或 interrupt 函数。controller 遇到 present 立即保存 PENDING 并返回，不尝试释放。

正常授权构造器仍可读取/刷新授权缓存并核对账户；这不是当前资源缺席证据，其内部工作与三个高层资源调用的计数分别说明。候选额外记录授权构造 attempted/completed，保留构造异常。

## 不变全局路由与限定入口

全局 release-map、全部旧科学 registry、旧 dispatcher、旧 observation allowlist 和它们的字节保持原样。原其他 scoped policy 已绑定旧配置字节，因此本候选不通过重算全局 hash 改写它们。

新的外层在命令位置精确匹配三个新 manager 命令时检查独立私有 policy；账户、原 R14 request/key/job 及参数顺序必须完全相等。另有该 policy 明确绑定的身份隔离：原账户的 manage/run 只要某一实际 argv 值精确等于原 key/job/request（包括 --option=value），即拒绝旧生命周期入口。识别账户/action 使用原固定 parser，因而前置 --provision-key、等号写法与 manager 短选项不会绕过范围。其它账户或其它请求的 argv 原样交给原 5f70b04f… dispatcher 的 dispatch_plan。新维护命令仍执行正常 account_launcher 的授权和完整 manager 准入。

隔离从此候选入口实际激活起成立，不依赖先读当前 phase 后再委托，所以没有 PLANNED→FENCED 或 PENDING 阶段的检查后使用竞态。当前没有激活，不能把该候选当作现存 fence。它也不声称能停止激活前已经进入旧代码的任意进程；正式准入仍要单独核原 worker 终态、既有管理请求身份及未来入口边界。未获批准不得直接调用旧绝对入口绕过隔离。

新的完整 control closure 为 34 个 Python 文件，复用 29 个旧文件，仅 1 个 manager 候选及 4 个新模块。新的正常 compute manifest 为 29 个成员，复用 24 个，另外是 2 个 hook 副本及 3 个新模块；bootstrap 固定新目录和完整 required 集。旧 release 均不覆盖。原解释器/runner/核心授权依赖和旧控制模块逐项保留。

scope policy 的全文件 SHA 被新 dispatcher 固定；policy 本身包含新完整 control closure 的域分离身份。新 normal launcher 只更换新 immutable compute 路径；新账户外层脚本只更换固定 wrapper 路径和 SHA。所有其它 source/config 依赖仍须在实际创建及资格阶段逐字核对，本源码准备不冒称已完成该核对或部署。
