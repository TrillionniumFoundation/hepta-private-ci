# Hard-floor 启动前注册表：精确 key 查询边界

## 结论

在本次实际可见的 MCP 工具表及固定官方源码范围内，**没有可直接调用的、无需全量验证历史的 process idempotency-key 只读索引查询**。因此，本片不能把 hard-floor 的 `same_profile_previous_scientific_execution` 填成 `false`；现有全局历史未知继续保留。

官方 Rust 层确有 `hepta_runtime::native::observe_request(ProcessStartParams)`，并有示例命令 `native_process_driver CONFIG observe ORIGINAL_REQUEST_JSON_FILE`。这是可信进程内 owner 的观察路径，不是已经暴露给当前 MCP 的新工具，也不是绕过现有 owner 的独立远程客户端。它第一次处理未知 key 仍验证当前 controller 的全部持久 JSON 记录。示例还先执行 `init_runtime`，创建/取得 controller 状态目录及排他锁；不能对正在运行的 controller 偷换配置、另建空 state、抢锁或用新 namespace 制造 absence。

本片只做官方 GitHub 只读源获取、已有本地原件读取和标准库身份检查。没有 H 请求、Rust 编译/测试、候选导入、模型/目标访问、任何科学或 registry 观察运行，也没有权限、准入、旧源或 Git ref 修改。

## 固定来源与部署限制

官方仓为 `TrillionniumFoundation/hepta-runtime`，本次读取的 main 固定为：

- commit `ba4ff924efcf02d166394bf6da010631de2f4eac`
- tree `1ec2154a38ff2608e1c6d8587065c2e977f09a66`
- 关键 `src/mcp/runtime/jobs.rs`：211339 B，SHA256 `88efa86c5edb7a96f3c57fb40944a0ac43157a71a4bd624a711fc53669d1fdf0`，Git blob `ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa`。

所有已取得正文均核 Git blob 身份和完整字节 SHA。正文完整保存在 `canonical/`；实际阅读的函数与范围在 `READ_SCOPE.json`，不能把“取得全文”写成“全文语义审阅”。未核部署二进制、实际 controller 配置或运行时缓存；官方 main 身份不自动等于当前部署身份。公开工具描述与已读 process API 相符，但这不补造部署 attestation。

主要官方源链接：

- [native facade](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/native.rs)
- [durable jobs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/jobs.rs)
- [MCP routes](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/server.rs)
- [native driver example](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/examples/native_process_driver.rs)
- [controller initialization](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/config.rs)
- [cross-controller owner fence](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/effect_owner_fence.rs)

## 哪些接口真的存在

| 路径 | 实际输入与行为 | 能否完成本次免全扫查询 |
|---|---|---|
| MCP `process_status/read/wait` | 配置 host + 已知 job_id；校验原 host/job 绑定后观察 | 不能反查未知 job_id |
| MCP `process_list` | 可选 host；全历史验证后只返回 id/host/time/mode/state | 不接受 key；当前 wire 超限不能当空结果 |
| MCP `process_list_page` | host/cursor/limit；每轮完整 schema/字节验证，独立 30 秒总观察上限 | 不接受 key；小 limit 不缩小全源验证 |
| MCP `process_start` | 完整请求 + key；可能分配身份并启动，部分旧状态还可能 launch reconciliation | 不能充当只读 lookup |
| Rust `native::observe_request` | 完整原 ProcessStartParams；只查当前 local registry；有记录时核完整请求 digest/host，再只读 status | 有合法内部能力，但不是当前 MCP 暴露接口；冷 key 仍全扫 |
| 示例 `native_process_driver ... observe ...` | 明确配置和原请求文件；先 `init_runtime` 再调用上述函数 | 不是运行中 controller 的客户端；当前安装/权限/独占配置未知，不可假定可用 |
| 隔离端 `jobctl` | 闭合操作 start/pty/status/read/cancel，按 job_id | 无 key 反查；不能改用提权入口 |
| `host_processes` | 当前 OS PID 观察 | 不是持久历史或 key registry |
| 异步 `operation_start` | 仅封装既有十类只读 API | 不增加精确 key 能力 |
| request history/archive | request dispatch metadata / owned request_id 范围 | 不是完整 process 参数或 key→job 索引 |

