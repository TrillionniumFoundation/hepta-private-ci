# 七笔历史云请求：原身份只读对账

## 结论

本次完成 **7 / 7 笔原本地控制器记录与历史 `request_id` / `provider_request_id` 映射核对，0 / 7 笔远端终态确认、0 / 7 笔资源释放确认、0 / 7 笔实际费用证据确认**。本地映射一致不等于提供方身份验证；六笔 Kaggle 的 `identity_verified` 明确为 `false`。这也不是七笔失败、未投递、零费用或已释放的证明。`X01` 的历史对账部分仍然未闭合。

按原控制器请求 ID 调用 `hepta-compute inspect`，时间为 **2026-12-13 21:44:28–21:45:24 America/New_York**（UTC：2026-12-14 02:44:28–02:45:24）。随后只读查询原控制器账本，并沿原账户绑定对六个 Kaggle 适配器请求 ID 调用 `batch status`；最后一次适配器状态读取结束于 **2026-12-13 21:56:34 America/New_York**。本地 effect 阶段补证结束于 **22:05:49 America/New_York**，七条原记录的 SHA-256 与前次读取完全一致。这些日期表示本次读取时间，不能替换旧任务原始创建或旧提供方回执的时间。

- 六笔 Kaggle 的提供方适配器均最终返回 `submission_state=UNKNOWN`、`remote_submission_state=MAY_HAVE_BEEN_SENT`、`remote_state=UNKNOWN`、`identity_verified=false`、`remote_effect_unknown=true`。适配器调用成功只能证明读到了原请求账本；这些字段明确不构成远端身份验证或完成证明。
- 一笔 Colab 的本次 `observation_error=AUTH_KEYRING_LOCKED`。`last_error=ALLOCATION_NOT_CONFIRMED` 是保留的历史错误，不能冒充本次提供方响应。旧分配回执仍是 `allocation_unknown`，有一次 `runtime_submit_attempts`；没有本次成功的提供方观察。
- 七笔控制器记录没有实际账单金额、释放确认或完整终态回执。按费用相关字段名遍历原记录，唯一命中是 `/evaluation/quota_is_allocation_guarantee=false`，这是语义说明，不是费用、额度消费或零费用凭证。

来源分别为 [inspect_receipts.jsonl](inspect_receipts.jsonl)、[controller_receipts.jsonl](controller_receipts.jsonl)、[provider_receipts.jsonl](provider_receipts.jsonl)、[provider_sequential_receipts.jsonl](provider_sequential_receipts.jsonl) 和 [effect_stages.jsonl](effect_stages.jsonl)。[conclusions.json](conclusions.json) 与 [reconciliation.csv](reconciliation.csv) 提供逐笔机器可读结论。

**投影更正：** 初版两个回执文件的 `effects` 字段白名单遗漏了外层阶段名 `submit`，所以其中的 `{}` 不能被当成原记录的空 `effects`。随后按完整阶段名只读补证：六笔 Kaggle 实际均为 `effects.submit.status=unknown`、`error_code=HTTP_ERROR`；Colab 为 `effects.allocate.status=unknown`。补证的七个原记录哈希与初版完全相同，证明这是字段裁剪问题。原回执保留，更正在 [projection_correction.json](projection_correction.json)；本目录的最终结论使用完整阶段投影。

## 固定的七笔范围

| 原控制器请求 ID | 提供方 | 原 `provider_request_id`（适配器标识） | 本次已确认的情况 |
|---|---|---|---|
| `cells9-aws-kaggle-92276e` | Kaggle | `hc-1b8b9901c4c4949153a4a34c4936c80579687c0c` | 远端状态未知，可能已发出，身份未验证 |
| `cells-r3-protect-43ddd4` | Kaggle | `hc-2978d199e15e9173e807e339a8026e8f1f5c1e3c` | 顺序补查成功，仍为未知、可能已发出、身份未验证 |
| `cells-r3-exactclock-43ddd4` | Colab | `hc-8148f6447946c314351678f74bbdb051866cb48d` | 本次观察被钥匙串锁定阻断；历史分配未知 |
| `cells-r3-kaggleclock-43ddd4` | Kaggle | `hc-57a7106b69b9b58b8b79889e2a8f0dec251f2802` | 顺序补查成功，仍为未知、可能已发出、身份未验证 |
| `cells7-kaggle-f4ef9-92276e` | Kaggle | `hc-d6bc96569711f19d99a1cc92c21c062f39a8c1d2` | 远端状态未知，可能已发出，身份未验证 |
| `cells10-interval-kaggle-92276e` | Kaggle | `hc-6b8a3efabfaa0bdb62714a8becde74ef5fa81a59` | 远端状态未知，可能已发出，身份未验证 |
| `cell11-credit-kaggle-b7480e` | Kaggle | `hc-db90fdcf41db9a83356f4eaaa3efe6bcd4c2ac86` | R11 的 `right`；远端状态未知，可能已发出，身份未验证 |

