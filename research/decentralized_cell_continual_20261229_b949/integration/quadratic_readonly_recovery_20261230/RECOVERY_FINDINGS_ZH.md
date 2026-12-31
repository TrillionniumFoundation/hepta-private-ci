# 原 quadratic 请求只读恢复核查

## 结论

原请求 `b949-quadratic-frozen-four-seed-20261230-v1` 的固定 Colab runtime 已无法通过原账户、原 provision key 和原 profile 读取。2026-12-31 02:14:18.208 UTC 完成的正式只读 `run read` 返回 `IntegrityError / fixed_cloud_runtime_no_longer_exists`，退出码为 2；stdout 73 字节完整保留，stderr 为空。这关闭了“原固定 runtime 是否仍在当前账户分配列表中”的未知，但不提供 provider 删除它的原因或准确时间。

原科学结果仍没有经验证的 terminal receipt、artifact manifest 或结果文件。本核查没有重提交、取消、换账户、换 profile、执行科学代码或授予上传重试。原 request / job 的 `submit_attempts` 仍为 1；该字段表示科学运行前的本地调度认领，不能当成已经训练一次。

## 固定身份与实际观察

| 项目 | 原件中的值 |
| --- | --- |
| 原 router request | `b949-quadratic-frozen-four-seed-20261230-v1` |
| 原 adapter job | `15979aa5-556b-4033-a85b-b172a0586c0e` |
| 账户 | `qiqian` |
| 原 provision / submit key | `hc-0f8e8faa240c8324c280b7d11f4694b294752274` |
| 原 endpoint | `m-s-usw1b4-28u0bo6zgeg3i` |
| 原 profile SHA256 | `7a0b9a7f3ca27817e8c3c0d19d1c7d328c37a0480071a8c3dc65d1bccf9acb0c` |
| 原 runner SHA256 | `2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3` |
| inspect07 Runtime job | `1a2c9d3f40f-13a23-2f2`，exit 0，stdout 16168 字节 |
| 本次 inspect-key Runtime job | `1a2c9dfc626-13a23-3b7`，exit 0，stdout 5284 字节 |
| 本次 read stdout Runtime job | `1a2c9e056dc-13a23-3bf`，exit 2，stdout 73 字节 |

三个 Runtime 观察均有完整且持久的终态，均无自动重试、取消、超时或日志截断。它们的退出码只描述观察命令，不是科学任务的退出码。两个新观察请求和原始工具回执在 `evidence/`。

## 原始故障发生在私有输入上传

原 `UPLOAD_ERROR.json` 是原 adapter 当时留下的 2163 字节记录，不是本次重建的异常。它绑定完整原 job / endpoint / kernel / session / code / payload / profile / runner 和私有输入契约。其时间为 2026-12-30 17:44:12.686130512 UTC。

原 1134672 字节 archive 的第 2 个 PUT 块（offset 262144、bytes 262144、marker 2）发生 `requests.exceptions.ConnectionError → urllib3.exceptions.ProtocolError → builtins.TimeoutError`。原网络 connect/read timeout 为 10 / 30 秒。原诊断明确：`remote_effect_outcome=unknown`、`retry_authorized=false`、`scientific_dispatch_authorized=false`。因此不能据此推断该块在远端完全没有写入，也不能重新发该块。

原 178 字节 IOPub 仅包含 `private_inputs_claimed=true` 与 `scientific_child_started=false`。原 78087 字节、56 条 stage prefix 已逐条验证 canonical bytes、record digest、previous digest、连续 sequence、完整 binding，以及 ENTER 与 RETURN/RAISE 配对。第一块 PUT 返回，第二块 PUT 抛出，外层 archive_upload 随后抛出；没有 archive_readback_verify、science_wrapper_execute 或 child_process_created_observed 记录。

## 科学派发边界：不能只靠日志缺项

`reference_sources/` 保存已按安装 manifest SHA256 核对的两份原生产源，只作证据，不导入或执行。

原 `Recorder.call` 在调用操作前尝试记录 ENTER，但 `_emit` 是 best-effort：如果记录器失败，会 disabled 并继续原操作。因此“没有 science_wrapper_execute ENTER”单独不能证明没有派发。

本次使用的是更强的联合证据：已保留的 `archive_upload RAISE` 来自原 `Recorder.call`，该方法记录后原样重新抛出；原 `Engine.run` 只有在 `_stage_private` 正常返回后，才进入紧随其后的 `science_wrapper_execute`。该上传异常直接进入原 catch 与 `_refresh`，跳过科学 wrapper 调用。`upload_private_archive` 只经固定 Contents API 上传，失败后重新抛出，没有另行执行科学代码。故在这份已经绑定、实际记录的原 adapter 控制流中，本次没有到达科学 wrapper 派发；这不是由“没有产物”推出来的模型训练失败，也不是对所有外部行为的全局证明。

## 为何旧 inspect 仍写 ConnectionError

原 `Ledger.problem` 使用 `error_code=COALESCE(error_code, ?)`，特意保留首次使观察不确定的错误。后续 `provider_open` 的 IntegrityError 不会替换最初上传时的 ConnectionError。56 条阶段记录末尾已经记录多次 provider_open / IntegrityError；本次原接口 `run read` 提供了精确公开错误代码。

已审原 `OfficialSDKProvider`：固定 session token 需要刷新时，它使用原账户授权读取 assignments，按原 endpoint 查找；找不到时抛出 `fixed_cloud_runtime_no_longer_exists`。本次错误来自这一原授权路径。没有更换 profile、重新 allocate/bind，或直接导入 SDK 绕过 dispatcher。原 profile、runner 与提交 payload 全部由 `inspect-key` 重新核对。

本地原 router task 目录没有 outputs，原 adapter job 的 artifacts cache 目录也不存在。原 inspect-key 的 manifest 为空、cloud_receipt 为 null。未调用 `hepta-compute collect`，因为已审实现会在成功收集后释放 runtime；本任务只授权观察。也没有对同一个已不存在 runtime 重复 fetch 或循环观察。

## 验证与保留范围

`verify_readback.py` 只解码、保存和核对原始字节，解析 JSON/AST，不 import adapter、资格脚本或科学代码，不连接 provider。实际运行 exit 0，核验 28 个输入证据文件及完整 56 条 stage 链。`VERIFICATION.json` 给出每件原件的字节数、SHA256、Git blob 和完整阶段时间线；`VERIFIER_EXECUTION.json` 保留实际核验回执。

`cloud_execution_stopped=false` 在这里仍不是运行证明。原任务没有可验科学成功或失败终态；恢复结论仅为：通过原固定 runtime 的输出读取已不可用，且没有观察到可复用的已验证本地 artifact cache。任何新的独立执行对象必须另行明确审查和记账，不能更改、重提或覆盖这条原请求，也不能把新的结果回填为原 Colab 任务结果。