上述前七项由正文/入口逐项核对；request/operation 的范围按本次现成公开工具描述，不冒称完整内部实现审计。

## 持久记录与缓存究竟在哪里

### 当前 controller

`jobs_dir()` 使用实际 `RuntimeConfig.state_dir.join("jobs")`；`record_path(id)` 是 `{id}.json`。路径名字来自 job_id，**不是 key 的哈希文件名**。`JobRecord` 正文保存 host、idempotency_key、完整 request_digest、命令/目录及 launch 状态。

`next_job_id()` 使用 wall-clock 毫秒、进程 ID、单调序号的十六进制表示。这里只据该源码解释已保存名字的时间部分，不能由名字推导原请求正文、成功状态或不可篡改的历史时间。

ROG 的 `remote_state_dir/jobs/<id>/request.json` 是另一层原始 supervisor 请求。已读 `launch_record_with_entry` 显示其中包含 job_id/digest/argv/resources 等，却不传原 `idempotency_key` 字段；根保存的 source-install request 也确无该字段。不能假设 ROG request 目录是 controller 的 key 索引。

### 当前内存 positive cache

`ReuseHitCache` 是进程内 `OnceLock<Mutex<...>>`，不是落盘可定点读取的索引。其快路径只服务以前完整验证、已 launched、严格文件身份仍匹配且 namespace epoch/content watch 未变化的正命中。

源码明示并实际维持以下门：

- 未知 key 不缓存 absence；pending、unknown、epoch 变化和错误回到全历史路径。
- 冷扫描逐个解码全部 `.json`，host 过滤发生在完整结构/字节校验之后；不能跳过坏邻居。
- 重复 host/key 拒绝，不自行选最早记录。
- 没有有效 content watch 时，执行两次完整扫描并比较完整绑定指纹。
- namespace 变化仅允许既有固定最多 3 次扫描尝试；不是丢失记录的宽容门。
- 正命中仍核原 job 文件、inode/owner/权限/长度、完整 key/host/id 及 epoch。

因此没有证据表明本次从未被当前缓存验证的 hard-floor key 会走快路径。源码存在优化不等于本次可命中，更不等于“之前未执行”。

### 前代 controller 与 PTY 不可混用

`effect_owner_fence.rs` 另有 `REPLAY_SNAPSHOT`，它把已独立 fencing 的前代私有 registry 完整核验后保存 key 集合到**内存**。每次使用都须持有原 owner 共享锁并核 authority/root/epoch/registry stamp。它用于新 effect 准入，未提供 MCP 的独立查询；冷建同样完整扫描，有既定 65536 记录、128 MiB、30 秒门。

该源码稍后描述的单文件哈希定位属于 **PTY 会话**，不可套到普通 process_start。没有读取凭据、猜测前代私有路径或调用该内部准入方法。

## observe_request 的准确语义

若将来在已有授权的可信 owner 内正式调用这条源接口，必须保留完整原请求：host、executable、args、cwd、env、stdin、timeout_seconds、idempotency_key、nice、CPU 与 memory 字段。不能只拼 key，不能把未知 argv 用空值补造。

函数取得同 host/key lock，查当前 registry 后：

1. 未找到：返回 Rust `None`（示例打印 JSON `null`）。这仅是当前 local registry 的缺失观察。
2. 找到：完整 request_digest 必须匹配；host 的实际配置/remote root/模式必须仍同原绑定。
3. 只读原 status；返回 `observation_only=true`、`reused=true`、`retried_launch=false`、`launch=null`、原 job 与 status。
4. status 不可读可保留 `status_unavailable/outcome=unknown`；不是“未运行”。
5. 重复、损坏、变更或未知绑定错误保留错误，不推出 absence。

