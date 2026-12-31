# HeptaRuntime 新启动索引拒绝：只读因果诊断

## 1. 结论和准入状态

本次已经证实的阻断位于 HeptaRuntime 的控制器准入/元数据路径。公开 hepta-compute launcher 曾被成功读出；对它发起的 help 请求返回 **“job start index unavailable; no new launch”**，没有返回 job 身份。该返回明确声明本次没有新启动。因此，本次没有取得 Colab/Kaggle CLI help、账号评估或云任务分配结果，不能将其归因为 Colab 忙、Kaggle 认证失败、远端 Python 或 v24 bootstrap 故障。

随后本审阅者仅做了一次、且是明确公开路径的只读请求，也在更早的请求审计准入层被拒绝：**“request audit unavailable; dispatch refused”**。该请求未进入远端文件读取。两条拒绝需要分开保存：它们可能共享控制器存储故障，也可能来自不同门；现有记录没有证明共同根因。

固定官方源码足以解释为何“已配置 allow_execute、旧 job 可读、launcher 可读”与“新启动被拒绝”可以同时成立，但不足以把实际故障归结为某个损坏记录、目录权限、记录数或磁盘容量。本包不发布功能修复，不变更源或运行门，不重试启动；输出的是有出处的因果定位、已排除的推断、以及下一步最小合法诊断条件。

**判定：PARTIAL_CAUSAL_DIAGNOSIS；具体部署根因未证实；云执行入口仍未恢复。**

## 2. 本次实际证据，逐条分层

完整父原件：
`/workspace/library-files/hepta_private_ci_29c216_restored/HEPTARUNTIME_RESTORE_PROBES.original.json`，
10,951 B，SHA256 `f2a328e4ba5b9f7bb09499b99d411424a19f69a00d240a15fddde2c6571288e3`。
本审阅者完整读取并核对原字节、7 个顶层返回对象和每个 content[].text；没有经 JavaScript 重建其中的 u64。该汇总保存的是响应封套，未含每次调用的完整 request 参数；稳定 key 和 help 命令以父任务指令为来源，不冒称从响应反解。

|原件键|真实内容|允许得出的结论|不能得出的结论|
|---|---|---|---|
|runtime_after_local_restore_original|effective-config 只给已加载能力/计数；target_probe_performed=false；ROG allow_execute=true|配置层声明允许执行|目标路径、索引、SSH、云账号、安装身份或本次请求均已通过|
|host_list_restored_original|7 个配置 host，含 rog/desktop/x230；operator 权限声明|别名存在于当前公开配置投影|健康、资源可用或可绕过当前准入|
|runtime_jobs_inventory_restored_0|jobs=[]、total=null、validation_pending=true、inventory_complete=false；pending cursor；总观察期限字段为30秒|后台完整观察尚未完成，未返回作业行|账本为空、没有未知作业、可以换 key 重新启动|
|runtime_jobs_inventory_restored_1|isError=true；“durable inventory source time budget exceeded; no partial inventory returned”|这次完整观察没有产出可准入清单|超时发生在哪一个阶段、已读多少原件、记录损坏、超过30秒或实际无作业|
|cloud_entry_rog_abs_restored|公开 launcher 的完整5行；普通命令 exec 指向 v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py；diagnose-inputs 有独立旧入口|普通 help 路由的静态目标可定位|目标 bootstrap 当前完整字节/解释器/依赖已验证；CLI 已运行|
|cloud_compute_help_restored_start_original|isError=true；“job start index unavailable; no new launch”；无 job/id/launch 返回|提供方明确拒绝本次新启动|所有历史 unknown 都未执行、已有作业可重放、私有索引可删除重建|
|old_law_job_status_restored_original|旧 job 1a2c8d5593f-49c7-27a6b 的 succeeded/exit0、complete/durable、stdout790/stderr0、automatic_retry=false|旧精确身份的状态读取成功，旧终态仍可回收|本次新启动索引可用；旧状态内时间戳等于本次检查时刻|

本审阅者额外唯一 H 调用是 read_multiple_files，精确只读：
`/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py`，
per-file cap 65,536 B、response cap 131,072 B。完整返回为 UNAVAILABLE / JSON-RPC -32603 / request audit unavailable; dispatch refused。没有拿到文件正文，没有后续 H 调用。

