# Kaggle HTTP_ERROR：实际普通调用链与最小下一观察

结论：不是普通表面只能返回 HTTP_ERROR。实际 ordinary adapter 已保留安全的 HTTP 状态及 RPC 阶段；信息在 hepta-compute 的汇总层被压缩。最小下一观察是用同一已配置账号、同一普通 wrapper 直接执行一次 batch quota，保存完整 JSON。

## 本次观察的证明范围

ROOT 报告唯一普通 evaluate job 1a288ebf229-774e-51e1 于 2026-12-18 11:31:35→38 UTC 完成，exit0、923B日志完整、actual elapsed2.893s。qiqian / sunfo / tomas 均返回 authenticated=false、ready=false、blockers=[HTTP_ERROR]，没有 quota detail。
这份新923B原文尚未由本审独立读取；上述实际结果按 ROOT 报告归属，未伪造其 SHA 或 HTTP 状态码。

## 信息在哪里丢失

| 层 | 已读真实行为 | 保留或丢失的信息 |
|---|---|---|
| ordinary kaggle_transport._request | 捕获 urllib.error.HTTPError，构造 RemoteError | 保留 rpc_action、http_status、remote_effect_unknown，以及可选的安全 API 错误字段 |
| actual hepta_kaggle.main 的 quota 分支 | 先 account()，再 call(quota)；AdapterError 由主 try/except 捕获 | 输出完整 error.as_dict() JSON |
| 实际账号 launcher / shell | 普通 qiqian batch 进入原固定 release，runpy 不重写已处理的 JSON | 正常 AdapterError 的字段可原样经 stdout 返回 |
| base.Launcher.call | 对 Kaggle ok!=true 构造新的 RouterError | 除 LOG_REPLACED 的合规 next_cursor 外，原 error.details 被丢弃 |
| base.Router.probe | except RouterError 只追加 exc.code | evaluate 最终仅显示 blockers=[HTTP_ERROR] |

底层 safe_http_error_diagnostics 最多读取64KiB错误响应，仅输出类型受限字段，不暴露完整响应正文、请求头、URL或原异常文本。
可能的字段是 rpc_action、http_status、remote_effect_unknown，另有 api_error_code、api_error_status、required_permission 或 denied_permission。可选字段不存在时保持缺失，不推造。
当前普通 launcher 固定 OAuth 账号加载，不使用环境或旧 token fallback。refresh / introspect / quota 三个阶段中任一 HTTPError 都可能变成这个顶层 code；只凭本次汇总无法选择其中一个。

## authenticated=false 与失败阶段

Router.probe 一开始把 authenticated 初始化为 false，只有整个 batch quota 成功返回后才赋值。
quota 在字典值求值时先执行 transport.account()，再执行真实 quota RPC；即使 account introspection 已成功，后续 quota HTTPError 仍会使外层保留初始 false。
因此目前不能由 false 推导“凭据无效”或“账号未授权”；能说的是认证及quota未在该完整调用中得到可用于路由的确认。
根据 ROOT 报告的 resource 中没有 quota detail，再结合这段固定语句顺序，可以推断异常在 batch quota 完整返回前发生，尚未到 readiness；这不是对新923B原文的独立读取。没有执行 SaveKernel、模型挂载、科学工作或 notebook 分配。
实际普通 OAuth 加载可能在访问令牌过期时正常调用 refresh 并更新既有凭据缓存。这是原入口既定认证行为，不能把该管理查询宣称为绝对没有任何认证状态变化；本审不直接读取或修改凭据。

## 唯一最小必要下一观察

```json
["/home/qian-qi/.local/bin/hepta-kaggle-account","qiqian","batch","quota"]
```

这是 base.Launcher.call 本来就使用的普通账号 wrapper、同一 qiqian release 和同一 quota 子命令，仅省去有损汇总层来读取 adapter 已公开的安全 JSON；不是另一个凭据、网络、provider 或内部特殊 adoption 路线。
不传 --credentials-file、--state-dir、--expected-username，不添加 unsupported --json / debug / verbose，不执行内部 Python/SDK 调用。
qiqian 是本次已有评估账号。只读这一账号一次，不把成功或失败泛化为另外两个账号，也不进行账号轮换。
保留完整 stdout/stderr、真实 exit/timeout、argv 和 H 原身份。普通 CLI 默认单个 HTTP timeout45s；base 对它原本设90s管理调用窗口；ROOT 按正常准入约束绑定外层，不因诊断放宽既有预算。
无 notebook request-id、无 plan、无 submit、无新 runtime。若管理启动 unknown，只正常观察原身份，不新 launch 重放。
若返回仍仅 code 而无 details，应按实际原件记录该限制；源码未给出绕过安全错误过滤、拉取原 HTTP body 或读取凭据的依据。
若显示 HTTP 拒绝、许可或认证失败，先依据真实 rpc_action / 状态解释，不改变账号、凭据或 route 去获得通过结果。

## 固定来源与阅读范围

base 原 Git 7b440647992d6a19747b72552a3be602a9542584 / SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9：本轮重读 Launcher.call、Router.probe、evaluate/parser 相关分支。
实际 ordinary shell 1076B、qiqian/tomas launcher6490B、actual entry10637B、两 transport24673/24998B、create-only19000B、backing jobs66760B及tool contract6177B身份均再次本地全字节核SHA，见 NEXT_NORMAL_QUOTA_OBSERVATION.json。
本次重读实际 entry 全文及 quota/readiness/error 输出分支，transport 的 RPC表、HTTP错误处理、账号链，launcher完整路由与隔离OAuth函数。没有以旧57631B jobs或v13副本替代当前 ordinary source。

## 固定模型 Version 1 的公开证据缺口

本次另作一次官方公开搜索：Kaggle 的 [Google EmbeddingGemma 2 model card](https://www.kaggle.com/models/google/embeddinggemma-2) 搜索结果显示 Transformers / embeddinggemma-2 / Version 1。
但打开页的工具结果无可读正文，未得到完整文件清单、数值 model/instance/version IDs、每文件原始哈希或可挂载确认；也未重复此前失败的直接版本/API端点。
因此固定候选仍是 google/embeddinggemma-2/transformers/embeddinggemma-2/1；Version标签可见不等于原资产清单已验，不将它等同HF revision。所有文件ID保持 unknown，未下载模型。

本审执行：H=0；凭据/DB文件读取=0；plan/execute/submit/分配/科学=0；安装源修改=0；Git tree/ref=0。只完成来源读取、字节身份核对及文档保全。