前六笔逐字取自 R11 `cloud/previous.jsonl`；第七笔同时由 R11 `dispatch.py`、`cloud/README.zh-CN.md` 及 `right.log` 的实际回执绑定。原输入文件大小与 SHA-256 在 [source_identities.json](source_identities.json)，历史状态副本在 [previous_states.json](previous_states.json)。没有凭空补造 ID，也没有纳入 R12 新观察任务。`provider_request_id` 是控制器保存的适配器请求标识，不能把这个字符串本身当作远端 notebook、version 或 kernel 身份已经验证的证据。

## 观察路径和证据界限

先使用 HeptaRuntime 的 `host_list`、`effective_config`、`host_health` 发现并确认 `rog`；实际 CLI 为 `/home/qian-qi/.local/bin/hepta-compute`，版本为 `0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+adoption-v1`。CLI 文件 SHA-256 为 `66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef`。正常 `inspect` 入口使用固定 v12 bootstrap；v10 仅供 wrapper 的另一诊断分支，不参与本次查询。[discovery.json](discovery.json) 保存能力、健康、版本和源指纹。

调用分为五步：

1. 七个原控制器 ID 各调用一次 `inspect`。七个调用均有 JSON 响应，CLI 退出码均为 0；返回状态全部为 `RECONCILIATION_REQUIRED`。`ok=true` 表示查询命令返回，不表示云任务完成。
2. 依据当前运行代码中 `Store` 的实际位置，以 SQLite `mode=ro`、`PRAGMA query_only=ON` 和只读事务选择这七条 `jobs.data`。未读取或导出账户配置、环境变量或凭据；未查询其他任务的数据。七条 `request_id`、`provider`、`provider_request_id`、`state`、`updated_at` 与第一步完全一致。
3. 六笔 Kaggle 沿各自原记录中的账户绑定调用 `hepta-kaggle-account … batch status --request-id <原提供方 ID>`。没有更换账户或建立新提供方请求。四笔正常返回，两笔返回 `AUTH_REFRESH_BUSY`。
4. 仅对这两个已知读取失败的请求顺序重查 `batch status`，均正常返回上述未知状态。第一次刷新占用回执与第二次结果同时保留；不将第一次失败从历史中删除。
5. 只读补取七条原记录的完整 effect 阶段名及选定状态字段，核对原记录 SHA-256 全部未变。该步骤没有提供方调用，修正初版阶段名白名单遗漏，未修改历史原回执。

`inspect` 会更新控制器本地观察时间和事件，所以这里的“只读”是指没有主动请求新的云执行、收集、释放、取消、删除或重新提交；不是声称整个控制器文件系统零写入。审阅实际运行代码确认，`inspect` 可内部调用原绑定的 `resume` 对账；已读取的 `resume` 方法重建持久提交回执或观察原 notebook，不调用新提交，即使未找到 notebook 也不授权重投。我们没有直接请求 `resume`，也没有依据未知状态接续执行下一步。这次控制器记录保留 `HTTP_ERROR`，底层原请求账本仍明确标为 `MAY_HAVE_BEEN_SENT`，不能据此断言远端没有发生过效果。所读方法片段及范围限制见 [runtime_read_semantics.json](runtime_read_semantics.json)。

个别 HeptaRuntime SSH 读取发生连接中断；均沿原观察进程 ID 恢复读取，没有为恢复读取另建云请求。一次额外的代码加载器元数据读取在 MCP 层超时，未换身份重试；它不包含提供方命令。前四步观察进程的稳定 ID、请求摘要和输出分页见 [runtime_receipts.json](runtime_receipts.json)，第五步见 [effect_read_runtime_receipt.json](effect_read_runtime_receipt.json)。这些是控制器观察进程身份，不是远端计算完成凭证。

