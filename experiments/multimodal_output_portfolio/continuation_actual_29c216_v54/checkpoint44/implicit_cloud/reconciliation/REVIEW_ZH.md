# 原 implicit Colab 请求的只读核对与故障隔离

## 结论

**现有保存证据不足以通过已读官方接口关闭原 allocation UNKNOWN。原请求继续保持 RECONCILIATION_REQUIRED；根因仍为 null。** 这不是对科学计算结果的失败或成功判定：H 包装进程正常退出并完整保存了 router 返回，但 router 仅记录一次未确认的 allocate，未记录 bind、submit_local、run 或 adapter_job_id。

已读官方控制实现存在恢复接口，但本案缺少它们要求的原始身份。原 provisioning 文件当前不存在；router 没有任何 provider receipt，也没有已确认的 owned endpoint。不能用当前 0 runtimes、目录空间足够或时间已过去，替代原 notebook UUID、原提交计数和所有权证据。

本次只新增 **8 次 H 公开文件只读调用**，未启动任何 CLI、provider API、service、create、lease、科学函数或 Git 操作。另对既有原件执行标准库复制、SHA、AST 与 200 项保存关系检查；这些检查的 PASS 只指保存字节与关系，不改变原请求状态。

机器可读结论见 RECONCILIATION_DECISION.json；逐项保存检查见 SAVED_METADATA_REVIEW.json。可选官方原请求观察模板单独保存于 NEXT_OBSERVATION_NOT_DISPATCHED.json，当前未派发，也不因本报告而获得派发许可。

## 1. 精确原请求与事实切点

| 字段 | 本案固定值 |
|---|---|
| request_id | ndu-nonzero-beta-implicit-value-colab-29c21622-v1 |
| provider/account | colab / sunfo |
| 原 provision_key / provider_request_id | hc-69521bdec12c7669a51af0ad3ad727eada47bfc5 |
| intent SHA256 | 39392a07ecfdc6f7b30acdb19c42028b7a28ba382684f094fbf8b18a88c6fa67 |
| scientific source SHA256 | a8ab5ed4c336bbaa71d7a5dad575f78bba20363588cd7152db386ee81401cbcf |
| account identity SHA256 | 1fd6411625081413fdab90518e3636ba9e9a830c41208aa895d13a3167f42ca9 |
| 原 execute H job | 1a2c6902d88-49c7-20f18 |
| 原 inspect H job | 1a2c693569f-49c7-20fb1 |
| 科学资源合同 | private-ml-cpu600-as16g-art96m-v1 |
| 资源合同 SHA256 | 5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625 |

独立重算的是请求身份、JSON 数值类型、哈希与保存关系，不是任何项目函数。provider key 确为固定 request_id 的 SHA256 前 40 位加 hc-；当前观察的 provisioning 文件名则为该完整 provision key 的 SHA256：

`/home/qian-qi/.local/state/hepta-colab/accounts/sunfo/bootstrap/provisioning/00121f9373ac83166a98468bf3323b1bc4cca0756d1779da3ff31a64acd9227b.json`

plan、execute、inspect 的完整 intent、source、private manifest、provider/account 和两种 key 类型严格一致。原计划包含 12 件、65,030 B 的私有输入声明；这些是当地计划身份，不是云端输入已上传或科学已运行的证明。

保存的六组生命周期为 plan、execute、inspect_original_01、bootstrap_inventory_01、bootstrap_filesystem_01、assess。逐组检查 normal 与实际 start 的 args/cwd/executable/host/idempotency_key、job identity、非 reused、exit0、无 H timeout/cancel/automatic_retry、完整且耐久的 stdout/stderr、seen=stored、原 bytes_hex 与原 text、offset/EOF。所有 u64 由 Python JSON 保持，不经 JavaScript 浮点重序列化后作为证据。

原 execute 返回 5,466 B，state 为 RECONCILIATION_REQUIRED，effects 仅含 allocate unknown / BOOTSTRAP_OPERATION_FAILED，receipts={}，observation_error 为 PROVISIONING_REQUEST_NOT_FOUND。原 inspect 保留该 allocate；未把 UNKNOWN 改成未执行或显式拒绝。

