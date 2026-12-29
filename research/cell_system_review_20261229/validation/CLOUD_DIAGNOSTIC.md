# Kaggle HTTP_ERROR 诊断：安全字段在 router 边界丢失

日期：2026-12-29  
任务范围：只读诊断与既有证据整理；执行主机别名为 `rog`。

## 已核验结论

已定位的确定问题是 **HTTP 错误诊断字段在已安装 router 边界丢失**。这解释了为何此前三个 Kaggle candidate 的汇总回执只显示 `HTTP_ERROR`，但不等于已定位 Kaggle 上游 HTTP 失败的业务原因。

1. 已安装 provider 的 HTTP 层将实际 HTTP 状态写入 `error.details.http_status`，并通过白名单解析保留部分 RPC/API 诊断字段。
2. 已安装 router 对 quota/readiness 错误只提取 `error.details.failure_diagnostic`；HTTP 分支不使用这个嵌套结构，因此状态码等字段没有进入最终 candidate。
3. `authenticated:false` 是 probe 的初始值。quota 子命令异常时，认证结果赋值尚未发生；该值不是凭据失效的独立证据。
4. **本次没有取得具体 HTTP 状态码**，不能把既有错误解释为 401、403、某种权限缺失、SDK 不兼容或其他特定上游原因。
5. 本次诊断没有重新 evaluate，没有运行 quota/readiness 账号命令，没有登录、刷新凭据、修改账号、申请计算或绑定/释放 runtime；没有修改已安装 runtime。

所有路径均以 release 名和相对路径表达。下列行号来自诊断时已安装文件的原始行号，而不是本 Markdown 文件的行号。

## 既有失败观察的范围

此前 evaluate 的原始 job 为 `1a2c067ff81-49c7-12639`，观察时间为 `2026-12-29T06:06:15.293255+00:00`。其 CPU / 300 秒需求下的三个账户别名 `qiqian`、`sunfo`、`tomas` 均报告：

```json
{
  "authenticated": false,
  "ready": false,
  "blockers": ["HTTP_ERROR"],
  "resource": {"accelerator": "cpu"}
}
```

这是既有观察的非敏感片段，不是本次重新查询。原汇总输出未包含 HTTP 状态、API 状态或具体 RPC action，无法从这份汇总回执恢复已丢弃的字段。

本轮直接核验了 `qiqian` 对应的 provider release 和三账号共用的 router 路径；未扩展读取另外两个账号的底层 release。没有证据表明三个原始 HTTP 状态相同。

## 诊断 job 与证据保留

本文件内嵌两个既有诊断 job 的必要非敏感片段，不另外创建证据文件。完整 stdout 的字节数来自当时的 `process_read`；本文件不是完整 stdout 的逐字节副本。第二个 job 的分页输出已拼接并成功解析为完整 JSON。

CLI help 子命令的 exit 0 已核验；两个外层诊断进程的最终 exit code 未单独查询，因此下表投影保留为 `null`，不据此宣称外层 exit 0。

```json
{
  "schema": "hepta.cloud.readonly-diagnostic-evidence.v1",
  "date": "2026-12-29",
  "host_alias": "rog",
  "projection": "Necessary non-sensitive excerpts from previously collected job output; not a verbatim full stdout archive.",
  "jobs": [
    {
      "job_id": "1a2c07f8c36-49c7-12a03",
      "purpose": "Installed CLI help and fixed entry source discovery",
      "provider_account_commands": [],
      "help_command": [
        "hepta-compute",
        "--help"
      ],
      "help_exit_code": 0,
      "help_stderr_bytes": 0,
      "observed_job_stdout_bytes": 9971,
      "observed_job_stderr_bytes": 0,
      "stdout_read_to_eof": true,
      "outer_process_exit_code": null
    },
    {
      "job_id": "1a2c0802b62-49c7-12a25",
      "purpose": "Read selected installed source definitions and error-handling branches",
      "provider_account_commands": [],
      "observed_job_stdout_bytes": 25199,
      "observed_job_stderr_bytes": 0,
      "complete_stdout_json_parsed": true,
      "outer_process_exit_code": null
    }
  ],
  "source_observations": [
    {
      "release_relative_path": "v23-readiness-diagnostics-29c21622-v2/hepta_compute_base.py",
      "observed_total_lines": 2232,
      "full_source_sha256": null
    },
    {
      "release_relative_path": "v23-readiness-diagnostics-29c21622-v2/hepta_compute_adoption.py",
      "observed_total_lines": 411,
      "full_source_sha256": null
    },
    {
      "release_relative_path": "batch-readiness-diagnostics-29c21622-v2/kaggle_transport.py",
      "observed_total_lines": 451,
      "full_source_sha256": null
    },
    {
      "release_relative_path": "batch-readiness-diagnostics-29c21622-v2/hepta_kaggle.py",
      "observed_total_lines": 151,
      "full_source_sha256": null
    },
    {
      "release_relative_path": "ordinary-account-readiness-diagnostics-29c21622-v2/account_launcher.py",
      "observed_total_lines": 98,
      "full_source_sha256": null
    }
  ],
  "full_source_sha256_status": "Not collected in the existing diagnostic receipts; no digest is inferred from excerpts or reconstructed source.",
  "operations_not_performed": [
    "new evaluate",
    "quota",
    "readiness",
    "login",
    "credential refresh",
    "account modification",
    "plan",
    "execute",
    "allocation",
    "runtime bind or release",
    "installed runtime change"
  ]
}
```

