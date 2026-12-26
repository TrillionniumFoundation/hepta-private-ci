# Hepta compute 认证与 keyring 持久化恢复审计

## 结论

已定位符合现有合同的账号专属恢复入口，尚未发现足以支持修改代码或放宽检查的缺陷。当前资源仍应按根代理提供的最新正式 evaluate 结果判为未就绪；本审计没有重新执行 evaluate，也没有启动 OAuth、分配资源、提交模型或重启服务。

应使用 ROG 当前已登录桌面中的账号专属入口：

```text
/home/qian-qi/.local/bin/hepta-colab-account <已配置的账号别名> authorize
```

这是必要动作的说明，尚未执行。入口会按原私有配置绑定该账号的 keyring service、预期 Google 身份、浏览器 profile 和安全状态文件，使用现有 loopback/PKCE 授权流程。这里不需要把授权码或凭据交给聊天。

对 AUTH_KEYRING_UNAVAILABLE，应先让该用户正常桌面会话的 SecretService/登录 keyring 可被正式 helper 访问；若系统提示锁定，由用户在正常桌面界面解锁。该错误码本身不是“已证明锁定”。对 AUTH_KEYRING_PERSISTENCE_UNVERIFIED，必须由原 helper 再次实际读回并确认可刷新凭据持久保存；已有浏览器登录或先前 inventory 成功均不能替代这次验证。若正常入口仍返回相同安全错误码，应保留状态，由部署维护者检查同一会话的 keyring 服务；本次没有足够证据指定某一底层故障或给出源码补丁。

## 1. 原始观察与本次检查范围

根代理提供的正式观察为 job `1a2b0137693-d253-2b2db`，exit 0，时间 `2026-12-26T02:00:11.968712Z`：

- Kaggle 三账号 authenticated=false，HTTP_ERROR。
- Colab 三账号 authenticated=true、T4 eligible、active_runtime_count=0。
- Colab 两项 AUTH_KEYRING_PERSISTENCE_UNVERIFIED，一项 AUTH_KEYRING_UNAVAILABLE，ready 全为 false。

这些账号状态来自根代理已保存的原观察，本审计没有把它冒称为自己新取的在线结果。Kaggle 的 HTTP_ERROR 不足以判断是凭据、网络还是 provider 返回；本次没有读取其凭据，也没有建议更改 provider 或替代认证。

本次仅执行了正式 CLI 的 `--help`、已知代码文件的 rg/源码分段读取，以及发布路由的有限源码元数据读取。所有六个只读/helper 进程均已核实际 exit 0、完整持久日志、无截断；它们不是六次认证、资源查询或科学计算。未读取 accounts.json、token、refresh token、session credential 或浏览器 cookie。release-map 只输出当前代码目录、解释器和指定源码摘要，没有输出其中的账号或历史任务范围。

## 2. 为什么 authenticated=true 与 readiness 失败能同时出现

部署的 hepta_compute_base.py（SHA256 `930cb45c210cf6c2e88babb6805861bb0cd70a56600d1f611192004c7a6697a0`）按顺序执行：

1. 调用同一账号的 `manage inventory`。
2. 从 inventory 的 account.status == authorized 设置 authenticated，并记录资源资格与已有 runtime 数。
3. 另调用 `manage readiness`。
4. 若后一次调用抛 RouterError，把错误码加入 blockers；原 authenticated 字段不被清零，ready 仍为 false。

更精确地说，当前 manage_colab.py 的 Backend 构造函数在每个命令进程内都会调用同一非交互 authorize helper。这个 helper 已含 keyring 持久化检查。因此先前 inventory 成功表示其检查时刻确实通过了该门；随后 readiness 是另一次独立进程中的重新检查。不能把观察改写成“只有访问 token，从未通过持久化”，也不能从前一次成功推出后一次必然成功。

readiness 成功分支本身只是返回已认证适配器可用的元数据；前面的 Backend 授权失败会先被捕获并返回原 AUTH_* 代码。这里没有发现用 authenticated=true 越过后续 blocker 的逻辑。

## 3. 真实发布路由与恢复入口

### 3.1 compute 与账号入口

正式 hepta-compute launcher 的实际原字为 464 B，SHA256：

`280f6af8c9471d2cead40d18118d5cd56fc112d5aeb7708515cff6e36d670926`

它仍进入 SDK 私有解释器和 v22-colab-release-recovery-7372/bootstrap_fixed.py。该 bootstrap 校验固定 release 的模块清单后才加载 router；本次没有改动清单或绕开 bootstrap。

hepta-compute --help 没有用于 Google 登录的 authorize 子命令。其中 authorize-adoption 是已签名任务采纳的核验命令，不能用于 keyring 恢复。

实际 hepta-colab-account launcher 的 SHA256 为：

`0046bc9967c8ffa320f22e46bf5627fb139393827dbcfb2b19ffc87285d3175e`

它先核系统解释器与 dispatcher 摘要，再进入 artifact-observation-dispatch-v336r1/release_dispatcher.py，后者实际 SHA256 为：

`17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264`

### 3.2 当前绑定

本次有限元数据读回的 release-map 原件为 34,368 B，SHA256：

`a827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd`

它是 schema 3，保留 schema 2 路由；当前 scientific registry 为 private-owned-encoder-v1：

| 操作 | 当前源码目录 |
| --- | --- |
| authorize | /home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1 |
| manage | /home/qian-qi/.hepta-colab-releases/private-owned-encoder-control-v1 |

