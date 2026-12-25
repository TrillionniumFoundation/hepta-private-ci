# 原 Colab 诊断请求 UNKNOWN：当前源码的恢复边界

对象：`5e92790d-ceae-4cf4-b47e-47f96a344d76`。本审只读源码、已保存身份和文档；没有 provider 调用、Git 执行、新模型、Jupyter execute、取消或释放。
## 1. 可以确定的结论

现成的执行结果恢复入口是原账号、原 profile 下的 `run status --job-id <原 UUID>`。它通过官方 Contents API 读取原 job 目录中的 `status.json`，校验原身份及终态证明，再读取其绑定的 `artifacts.json`。它不会调用 `ColabRuntime.execute_code`，也不会新建 kernel。[S2 §Engine.status/_refresh; S8]
这不等于它完全无写操作：它会更新本地 ledger，可能刷新本地令牌缓存、缓存已验证产物；若存在已持久化的取消意图，刷新 starting/running 回执时还会补交原 job 的取消文件。现有 CLI 没有显式的“禁止补交取消、仅 GET”选项。[S2; S3]
根已保存的空 inventory、release 返回 `FIXED_RUNTIME_NOT_FOUND`、原 job 五条事件及没有执行回执，不能推出该脚本未执行、已执行完毕或已停止。此结论保留 UNKNOWN；本审没有重新查询这些现场值。
在已审代码和固定文档中，没有一个能在原执行回执已丢失时，用资源缺席替代该回执的执行终态接口。管理层的 `reconcile` 和“原 job 的回执 reconcile”是不同接口。不得用它们互换结论。[S2; S4; S7]
## 2. 身份闭合

- 当前固定启动器：`/home/qian-qi/.local/bin/hepta-colab-account`，SHA256 `0046bc9967c8ffa320f22e46bf5627fb139393827dbcfb2b19ffc87285d3175e`。
- 它绑定 dispatcher SHA256 `17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264`，按原 jobs ledger 的 runner hash 路由，拒绝任意 profile/state/account 覆盖。[S1]
- 经根明确授权，本审仅从现存 LEDGER.private.json 提取本 job 的两个身份字段：runner `80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171`；profile `e8a7e1d734339ca834757a1d88c7ccd36a3af28b4632d8cb0dbb8949f141a24f`。未展开凭据、session 或 endpoint 值。
- 该 runner 对应已实际全文读取的 `private-owned-encoder-v1`，adapter SHA256 `88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c`。本 job 不在当前 observation-only release 的显式 job allowlist；不能自行扩名单。
- 文档和对照源码来自此前已审固定 hepta-runtime commit `8851e60101ab33a1418e14145c66c67141036a0f`，不把该 commit 冒充本轮最新 HEAD，也不把其源码冒充已安装字节。[S7]
## 3. 各入口实际做什么

| 入口 | 原对象与行为 | 能否证明该 job 已停止 |
|---|---|---|
| `run inspect-key --key 原提交key` | 原 profile/runner 校验，SQLite mode=ro + query_only 读取该 key；无 provider 执行；输出仍含私有身份 | 仅展示已有回执；没有回执则不能 |
| `run status --job-id 原UUID --local` | 不连云；但 CLI 构造 Ledger，包含 mkdir/chmod、schema 初始化和 WAL PRAGMA，严格意义上不是只读文件打开 | 仅展示已有回执；不能把 exit0 当成功 |
| `run status --job-id 原UUID` | 原 Contents GET；核身份/终态/manifest；本地写入和已有取消补交如上 | 仅当原终态回执及其清单完整通过 |
| `manage reconcile --key 原provision-key` | 查询原分配与专属 Jupyter session；可能更新 manager journal | 只证明其资源/kernel 层事实 |
| `manage release` | 有远端解除分配副作用；active/unknown job 本来应阻塞 | 本次 NOT_FOUND 在实际解除分配之前，不构成停止证明 |
| `reconcile-unstarted-absent` | 固定历史 scope、从未派发证明和独立资源缺席合同 | 不能用于此已 claim 的未知脚本 |
| pre-science absence retirement | 固定私有上传失败 ABI、完整阶段链、两次资源观察；不改科学 ledger | 其自身明确不生成科学终态回执；且不支持本 job 的 runner |
所有“本地查询”返回应私有保存，公开投影只留明确允许的 job/hash/状态字段。不得将完整 `public_job` 名称误解为已脱敏；源码实际返回 endpoint/kernel/session 等字段。[S2]
## 4. 原回执的精确接收条件