原事件时间写的是被保存的 UTC 时间，不是新的观察时钟：allocate intent 在 2026-12-30T10:47:54.944799+00:00，错误响应记录在 10:48:11.434801。二者间隔不是 SDK POST 耗时证据，包含路由、启动、鉴权、库存与本地记录等潜在阶段。

## 2. 当前公开来源与阅读覆盖

全部正文保存在 readset/public/；完整字节、SHA、来源与逐行覆盖见 READSET.json。不是全 SDK 或全安装树语义审计。

| 模块 | 字节 | SHA256 | 语义覆盖 |
|---|---:|---|---|
| bootstrap_fixed.py | 4523 | 460f386f11e9d3fbc17c018095e80c6fa315fe5e4c77fd8ecdc431b4acd0ddb4 | 全文 |
| release_dispatcher.py | 31582 | 17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264 | 全文 |
| hepta_compute_adoption.py | 27201 | 81da653d820443ee6418162c770e46d8eaee8a4b4f8395b59cc46b12c76348b1 | 全文 |
| hepta_compute_base.py | 134515 | a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2 | 明示区段 |
| account_launcher.py | 10561 | 6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b | 全文 |
| manage_colab.py | 68838 | c6ad6540e76cdef6587f93ef43808b435a43c5ab308bbb5613db80238fe8927d | 全文 |
| resource_profiles.py | 14926 | c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa | 全文 |
| reservation_retirement.py | 5717 | 18d13c75f9cc3b99457fec040307bc0b9244408769ee8136964d93edb54b4b67 | 全文 |

base 的全文区段为 1–169、378–408、555–709、982–1287、1390–1858，覆盖账号身份、资源参数桥、safe receipt、所有权门、Launcher、Store、probe、退休入口、effect、observe、execute、inspect 和清理门。其余代码虽完整保存，没有计入本次语义全文审阅。

当前两份 wrapper、runtime-files.json 和已保存 RELEASE_MAP 共同连接：hepta-compute → 固定 v23 bootstrap → hepta_compute_adoption/base → hepta-colab-account → release dispatcher → history-capacity-control-282018-v1/account_launcher → manage_colab。adoption 的额外授权分支仅在另一个 Kaggle route 上；本案 colab/sunfo 沿原 base 路径。

两个公开启动模块有新 H 全文/EOF/version，四个下游公开来源有新 H file_info；其现成本地全文与该完整 SHA 一致，因而没有重复搬运。reservation_retirement 有新 H 全文/EOF/version，且与 runtime-files 固定 SHA 相等。所有新请求与原响应保存在 remote_reads/。

本报告核的是**现时公开、精确固定的实现**及原调用保存证据。未取得原 create 子进程的完整历史调用栈；不能仅凭当前相同代码推定原时刻所有配置、文件系统和依赖状态从未变化。

## 3. 从原 source 可以确认的控制顺序

### 3.1 router 为何 exit0 而 allocation 仍 UNKNOWN

hepta_compute_base.Router.effect 先把 effect intent 持久化，再调用 Launcher。Launcher 收到 provider 的 blocked/error_code 后抛 RouterError；effect 保存 unknown 与原错误码；execute 捕获后保存 execution_needs_observation，转 observe_locked。adoption.main 对这个正常返回的 record 输出 ok:true 并返回 0。

因此 H 的 succeeded/exit0 完全可以与 router RECONCILIATION_REQUIRED 同时成立。不能把外层退出码提升为云计算、分配或科学 PASS。

Launcher 没有为这条普通 blocked 返回保留完整 adapter 子进程 stdout/stderr。manage_colab.main 在 create 的 BaseException 分支也不输出 safe_bootstrap_failure 分类；该分类只附在 inventory/readiness。故现有错误码确实丢失了具体异常类型和失败位置。本案 router receipts 为空，不能事后补填 allocation_origin、POST 结果或 stage receipt。

### 3.2 唯一 assign 之前有两次 journal 保存

manage_colab.Manager.create 的新记录分支依次执行：

1. 校验 resource contract，取得 journal 锁，读取原 key。
2. 当前 inventory 与 select_resource。
3. 生成随机 notebook UUID、session 标识等；以 phase=admitted 保存原 key。
4. 设置 runtime_submit_attempts=1、phase=allocation_unknown，再次保存。
5. **只有前两次 save 正常返回后**，才调用一次 backend.assign。
6. 如观察到 endpoint，先持久化 ownership，再核库存、返回与保存状态。

