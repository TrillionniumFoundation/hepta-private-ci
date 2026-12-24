# 正常云认证恢复与 Kaggle 观察合同（只读源码审阅）

## 1. 已发生的 Colab 拒绝

Root 收齐的正常 bind H 是 1a2a8e862c4-d253-1e384，request digest f669b46e30dfe2ee1b27176eefcc5eaa46d899df72b04dee72f5b57a80b0f16e；exit 3，完整、持久、终态确认，stdout 71 B / stderr 0 B 且双 EOF。公开唯一错误为 AUTH_KEYRING_LOCKED。本报告不再次调用该 H 或任何 provider。

这属于本轮新功能任务的认证前置失败。本轮尚未创建 kernel、submit、run 或执行模型；不能写成原 5e92790d-ceae-4cf4-b47e-47f96a344d76 的重放、停止或恢复。该旧 UNKNOWN 保持不动。原 owned_runtime=false 也不改写为 true；Root 已另行审阅的正常共享 runtime 合同与原独占门是不同记录。

## 2. 拒绝位置与正常恢复边界

固定 authorize_colab.py 的 preflight_keyring 只在 Linux 的 SecretService backend 上建立 D-Bus 连接、选择原 collection 并调用 is_locked，限时 5 秒；没有 unlock、get_secret、provider 或 cookie 调用。锁定即抛 AUTH_KEYRING_LOCKED。authorize 在 get_credentials 之前调用它。

当前 control manage_colab.py 的 Backend 构造先以 non_interactive=true / open_browser=false 调 authorize，成功后才构造 SDK Client / AuthorizedSession。main 在进入 Manager.bind 前构造 Backend。因此这次指定错误发生在该 bind 的 kernel POST 之前；它不是提交后丢失回执的 UNKNOWN。

正常前提是原 ROG 用户会话解锁原 SecretService collection。现有 wrapper 没有公开 unlock 命令；不应读取密码、token、secretstore，切换 keyring backend，复制凭据，换账户，或把锁定改判成可用。锁定本身不证明 OAuth 已撤销、缺失或过期。若需要用户操作，应明确请求其在原账户正常系统密钥环界面解锁；不要求在聊天中提供密码或 token。

| 正常入口 | 真实副作用 / 可证明范围 |
| --- | --- |
| hepta-colab-account qiqian authorize --non-interactive | 仍先检查锁定；成功后可能取用、刷新凭据，调用 tokeninfo，写原 auth-status。不是纯状态查询，也不是解锁命令。 |
| hepta-colab-account qiqian authorize | 允许原正常浏览器 / loopback OAuth 流程，可能需要用户交互。没有自动执行授权。 |
| qiqian manage account / inventory / readiness | 都先认证；后两者还观察 provider。不能绕过同一锁定门。 |
| 内部 preflight_keyring | 可作元数据预检，但目前不是独立公开 CLI。本交付不另造 runner。 |
| 已保存 auth-status | 只是历史记录，不能证明当前 collection 已解锁。 |

account_launcher 明确原 XDG_RUNTIME_DIR 与 D-Bus 地址，keyring service 来自固定账户配置。本次只读源码，没有读取账户配置正文、凭据文件或 session envelope。

## 3. Kaggle 当前安装接口与 Git 文档的区别

当前正常入口是 /home/qian-qi/.local/bin/hepta-kaggle-account；qiqian batch 固定走 ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py，再走 batch-private-inputs-196d-20261203-v3/hepta_kaggle.py。这里只使用 qiqian，不触发其他账户或专用旧诊断 / reconcile 入口。

当前 launcher 仅有 batch / session / interactive，没有 authorize mode。它禁止调用方覆盖 credentials-file、expected-username、state-dir，移除环境中的 Kaggle 凭据回退，并固定 OAuth-only 的账户凭据路径。现有正常路由的这些行为保持不变。