`Engine._refresh` 读取 status 原字节后要求：
1. 解码对象与原 `job_id,payload_sha256,endpoint,kernel_id,session_id` 全相等；并满足原 profile 的资源字段。
2. state 属于合法集合。终态为 `succeeded/failed/cancelled/timed_out`，须 `cloud_execution_stopped is True` 且 `cloud_process_group_alive is False`；succeeded 另需真正 int 0 exit。
3. 终态必须取得 artifacts 原字节，长度及 SHA256 与回执一致，最长 65536 B；清单同样核原身份，包含 stdout/stderr，每个 entry 经原规则验证。succeeded 须含声明产物且无 manifest errors。
4. 如原 job 使用私有输入，还要通过其既有 attestation/资源/owner 收尾门；不得为诊断而省略。
5. 通过后才调用 `Ledger.reconcile`。已保留的终态不被旧 running 覆盖；不同终态回执拒绝。
返回 `cloud_observation=fresh` 表示此次取得并验证了 status，但 fresh/running 仍不是完成；`retained` 表示展示既有证据；`unavailable` 表示没有已验证回执。失败可在 CLI exit0 的 JSON 中表现为 unknown 与 `refresh_error`；外层 H exit0 也不能替代这些门。[S2]
原 runtime 不在官方 assignments 时，Provider 初始化可报 `fixed_cloud_runtime_no_longer_exists`；这是观察失败。若旧 token 尚未刷新，也可能在原 Contents GET 得到 404。两条分支均不构成脚本执行终态。[S2]
## 5. 具体源码缺陷：首错会被覆盖

当前安装的 `Ledger.problem` 使用 `error_code=?`，每次新观察失败覆盖之前的字段。已读 hepta-runtime 固定源码及 README 则使用/约定 `COALESCE(error_code,?)` 保留本观察周期的首错，只有验证回执后清除。
因此，本 job 首个 HTTPError 不能从后来覆盖后的 scalar error_code 反推；应继续保留完整五事件的原次序。本审没有重写任何行，也不从异常类型猜 HTTP 状态或服务端执行事实。
`first_error_retention.patch` 是对已安装 88cd82b7… adapter 的独立 SOURCE ONLY 窄修订：只将赋值改成 COALESCE。它可防止未来覆盖；不能追溯恢复已经覆盖的字段、产生旧执行回执或闭合 UNKNOWN。没有安装、测试或运行该补丁。
## 6. 给根的执行建议

当前材料已经足以确定“没有执行终态证据”；不推荐为了取得同一个 UNKNOWN 而再发 `run run`、submit、cancel、release 或 manage reconcile。
若根后来掌握原 runtime/原目录仍可观察的可靠依据，可考虑一次原 `status` 观察；必须复用原账号/provision-key/job，不生成新 key，不改 profile。具体参数见 REQUEST_NOT_RUN.json。该文件是建议模板，明确未执行、缺原 argv 两字段，不是可直接派发的既成 request。
如果要求严格的 provider 只读，还须先排除/禁止已有 cancel 补交；现有 status 自身不提供这项独立保证。不要因为其不 execute_code 就宣称它不会远端写文件。
可接受的终点只有“原完整回执恢复并核验通过”或“保留 UNKNOWN，标明缺失何种证据”。没有可靠原件时，不能以时间经过、30s脚本限制、本地 worker 已结束、空 inventory 或文件404补造终态。
## 7. 已完成与范围

本审完成源码读取、调用链和返回门核对；原任务源码 observe.py 亦完整读取，其 own 20s 合作 deadline/调用方30s声明不会证明它已实际启动。0 模型、0 LP、0 新云任务、0 provider API、0 旧任务重放、0 Git执行。
上游 Google SDK固定源只用于核对 Contents download 为 GET、assignment/unassign 的语义；未读取本机凭据/session 文件，也未把所读 Git 源当作已验证的安装依赖闭包。
新文件为纯审阅/patch/请求建议。所有旧 frozen 源、失败原件和 ledger 不变。