private_write 使用临时 O_EXCL、file fsync、os.replace、parent fsync。Backend 明示关闭自动 assign 重试。这证明的是执行顺序和条件性前置屏障。

在“实际运行的正是该闭包、原目录未被外部改动/丢失、所有观察都指向同一 root”等额外前提下，assign 已发生应伴随此前已提交的 journal。当前 ENOENT 与该路径的成功持久化历史不相容。但本案没有足够历史证据来证明这些附加前提，所以**不能由现在的 ENOENT 反推 runtime_submit_attempts=0 或 POST 从未发生**。

尤其 original notebook UUID 是随机生成的，不由 provision key 派生。不能根据 key、时间、其他记录或当前空账户重建它。

### 3.3 “同 key create”也不能当成安全观察

create 仅在 journal.load(key) 返回现有记录时进入 _reconcile。若记录缺失，它进入全新的随机 notebook 身份与分配分支。因此在本案已知 ENOENT 的条件下，直接再次执行 manage create --key 原 key 并不具备所需历史幂等证据。

原 router 的 effect 门对已开始但未确认的 stage 明确拒绝重放；新 request_id、直接下探 manager 或手工造记录都不能替代它。本报告没有提出或执行这些路径。

## 4. 现有观察能排除什么，不能排除什么

| 观察/源码 | 已支持的有限结论 | 未支持的扩展 |
|---|---|---|
| 原 H full/durable、stderr0、exit0 | router 完整返回结构化 UNKNOWN | 科学成功、分配成功、未分配 |
| 当前鉴权通过、0 runtimes / count0 | 所选账号在该次连续观察中空闲 | 原时刻从未有 POST；未来不会出现分配 |
| 当前精确 key 文件 ENOENT | 该次路径观察未见文件 | 原时刻未写入；没有状态 root/路由变化；安全新建 |
| 当前 739 项、0 temporary、未截断 | 既有有界目录观察完整到该门 | 全历史事件已审，或没有发生临时文件失败 |
| 当前约 56.3 GB 可用、约 4143 万空闲 inode | 后续观察未见容量耗尽 | 原时刻无 I/O/权限/配额/短暂故障 |
| create 不扫描全部 journal | 739 不能作为“create 超过历史扫描上限”的证据 | bind 的其他历史门已通过 |
| 当前 resource contract 与原 intent 精确相等 | 600s/96MiB/4MiB 的正式声明未被本审阅更改 | provider 曾成功接受了该请求 |
| safe_bootstrap_failure 未对 create 输出 | 原异常码缺少阶段/类型信息 | 已确定故障是网络、权限或 auth |

具体可能性仍包括 backend 构造/鉴权异常、Journal 目录或锁的 OS 异常、首次或第二次 journal 写入/同步异常、以及更晚的持久化错误；也不能排除历史路由或文件系统事实与现时观察不同。没有将这些可能性排序为“首因”，没有未经证据归因清理、并发代理或缓存故障。

private_write 的 finally 会尝试清理临时名；“没有 .bootstrap-*”本来就不等于“从未发生写入异常”。

## 5. 官方恢复路径与本案缺口

### A. 原 manager reconcile / allocation_absent

Manager.reconcile 先 _record(key)。当前缺失即 PROVISIONING_REQUEST_NOT_FOUND，尚未进入 provider GET。

若未来能从真实原始来源恢复这条记录，_reconcile_absent_allocation 仍要求：原 phase=allocation_unknown、owned flags 为 false、无 endpoint/kernel/profile、runtime_submit_attempts 严格为 1、kernel 为 0、release 为 0，且原 resource contract 可验证。随后需按**原 notebook UUID / spec / account / resource**获取两次带完整作用域的 typed absence；检查时间窗、间隔、当前 assignments 与 consumption 均为零。年龄门是稳定性条件，不是未分配证明。有效退休仍明确保留 historical_allocation_outcome=unknown，禁止重放原请求。

本案没有原 record/UUID/counters，不能把 router 的 allocate intent 当成这些字段的原件。

### B. router reservation_retirement

