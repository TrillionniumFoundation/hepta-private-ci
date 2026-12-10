# Head-width 原请求：官方恢复被 kernels.get 权限拒绝

## 当前结论

对同一个 original request 运行了一次已经审查过正文的官方 `resume`，得到 **HTTP 403 / PERMISSION_DENIED / denied_permission=`kernels.get` / rpc_action=`get`**。这解释了 Router 先前只显示的 `HTTP_ERROR`。当前不能通过该账号的官方 GetKernel 调用核验这个 notebook。

原请求没有因此恢复绑定：`request.json` 调用前后 SHA-256 都是 `57c776c6766b2baf0fb323c63b6a3bccb1d890366ab70b182c55e009f50cf2ff`；仍是 `UNKNOWN` / `MAY_HAVE_BEEN_SENT`，`kernel_id` 与 `notebook_version` 都为 null，事件数仍为 4。

**该运行状态 blocker 仍开放。** HTTP 403 不能证明 notebook 不存在或实验没有运行，也不能仅凭这个响应区分资源不可见、private ACL、授权 scope 或其它服务端权限原因。错误详情中的 `remote_effect_unknown=false` 只属于这一次只读 GET，不会消除先前 submit 的未知副作用。

## 唯一请求与身份边界

| 字段 | 原值 |
|---|---|
| Compute request | `hepta-head-width-ef27-20261209-kaggle-v2` |
| Provider request | `hc-707db7644c70e7fdecb5025bd1c43db28ccff436` |
| Account alias / owner | `tomas` / `braynttomas` |
| 原 source SHA-256 | `41ab80979b7b5ae189d30328ff3e40a94ee9c5651b4105273dcbf61d04e9acd7` |
| 送 provider 的 execution source SHA-256 | `d6d095b4d83bd2e31b4a0b04139f8888134fe11bc2718488461714d086fe4d9c` |
| Request nonce | `e9481571fdc1ea409cd3f2aafe203eed` |
| Notebook ref | `braynttomas/hepta-hc-707db7644c70e7f-e9481571fdc1ea409cd3f2aa` |

执行诊断前先精确断言上述 request、nonce、ref、provider source hash 和 username，避免读取另一账号或另一任务。没有新 execute、新 request、重新提交、改源、改权限、手工编辑 adapter state 或跨账号尝试。

## 已核官方恢复路径

实际入口是 `/home/qian-qi/.local/bin/hepta-kaggle-account tomas batch`，不是一个独立的 `/home/qian-qi/.local/bin/hepta-kaggle` 可执行。account wrapper 将 tomas 的 batch 请求送入现有发布目录：

`/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3`

已读取并核对下列实际源文件的身份与行为；完整函数片段见 `OFFICIAL_RECONCILIATION_SOURCE.txt`。

- `hepta_kaggle.py`，SHA `a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de`：实际导入 `CreateOnlyKaggleAdapter`；`resume` 由 CLI 正式分发，错误通过 `AdapterError.as_dict()` 输出。
- `kaggle_create_only.py`，SHA `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1`：`resume` 先检查已有 create-only 提交响应不得声称 version 大于 1，再调用基类恢复。
- `kaggle_jobs.py`，SHA `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`：`resume` 核验原 username/user_id，检查原 durable SaveKernel 响应，再读原 notebook ref。全函数没有 submit / SaveKernel 调用。
- `kaggle_transport.py`，SHA `28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a`：本次正式 CLI 返回的安全错误保留了 HTTP 状态及被拒绝的操作名。

恢复的两条路径不能混淆：

1. 有唯一且一致的原 durable SaveKernel version/kernel 回执时，用该 version 做 pinned GetKernel，严格核验原 ref、kernel、private 状态和完整 source hash，再持久化已观察到的绑定。
2. 没有足够的原 version 回执时，只能对原 ref 做候选观察。即使 source 匹配，源码仍明确标记 `original_execution_proven=false`；latest 不能替代原执行版本。404 也只记录不可见观察，明确不授权重新提交。

本次 403 在正常恢复调用中返回，官方代码没有改写原请求。没有绕过这些身份和版本条件。

## 为什么 Router 隐去了真实 HTTP 原因

当前 compute 发布目录 `v12-colab-live-capacity-6660/hepta_compute_base.py` 的 `Launcher.call` 会读取 provider CLI 的安全错误，但除 `LOG_REPLACED` 的 cursor 外，只保留 `error.code`，丢弃其 details，再抛出 `RouterError`。因此，Router 的 `HTTP_ERROR` 本身不包含 403 / `kernels.get`；通过同一账号的正式 provider CLI 才取得了这次安全诊断。

这是一处可改进的诊断信息缺口。若以后修复，应仅保留经固定 allowlist 核验的 `http_status`、`rpc_action`、`api_error_status`、`denied_permission` 等字段，不能透传任意上游 body、URL、认证字段。本轮没有修改任何发布代码。

## 实际执行和取证结果

官方命令：

```sh
/home/qian-qi/.local/bin/hepta-kaggle-account tomas batch \
  --http-timeout 30 resume \
  --request-id hc-707db7644c70e7fdecb5025bd1c43db28ccff436
```

此命令在原请求上的实际观测耗时约 5.303 秒，官方 CLI exit 为 **1**。完整安全 stdout 保存在 `OFFICIAL_RESUME.stdout.txt`。

外层只读诊断 helper 的 durable job 为 `1a25afea97c-e37d-2321e`，稳定 idempotency key 为 `head-width-original-resume-ef27-v1`。helper 自身 exit 0、输出完整、stdout 1,170 字节、stderr 0 字节；这只说明它完整收到了上述失败结果，不是恢复成功。官方 CLI 的 exit 1 与 helper 的 exit 0 已分别保存。

另外保留两个工具环境事实，不把它们当作科学结果：首次帮助查询发现独立 `hepta-kaggle` 可执行不存在；随后正式 account wrapper 的 `--help` 正常返回。多次源文件或 durable 日志读取遇到 SSH 255 / connection closed，重试的都是原日志读取，没有重复提交科学任务。

## 可继续恢复的必要条件

现有官方路线已经明确。要继续绑定，需要当前原账号能够读取该原 notebook，并且满足原回执 / pinned version / exact source 身份条件。当前错误不能授权换账号、提高权限、重新提交或把最新版本当原版本。后续如由正常授权或服务恢复使原 GetKernel 可读，应继续观察同一个 request；若仍缺原版本证明，应保留这个独立 blocker。

本轮完成的是原因定位和官方安全恢复尝试，**没有将未知运行宣布为未运行，也没有将权限失败宣布为实验失败**。