### Job 1：CLI help 与固定入口

Job ID：`1a2c07f8c36-49c7-12a03`。

已安装 `hepta-compute --help` 的必要片段：

```text
usage: bootstrap_fixed.py [-h] [--version]
                          {evaluate,plan,execute,inspect,collect,adoption-intent,authorize-adoption,retire-private-stage-absent,batch-plan,batch-execute,batch-inspect,batch-collect} ...
Eligibility uses current provider observations, not historical job rows.
Explicit inspection can still reconcile the original request without replay.
  {evaluate,plan,execute,inspect,collect,adoption-intent,authorize-adoption,retire-private-stage-absent,batch-plan,batch-execute,batch-inspect,batch-collect}
```

该帮助输出未列出独立的 HTTP/readiness 诊断子命令。此观察只针对已取得的总帮助，不声称穷尽所有 launcher 特例或子命令参数。

固定入口源码 `v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py` 的既有片段确认 `compute` 模式映射到 `hepta_compute_adoption`；已读取的 `hepta_compute_adoption.py` 第 63 行先调用 `super().probe(...)`，第 59 行使用 `base.Launcher`。因此以下 base router 错误链属于本次已安装入口，不是仅凭参考仓库作出的推断。

### Job 2：源码链核验

Job ID：`1a2c0802b62-49c7-12a25`。

#### A. HTTP 层保留状态与安全诊断

来源：`batch-readiness-diagnostics-29c21622-v2/kaggle_transport.py`。

```text
48: class RemoteError(AdapterError):
49:     def __init__(self, code: str, message: str, *, status: int | None = None, ambiguous: bool = False, diagnostics: dict | None = None):
50:         super().__init__(code, message, details={**(diagnostics or {}), "http_status": status, "remote_effect_unknown": ambiguous})
51:         self.status, self.ambiguous = status, ambiguous

96: def safe_http_error_diagnostics(error, action):
97:     """Read <=64 KiB; return only typed allowlisted fields, never body text."""
98:     details = {"rpc_action": action}
99:     try:
100:         body = error.read(MAX_ERROR_BYTES)
101:         if len(body) >= MAX_ERROR_BYTES: return details
102:         result = json.loads(body)
103:         entry = result.get("error") if isinstance(result, dict) else None
104:         if not isinstance(entry, dict): return details
105:         code = entry.get("code")
106:         if type(code) is int and 0 <= code <= 599: details["api_error_code"] = code
107:         status = entry.get("status")
108:         if isinstance(status, str) and status in _RPC_STATUS_NAMES: details["api_error_status"] = status

287:         except urllib.error.HTTPError as exc:
288:             diagnostics = safe_http_error_diagnostics(exc, action)
289:             # Do not include body, URL, request, headers, or the raw exception.
290:             raise RemoteError("HTTP_ERROR", "Kaggle HTTP request failed.", status=exc.code,
291:                               ambiguous=mutation, diagnostics=diagnostics) from None
292:         except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
293:             diagnostic = safe_transport_failure(action, failure_stage, exc, mutation)
294:             raise RemoteError("TRANSPORT_ERROR", "Kaggle transport did not yield a complete response.",
295:                               ambiguous=mutation, diagnostics={"failure_diagnostic": diagnostic}
```

`safe_http_error_diagnostics` 还对白名单内的权限名称进行严格匹配；已核验的可选字段包括 `rpc_action`、`api_error_code`、`api_error_status`、`required_permission`、`denied_permission`。它不输出任意响应正文、请求头或原始异常。

关键结构差异：

- `HTTP_ERROR` 使用 `http_status` 和其他顶层安全字段。
- `TRANSPORT_ERROR` 才在对应分支包装 `failure_diagnostic`。
- 下面的 router 仅取后一种结构。

#### B. Router 丢弃 HTTP 顶层诊断字段

来源：`v23-readiness-diagnostics-29c21622-v2/hepta_compute_base.py`，`Launcher.call`。

```text
1009:         if provider == "kaggle":
1010:             if data.get("ok") is not True:
1011:                 error = data.get("error") or {}
1012:                 details = {}
1013:                 cursor = (error.get("details") or {}).get("next_cursor")
1014:                 if error.get("code") == "LOG_REPLACED" and isinstance(cursor, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}:\d+", cursor):
1015:                     details["next_cursor"] = cursor
1016:                 if args[:2] in (["batch", "quota"], ["batch", "readiness"]):
1017:                     diagnostic = public_readiness_failure((error.get("details") or {}).get("failure_diagnostic"), "kaggle")
1018:                     if diagnostic is not None:
1019:                         details["readiness_failure"] = diagnostic
1020:                 raise RouterError(error.get("code", "PROVIDER_FAILED"), details)
```