公开 facade 特别说明：缺失 local binding **不证明外部 effect 未发生**。此外这条观察函数不自动检查全部 predecessor histories；不能把 current-controller `None` 扩成 global/profile assertion。这里没有提供可立即发送的 H 请求，因为当前没有相应公开 route；也没有生成一个会初始化第二 controller 的执行请求。

## 已有 ROG 观察到底证明了什么

独立重新核对本机保存文件：

- `RESULT.original.json`：17908 B / `a6f6244066684cd02af2e5e0a8a52640e17ef902855d90f1374e699f46a1156b`。
- 原统计：124454 请求文件，354756047 字节，112.47163358493708 秒。
- 0 个匹配的可能科学请求；唯一 same-MF/entry 匹配被原观察标为 source installation。
- 627 个缺 request 的目录；目录集合前后不相同；原 `passed=false` 保持。
- 原 inventory 15476095 B 的 SHA/远端路径只是原 RESULT 引用，本片未重新取得或审完该大 inventory。
- 本片用保存的 job 名字解析得到 missing 最大前缀时间 1798419807820；source-install 名字前缀为 1798432873549；627 个已列缺项都更早。与根报告一致，但未把此计算升级为当前部署的完整 created receipt 认证。

这是有用的排查收敛：已列旧缺项没有位于该 source-install 的名字时间之后。它不覆盖目录变化期间新增/删除、别的 host、旧 controller/private histories、其他 key/其他路径下的相同科学 profile，亦不能修复缺失 request。安装前不存在**这个新输出目录**的事实也不能替代全局执行注册表。

## Hard-floor 实际 gate 保持不变

已核 frozen MF `a1fb3de2e0410573a317336da462d3d49030d185feba956a9eea6ecd4bbe7207`。模板要求：

- `operator_global_execution_registry_must_be_checked=true`；
- `same_profile_previous_scientific_execution=false`；
- 原 preregistration SHA；
- 一个真实 registry-observation SHA。

`entry.py` 在 candidate 导入前验证这些 assertion/identity。它只验证外部观察摘要字段及 SHA 形状，并不自行读取全局注册表。因此“能填一个 SHA 字符串使程序过门”不是完成外部事实义务。

作者的 `STATIC_AUTHOR_REVIEW`、`ROOT_EXECUTION_REMAINDERS` 和已记录 root-only 启动权只覆盖本线 source/AST 与职责。它们没有声称全主机历史 absence，本报告也不替它们扩大范围。

本片机器结论明确保留：

`exact_key_prior_execution = null`
`same_profile_previous_scientific_execution = null`
`global_registry_complete = false`
`authorization_may_be_filled_from_this_report = false`

## 最小合法后续与未覆盖项

现有合法精确观察路线只有“已知原 job_id → 既有 status/read”，以及在本来就受信任、拥有原 controller state 的宿主内使用 `native::observe_request`。本次不存在已验证的 hard-floor science job_id，也没有取得该可信宿主的原状态访问/部署身份，因此不能声称这条路已可操作。

若以后由维护者正式增加公开只读原请求查询，可复用现有 observe_request 的 complete-request/duplicate/epoch/host 门，须保留 null 与 external/global absence 的区别。这属于新的受审接口，不是本片部署或绕门。单加该 route 也不会解决冷 key 全扫描的成本；持久精确索引或 profile registry 需要完整历史覆盖、原 owner/fence、增删与完整性验证的新合同，不能用更快的字符串搜索代替。

未覆盖：部署二进制/实际配置/凭据、当前 in-memory cache、前代私有 registry、失踪 request 内容、全部 host 历史、被删数据、观察期间新增项、原 inventory 全文。无需为本报告再发必然全扫的相同 H 请求。本次任务的具体阻断是：**缺少有权访问且已完整覆盖的 global/profile registry 证据；现有公开 key 查询能力不能补足。**