## 为什么不能关闭七笔旧账

### Kaggle：缺少已验证的远端对象与终态

六笔控制器的本次 `observation_error` 均为 `HTTP_ERROR`，`receipts={}`。适配器能找到对应的原请求记录，但全部仍为 `identity_verified=false`、`remote_effect_unknown=true`。通用 `HTTP_ERROR` 没有在现有回执中提供可确认的 HTTP 状态码，不能自行解释成 404、认证撤销或资源已不存在。

完整原 effect 阶段显示六笔均存在 `submit`，其状态为 `unknown`。例如 R11 `right` 的原事件包含 `effect_intent_persisted` 和 `effect_response_unconfirmed`，而底层账本明确说可能已发送。需要在原账户、原适配器请求 ID 及可验证的远端对象身份之间补齐关联，随后取得终态和资源/费用证据；重新提交一个成功任务不会证明旧请求的去向。事件投影只保留末尾十条，未声称逐条审阅所有历史事件。

### Colab：本次认证受阻，旧分配观察不是当前释放证明

历史 `allocate` 和 `provision_observation` 都保留 `phase=allocation_unknown`、`runtime_submit_attempts=1`、`kernel_submit_attempts=0`、`owned_runtime=false`、`owned_kernel=false`。最近保留的旧 `provision_observation.updated_at` 为 `2026-12-13T08:27:35.264780+00:00`；本次控制器时间更新了，但新提供方观察被 `AUTH_KEYRING_LOCKED` 阻断。

因此不能把旧 `owned_runtime=false` 当成当前资源已经释放的凭证，也不能把 `kernel_submit_attempts=0` 扩张成从未分配运行时。恢复既有合法认证后仍须按原绑定观察；本次没有解锁、修改密钥、采用新身份或主动释放任何资源。

### 费用：没有账单或实际消费数量

原控制器记录与本次保存的适配器状态投影都未提供可用于金额结算的证据。`null` / `unknown` 与金额 `0` 有本质区别。后续必须保存可关联原请求和提供方对象的计费或额度消费记录；如果提供方不提供按请求计费明细，应明确记录其可证明的账户级消费范围和无法分摊部分，不能生成不存在的单笔费用回执。本次未进行提供方账户完整账单审计。

## 文件与复核

所有响应只保存明确白名单字段、字段结构、字节数和原响应/原记录 SHA-256；原始提供方 stdout、stderr、账户值、执行配置和凭据未导出。哈希绑定原始字节身份，但没有原字节时不能把哈希本身当成可独立重算的完整原响应。

五个 Python 文件是本次查询/投影流程，固定为这七个历史 ID：

- [inspect_original.py](inspect_original.py)：七笔原 ID 查询；**只在已有授权的原控制器环境使用**。
- [read_controller_records.py](read_controller_records.py)：只读七条原控制器记录，不调用提供方。
- [inspect_provider_original.py](inspect_provider_original.py)：沿六个原绑定查询 Kaggle 状态。
- [retry_busy_provider_status.py](retry_busy_provider_status.py)：仅顺序读取首次返回刷新占用的两笔原请求。
- [read_effect_stages.py](read_effect_stages.py)：保留全部原 effect 阶段名，并将原记录哈希与前次投影对应。

这些脚本没有任务调度、持续轮询或自动重投循环。对账脚本中的未知状态始终输出为未知。各资产文件的摘要在 [digests.json](digests.json)，本次离线结构、身份一致性和凭据格式检查在 [verification.json](verification.json)。本目录不修改 `blockers.csv`；根报告可以据此扩充 `X01` 的证据，但不能将其改成已闭合。

发布时仅将五份查询脚本多余的末尾空行移除，并将生成的 CSV 换行由 CRLF 统一为 LF，以通过仓库 diff 检查。Python AST 与 CSV 行内容保持完全相同，没有重跑查询或改写回执。原脚本、CSV、原摘要表及发布前说明保存在 [formatting-originals.zip](formatting-originals.zip)；前后摘要与精确操作在 [formatting_adjustments.json](formatting_adjustments.json)。当前 digests 绑定最终发布字节。