| 固定观察命令（前缀均为 hepta-kaggle-account qiqian batch） | 正常行为 | 不能据此宣称 |
| --- | --- | --- |
| --http-timeout 45 capabilities | 本地包 / action / expected-account 信息；authorization.state=not_checked；没有 credentials loader / provider 调用。 | 已授权、quota 足够、已有 GPU 或 owner。 |
| --http-timeout 45 account | 正常 OAuth loader，可能刷新；官方 IntrospectToken；账户 guard。 | 可分配 GPU、runtime 空闲或新 notebook 已创建。 |
| --http-timeout 45 readiness | 当前 create-only submission_readiness：认证 + targetless 协议；不枚举 notebook、不检查 quota、不分配。ready=false 的正常退出值为 4。 | quota_checked、inventory_verified、allocation_guaranteed 为 true。 |
| --http-timeout 45 quota | account 后调用 GetAcceleratorQuotaStatistics；保留 provider 的 used / reserved / total / minimum / refresh 含义。 | total-used 就是可立即使用容量，或硬件已取得。 |

固定 hepta-runtime commit 4e0225bf4d426743ee800189d326e4d68fed0a59 的 tools/cloud-compute/kaggle/README.md 仍描述旧 full-inventory readiness。它不能覆盖当前已安装 create-only 实现。当前 readiness 明示 inventory_verified=false、quota_checked=false、cloud_mutation_performed=false、allocation_guaranteed=false、submission_must_recheck=true。这里的 cloud_mutation 仅指 notebook 业务动作；不抹去正常 OAuth refresh 的副作用。

## 4. 认证、输出和授权边界

account / readiness / quota 可在原账户目录创建或打开 .hepta-credentials.lock，进行非阻塞 flock，读取原 OAuth 文件；临近过期时单次刷新并 atomic_json 写回原文件。Root 最新授权明确允许正常接口内的这些行为。本审没有执行它们，也没有读取 lock 或任何凭据正文。观察命令不创建 notebook、kernel、科学 job 或新 owner。

当前 launcher 的 OAuth-only loader 没有通用环境 token / legacy API key 回退。若 AUTH_REQUIRED、AUTH_REFRESH_BUSY、AUTH_ACCOUNT_MISMATCH 等正常拒绝发生，保存实际拒绝，不改账户、参数或 allowlist。Git README 的普通 kaggle auth login 默认文件不能未经核实视为当前固定 per-account 文件的正常恢复方式。

CLI 对最终 JSON 调用原 scrub：已记住的 access / refresh secret、常见凭据键、KGAT / JWT 和带凭据 URL 会脱敏。account 与 readiness 的业务结果由显式字段构造，不返回 token 正文。

**quota 的 raw_quota 是经 scrub 的 provider 完整 JSON，不是严格字段白名单。** 源码没有证明任意未来 provider 扩展字段都属于安全业务字段；不能把“调用 scrub”写成形式化的无秘密保证。Root 应把完整原始 H 回包留在私有记录中，不直接 text / 公开 stdout；按 OUTPUT_PROJECTION.json 仅发布账户身份和经类型核验的 quota 业务字段。未知字段或非预期类型保留在私有原件，不推断为零、无限或可用。现有源没有预期输出 access / refresh token；本次也没有看到任何真实 quota 回包。

KAGGLE_REQUESTS.json 是四个正常 CLI 的具体、有界候选请求，不自动派发、不重试、不接 submit。capabilities 使用 H 30 秒 / 256 MiB；另外三项各 H 180 秒 / 512 MiB，CPU100 / nice19，HTTP timeout45。单次 transport 响应正文门为 16 MiB+1 检测；原 CLI 没有单独的 stdout 字节门，不能另称有该保证。H 完整终态、双 EOF 与业务结果都必须各自核验。

## 5. 下一固定边界

Root 可先实际 capabilities，再按固定 qiqian 正常 account / readiness / quota 观察；OAuth 刷新与原文件写回已按正常接口授权。任何一步失败保持其真实 H 身份，不据 H0 或 ready=true 推理尚未取得的 quota、ownership、GPU 或科学性能结论。

Colab 仍需原 collection 正常解锁；本报告不发新的 bind 请求。Kaggle 账户观察即使成功，也不自动使当前 Colab 科学 payload 在 Kaggle 的 Python / CUDA / 输入及输出目录合同下可执行。后续适配必须保留已发表科学来源、资源和目录门，由 Root 单独审核实际任务。

SOURCE_BINDINGS.json 绑定本次完整读过的已安装源码及固定 Git README。源码审阅不等于认证成功；本交付的 provider、OAuth、解锁、H、安装、模型、AST 和 Git 执行数均为 0。