独立全文读了 runtime manifest 所锁的 reservation_retirement.py。它在年龄等门后，首先从已存 receipts 中找满足 task_owned_colab_allocation 的 endpoint，**必须恰好一个**。之后才做新 inventory 和终态/输出核验。

本案 receipts={}，故 colab_evidence 返回 None。多等一小时或再读一次空 inventory 不会创造这个缺失的 endpoint 身份。不能以该接口将本案退休为 RETIRED_REMOTE_ABSENT。

### C. close_unstarted / release

这些接口要求原 task-owned runtime 记录、唯一已确认 endpoint、固定 jobs scope 和无 foreign/busy kernel 等门。本案没有可释放的原始所有权依据。当前空账户也不是选择另一个 endpoint 或更换账号的授权。

### D. inspect 的准确副作用范围

官方 hepta-compute inspect 不重放 allocation；但它会取得官方锁，可能保存观察/退休记录。Store 初始化和 Journal 初始化也有既有的目录、锁、数据库操作。因此只能称“provider 观察/核对路径”，不能称物理文件系统零写入。

本次审阅没有调用 inspect；使用的是根已保存的原 inspect 结果。若以后需一次新的官方观察，必须保留完整新 normal/start/status/logs，且明确此区别。条件模板保持原 request_id；模板的 H 观察 idempotency key 不是新 provider request，也不是 create 重试。当前无新增证据时再做同样 inspect 通常只重复缺失，未安排无意义轮询。

## 6. 可执行的下一步隔离合同

**现在可以完成并已完成：** 冻结原请求/原 UNKNOWN、原 source 与资源身份、现有六组完整正常进程记录、完整公开读集和本报告。停止以重复库存尝试“积累”原始身份。

**下一项真正有信息增量的证据：** 由原系统操作者提供已存在且可认证的原 provisioning/launch/stage 原件，必须精确绑定本 request/key/account/resource；或提供证明这次原 bootstrap 异常位置的既有安全诊断。不能创建看起来合理的替代 record，不能读取 credential/session token 正文，不能用其他739条记录的相似字段代填。

若找到原 record，先审原完整字节、生成来源、原 random notebook 身份、提交/释放计数、account/resource 和 state 路由。任何恢复旧系统记录的写入都属于单独权限和官方恢复合同，不在本审阅授权内。随后才可由根通过官方原请求 inspect/reconcile 核对；仍不能直调 create。

若原身份无法找回，当前已读官方接口没有可满足的自动关闭分支。应保持 UNKNOWN，向原工具/部署操作者提交本完整 evidence 包，要求其给出受支持的、保留历史 UNKNOWN 的 disposition 流程。未取得这项流程前，不发起新科学请求来绕过原未知状态。

未来若改进诊断，只能另立经审版本，在 create 的安全异常处理里保存固定 stage 枚举、固定异常类别/允许的 errno、原 key/account hash 和持久化检查点；不输出异常文本、URL、token、环境或凭据。这样的未来观测改进不能补造本次已经丢失的历史。

## 7. 边界与交付

原 scientific source、release、wrapper、账本、guard、approval、原请求和所有旧失败均未修改。没有新候选/reader/模型/科学函数执行。公开源码只做 AST 与全文/区段静审，不导入。

本地 CAPTURE_METADATA.py 初次在原 H start 的结构上遇到 KeyError：原 identity 在 response.job.id，不在顶层 job_id。该**本地 metadata 检查失败**保存在 CAPTURE_ATTEMPT0.json 与原脚本读本；随后按真实 schema 修正并仅复用逐字相等的既有副本。它没有任何 H/provider/scientific 效果，不能与原 Colab 故障混同。

最终 VERIFY_SAVED_METADATA.py 完成 200 条有限保存关系，覆盖 41 件原 provenance 文件、六组完整 stream 对和八个公开 Python 读本的字节/AST。完整 ZIP、文件清单、原 bytes 与所有新公开读取响应均随交付保存。报告与规则的最终状态是：

- 原 allocation：UNKNOWN。
- 原科学 outcome：null；保存 router 未记录科学 dispatch。
- 精确故障位置/根因：null。
- 本轮恢复、重放、清理、退休或新科学：均未执行。
- 现有证据下官方自动恢复资格：未满足，缺原始身份。
