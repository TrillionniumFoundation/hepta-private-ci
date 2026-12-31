# process_record_observe V1 契约与来源

## 固定问题来源

General 的完整只读诊断 blob 为 `6581c26f168cd24c607b28169705b8db3a95e657`（9,510 字节，SHA256 `c0dc570f8142722129a9b461981947d5780597c3e096fe3916828c27be457070`）；其 13 件来源身份在 `d5c8dc95f6d48e3c453527848fe57e1196df2643`。二者位于 `TrillionniumFoundation/hepta-private-ci`。当前源码基础固定为 `TrillionniumFoundation/hepta-runtime@aa477e92f51562b90824619d19287f32532156f4`，不是对已安装服务身份的推断。

该诊断明确：原单作业的远端 leaf 打开失败与 inventory 行数门失败，都不能证明首次启动从未发生；现有公开工具不能在零远端访问的条件下交付原单 JobRecord。本补丁只补足这个读取入口。

## 入口与授权顺序

1. MCP 原有 runtime 工具 visibility、session owner 与普通 request audit 路径保持原样。新增名字加入现有 runtime-only 名单；不增设 metadata-observer 审计豁免。
2. handler 使用 `spawn_blocking` 调用同步 wrapper；异步 handler 不直接调用 `std::fs`。worker join 失败转固定安全错误。
3. 同步 reader 首先按现有 `valid_name` 验证 host/job_id，再要求已安装 runtime 和该配置 host。host 不是 SSH 目标参数，job_id 不是任意文件路径。
4. 复用 `inventory_owner_is_current`，要求既有 controller owner、进程和 root/lock 绑定仍有效；随后 `REGISTRY_ACCESS.try_read()`。被写者占用或 poisoned 时立即拒绝，不新增等待/重试循环。
5. 精确打开一个现存 `<job_id>.json`，反序列化既有完整 JobRecord，比较 id、host、execution mode 与当前配置，复用 `verify_host_binding` 和 `check_binding`。原 SSH target 与 remote_job_dir 参与验证，但不进入响应。
6. 完成内容与 identity 复核后，再做 owner 复核、固定投影序列化与 8 KiB 响应门。任何失败不返回已经准备好的成功投影。

`allow_execute=false` 和 `allow_write=false` 的既有 host 可以进行原记录只读观测；没有打开执行或写入能力。controller-only reader 不调用 start/status/read/wait/cancel/retire、SSH、Python helper、HIA provider、checkpoint、原请求 replay、扫描器或目录创建 helper。

## 文件与并发契约

复用现有 `Directories::open`、`open_at`、`named_stamp`、`stamp`、`stamp_digest` 和 `Directories::finish`。私有子模块可访问这些 parent-private helpers，未扩大 helper 可见性。

| 检查 | 失败条件或含义 |
| --- | --- |
| 配置根路径 | UTF-8、绝对、无 `.`/`..` 分量；新 reader 限配置根路径字节数不超过 4096；沿现有 descriptor helper 逐分量 no-follow |
| controller root | 既有 owner 检查要求当前 uid 和 mode 0700；descriptor helper 再固定 root 身份 |
| jobs 目录 | 现有 helper 要求当前 uid、无 group/other 写权限；保留其既有规则 |
| 记录打开 | O_RDONLY，复用 O_NOFOLLOW / O_CLOEXEC / O_NONBLOCK；不设置 O_CREAT |
| 记录准入 | regular file、当前 euid、mode 恰为 0600、单链接、1..4,194,304 字节 |
| 第一轮读取 | 原长度加 1 字节的 take 上限；读取后长度与 FD stamp 必须匹配 |
| 原记录绑定 | 完整既有 schema 和所有本次使用的 host/id/mode/target/remote directory 绑定一致 |
| 投影完成后 | rewind 同一保留 FD，第二轮同样有界读取；长度与第一轮内容摘要一致 |
| 收尾身份 | FD 与 named stamp 的 10 个字段一致；固定 jobs/root 目录仍同一身份；owner 仍当前 |

Stamp 包含 dev、ino、uid、mode、nlink、len、mtime、mtime_nsec、ctime、ctime_nsec；输出只给该 tuple 按既有固定 framing 计算的摘要。记录的 SHA256 是首次读取原字节的身份，不能当作原 request_digest 或终态 witness。

这些检查可以拒绝被检测到的内容变化、替换、link/mode 改动和目录重绑定。两次读取之间及复核之后仍有同账户写者可活动；mmap 可有不改变已捕获时间戳的写入。第二读加强了某些情形的检测，但不产生线性化点、不可变存储承诺或针对恶意写者的完备证明。`REGISTRY_ACCESS` 只协调原 owner 进程内遵守该锁的写入。