此处 INVALID_ARGUMENT 是父返回封套的 error_code 标签；不能凭这个标签把明确的索引不可用错误解释成用户 argv 拼错。没有健康探针原件包含于这7份汇总，故本报告也不把配置 host_list 写成 fresh host_health。

## 3. 固定源码及部署边界

读取的官方仓库是 TrillionniumFoundation/hepta-runtime。main 本次解析为完整40字符 commit：

`41091c355af0eb91dc3d9eff1bc72ef3944e4ac2`

全部13份源文件原 Git 返回已保全；其中9份完整全文读，4份大型文件按完整相关函数/模块块读，范围列在 READSET.json。未读部分不能视作完整仓库审计。

一个关键限制是：实际返回的精确字符串 **job start index unavailable; no new launch** 不存在于已完整取得的本 commit 的 jobs.rs 中；针对该字符串的 Git 搜索也没有返回命中，但搜索未命中本身不证明全仓不存在。固定 server::process_start 只是将 jobs::start_job 的 error.to_string() 返回，没有在此添加该文案。当前工具清单中 process_list_page 的描述又比固定 server.rs 的 captured-membership/lease 描述短。后者可能是工具描述缓存差异，不能据此确定运行二进制版本。必须把“固定公开代码的控制流解释”与“现役部署该错误的精确来源”分开。没有读取私有配置、环境、凭据、DB 或实际 ledger 来猜部署身份。[process_start wrapper](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/server.rs#L3146-L3163)

## 4. 已证明的新启动前置链

固定源码中的顺序是：

1. 参数校验，取得同一 host/key 的启动串行化锁。
2. 新副作用 owner fence；若存在 predecessor，先完整核历史身份。
3. 计算同一完整请求的 digest/fingerprint。
4. 对 host/key 做幂等查找。
5. 只有已证明没有原身份后，才分配新 job id、持久化 pending intent，并进入远端 launch。

因此帮助命令也受同一幂等性门约束。命令很短、无需模型、allow_execute=true 都不能跳过这条链。[完整顺序](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs.rs#L4778-L4917)

### 4.1 冷的新 key 查询为什么可以被本地元数据挡住

find_idempotent_async 通过 spawn_blocking 调 find_idempotent。冷/不确定路径遍历控制器 jobs 目录的原 JSON，完整读取和验证每条记录，之后才按 host/key 选择。其他 host 的原记录仍参与完整 schema/来源核对。稳定已知 launched 身份可有严格正缓存；不存在的 key 不能简单从缓存缺席推出“从未被接受”。失去原绑定、重复绑定、根身份变化等都按拒绝新启动处理。[全记录扫描](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs.rs#L1195-L1259)；[严格查找与 async 包装](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs.rs#L1440-L1740)

这解释了“旧精确 job 的 status 可以读取，但新 key 查找不通过”的结构原因。它没有证明当前发生了上述哪一种失败。不得把读取旧 job 成功当成新启动索引已经恢复，也不得通过换 key、删历史或改 shell 跳过历史排重。

### 4.2 跨 owner 的 predecessor 门是独立候选

如果已部署并启用了对应 owner 代际合同，require_new_process_identity 在分配新 job 前核 predecessor 的完整保留记录：上限65,536件、128MiB、30秒，绑定根/epoch/稳定记录与原 request_digest；命中旧 key 则拒绝由新 owner 重放。这个阶段使用自己的明确错误，不是 inventory 的5秒步骤门。本次没有证据证明该可选分支在现役部署启用，故它仅列为需由部署身份排除/确认的候选，不推断其私有路径。[predecessor 完整分支](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/effect_owner_fence.rs#L330-L527)

## 5. 列表超时为什么不是“没有作业”

process_list_page 的后台 worker 首先验证完整来源，按全部原件读取后才过滤 host。limit=1 或只选 rog 只缩小返回页，不缩小原数据准入范围。调用方继续 pending cursor 仅轮询同一持续工作；不能暂停再给新预算。[入口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/server.rs#L3277-L3295)；[观察与轮询](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs_inventory_pending.rs#L250-L347)；[分页入口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs_inventory_cache.rs#L493-L538)

正式默认合同为每内部步骤最多128MiB/5秒、整个观察独立30秒、共享32MiB retained payload。它不是 RSS 保证。初始成员列表捕获、记录完整读取、最终成员/命名 inode fence、结果发布都有检查。原始内容的读取可以在完整记录之间保留进度；最终 fence 不能把一个未完成 fence 冒作完整结果。捕获式 validation 的受界重试也仍受原30秒总钟，严格模式不继承该例外。[时间错误定义](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs_inventory_source.rs#L128-L164)；[完整读取/收尾](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs_inventory_progress.rs#L120-L270)；[受界 validation 例外](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/jobs_inventory_progress.rs#L426-L530)

所以实际 source time budget exceeded 足以否定本次 inventory 完成，但不暴露到底耗时于：
- 取得 publication read gate/完整成员列表；
- 进入或完成原件读取阶段时的预算/成员检查，不能仅凭返回指认某一原文件；
- 完整命名稳定性 fence；
- 已完成观察的受界结果发布。

它也不同于另外的 observation deadline exceeded 错误。没有阶段或耗时数据时，不能把这次响应写成“超过总30秒”“账本太多”“某文件损坏”或“已读一部分就可忽略余项”。

## 6. 本审阅者新遇到的 audit 拒绝更早

server::call_tool 在 router.call 前调用 request_audit::begin_with_read。失败就返回，尚未进入 read_multiple_files/SSH。只有精确 canonical 的 request_history、request_archive、usage_stats 元数据观察路由在固定源码中不新增自己的 audit intent；本任务未调用这些观察器，也不借其扫描无关请求。[audit→dispatch 顺序](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/server.rs#L4099-L4253)

request_audit 的 intent_failure 只保留 typed descriptor capacity 错误；其他错误统一变为 request audit intent unavailable，再由 server 变成此次观察到的 public 文案。因此，同一句错误可能覆盖：
- root/store 的 owner/mode/no-symlink 条件不符；
- inode/record/JSON/anchor 或 namespace 稳定性拒绝；
- 本地 I/O、fsync、分配或身份生成失败；
- 审计队列/协调器/锁或 blocking worker 失败。

这是一份从源码得到的候选集合，不是当前机器的病因清单。公有响应已主动去掉内部路径/原文，本次没有证据允许进一步选中其中一项。[目录/inode 门](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/request_audit.rs#L655-L817)；[intent与错误投影](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/request_audit.rs#L1593-L1743)

源码已有 opt-in、闭合词表的审计诊断：stage、elapsed_us、failed、cause、errno、cohort/slot 和丢弃数；不格式化请求/路径/原始错误。它是 best-effort 的有界异步日志，既不改变业务返回，也不作为 durability ACK。本次既未读取当前环境，也未启用它；不能假设现役已保存这些日志。现有记录若没有，须由维护者在另行审阅的诊断配置中决定，不能以本任务权限直接改部署。[完整 trace 实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/request_audit_trace.rs)

## 7. 为什么健康/读取路径能曾经成功

固定 host_health 执行固定的、10秒有界 SSH challenge；multi_read 直接走配置后的文件读取 helper。两者不经过新 process_start 的完整 job registry 查找，因而能与新启动拒绝并存。但它们仍受 call_tool 的公共 audit admission，所以后来 audit 失败也可以让只读请求被更早拒绝。[health](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/health.rs)；[multi_read](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/runtime/multi_read.rs)

公开 launcher 的5行只确定路由：普通命令使用固定 SDK 解释器的 -I -B 并转到 v24 bootstrap；diagnose-inputs 则转另一固定入口。它不是符号链接目标的独立 stat 证明，也不是 bootstrap 全 source closure。本次没有执行任何 launcher，未进入账号 loader 或云 provider。

## 8. 可合法推进的最小修复流程

本次没有确认可安全应用的功能性代码 bug，因此没有把“加大超时、跳过坏记录、删账本、重建空索引”做成补丁。恢复需要补齐两项具体来源，而不是尝试更多云账号。

### 8.1 先绑定现役实现，保持旧身份

通过维护者已有的公开 build/release/owner 回执，绑定当时处理 help 请求的 controller 二进制及精确源码，或者提供该错误的实际实现函数。不要只用仓库 main、CLI 路径、工具描述或 host 配置猜部署。保留原 help key、原拒绝、全部历史 unknown/fence；本次明确 no-new-launch 只约束本次响应，不改写其他旧提交。

### 8.2 只取已存在的脱敏诊断，或先审新的只读诊断合同

最有辨识力的最小字段为：
- 层级：audit_admission / owner_predecessor / current_registry_lookup / inventory；
- 固定 build 身份与调用关联（不得包含其他用户请求正文）；
- 安全 cause enum、errno、失败阶段、同一观察累计耗时；
- 已验证记录数/字节、期望总数是否已知、当前内部阶段；
- 根身份是否稳定、原 schema/pin 是否拒绝、对应预算的 limit 与 used；
- 意图是否已提交、remote launch 是否已经越过入口；未知则明确 unknown。

这些是 **拟议诊断字段**，不是声称已有公开 API。请求审计已有相近的 opt-in trace；inventory 源中的详细 budget trace 位于 cfg(test)，不能声称生产设置该变量即可获得它。新生产诊断若必需，需单独审阅并保持全部准入门、原始记录和时间/字节上界。

### 8.3 根据明确类别处理，而非先改规则

- 若是已证实的合法规模下算法/阶段进度问题：以同一原字来源和稳定性谓词优化观察，独立测试 publication/mutation/timeout，保留失败拒绝，不能读到一半返回完整清单。
- 若是 identity/schema/权限条件：由原 owner 的维护流程依据保存原件修复精确缺陷；不得从本报告推导 chmod、删除、复制未知账本或跨 owner 重放授权。
- 若是 audit I/O/队列/服务故障：先恢复其完整 durable intent/receipt 条件；不能把只读业务成功代替 audit 修复。
- 只有正式准入恢复有证据后，root 才可决定对原帮助请求如何按实际语义调和，并继续官方 hepta-compute discover/evaluate/plan；不能根据旧 ready 或旧401预填当前云结果。

## 9. 尚可证伪的候选与当前证据缺口

|候选|源码依据|当前能否判定|需要的最小新证据|
|---|---|---|---|
|现役 start index 自身的完整性/可用性拒绝|实际精确文案；官方相近冷查找在 launch 前|拒绝属实；具体分支未知|现役错误函数/build绑定+安全cause|
|inventory 某内部步骤不能在5秒完成|SourceTimeBudgetExceeded与阶段检查|观察失败属实；阶段未知|同一次worker的stage/counters/耗时|
|predecessor 历史门失败|固定源码有30秒/128MiB/65,536件独立门|未证明现役启用|公开owner/build合同与该门安全诊断|
|审计持久化/I/O/安全校验或协调器失败|本次只读audit拒绝+错误脱敏实现|前置拒绝属实；细因未知|现役已保存trace的stage/cause/errno|
|ROG launcher/Colab/Kaggle 自身错误|尚未进入本次help远端执行|本次无支持证据|合法调度恢复后的一次真实官方CLI结果|
|整个 H 服务完全离线|父原件有配置/launcher/旧状态成功，本次audit有明确RPC响应|不能据新启动失败如此概括|不需要为本任务再做探针|

## 10. 保全和操作边界

本包包含：本报告、13份源的完整pins/逐段读集、父7响应的精确原文件、本审阅者唯一失败只读请求及返回、完整Git/tool封套、分层findings和诊断合同。所有大整数仍保存在原 content[].text 中；没有将旧 request_fingerprint 从浮点重建。

本审阅者未执行 process_start/process_list_page/health/PTY，未调用云分配、科学或项目函数；没有修改账本、凭据、权限、配置、源或 Git refs。唯一 H 调用的失败已保存；本地命令只读取原封套及做文本/文件完整性元数据处理。Git只读来源与本包 immutable blob 保全不代表现役部署已更改。

**当前实际状态保持：本次 help 未新启动；inventory 未完成；新只读遭 audit 拒绝；原旧作业终态不变；Colab/Kaggle 本次入口未恢复。**
