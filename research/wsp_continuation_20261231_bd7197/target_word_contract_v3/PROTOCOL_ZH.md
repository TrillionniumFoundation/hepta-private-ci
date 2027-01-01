# 原目标字 lowering 的一次离线合同资格

## 1. 目标与当前状态

本包把已保存的 Pocket scorer3 两个固定候选的目标 F32 字，降低为原 Scorer3AOwner.stage 所接受的数据参数，并验证控制流程必走 AlwaysRestore。本次拟执行的是 Python 标准库的独立组件测试，不是原 HIA 事务、SDK、SQL、模型、范数门或 582 次原生核验的重放。

当前只完成输入原字恢复、源编写和 Python AST/代码对象编译。85 个病例、原 FixedPlan 构造、lowering 和模拟流程均尚未执行。Root 审核源码并发出一次独立 admission 后才可运行。失败不自动重试，不改旧失败或旧成功记录；后续重复需要新身份、保留旧终态并另授权。

## 2. 原始输入和派生 fixture

仅七个私有文件，合计 311968 字节：

| 文件 | 来源性质 |
|---|---|
| CHILD.adapter.safetensors | 已保存的原 9988 字节 child |
| DIRECT_RIDGE.adapter.safetensors | 已保存的原 9988 字节 DIRECT 候选 |
| BP_FIXED_BRIER.adapter.safetensors | 已保存的原 9988 字节 BP 候选 |
| SNAPSHOT_MANIFEST.original.json | 原 5628 字节 parent/base/bias 锚清单 |
| TRANSACTIONS_RESULT.original.json | 原成功事务的 268142 字节保存结果 |
| DIRECT_RIDGE.READY_HEAD.derived.json | 原结果 stage.parent 的明确派生 JSON 表示 |
| BP_FIXED_BRIER.READY_HEAD.derived.json | 原结果 stage.parent 的明确派生 JSON 表示 |

所有 descriptor 由 FIXTURE_CUSTODY.public.json 固定。三容器经已授权的 H binary_read 单文件完整 EOF 读取恢复；snapshot 经原固定路径读取并逐原 SHA 核对。没有重新包装 safetensors，没有生成替代参数，没有读取 SDK 数据库或激活 lease。

两 head 文件不是历史网络报文原字。它们是完整原对象的规范 JSON+LF 序列化；原对象中的 artifact id、uri、sha256、完整 tensor_binding、generation、epoch、状态及保留字段全部保留。它们只证明保存当时的 typed head，不证明任何当前 live owner 的状态。

运行时为每个固定候选直接调用原 FixedPlan 类。binding_json 从该保存 head 的 tensor_binding 派生：移除 independent_admission_sha256，将 numeric_contract_id 和 numeric_contract_sha256 还原为原未 seal 的 None，然后用原 canonical 函数序列化。此操作明确是原构造器输入的派生，不声称另一个历史 binding_json 文件已经恢复。原完整 child/selected 容器、A span、写集、snapshot 和 parent 锚仍由原构造器逐项验证。

不调用原 make_fixed_plan 的 parser，不读原训练/测试面板、行情、标签、effective 矩阵或完整 checkpoint。此组件不重新验证原预算数值或模型质量。

## 3. 两种原写集编码必须同时保留

原 FixedPlan 的 write_set_sha256 散列紧凑排序 JSON 后的一个 LF。原 owner.evidence_binding 的 write_set_sha256 散列紧凑排序 JSON，本身不带 LF。内容相同也不可互换这两个 digest。

IR 必须是无尾换行的规范 owner-wire JSON，字段集合封闭。所有编辑三元组必须是严格 int，bool 和浮点均不允许。index 在 0..767，old/new 为 0..2^32−1，指数全 1 的 F32 NaN/Inf 字拒绝。负零保留其原始 bit pattern；不会把字编辑变成实数增量、浮点加减或量化重编码。

在真实候选路径，全部 768 个三元组、整个 9988 字节容器身份、A 的实际偏移、3072 字节 A 和所有非 A 字节必须同时一致。不允许“数值相同但字不同”的替换。七个单字边界病例只是独立位域检查，不能授权新的候选。

## 4. generation、epoch 与原 CAS

已逐源核对原 NativeControlledPagedF32Owner._counts、PagedF32Owner.stage、NativeControlledPagedF32Owner.decide、_finish 和 observe_control：

| 路径 | generation 增量 | epoch 增量 |
|---|---:|---:|
| 成功私有 stage | 0 | 1 |
| VerifiedRejection / AlwaysRestore 完成逆向 | 0 | 1 |
| 恢复后的 observe_control | 0 | 0 |
| 另有真实授权的 VerifiedQuality 接受 | 1 | 1（相对待决定 head） |

最后一行在当前原 Scorer3AOwner/AlwaysRestoreIssuer/TransitionOnlyControl 组合内被拒绝，没有接受权，也不在拟执行控制器中开放。

