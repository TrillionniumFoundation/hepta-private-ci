# Stage A v2：同一科学定义的新身份与正常 CLI 紧接调度

## 1. 原任务与本版本边界

原 execution_id 为 wsp-bd719729-two-parameter-stage-a-colab-v1。真实 normal plan 选择 sunfo 并达到 PLANNED；execute 时正常 Manager 观察到非本任务 runtime，owned_runtime=false，按原所有权门拒绝。execute、inspect、collect 的原结果均为 REJECTED，runtime_submit_attempts=kernel_submit_attempts=0；这些是原保存记录中的值。原身份永久保留，本包不重放、retire、修改它，也不解绑该非本任务 runtime。

新 execution_id 为 wsp-bd719729-two-parameter-stage-a-colab-v2。新 ROG 根是 /home/qian-qi/HeptaRuntimeTasks/wsp-two-parameter-stage-a-bd719729-colab-v2。唯一物化 key 和唯一 normal-chain key 都是新值；任何既有 normal_cli_once 目录都拒绝进入。

科学入口仅替换一次 RUN 字符串。helper、九数据的 bytes/SHA、384 TRAIN 行、708 原保护 anchor、740 半平面、原父锚预算4、alpha=0 的精确区间与最多4次31步字空间二分均不改。真实标签/latent 混合 JSON 的原曝光边界仍按原协议记录，不增加旧64/1536评价或新样本。没有新候选、模型、原生头、训练或外部优化器调用；区间与 Fraction 运算仍有实际计算成本。

MECHANICAL_REBINDING.json 是已经在 V8 实际完成的逐字归一化比较：新 ID/路径/四个关联哈希恢复后，完整原入口与物化器原字相等，helper 原字相等。source/verify_rebinding.py 可再作明确的 AST-only 比较；其后本地恢复，独立的有界 metadata 入口实际 parse/compile-only 8件Python并对3对旧新源核AST等价；未执行任何target函数。LOCAL_STATIC_METADATA.json绑定该实际检查。V8比较与这次后续AST检查分列，不把前者冒为后者。

## 2. 来源冻结与执行门

原科学 SOURCE_FREEZE.json 只以原 schema 更新 RUN 与关联内容身份。normal chain 为独立控制文件，不塞进原15个云输入，不改变原科学输入闭包。CONTROL_SOURCE_FREEZE.json 额外绑定控制源、协议、模板、旧失败公开投影和机械比较证据。

source/materialize_once.py 是原 create-only 元数据入口的机械派生，先核7个文本输入、原9个数据和原正常路由，再创建新根。仍只解析/compile两个 Python 源，不导入它们，不解析数组，不调用 CLI。新 SOURCE_REVIEW.json 须绑定新科学 freeze 与 entry，沿用 schema hepta.two-parameter-stage-a.source-review.v1；同时要求 normal_cli_chain_source_review_pass=true 及 normal_cli_chain_source_sha256 精确匹配控制源。它们表示源审通过，不表示已执行。

ROOT_ADMISSION.json 仍是原范围的 Root 单次科学许可。normal chain 另需 Root 配置 root_normal_chain_admitted=true，并绑定实际已成功的 METADATA_RESULT bytes/SHA、上述 review、Root admission 和正在执行的完整 -c 源 SHA。所有交付模板均 false/null，不能直接执行。Root 先实际物化，读取真实终态，再用真实 metadata descriptor 构造唯一 chain 配置。

source/normal_cli_chain.py 不导入科学入口、helper、NumPy、Torch、SDK 或 actor；它只作有限文件元数据/字节校验、正常私有输入 ZIP 的独立确定性编码、普通 CLI 调度和日志保存。编码 ZIP_STORED 的方式逐源核对原 colab_private_protocol.py，不解压或数值解码输入。它不能授权放宽任何普通路由门。

## 3. 固定账号、完整 plan 身份、紧接 execute

模板预声明 qiqian 和 sunfo 两个互斥选择。Root 根据当时正常 readiness 选择一个；两模板共享同一个 v2 execution_id、create-only 输出根和 H idempotency key。另一个不能成为自动后备。只要本次产生任何 plan/execute 身份，程序就不自动换账号、重试或重复执行。

普通入口固定为 /home/qian-qi/.local/bin/hepta-compute；wrapper、bootstrap、private protocol 三个现有原字前后核定。原 bootstrap 自己继续核正常26文件的安装清单，本控制器不修改它的解释器、HOME、选择器、profile 或认证配置，不冒此三条为完整运行时闭包。

四个 CLI 各最多一次，argv 中保留正常 --colab-private-inputs-v1、cpu、timeout60、两个原科学 artifact，collect max-bytes=8388608：
1. plan 使用 Root 选定的固定账号；
2. 只接受 PLANNED、空 receipts/effects、恰一个同账号 ready/authenticated/profile_binding_ready、active_runtime_count=0 且 blocker 空的观察；
3. 精确核 request_id/provider/account、64位 digest、整个 intent，包括 source SHA、原始 manifest SHA、全部15份输入顺序/名称/长度/SHA、总字节、独立正常 ZIP bytes/SHA、原 private60 profile 全字段与协议 SHA、artifacts、timeout；
4. 再核 normal job cache 的 source.py 与 private-input-manifest.json 实际原字，以及原 staged 输入/路由未变；
5. 从 plan 首次 WNOWAIT 终态观察起5秒内进入唯一 execute Popen，否则失败停止。该门减少人为工具轮次间隙，不使 readiness 成为原子分配锁。正常 owned-runtime/kernel 检查仍可能正确拒绝。
6. 对已成功返回的同一 normal job 分别调用一次 inspect、collect，均要求同 digest、account identity、cache 路径和完整 intent。