两个 closure 绑定相同解释器、runner、account_launcher、authorize_colab 和其他兼容模块。只有管理控制源码是独立版本；dispatcher 不允许它静默换一套认证模块。这里核的是当前元数据和相关实际源码，没有重新执行 dispatcher 的全部历史 job 验证。

部署 account_launcher.py 的完整实际源码 SHA256 为 `6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b`。它从账号配置选择独立 keyring service，并把 legacy token 路径改为该账号的禁用位置；authorize 分支绑定原账号和浏览器 profile，不接受尾随参数改身份。

另外发现稳定位置仍有一个历史 hepta-colab-authorize launcher。它硬绑定单一账号及较早 release，SHA256 为 `7ea2b71bf43cf4e14872212a1a8661c2c58fe81bb62885d11a82adfd67d34c73`。本次只记录这一定位事实，不发布其私有账号内容；它不适合作为现有三账号通用恢复指令。没有证据表明此前失败是由使用这个旧入口造成。

## 4. 两种 keyring 错误的精确语义

当前实际 authorize_colab.py 为 17,919 B，SHA256：

`2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9`

已逐字确认它等于固定 Git 提交 `4e0225bf4d426743ee800189d326e4d68fed0a59` 中的 [authorize_colab.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/tools/cloud-compute/colab/authorize_colab.py)。

| 错误 | 源码中的实际条件 | 不能据此断言 |
| --- | --- | --- |
| AUTH_KEYRING_UNAVAILABLE | 在 Linux SecretService 后端、会话 bus、默认/指定 collection 元数据探查中出现其他异常 | 不能等同 LOCKED，也不能只据此认定 refresh token 不存在 |
| AUTH_KEYRING_LOCKED | 正常取得 collection 后明确 is_locked 为真 | 本次根观察并不是这个码 |
| AUTH_KEYRING_PERSISTENCE_UNVERIFIED | 凭据有效且有 refresh token 后，原 keyring 再读回/解析失败，或保存的 refresh token 不是字符串/与当前凭据不一致 | 不能选定缺失、超时、内容变化等某一个底层根因；不能把浏览器回调当作成功 |

preflight 只检查后端和 collection 元数据，不解锁或读取 secret。真正的凭据读取由原 helper 在其认证流程内部完成。本次审计没有执行这个流程，也没有自行调用 keyring API。

上游固定官方 SDK [auth.py](https://github.com/googlecolab/google-colab-cli/blob/d2d97794941723ab806c0f3642416691a951ec7d/src/colab_cli/auth.py) 在保存 keyring 失败时记录警告，但仍可能返回内存凭据。Hepta 的读回相等检查因此具有独立意义。这个一般机制解释了为什么不能取消 persistence guard；它不证明本次两个失败恰好来自一次 SDK 保存异常。

## 5. 可执行的正常恢复步骤与成功条件

本段是待操作者实施的正常路径，没有在本审计执行：

1. 在 ROG 原有登录桌面会话中确认登录 keyring/SecretService 正常可访问。在系统提示时用正常界面解锁；不要在聊天、argv 或环境变量中提供密码、token 或授权码。
2. 对待恢复账号运行该账号专属的 hepta-colab-account ALIAS authorize。不要加 expected-account、state-dir、profile、status-file 等覆盖参数。入口会自行绑定原身份并走 Google loopback/PKCE；浏览器可能需要本人完成授权。
3. 以 helper 最终安全状态为准：status=authorized、credential_storage=os_keyring、refresh_token_persistence_verified=true，并通过原账号、scope 和有效期检查。浏览器已登录、回调页出现、或打开终端的 exit 0 都不足以替代它。
4. 在恢复动作完成后，由正常原 router 再做一次明确的 evaluate/readiness 观察，核各账号 ready 和当前 blocker。该观察也不等于已分配资源；后续任务仍须原 plan/execute 与资源、所有权和私有输入门。

这一路径不会要求更换 provider 认证策略、读取缓存凭据、搬运 token、清空 job ledger、修改 keyring guard 或重启共享计算 runtime。若原 keyring 会话仍不可用，先处理其正常桌面服务条件；当前代码审计没有建立一个可安全自动应用的“修复代码缺陷”。

## 6. 首次错误与证据保全

- 第一次 rg 使用相对 executable 被 h 明确以 INVALID_ARGUMENT 拒绝，未创建进程；之后使用绝对 /usr/bin/rg 的新声明，真实执行成功。
- 原源码分页读取在同一 job 的 offset 16384 遇到 MCP request timed out。保留这次传输错误；随后仅读同一 job 的同一分页，原进程没有重启，完整 23,021 B stdout 已接齐。
- 本地工具响应汇总器最初把该错误文本误当 JSON，产生一次 SyntaxError；原 raw tool response 在解析前已存。后续只读恢复采用 isError 检查，不影响远端源码进程或资源状态。
- 六个实际只读进程的终态、完整日志大小和摘要另列于证据 JSON。没有将这些工程读取说成科学资格，也没有将根提供的认证状态冒称新的在线观察。

## 7. 仍未闭合的范围

没有重新运行认证或资源探查，因而本报告不声称 keyring 已恢复或任何账号已 ready。没有读取底层异常字符串、secret 内容或授权状态文件，不能再区分 SecretService 的具体运行状态、持久化读取异常或实际保存内容差异。没有审计全部 SDK 安装字节，只核了当前发布路由、相关实际 helper 源以及其声明的固定官方上游源码。未提出源码补丁；如后续正常恢复仍失败，应先保留同账号的新安全错误码和时刻，再决定是否需要独立、只含元数据的诊断修订。