第 1012 行重新创建空 `details`；除 `LOG_REPLACED` 的受限 cursor 外，quota/readiness 分支仅查询嵌套的 `failure_diagnostic`。HTTP 分支产生的 `http_status`、`rpc_action` 等字段未被复制，第 1020 行向上抛出的错误因此通常只留下 `HTTP_ERROR`。

随后 `Router.probe` 仍然只处理 `readiness_failure`：

```text
1218:         except RouterError as exc:
1219:             result["blockers"].append(exc.code)
1220:             diagnostic = public_readiness_failure(exc.details.get("readiness_failure"), provider)
1221:             if diagnostic is not None:
1222:                 result["failure_diagnostic"] = diagnostic
1223:         result["completed_at"] = now()
1224:         return result
```

这是已核验的错误透传缺口。它解释诊断信息缺失，不解释服务端为何返回 HTTP 错误。

#### C. authenticated 默认 false 不是凭据失效证据

来源：`v23-readiness-diagnostics-29c21622-v2/hepta_compute_base.py`，`Router.probe`。

```text
1162:     def probe(self, provider, account, accelerator, wall_seconds, request_id):
1163:         result = {"provider": provider, "account": account, "observed_at": now(), "authenticated": False,
1164:                   "ready": False, "blockers": [], "resource": {"accelerator": accelerator}}

1197:             else:
1198:                 quota = self.launcher.call(provider, account, ["batch", "quota"])
1199:                 result["authenticated"] = quota.get("account", {}).get("authenticated") is True
1200:                 result["account_identity_sha256"] = account_identity(provider, quota.get("account", {}))
```

调用顺序是：先将认证状态初始化为 false，再调用 quota 子命令，成功返回后才更新认证状态。子命令抛出错误会直接进入上述 except 分支。因此，当前回执不能区分底层错误发生在凭据刷新、身份确认、额度 RPC 或其他内部步骤。

#### D. 底层 CLI 可以输出安全错误 details

来源：`batch-readiness-diagnostics-29c21622-v2/hepta_kaggle.py`。

```text
141:     except AdapterError as exc:
142:         print(json.dumps({"ok": False, "error": exc.as_dict()}, ensure_ascii=False))
143:         return 3 if exc.code.startswith("AUTH") else 1
```

该出口会输出 `exc.as_dict()`；HTTP 状态的丢失发生在更上层 router 的筛选，而不是此处只输出一个固定错误码。

#### E. 未追加账号查询的代码依据

来源：`ordinary-account-readiness-diagnostics-29c21622-v2/account_launcher.py`，`isolated_oauth_load`。

```text
32:   if not access or expires<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5):
33:    result=self._request('refresh',{'refresh_token':refresh,'api_version':'API_VERSION_V1','expiration_duration':43200},mutation=True)
34:    access,seconds=result.get('token'),result.get('expiresIn')
35:    if isinstance(seconds,str) and seconds.isdigit():seconds=int(seconds)
36:    if not isinstance(access,str) or not access or type(seconds) not in (int,float) or seconds<=0:raise t.AdapterError('INVALID_REFRESH_RESPONSE','No usable account refresh response.')
37:    t.remember_secret(access);data['access_token']=access
38:    data['access_token_expiration']=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=seconds)).isoformat()
39:    t.atomic_json(self.oauth_path,data)
```

源码显示账号命令可能在到期条件满足时执行 refresh 并写回凭据文件。上述片段是静态读取结果，不是执行轨迹。本轮没有调用这条流程，也没有通过追加账号命令取得新的 HTTP 失败回执。

## 源码 SHA-256 与证据边界

两个既有诊断 job 未记录完整源码文件的 SHA-256；当前可用材料是带原行号的源码摘录。因此：

- 本文件将完整源码 SHA-256 明确记为未采集，不填入猜测值。
- 不将摘录、重新序列化 JSON 或按行拼接的文本摘要冒充完整源码摘要。
- 固定入口的源码确实包含安装清单和文件摘要校验逻辑，但既有输出没有保留清单中的具体摘要值；这不能替代已采集的源码 SHA-256。
- 本次写文档只使用既有 job 返回，没有再次运行账号命令、重新读取凭据或扩大资源扫描。
- Job ID、release 相对路径、原行号及上面的代码片段可用于复核诊断链；它们不构成完整安装镜像的内容固定证明。

## 可修问题的准确表述

已确认可修复的问题是 router 对 HTTP 安全诊断字段的透传缺口。未来若单独实施修复，应采用明确的字段白名单与类型校验，让 HTTP 分支的诊断也能进入 candidate；不应直接转发响应正文、请求头、URL 或原始异常。

本任务只保留可复核根因证据，未实施或测试该修复，未改变既有账号、调度策略或任何运行中的任务。