CLI exit0 只代表命令成功返回。REJECTED 原样保存并由本控制器 exit2；COLLECTED 且正常 outcome compute_succeeded=true/resource_released=true 时，控制器只报 normal_chain_collected_pending_result_review。它不独立签科学结论。其他已返回状态 exit3；超时、解析失败、启动/返回未知 exit1，保留未知效果，后续仅由 Root 观察同一原请求。不补终态、不自动重新执行、不手动解绑任何 runtime。

## 4. 预算和进程生命周期

原科学和云预算完全不变：
- 科学入口 work24秒、final30秒含 fsync，CPU20/22、AS256MiB、FSIZE4MiB；
- 正常 private-cpu-process-60-v1：whole child60秒、CPU45/46、AS1GiB、FSIZE4MiB、affinity1、nice15、nofile64、core0；
- 原 profile 明确 cgroup_enforced=false，aggregate_memory_or_CPU_quota_claimed=false。本包不把进程限额冒成远端聚合 cgroup 证明。
- 云解释器仍 /usr/bin/python3.13、Python3.13.18 与原6536120B/SHA冻结；不替换为 host Python。

新的 ROG 传输父进程预算独立：正常四命令上限仍为90/180/60/120秒；整个控制器成功必须在450秒内完成最终fsync，绝对清理截止455秒，H外部请求460秒、CPU quota100%、memory_max1GiB、nice15。父及其 exec 子进程继承 CPU60/61、AS512MiB、FSIZE8MiB、core0；这是逐进程限制，不声称是父子累计CPU配额。普通 CLI 内部认证/网络/运行时管理成本和随机性未被本脚本穷尽计量，不能把 local_rng_calls=0 推成整个系统无RNG。该新增控制预算不延长远端60秒科学时限。

每次调用先 fsync INTENT，最多一次 Popen(shell=False,start_new_session=True)，保存实际 PID/PGID。首次 WNOWAIT 观察必须早于该步骤与总体成功期限；保留 PID 到唯一 killpg(SIGKILL) 清理后再 wait4/reap。killpg 只针对本次新子进程组，不针对远端 runtime；group_cleanup_completed 仅表示调用成功或 ESRCH，不声称每个未知后代均单独wait4。任何未确认重获/回收都保留失败/未知，不更换身份重启。

stdout/stderr 各1MiB；循环中及 child reap 后都检查大小，完整日志以0600保存并fsync。首次terminal观察、group清理、reap、CPU/RSS、退出码分账。允许失败记录 best-effort；最终真实 H/provider 非零、timeout 或不完整输出始终盖过文件中的完成字段。固定绝对清理截止不在异常层重置宽限。

## 5. 可复核负例与公开/私密保全

以下是预声明代码拒绝分支，尚未执行为测试：false/null 模板；错误 metadata/review/admission SHA；任一数据/源/正常路由字节变化；非 PLANNED；账号、intent、private profile、cache 字节不符；ready=false/active_runtime_count非0；5秒 dispatch 间隙超限；普通所有权拒绝；CLI stdout 超成功限额；非零退出、未知 Popen、未reap或期限超限。每个分支只能保留原前缀和失败，不能通过第二账号或重试修复。

1MiB 是每份日志的循环检查及最终成功上界；正在退出或失败的进程可能在轮询间隙写入更多，逐进程 FSIZE8MiB仍在。超1MiB就不能成功，原失败字节不删除，不伪称全程未超过1MiB。后续 file/日志保全可由 Root 只读处理。

normal_cli_once 内保存 ROOT_CONFIG.private.json、完整 SUPERVISOR.py、PREFLIGHT、四次 INTENT/STARTED/RETURN、四对完整原 CLI stdout/stderr、RESULT.private.json 与 TERMINAL.json，异常另有 FAILURE.private.json。Root 的真实 H request/start/status/read 原对象另行保留；脚本不自行构造外部provider成功记录，也不把重序列化对象冒为网络原字。

原 CLI stdout 可能包含账号身份、capability URI、nonce、私有路径。它们仅进0600私包/Library，不放公共Git。公开 Git 保存控制源、协议、固定输入哈希、机械比较和显式白名单历史投影；不包含原九数据或未来原结果。history/PRIOR_EXECUTION_STATUS.public.json 与 NORMAL_PLAN.public.json 均是明确投影，原私有229778B对象的SHA单独保留，不称投影原件。

独立结论的边界：本包只把已审相同 Stage A 任务接到正常路由并缩短人为调度间隙。COLLECTED也不等于两参数候选已经物化、原保护已在实际机器 scorer 上通过、旧十二门通过或金融收益改善。最终仍需原结果/attestation/child/provider真实终态和保存产物审查。任何 EMPTY 输出按原数学范围解释，不能据此声称整个二维可行域为空；任何未来转换为候选/权重编辑都需独立新范围。

## 控制修订 r2：关闭 spawn 信号窗口

首次控制封存未执行、未获独审PASS。新 r2 仅在 Popen 到 process/PID/计数登记期间屏蔽 SIGALRM/SIGTERM/SIGXCPU；子进程在 exec 前恢复原 mask，父进程登记后 finally 恢复。若原 mask 已屏蔽这三种 deadline 信号，则 fork 前拒绝。恢复时交付的 pending signal 会进入已有 process 引用的原清理分支。未改变 argv、科学源、输入、账号或任何预算。LOCAL_STATIC_METADATA_R2.json 是本次真实单文件AST/compile-only结果：仅 run_cli 改，18个其他顶层函数AST相同，Popen/CLI/科学0。
