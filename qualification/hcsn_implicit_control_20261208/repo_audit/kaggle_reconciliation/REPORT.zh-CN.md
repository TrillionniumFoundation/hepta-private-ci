# 两个原 Kaggle 未知请求：只读恢复调查

调查日期：2026-12-08。核心远端观察时段：16:57:56–17:02:51 UTC（11:57:56–12:02:51 America/New_York）。完整脱敏回执、读取命令身份、静态源码片段与 SHA256 保存在 `EVIDENCE.json`。

## 结论

**未恢复到可安全收集的原 notebook version / kernel identity，也未取得未执行证明。两个原任务仍必须保持 UNKNOWN。** 有效 OAuth 和 notebook 列表查询正常，但对两个原目标的直接 status lookup 都返回 `403 PERMISSION_DENIED`，缺少 `kernels.get` 读取权限。这个响应不能解释为目标不存在。

本轮没有 submit、resume、取消任务、换账号重放、修改 ledger 或 credentials，也没有改动 h-runtime。没有发起任何新的计算任务。所有新建远端 process 都只运行帮助、静态源读取或只读查询。

## 原始身份

| 对象 | classifier continuation | QVI temporal pilot |
|---|---|---|
| 固定 account alias | `sunfo` | `qiqian` |
| OAuth 确认 owner | `fosun1` | `alexqipku` |
| router request | `hcsn-b851-classifier-continue-20261208-v1` | `hcsn-b851-qvi-temporal-pilot-20261208-v3` |
| provider request | `hc-96900b08dfed40bad8005c110b6344b0a7a4548c` | `hc-f2686b83bb82b2fab5fa30198e8d67f1e95175fa` |
| 原提交错误 | `TRANSPORT_ERROR`，无完整响应 | `HTTP_ERROR`，submit HTTP 499 |
| 原意图 | CPU / 1800 秒 | NvidiaTeslaT4 / 3600 秒 |

两个目标 reference 分别是：

- `fosun1/hepta-hc-96900b08dfed40b-ed8c3635274c409a59b85edc`
- `alexqipku/hepta-hc-f2686b83bb82b2f-10b45bb167a4d9985f478ce3`

前后两次 `inspect` 均返回：`submission_state=UNKNOWN`、`remote_submission_state=MAY_HAVE_BEEN_SENT`、`remote_effect_unknown=true`、`identity_verified=false`。`notebook_version`、`kernel_id`、`kernel_session_id` 均为空。它的 observation 明确为 `local_ledger_only`，不能当作新远端运行状态。

## 实际获得的远端证据

### 1. 授权有效，列表查询成功

两个账户都通过 official token introspection；没有尝试更换凭据、scope 或账户绑定。使用正常 account launcher 查询 `notebooks --page-size 50` 均成功，分别返回 50 条 notebook reference，目标 reference 不在返回集合中。

这只是有界列表观察。结果没有提供下一页 token，不能自行构造未返回的 pagination token，也不能用“最近 50 条未见”代替完整 absence proof。随后使用 CLI 明确允许的 page size 200，两个 provider 请求均返回 HTTP 400 / `INVALID_ARGUMENT`。这个失败被保留，未改运行时适配器或参数验证规则去绕过它。

### 2. 专门的只读 absence 操作被 provider 权限错误阻断

先审阅实际 `kaggle_create_only.py:54–105`，确认 `reservation_absence()` 只读原 target，不改 provider ledger，然后才在两个原 provider ID 上执行。

它要求原状态为 UNKNOWN/SUBMITTING、`MAY_HAVE_BEEN_SENT`，没有已绑定 version/kernel/session，且没有任何 durable submission response；然后检查原 target 的 status 和 get，并要求严格类型的 404，最后才做完整 owner inventory。

两个调用均在第一项 status lookup 返回：

```json
{
  "code": "HTTP_ERROR",
  "details": {
    "rpc_action": "status",
    "api_error_code": 403,
    "api_error_status": "PERMISSION_DENIED",
    "denied_permission": "kernels.get",
    "http_status": 403,
    "remote_effect_unknown": false
  }
}
```

这里的 `remote_effect_unknown=false` 描述的是**本次只读 status 请求**，不是对原 submit 是否执行的判定。原 submit receipt 的 `remote_effect_unknown=true` 保持不变。因为不是 typed 404，absence 方法正确拒绝出证，没有走到 notebook get / inventory 证明阶段。

通过了前置 eligibility guard 才出现这个 status 错误；结合已审查的源码，可推知当时该 provider ledger 中也没有可用的 durable SaveKernel response。这是源与执行路径共同支持的推断，不是伪造了一份新 ACK。

### 3. 普通 status / logs / resume 不能绕过这个身份缺口

静态读取 `kaggle_jobs.py`，SHA256 为 `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`：

- `_status():561–572` 对 UNKNOWN 状态只返回本地 receipt；不会通过它新发现 version。对已 ACCEPTED 状态它会记录 `remote_status_observed`，因此它也不是一概无 ledger 写入的接口。
- `ref_params():420–431` 在 pinned 模式下要求确切 notebook version，缺失就拒绝；latest 不可替代原执行版本。
- `logs():643–687` 要求 pinned source identity，并会写 log snapshot 和 `ledger.save()`。本轮为遵守只读约束，没有调用它。
- `resume():578–631` 可以利用已保留的原 SaveKernel ACK 绑定 version/kernel；无 ACK 时只能观察 latest candidate 并明确标为 `original_execution_proven=false`，同时写 reconciliation event。本轮没有调用它，也没有手动补写任何事件或 identity。

这些约束意味着：即使将来能看到同源码的 latest notebook，也不能把它自动当作本次原执行的完整身份。恢复应使用原提交的可验证证据及原 request，而不是插入 ledger、重建新请求或换账号碰运气。

## 未改变原请求记录的检查

absence 调查前后两次 `inspect` 的事件计数和更新时间完全相同：

| 对象 | event_count | updated_at（UTC） |
|---|---:|---|
| classifier | 4 | 2026-12-08T15:49:49.106052+00:00 |
| QVI | 4 | 2026-12-08T15:49:18.210901+00:00 |

其身份字段、意图 source SHA、submission flags 和原错误也一致。本轮没有调用会写这些记录的路径。这里只报告可见 receipt 字段的一致性，不声称对整个远端状态目录做了原子 byte-level snapshot。

初次 CLI help 调用漏了必需的 account 位置参数，四个调用在 argparse 阶段拒绝；另一个帮助 process launch 未被观察到，沿其原 process identity 查询时没有找到 job directory。该帮助请求与两个计算提交无关，没有换 key 重放它；错误也保留在证据中。随后使用正确 account 前缀读取五项帮助，所有实际调查命令都按这个已确认接口执行。

## 恢复的必要前提与当前不能宣称的事项

当前能安全做的是保留两个原 request 和原 notebook ref，继续已有的其他研究/实验。要对这两项恢复采集，至少需要取得原 provider execution 的可验证 ACK / version / kernel identity，并通过既有原 request 的 source/owner/version 检验；或者由 provider 给出该原目标的可信状态与历史执行证据。若是判定从未执行，则需要合格的 absence evidence，而不是这个 403 或不完整列表。

本轮没有改变权限、绕过 provider 拒绝、退役 reservation 或授权 resubmission。因此以下事项仍然未闭合：原 classifier 的缺失候选及整体官方 test seal；原 QVI GPU pilot 的结果；这两个原任务是否曾实际创建、启动或完成。其他已验收的 Colab 结果不能冒充它们的完成回执。
