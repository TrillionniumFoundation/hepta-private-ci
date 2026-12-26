# 六组云资源拒绝的源码取证与最小诊断修订

## 结论

原任务确实完成了正常 `hepta-compute evaluate`，六组全部未就绪。已有原件没有保存足以区分底层网络、TLS、响应解码、SDK 或缓存身份读取失败的证据；目前不能把它归因为无效凭据、会话过期、配额耗尽或一个已经定位的云服务故障。

本次正常只读取证发现了可以直接修复的**诊断信息丢失**，但没有证据把诊断修订冒称云计算已经恢复。本包只提供独立候选，没有改安装目录、release map、凭据、账号、付费配置、资源分配、服务 owner 或 Git ref。没有重做六组探测。

1. Colab 的管理入口直接调用 `authorize()`；授权 CLI 的 `main()` 才有固定网络/TLS错误分类。因此同一异常经管理入口走到通用 `BOOTSTRAP_OPERATION_FAILED`。管理入口随后调用的 `cached_credentials()` 可抛 `AuthRequired`，`cached_account()` 可抛 `IntegrityError`，这两类也不在其已知异常分支中。
2. Kaggle transport 把 `URLError`、`TimeoutError`、`OSError`、`JSONDecodeError` 合成 `TRANSPORT_ERROR`。没有保留具体 RPC 是 refresh、introspect 还是 quota，也没有保留 open/read/decode 阶段。
3. Router 又把 provider 的安全详情压缩为单一代码。包括正常 OAuth refresh 的 `remote_effect_unknown`，旧 evaluate 也不保留。新候选保留严格白名单诊断；原 blocker、失败返回码、ready/authenticated 布尔、重试行为均保持。

这些是当前已读安装源码中的确定缺口。原六组运行没有逐源码快照，当前安装链不能追认为当时的完整执行源码证明；对旧现象的路径定位是一项与现有代码一致的解释，原底层异常仍然未知。

## 原始运行事实

固定已发表来源：`TrillionniumFoundation/hepta-private-ci@3cd48e7eee32c19e445c1b333c8e279f4b99df96`，目录 `experiments/multimodal_output_portfolio/cloud_readiness_20261226/all_configured_t4_v1/`。本次完整读取该目录的 15 个文件。

正常作业 `1a2b1b1c47e-d253-2e2ad` 的 terminal 是 succeeded、exit 0、非 timeout、非 cancelled；stdout 1683 B、stderr 0 B，两流完整且 EOF。由 stdout 的原 bytes_hex 解码所得 JSON 与 RESULT 一致；stdout SHA256 为 `d48a1be55e974a721224d39729ba0418542c53f97c438bb930c6ad638d696f2d`。

| 平台 | 已配置别名 | 实际 blocker | ready |
| --- | --- | --- | --- |
| Kaggle | qiqian、sunfo、tomas | TRANSPORT_ERROR | 0/3 |
| Colab | qiqian、sunfo、tomas | BOOTSTRAP_OPERATION_FAILED | 0/3 |

首组开始 2026-12-26 09:32:28.488172 UTC；全组结束 09:33:04.568054 UTC；保存总耗时 36.08 s。三组 Kaggle 分别约 18.054、17.847、17.649 s，三组 Colab 分别约 26.458、26.412、36.044 s。时间相近不是共同 DNS、TLS 或代理故障的证明。

命令中的 `--timeout 20` 是被评估任务的 wall_seconds 需求，参与剩余配额比较；不是网络请求或整条 readiness 的 20 秒超时。当前 Launcher 的默认进程超时为 90 秒，Kaggle 默认 HTTP 超时 45 秒；Colab 的认证 tokeninfo、缓存 tokeninfo、public REST 和 SDK 有各自边界。原 36.08 秒没有违反一个实际 20 秒网络合同。

`authenticated=false` 是 Router 结果的初始值；provider 首个 inventory/quota 调用失败时不会改写它。原记录没有 account identity、eligible/remaining_seconds 或后续 readiness 字段。因此旧结果说明“未能建立认证及资源就绪事实”，不等于认证服务实际判定凭据无效，更没有证明账户配额为零。

## 正常安装路由与身份

全部读取通过配置的 `rog` 普通 h binary_read/file_info，按返回 version 固定分块并核 SHA。没有 raw SSH、账号配置或凭据内容读取。SOURCE_INVENTORY.json 给出 17 个完整源码文件的绝对路径、字节数、SHA 和实际审阅范围。读取了 Colab release-map 以确定管理路由；公开包只保留该文件的完整 SHA 与所选控制路由投影，不公开其私有观测作业表。

真实入口是：

- `~/.local/bin/hepta-compute` SHA `280f6af8c9471d2cead40d18118d5cd56fc112d5aeb7708515cff6e36d670926`。
- 它进入 v22 `bootstrap_fixed.py`，SHA `5035bd700e3517a0aade4b3045640e8e232074de0c387051cfdd5f570d8d8d9f`，校验 runtime-files 清单。
- v22 adoption 的 evaluate 仍调用其 base Router；base SHA `930cb45c210cf6c2e88babb6805861bb0cd70a56600d1f611192004c7a6697a0`。
- base 实际启动 `~/.local/bin/hepta-{provider}-account`，所以不能只审 v22 自带的 trusted/account_launcher 后就声称闭包已定位。
- Colab 账户入口进入实际 dispatcher SHA `17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264`。manage 使用 `private-owned-encoder-control-v1`，不是其 scientific route。实际 manage SHA `1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1`。
- Kaggle qiqian/tomas 的 batch 使用 `batch-private-inputs-196d-20261203-v3`；sunfo 使用 `batch-private-inputs-nbm-20261204-create-ref-v1`。transport SHA 分别 `28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a`、`54cf44baba15112b4cc6bc9b31d83bae2cbc1b9c0f7c4df0a5507368f04914e2`；逐字差异只增加 dataset input_list 支持，readiness 所用 _request/account 路径相同。

