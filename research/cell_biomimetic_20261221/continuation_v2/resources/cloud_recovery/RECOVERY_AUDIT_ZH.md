# Colab 原任务只读定位：endpoint 消失，执行结果仍未决

截至 **2026-12-21 15:05:43 UTC**，官方账号分配列表中已不存在本轮新建的 endpoint；原任务仍是 `unknown`，不能宣称计算完成，也不能由当前不存在倒推其从未执行。此次定位没有分配资源、重新提交或派发任务，没有修改原 ledger、profile、凭据或部署代码。

## 固定身份与观测

| 项目 | 原始身份 / 事实 |
|---|---|
| 账号别名 | `qiqian` |
| provision key | `hepta-cell-8250-cont2-cpu-20261221` |
| job ID | `8f779c7a-b378-450c-8d18-8b4f639b2b94` |
| endpoint | `m-s-ass1b3-3jyxouvqn9qns` |
| kernel | `663fc306-807b-4ca8-b28a-41d6fa445be5` |
| profile SHA256 | `4ab932c6c2082190b7d8eb48a3a3574ce7df4235eb22b3cead17110cc8df0e49` |
| 固定 runner SHA256 | `33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778` |
| 原提交次数 | `1` |
| 原 ledger 状态 | `unknown` |
| 云端 receipt / manifest | 均为空 |
| 原 worker | `/proc/2703383` 已不存在 |
| 原 IOPub 日志 | 未产生对应 `8f779c7a-….iopub.jsonl` |
| 原阶段日志 | 未产生对应 `.stage-receipts-v1.jsonl`；该版本仅为新 private-input 提交启用阶段日志 |

原 provisioning 记录于 14:35:50 UTC 创建，14:37:31 UTC 更新为 `bound`。本次读取时仍保留此状态和原 profile；该记录没有 release 字段或更新，不能据此断言其他路径未曾释放资源。参见 [PROVISIONING_OBSERVATION.json](PROVISIONING_OBSERVATION.json)。

原 jobs 表和 events 表只通过 SQLite `mode=ro`、`query_only=ON` 读取。事件序列为 queued → dispatch_claimed → HTTPError → FileNotFoundError → FileNotFoundError，未发现 terminal 回执。参见 [ORIGINAL_LEDGER_OBSERVATION.json](ORIGINAL_LEDGER_OBSERVATION.json)。

## FileNotFoundError 的实际含义

固定部署版本为 `private-inputs-phase-chunks-v1`。`hepta_colab.py` 的 `BoundedContents._request` 将云端 Contents API 的 **HTTP 404** 映射为 `FileNotFoundError("remote_file_missing")`。`Engine._refresh` 首先读取原 job 目录的 `status.json`，失败后保留 `unknown`。这条错误不是本机 profile、凭据文件或解释器缺失的证据。

部署源码核验使用原 `release_dispatcher.make_plan`，返回 `original_runner`，保留原清单、模块和解释器的完整性检查。观测脚本未覆写任何固定模块。

随后只读 GET 三个绑定路径：

- 原 kernel 的 `/api/kernels/<kernel_id>`；
- 原 `/content/hepta_jobs/<job_id>/status.json`；
- 原 `/content/hepta_jobs/<job_id>` 目录。

三者均为 HTTP 404，返回体均为 19 字节，SHA256 均为 `b16e15764b8bc06c5c3f9f19bc8b99fa48e7894aa5a6ccdad65da49bbf564793`。请求前核对 profile 指纹和 SQLite 原记录、session 的 endpoint/kernel/session 均一致，现有 proxy token 尚在有效期。没有输出 token、带认证参数的 URL 或响应中的账号内容。参见 [BOUND_HTTP_OBSERVATIONS.json](BOUND_HTTP_OBSERVATIONS.json)。

为区分单文件缺失与 runtime 分配消失，另以官方 `Client.list_assignments()` 执行一次账号内只读查询。缓存 OAuth 凭据已有效；仅读取，不刷新或保存。原账号身份经现有 tokeninfo 检查一致；HTTP 会话没有自动刷新能力。结果在 15:05:43.927961 UTC 对原 endpoint 匹配数为 **0**，没有输出其他分配。参见 [ASSIGNMENT_OBSERVATION.json](ASSIGNMENT_OBSERVATION.json)。

## 能确认和不能确认的结果

能确认：当前原 runtime 已不在该账号的官方分配列表，原 kernel、原 job 目录和回执不可读取；本机固定适配器、profile 和 session 可用且绑定一致。

尚不能确认：runtime 消失的具体原因和时间、原执行请求是否曾到达内核、子进程是否曾创建、研究代码是否曾完成。最早的 HTTPError 只保存了类型，缺少其阶段及 HTTP 状态，无法从现有原证据确定它发生于 kernel 连接还是后续传输。因此不把本次观测登记为任务失败、未执行、成功或已停止。

原任务保持 `unknown / submit_attempts=1`；本次没有重新执行 `run`、修改 ledger 或换 key 重做。主研究可依据这份真实资源故障记录使用已可用 ROG，并在结果中明确实际执行资源。该迁移不关闭原云端任务的执行结果缺口。

## 后续可审阅的窄改方向

未来 adapter 版本可在不记录凭据的条件下，为普通提交也保存有限阶段观测：provider 打开、固定 kernel 接入、发送 execute 请求前后、原回执读取。记录异常类型、HTTP 状态和固定路径类别，不记录原 URL、Authorization、消息正文或 token。现有 private-input 阶段机制表明实现可复用，但本轮未修改部署代码，也未把新的观测补写到旧任务。

另可在原子 claim 前做绑定 endpoint/kernel 的只读可达性检查，提前发现已消失的资源；这仍不能排除检查之后资源消失，不能作为重派发未知旧任务的依据。新的 adapter 必须以完整发布清单发布、保留原 runner 路由，不能绕过现有摘要验证。

## 证据范围

本目录只保存本任务的脱敏观测，不保存账号配置、token、OAuth 内容或其他任务的数据。原远端观测进程 ID 逐项写在 JSON 中；本目录没有研究数值输出，不能用作推导检查或训练实验通过的证据。
