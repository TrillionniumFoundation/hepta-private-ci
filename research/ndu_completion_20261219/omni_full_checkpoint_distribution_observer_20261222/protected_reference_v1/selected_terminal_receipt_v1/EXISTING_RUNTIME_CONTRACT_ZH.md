# 现有 runtime 上新专属 kernel：替代执行合同

状态：可审 SOURCE ONLY；本包未调用 bind/submit/run/provider。当前 create 的实际 H0 已返回 owned_runtime=false、runtime_submit_attempts=0、owned_kernel=false、kernel_submit_attempts=0。原已发布 owned-runtime gate 保持未通过；本合同不能把该旧门改记通过，须由 Root 在第一次 bind 前明确采用为本次功能科学任务的替代准入。

## 现有能力与责任边界

原固定 manage_colab.py 的 Manager.bind（第863行起）本就允许 runtime_ready 的 existing_assignment；它没有 owned_runtime=true 前置门。它先锁当前 journal、正常 reconcile/验证原 assignment和固定jobs ledger，再GET kernels/sessions保存 baseline_kernel_ids，拒绝同 endpoint kernel_unknown 和同 path 已存在session，然后在单次POST前持久记 kernel_submit_attempts=1/phase=kernel_unknown。_observe_kernel（第837行起）只认当前新 path 的唯一session，拒绝 baseline kernel ID、身份漂移或缺少本次 attempt，之后才记 owned_kernel=true并生成当前key自己的profile。源 SHA见 SOURCE_BINDINGS.json；该说明不修改 manager 或 policy。

新 kernel 是独立 Python kernel/session 与本次 worker/process-group 的归属，不是独占整台 VM/GPU、独立 OS 用户或安全沙箱。旧 owner、OTHER profile、已有 kernel 和 runtime 不变；本次不 release/cancel/delete 这些资源。原 release/close-unstarted 要求 owned_runtime=true且 allocation attempt=1，因此不调用它们来处理本选择。没有声称正常CLI已提供 kernel-only删除；执行后只证明本次科学进程组已停止，新kernel的管理状态继续如实保留。

当前本地观察并非跨云/所有客户端的原子锁。完整停止receipt是原 job终态证据，同endpoint无登记active/unknown只覆盖同一SQL快照；OTHER record首末一致不是未来排他租约。正常 bind自己的journal锁与新kernel identity门也不证明整个runtime idle。不得由这些事实宣称全runtime排他/无人交互/独占性能。

## 进入正常 bind 的实际条件

- Root取得本包观察的 actual H0、完整终态/双EOF，observed_local_only=true、original_job_stop_proof_complete=true、local_reuse_prerequisites_observed=true、other_record_same_bytes=true；当前 record/source首末门全部实际通过。
- 当前 key、endpoint hash及resource_contract保持原 create身份；requested/actual为GPU/T4/STANDARD。原 new key/currentrecord未派科学、没有kernel_attempt；不重create、不换key/账号/allowlist。
- Root明确采用本合同：目标是固定模型与输入的功能/来源/输出科学核验，并报告共享环境实际费用；不据这次运行声称独占GPU吞吐、因果wall加速或跨任务性能优势。
- 若所需结论改为排他资源性能，当前证据不足，不能用本合同进入那个目标。

上面条件满足，可用 NORMAL_REQUESTS.json 中原 BIND_REQUEST，仅 same qiqian/provision-key。无需更改已构建payload、已有source publication或manager谓词。若正常API拒绝、身份不符、kernel_unknown或H不完整，保留具体拒绝/未知，不改metadata为通过、不回退、也不重试该POST。

## bind、submit 与唯一 dispatch

| 阶段 | 必须保留的真实结果 |
| --- | --- |
| bind | phase=bound；owned_runtime仍false、runtime_submit_attempts仍0；owned_kernel=true、kernel_submit_attempts=1；jobs_ledger_initialized_before_kernel=true；正常manager证明新的kernel不在baseline集合；无error_code |
| 新profile | 当前key自己的path/hash，与新endpoint/kernel/client_session绑定；bound_resource_contract_sha256等于当前record研究合同9f75cbf3fc26a1b8f99e79fd89c6446f5d021cd4e94cfc6bcab66dcbc9143eb3；绝不借用OTHER的legacy-600s-32m-v1 profile |
| submit | 原固定代码203001 B /6ba463177336373732224602ea2599697942917c3aa0dd9b2f06d27cc2b35d78；原submit key/3600 s/三个artifact；queued、submit_attempts=0，保存真实job_id/payload_sha256 |
| inspect-key | 同当前profile hash、新五身份、runner80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171、runner_matches_current=true；原三个artifact与3600 s |
| run | Root仅对上一步真实job_id dispatch一次；无新key重放；不查询/控制旧5e UNKNOWN |
| 结束 | 原adapter的完整typed terminal identity、stopped=true/group_alive=false、manifest与全部artifact；科学父/子/原件门另核，不以H0代替 |

研究合同上限仍wall3600 s、artifact134217728 B、output8388608 B；原 BIND180 s /512MiB、SUBMIT/INSPECT60 s /512MiB均不扩。后续run控制请求由Root绑定实际job_id与原3600 s合同，不在SOURCE包填假job_id或制造可执行占位请求。

## 为什么不用全 runtime idle 冒充必要条件

固定科学源实际要求：CPython3.13.18和已pin解释器、Linux x86_64、原隔离flag与输出RLIMIT；MemAvailable/可见cgroup余量至少6 GiB；单CUDA设备T4、capability(7,5)、CUDA13.0；CUDA free至少12 GiB、total至少14 GiB；本进程CPU RSS/HWM≤8 GiB、CUDA peak reserved≤13 GiB；原3600 s、分阶段deadline和owner清理。SOURCE_BINDINGS列出原环境、worker、text_loop来源；这些门没有把全runtime空闲或GPU独占列为功能科学的前提。

因此，在上述本地停止/未决观察和正常新kernel归属门下，允许共享runtime并在运行中继续满足原实际资源门，是有意义的功能性后继；不要求工具不具备的idle保证。其他kernel可能保留显存、改变环境或产生竞争，这些仍可导致原资源/来源/时间门拒绝。保留失败，不放松门或延长配额，也不保证成功。

保护reference的全部祖先UID0/no0022、文件/known/stat/close和来源SHA门原样执行；此合同不推测/content、/tmp或/usr/local实际权限，不chmod、不fallback、不创建第二owner。完整checkpoint、23源码/30输入/55角色/47capsule、4请求32/8/8/32步与80最多forward不变；没有新训练或模型资格执行。旧108/498通过只证明有限离线来源分支，不能写成实际GPU已经通过。