Git 搜索找到的 hepta-runtime `ffc085a6bd719bad530e5b6ff3f2c7d221597a01` 只作定位参考；其 router 文件与实际 base 不同，不能当成当前部署 commit。本包以实际绝对路径及 SHA 绑定候选。

## 错误范围与仍未知的事项

### Colab

实际 manage Backend 构造依次调用 authorize、导入 SDK/AuthorizedSession、cached_credentials、cached_account，然后初始化 Client。authorize 的正常身份流程会检查 keyring、获取有效 credentials、验证 refresh token 持久化、调用 Google tokeninfo。其直接函数调用并不经过 authorize.main 的安全分类 except。

在 Backend 成功构造后，inventory 对 consumption、assignments、public REST 的普通 Exception 已分别转成固定 unavailable 子结果。这进一步把旧通用 BOOTSTRAP_OPERATION_FAILED 的重点排查窗口收窄到构造和未分类异常，但不是反向恢复原 exception 的证据。新候选会保留 backend_construction / inventory / readiness 阶段和固定错误类别。

### Kaggle

实际 batch quota 先调用 transport.account，再发 quota RPC。account 的正常 OAuth loader 可能在 token 将到期时调用 refresh 并写回自己的缓存，然后调用官方 token introspection；最后才查询 quota。旧 TRANSPORT_ERROR 可以在其中任何一个 RPC 发生。它没有 HTTP status，且 HTTPError 是另一分支；故不能从该代码直接推出 401、403、429 或配额拒绝。

旧错误也把 JSONDecodeError 和网络异常合并，因而不能直接说“网络不可达”。本候选只记录由已捕获异常产生的安全类别、RPC action、阶段，以及有限 errno；绝不输出 raw exception、reason 字符串、URL、headers、body 或 token。

### 原 scope 的精确限定

原 SCOPE/ROOT_REVIEW 中的 credential_changes=false 原字保留。本审计将其解释范围明确为：任务没有显式修改账号/认证/发布配置，没有执行解锁或重新登录。实际正常 OAuth 代码具有条件 refresh/cache-write 分支。原 evaluate 没有保存每 RPC 身份及返回，因此“是否执行过 token refresh、是否更新缓存”未知，不能据原六组结果证明为零。

当前取证自己没有调用任何认证、refresh、tokeninfo、provider、evaluate 或 allocation；只读取程序文本与原运行证据。

## 最小候选的实际范围

MINIMAL.patch 仅改四个独立 source overlay：

1. Colab manage：加入有限分类函数，并在 inventory/readiness 的通用失败返回中附固定 schema 的 failure_diagnostic。现有 BOOTSTRAP_OPERATION_FAILED、rc 2 及 AuthFailure/BootstrapError 的原分支不变。
2. 两个 Kaggle transport：在原 TRANSPORT_ERROR 分支附 refresh/introspect/quota 的安全诊断。其他 RPC 和现有 HTTP 错误分支不变，mutation 的原 ambiguous 语义不变。
3. Router base：严格验证并转交该诊断，只作用于 inventory/quota/readiness；未知字段、错误类型、provider 混用均丢弃诊断而保留原失败。没有把任何未知状态转为 ready。

没有移除验证、增加自动重试、更换账号、复用外部资源、增加网络调用或降低状态/身份约束。它是诊断修订，不是绕过服务限制的工作路径。

候选完整原文及所需 original 原文均在包内。当前仅由静态文本替换构建；没有 AST/compile 进程、没有执行 26 组离线夹具，也没有部署。最终 SHA 见 SOURCE_MANIFEST.json。固定离线 runner 会抽取并执行这些实际文件中的 main / _request / Launcher.call / Router.probe 分支，注入纯合成返回，禁止真实 SDK、网络和进程启动。

## 需要的最少后续验证

1. 根完整审阅和源码冻结后，单次运行 26 组纯故障资格。其覆盖八个 Colab main 失败路径、六个真实 _request 捕获路径、六个诊断 schema 门和六个 Launcher/Router 路径。每组先保存原合成返回再断言；零云 API、零凭据读取、零模型。
2. 若通过，由服务维护者按正常 release 机制创建新版本，并更新各自发布清单/入口绑定。不能直接把 overlay 覆盖进当前 hash-locked release，也不能只修改 checksum 来绕过 owner 或部署审查。本包没有安装器，也不改实际配置。
3. 获得明确部署及一次验证授权后，用一个正常有限 job 串行观察每平台一个已配置账号（建议 qiqian），每个官方 evaluate 只调用一次；不再展开六对、不分配资源。保留原 request/status/stdout/stderr 及新安全诊断。正常 OAuth 路径可能 refresh 的范围应明确，不能将该观察描述为严格零认证副作用。
4. 若仍拒绝，只依据实际 stage/kind/errno/rpc_action 决定下一步。无需再次查明 cause 时不重复探测。DNS/TLS/HTTP/JSON 等类别仍是诊断，不自动授权网络配置、凭据或额度修改。

目前没有足够证据提交一个声称“修复了云端可用性”的补丁；此包关闭的是可证实的信息丢失，使下一次正常有限观察可判定具体故障层。
