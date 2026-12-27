# Worker 轨迹 producer 语义核验

## 结论与证据范围

现有 worker 元数据可以提供真实进程的可观测终态、日志交付质量与 supervisor 观察到的经过时间。它们不能单独提供用户任务成功、通用效用、CPU/GPU 消耗、峰值内存或策略反事实标签。应把这些目标分别建模，并保留未知、取消和超时的显式状态。

本核验取得了 `TrillionniumFoundation/hepta-runtime` 固定提交 `ba4ff924efcf02d166394bf6da010631de2f4eac` 的 `src/mcp/runtime/jobs.rs`，211,339 字节；Git blob 实测与缓存 tree 的 `ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa` 完全一致，SHA256 为 `88efa86c5edb7a96f3c57fb40944a0ac43157a71a4bd624a711fc53669d1fdf0`。只通过授权 GitHub 连接取得这一个源码文件，没有下载仓库归档。[S1]

同时只读检查了数据审计分工取得的实际 supervisor 模板 `worker_sources/runner_65564ce7.py`，40,463 字节，SHA256 `65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1`。它不包含请求正文。实际模板与固定提交重建的完整模板**不是同一份字节**；当前提交还有额外 HIA 路径，因此本报告不将当前 Git HEAD 冒充所有历史 job 的实际 producer 版本。对 publish_terminal、reap_original_child、process_identity、stage_owner、stop_handler 五个相关函数做了不执行源码的 AST 比较，五项完全相同；时间、超时、退出和日志的结论还直接逐段检查了实际模板。[S2][S3]

`request_digest` 在上游 Rust 生成，实际 runner 不会重新构造它。下述精确定义是固定提交的已核实 producer 契约；历史全量记录仍需保留 producer-version-unverified 标记，不能从一个 digest 字段证明某个历史二进制一定采用了该版本。实际样例中字段存在和格式的一致性是兼容线索，不是二进制来源证明。

## request_digest 的精确定义

`RequestBinding` 按下表字段顺序由 serde_json 序列化，并对序列化字节计算 SHA256，输出小写 64 hex。`env` 使用 BTreeMap，字段顺序由声明保持；可选 None 序列化为 null。原始字符串内容参与绑定，不是只绑定文本长度或路径。[S1:1897–1957]

| 参与字段 | 语义 |
|---|---|
| `args` | 请求参数字符串数组 |
| `cpu_quota_percent` | 可选请求 CPUQuota 百分比 |
| `cwd` | 调用者传入的可选工作目录 |
| `env` | 调用者明确传入的环境变量映射 |
| `executable` | 请求的 executable 字符串 |
| `host` | 配置的 host alias |
| `memory_max_bytes` | 可选请求 MemoryMax 字节数 |
| `nice` | 可选 nice 请求值 |
| `stdin` | 可选 stdin 原始字符串完整内容 |
| `timeout_seconds` | 可选 timeout 秒数 |

**不参与**：idempotency_key、job_id、created_unix_ms、launch_nonce、unit、远端生成的 default_cwd、继承环境、可执行文件当前内容、输入文件当前内容、host 当前配置。请求字段 None 与显式 0/空值可能产生不同 digest，即使后续实际执行方式相同；反之相同 digest 不能保证可执行文件、继承环境和外部状态不变。

本次审计未读取远端 args/env/cwd/stdin 值，也未为复核 digest 下载这些正文。源码能证明字段构造规则，不能在不读取正文的条件下重新核算每个历史请求的 digest。

`request_fingerprint` 有两个层次，不能混为一谈：[S1:1949–1975,4430–4446]

- Rust `JobRecord.request_fingerprint` 是完整 digest 前 16 hex 转成的 u64；旧记录仅有该字段。
- 新远端 `request.json.request_fingerprint` 写入完整 `request_digest` 字符串；只有兼容回退才写旧前缀。64 字符 fingerprint 因而可能正是完整请求绑定。

同一个 host 和 idempotency_key 的精确重试关联原有 durable job；不同 key 即使请求 digest 相同，仍可能是不同物理执行。旧记录缺少完整 digest 时不会仅凭旧 prefix 自动重新启动。[S1:1960–2001,4776–4898]

**数据去重应分两层**：以 host/job_id/launch_nonce 标识物理执行，用它消除同一执行的重复观测；将完整 request_digest 作为不公开正文的相同请求组，用于 split 隔离或重复率统计。同 digest 的独立执行不能直接丢掉，也不能把它们当作相互独立的新任务模板。digest 和 job ID 应作为分组元数据，不能伪装成有语义的 model feature 或 outcome。

## 时间、退出、取消与 witness