## 投影字段

| 输出 | 来源与含义 |
| --- | --- |
| schema / observation_scope | 固定 `hepta.process-record-observation.v1` / `controller_original_record` |
| status_authoritative | 固定 false，不能解释成远端当前状态 |
| historical_execution_outcome | 固定 `unknown` |
| remote_observation_performed / registry_scan_performed | 固定 false；reader 无相关调用边 |
| observation_started/completed_unix_ms_decimal | controller 时钟字符串；保留 u128 精度，不是受信远端时间或单调顺序证明 |
| record.host / record.job_id | 原记录字段，与请求和配置检查匹配 |
| created_unix_ms_decimal | 原记录 u128 的十进制字符串 |
| execution_mode / system_jobctl | 原存储元数据，不能证明实际 helper 或 worker 安装身份 |
| request_digest / request_digest_state | 已存在且格式为 64 位小写 hex 时保留；缺失保持 null / legacy_absent；异常存在值拒绝 |
| recorded_launch_state | 仅 pending、launched、launch_failed、launch_unknown、cancelled；其他值不回传 |
| launch_state_field_present / recognized | 区分字段原本缺失和已知 whitelist；不把既有反序列化默认 launched 冒充原确认 |
| launch_error_present / class | 是否存在和 absent / remote_launch_outcome_unavailable / remote_launch_state_unavailable / redacted；不回传原错误文本 |
| record_bytes / record_sha256 / record_stamp_sha256 | 选中原字节长度、字节身份和 metadata 身份 |

完整 JobRecord 解析会在本进程内暂存其私有字段；不添加日志或输出这些字段。沿用原 schema 的 unknown-field 兼容规则，不另外宣称对存储 JSON 做 deny_unknown_fields。launch 字段缺失可与旧 schema 相容；原 request_digest 缺失时不能由 legacy fingerprint 或 HIA request_sha256 补造。

## 固定安全错误

reader 不把底层 I/O、路径、serde 字段文本、配置错误或内部 panic 文本拼到响应里。下列固定码区分失败阶段：

| 错误码尾段（共同前缀 PROCESS_RECORD_） | 阶段 |
| --- | --- |
| INVALID_IDENTITY | host/job_id 不满足原名称规则 |
| RUNTIME_UNAVAILABLE / HOST_UNAVAILABLE | runtime 未安装或 host 未配置 |
| OWNER_UNAVAILABLE / REGISTRY_BUSY | 既有 owner 或本进程 registry gate 不可用 |
| ROOT_UNAVAILABLE / UNAVAILABLE | 配置根/目录或精确记录不可打开 |
| INODE_OR_SIZE_REFUSED | owner、mode、type、link 或长度门拒绝 |
| SCHEMA_REFUSED / BINDING_MISMATCH | 完整原 schema、digest 格式或原 host/id/mode/target 绑定不符 |
| CHANGED_DURING_OBSERVATION | 内容、FD/named stamp 或目录身份复核失败 |
| OBSERVATION_BUDGET_EXCEEDED / RESPONSE_UNAVAILABLE | cooperative 检查超时或有界输出门失败 |
| WORKER_UNAVAILABLE | blocking task 未能交付结果 |
| UNSUPPORTED_DESCRIPTOR_PLATFORM | 非 Unix 分支不提供退化 reader |

普通 MCP transport/owner/audit 层的原有错误仍由该层负责；此补丁未改变它们。错误码本身不是关于远端实际执行历史的判定。

## 有界成本的准确范围

最多一个选中内容对象、两次最多 `n+1` 字节的读取；n <= 4 MiB，因此两轮尝试合计 <= 8,388,610 字节。`raw` 在校验前 `try_reserve_exact(n+1)`，第二读复用同一 Vec；没有按 registry 行数增长的集合。输入 schema 的 String/Vec 分配仍随固定输入长度变化，因此不宣称单一 4 MiB RSS 上界。

根路径长度门约束 descriptor 逐分量工作量；配置 owner helper 原有检查会先于 snapshot 的根路径门发生。controller 本地文件系统查找本身的内核成本、排队、page cache、挂载延迟和 audit 工作并未由此得到严格物理成本证明。源级“无全量扫描”不同于实测百万行延迟。

2 秒计时覆盖 snapshot 的部分阶段，由读取后和收尾两个 cooperative 检查执行，不是整个 MCP 调用的硬时限。成功响应 <= 8 KiB，来自固定字段和两个 <=128 字节名称；外层普通 audit 不在该响应预算内。没有新增重试、sleep、远端观测或状态推进。