因此 ready head 必须满足严格整数 0≤generation≤2^63−1，0≤epoch≤2^64−3。原阶段加一后仍可完成逆向的第二次加一。signed generation 的最大值可用于负向恢复路径，因为该路径不增加 generation；这不允许把它用于正向接受。

两 generation 上界病例和三 epoch 边界病例是原完整 head 的明确合成 counter 副本，只测试 lowerer 的范围合同。它们不写 SQLite，不声称实际保存 head 曾处于那些上界。原真实两 head 均是 generation=0、epoch=0。真正未来执行仍由原 owner 对整个 typed head 做 CAS，lowerer 不能代替 SQL。

## 5. 固定 85 病例和真实计数

CASE_CATALOGUE.json 是唯一顺序：

| 类别 | 数量 | 主要范围 |
|---|---:|---|
| 原候选有效 lowering | 2 | DIRECT、BP 原容器与完整 head |
| IR 变异拒绝 | 36 | 双 digest、严格类型、范围、非有限词、顺序/重复/缺项、head 全字段、负向权限 |
| counter 类型/范围拒绝 | 6 | bool、负数、溢出 |
| epoch 边界 | 3 | 剩两步、只剩一步、无余量 |
| generation 边界 | 2 | 最大 signed 值；同时位于最后两 epoch 余量 |
| 仅身份不授权 | 2 | 改 sidecar digest 或尚未执行的 stage key |
| 原 FixedPlan/容器拒绝 | 8 | 假类、非 A 字节、snapshot、截断、span、bool 三元组、parent 锚 |
| F32 单字域 | 7 | ±0、最小正次正规、最大有限、NaN、±Inf |
| 控制流模拟 | 19 | 数值过/拒、retention、未知/非 dict/畸形 stage、数值/恢复、finally 记录失败 |

成功应记录原 FixedPlan 构造尝试 9、返回 3、预期原构造器拒绝 6；lowerer 尝试 53、返回 7、预期拒绝 46。原构造器的 bool 编辑索引病例因 Python False==0 的 tuple equality 可以通过原构造器，而新 lowering 的严格 wire/类型合同会拒绝它；不改原类来隐藏这一边界。

两个有效候选各在私有 bytearray 中先验证全部 old words，再逐目标字写入，比较完整 selected 容器，最后在 finally 中逐 old word 恢复并比较全部 9988 字节。BP 病例故意在写入后抛出固定异常。预期共 3072 次 host u32 store、两次完整容器恢复、一次计划内故障。没有写出新候选参数文件。这不是原生 patch 或原生 inverse。

控制流明确使用 SimulatedPorts 和原保存 reply 的副本：18 次模拟 stage 方法、11 次模拟恢复方法、8 次模拟 postcommit 方法。所有均不是 SDK/native/SQL 调用。成功/拒绝的数值事实都必须恢复；没有传入 accepted=true 的接口。每次 stage 尝试开始即标为 UNKNOWN；只有原 AlwaysRestore、全容器恢复和 postcommit 全部确认后才清除。stage 返回前异常、非 dict、未知 status、包括简化或畸形对象在内的所有 returned rejection、缺完整 staged head 或数值子作用域未关闭时，均保留 UNKNOWN，不猜逆向，不自动重放。原 PagedF32Owner.stage 确有 OwnerRejected→_finish→rejected 路径，但本组件不独立验证该拒绝的完整 head、SQL 与原生终态；因此不能从 returned rejection 推断真实零调用或安全关闭。模拟可验证正常 Python 异常展开下 finally 的结构，不能保证 SIGKILL、CPU 硬杀、进程死亡或未确认原生子进程之后的恢复。

每例成功后立即写独立 JSONL 行并 fsync。任一非预期异常中止余下病例；已经落盘的前缀保留，未开始部分不冒完成。失败计数分别使用 attempts、returns、completed，不能把单一已完成计数当尝试上界。

## 6. 入口、资源、I/O 与准入

唯一入口为 source/qualify_offline_once.py；实际 ROOT_ADMISSION.json 和独立 SOURCE_REVIEW.json 必须由 Root 审查后 create-only 写入。模板均 false。CLI 只接收 admission 原字 SHA；source review 再绑定整个 SOURCE_FREEZE 原字 SHA。

| 项目 | 固定上限 |
|---|---:|
| 成功墙时 | 10 秒，包含输入核验、85 病例、最终文件与 fsync |
| 失败保全绝对期限 | 起点后 12 秒，不串联新宽限 |
| CPU soft / hard | 5 / 6 秒，单进程 |
| CPU affinity | 从实际允许集合取最小一个 CPU |
| 地址空间 | 256 MiB |
| 显式应用输入读取 | 64 MiB 总量，单文件≤32 MiB |
| actual_once 全部文件 | ≤1 MiB、≤8 个普通文件 |
| 每例 JSONL 行 | ≤8192 字节 |
| 外部 Root 超时 | 12 秒 TERM，额外 1 秒最终 KILL；外部 exit 必须记录 |