| 字段或文件 | 实际含义 | 标签限制 |
|---|---|---|
| `started.json.at_unix_ms` | `int(time.time()*1000)`；supervisor owner binding 在 child Popen 前写入并 fsync | Unix wall-clock 毫秒，不是精确 child 启动时刻 |
| `owner-intent.json` | 与 started 使用同一 owner binding；先落盘的启动意图 | 存在不证明 child 已启动 |
| `exit.json.at_unix_ms` | 正常路径在实际 waitpid、output drain 与日志 flush/fsync 后取 wall-clock 时间 | 和 started 的差值包含启动准备及日志收尾；不能称 CPU time |
| `timed_out` | 单调时钟 deadline 到达，且观察 child 尚未退出；进入终止过程 | 是 timeout/censoring 标签，不能当正常运行时长样本 |
| `cancelled` | supervisor 收到 SIGTERM/SIGINT 设置的取消标志 | 可能由外部取消；不能仅据此判任务失败或策略低效 |
| `exit_code` | 正常路径为实际 child returncode；超时时覆盖为 124；部分未知路径覆盖 125；pre-spawn 失败可为 127 | 需结合状态和 flags；124/125/127 本身也可能被用户程序正常返回 |
| `effect_outcome=unknown` / `status_authoritative=false` | supervisor 无法确认原始效应或可靠终态的路径 | 排除 precise outcome 标签，不能填成普通失败或成功 |
| `exit.witness.json.exit_sha256` | 对实际写出的 exit.json 完整字节（含换行）的 SHA256 | 必须与 job_id、nonce、protocol 一起匹配；仅证明终态发布绑定 |

实际模板的 started 时间在 Popen 前；timeout deadline 在 Popen 和 reader 启动之后才建立。因此 `exit_ms-started_ms` 既不等于 timeout_seconds，也不是只包含 workload 的测量。wall-clock 还可能跳变；负值、非法类型、异常时间顺序必须剔除或标记，正值也不自动具有单调时间的严格保证。[S2:327–389,542–545,635–648,727–812]

`publish_terminal` 先原子写 exit.json、刷新文件并执行目录 barrier，再写 witness。固定 source 的 status 读取在 protocol=1 时检查 request/exit/witness 的 job_id、32 hex nonce 和 exit SHA256 一致，才加 `terminal_publication_confirmed=true`。缺 witness、不匹配或不安全文件均保持未确认。源码注释也明确 witness 的可见性不保证 witness 自身最后的目录 fsync 已在断电后存活。[S1:3730–3768; S2:115–125,274–288]

这些绑定不提供任务效用签名，也不能替代独立 task/outcome observer。

## 日志与成功判定

正常路径 `output_complete` 要求无 leader drain error、各日志读到 EOF、无 log_errors 且无截断；`output_durable` 还要求各日志 fsync 成功。进程返回 0 而输出不完整或不持久时，当前 status 逻辑会判 failed；supervisor 自身也可能以 74 返回。故不能只用 exit_code=0 构造“成功”标签。[S1:3769–3780; S2:787–846]

unknown supervisor 路径会保留额外信息，但其已知 child_exit_code 不会把未知副作用自动变成已知任务结果。日志字节数是交付数据量，不能当 CPU/GPU、token 数或经济成本。只读取日志字节元数据符合本次白名单范围，不需要打开 stdout/stderr 正文。

合理的目标名称应是 `process_terminal_class`、`supervisor_elapsed_ms`、`output_complete`、`output_durable` 等。不能命名为 task_success、reward、general_utility，也不能将 failed/cancelled/timeout 混成同一个负 reward。

## 事前资源请求与实际成本的区别

`cpu_quota_percent`、`memory_max_bytes`、`nice`、`timeout_seconds` 来自启动请求，能够作为事前配置特征。但 None 必须保留 missing mask，不能未经解释填成 0。固定源码校验 CPUQuota 1..1000%、MemoryMax 至少 16 MiB、nice 0..19、timeout 1..604800 秒。[S1:4054–4080]

Linux systemd 路径把这些请求分别写成 CPUQuota、MemoryMax、Nice 属性。detached fallback 不允许携带请求 CPU/memory limits；detached nice 的 os.nice 异常会被忽略。故应保留 launch.backend，并把这些数值标为 requested configuration，不声称它们是测得的实际用量或每次都已独立核验的资源执行结果。[S1:3584–3630; S2:359–364]

当前文件没有 user/system CPU accounting、GPU 时间、峰值 RSS、GPU 显存、energy 或 task-quality 数据。worker 成本研究可先用 elapsed 与交付状态进行窄目标监督，但仍缺真实资源消耗和独立任务 outcome。新的非交易任务数据应使用独立 schema、训练切分及训练集归一化；不能不经转换直接 resume 现有 8→4/4/1 交易领域 checkpoint 的训练契约。

## 可执行的筛选边界

第一层确认每个物理 job 的 request/start/exit/witness 身份与发布状态，保存未知原因；第二层独立筛正常终态、非取消/非超时、权威状态、有效时间顺序。若要使用取消或超时数据，应采用明确的 censored/分类目标，不能混入正常 runtime 回归。模型输入只取启动前可用字段，exit flags、日志字节和结束时间只能作标签或审计元数据。

本报告没有核验 81,800 个目录都具有这些完整证据；全量数量、过滤后可用数、重复分组及 split 泄漏检查由独立 census 产物给出。16 个跨日期模板同 hash 的信息来自数据审计分工，应保留抽样来源，不能外推为全部历史 producer 相同。

## 来源

- [S1] `worker_producer_source/jobs.rs`，固定 Git blob 与 SHA256 见本报告开头；原始链接：https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/jobs.rs 。
- [S2] `worker_sources/runner_65564ce7.py`，实际授权主机 job 归档中的纯 supervisor 模板；未执行该模板。
- [S3] `worker_producer_source/runner_static_comparison.json`，只解析 AST 的函数级比较结果，不包含请求正文。
- 机器可读来源、字段、单位和限制见 `WORKER_PRODUCER_SOURCE_MANIFEST.json`。