外部 timeout 的 13 秒最终回收上限与组件的 10 秒成功门分列；不能把失败清理算成功科学时间。Root 的外部观测必须再检查实际 exit0、无 timeout/kill，且 worker RESULT/TERMINAL 的身份一致。仅有写出的 TERMINAL.exit_code=0 不能覆盖后续 fsync、stat、CPU 或实际进程 exit1。

所有源、七个原 fixture 和 ENVIRONMENT 中的 41 个实际运行库键文件在前后重新散列。当前键文件合计 23514452 字节，包含真实 13363368 字节 CPython 可执行文件；没有把最初 2 MiB 单文件假设当实际环境。选定运行库清单不是完整动态 loader/libc/所有 stdlib 闭包，不作这一扩张声称。

audit hook 拒绝目标模块、NumPy/Torch、SDK、SQL、ctypes、随机算法、网络和子进程操作；只允许已绑定输入/标准库读取及 actual_once 平面文件写入。它是冻结的非敌对组件代码的运行边界，不是 OS 沙箱，也不证明可抵抗恶意 Python 或并发恶意文件系统。

显式 read/write 计数只覆盖本入口包装过的文件 I/O；不把动态 loader、解释器启动、标准库 import 的全部物理磁盘流量冒称已测。Python 内部哈希随机化/系统熵未声称零；源中 RNG 算法调用为零。原子 CPU/wall 数据和工具墙时是各自范围，不能叠加重叠区间。

## 7. 未来真实接入仅源级

existing_owner_controller.py 不在四个可执行离线模块内，导入被 audit 拒绝。它只描述未来分别授权的新一次事务：原 stage、整个原生 candidate 容器留存、原单次 norm/三次 full_effective 返回捕获、原 582 页/merge 核、原 AlwaysRestore、原完整容器恢复及原 postcommit。

参数服务库、范数服务库和 owner SQL 必须互不相同。原因是原范数 compare_after 只允许它自己的两条新 lease、一个 artifact-root profile及固定追加范围；参数库当前两条活跃 lease 不能混入它。不能为整合而放宽原 SQL 比较器。未来 outer 仍须绑定两个真实 store 闭包、原 profile/环境、审计 allowlist、真实 lease、新源与新增总体资源。当前包没有签发这些权限。

完整数字事实只能作为绑定的 sidecar，不能替代 AlwaysRestoreIssuer。当前典型单候选预算：参数/控制 5 native + 范数 582 native = 587；原 CPU norm 拒绝则范数 0，参数仍 5。一个原 norm、三次原 full_effective 返回；新参数/transition 两 lease 加新 norm page/merge 两 lease。既有代码资格可复用的条件须另核，不在本次自动承认。

## 8. 保密、交付和结果范围

公开 Git 仅存源码、协议、case catalog、环境/原件 descriptor、审查及安全聚合。三个 adapter、原结果、完整 head、原工具响应/能力 URI 留私有包和 Library。当前已恢复输入是原已有数据，不能由此声称新的模型结果。

即使离线 85 病例以后全部通过，也只证明这份源/环境/有限输入上的 lowering 与控制流组件结果；不会证明原 SDK 任意输入、原生核完整细化、并发 SQL、真实模型质量、NDU、交易资格或生产采用。

## 9. v2 的精确修订

v1 的 82 病例从未执行，原冻结 e85ba06025a5a402ce1587ddf9f18010d9fe46d6b5b214c9420e4d9f245bcc6f 及全部原件保留。Root 的执行前审查发现 returned-but-unconfirmed stage 未标 UNKNOWN。v2 使用新目录、execution_id、冻结与默认 false 模板；新增三例只扩充控制流拒绝边界。原 FixedPlan、lowerer、真实 owner 源、七份私有 fixture、预算及未来控制器源字节不变。旧 v1 独审仅作为历史观察，不能授权本版本。

## v3 解释器字节绑定修订

v2 在 Root 执行前的只读 metadata 预检遇到符号链接 leaf，尚未写真实 admission，85 病例全部未执行。原 O_NOFOLLOW 合同正确拒绝符号链接。v3 保持名义 sys.executable 和命令 argv 的 python 路径，只有 runtime 字节核验项改为同目录真实普通文件 python3.12，13363368 字节及 SHA ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796 不变。41 个运行库 key 已逐 lstat 与 O_NOFOLLOW 只读核验；其他 40 项原字/路径不变。source/execution namespace、冻结与模板独立为 v3；85 病例、所有算法、预算和 O_NOFOLLOW 不变。Root 预检失败不是科学或病例失败，原 v1/v2 均保留。
