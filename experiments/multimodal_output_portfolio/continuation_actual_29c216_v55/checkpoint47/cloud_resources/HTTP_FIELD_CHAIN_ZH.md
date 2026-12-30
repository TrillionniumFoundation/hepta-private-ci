# 当前 Kaggle HTTP 错误字段链与一次正式诊断请求

## 已取得的事实

根实际 `hepta-compute evaluate --accelerator cpu --timeout 16200 --json` 的 job 为 `1a2c73b88ee-49c7-22fe4`，exit 0；完整 stdout 为 2,329 B，SHA256 `70ac36514f301780771fd89dc8ec14197f3609fc290602283e2cb7d9fdadf90a`。三个 Colab 账号在该次观察中 ready=true、active_runtime_count=0；三个 Kaggle 账号均只有 HTTP_ERROR。该回执没有 HTTP 状态、RPC 动作或服务端错误类型，不能将本次错误直接写为 401、权限缺失或协议不匹配。

公开现役源码的完整原字和 H read_multiple_files/file_info 原封套位于本目录 `current_source/`、`originals/`，逐文件 SHA、版本和原封套关联位于 `CURRENT_SOURCE_READSET.json`。没有读取凭据、账户配置正文、keyring、运行时数据库。

## 字段在哪一层丢失

以下路径的共同远端前缀是 `/home/qian-qi/.hepta-kaggle-adoption-releases/`。

| 层 | 原文件与位置 | 实际行为 |
| --- | --- | --- |
| HTTP transport | `batch-readiness-diagnostics-29c21622-v2/kaggle_transport.py` 48–50、96–115、287–291 | HTTPError 转成 RemoteError(code=HTTP_ERROR)，`details` 含 `http_status`、`remote_effect_unknown`、`rpc_action`；错误正文最多读 64 KiB，只投影有限 API 状态/权限名，原正文、URL、headers、凭据不返回。 |
| 正式 batch CLI | 同目录 `hepta_kaggle.py` 109、141–143 | `quota` 先 account()，再 quota RPC；AdapterError 原样通过 `as_dict()` 返回已脱敏 details。 |
| compute launcher | `v23-readiness-diagnostics-29c21622-v2/hepta_compute_base.py` 1010–1020 | 非 ok 的 quota/readiness 只把 `details.failure_diagnostic` 交给 public_readiness_failure；HTTPError 的平铺字段没有此键，结果为空 details，最后只抛 HTTP_ERROR。 |
| compute evaluator | 同文件 1197–1223 | Kaggle 先 quota，后 readiness；异常只保留 code 和已通过投影的 failure_diagnostic。因此本次三个 HTTP_ERROR 在 quota 阶段终止，尚未证明运行至 notebook submission-readiness。 |

这不是对现网源码的修改建议或补丁。当前普通网络异常使用另一条 `TRANSPORT_ERROR`/`failure_diagnostic` 分支，不能把它与 HTTPError 字段布局混为一谈。

## 根可审阅的一次正式调用

`NORMAL_KAGGLE_QIQIAN_QUOTA.review_required.json` 为完整 H process_start 参数，350 B，SHA256 `9292461542c61777b1fb09032a66cc24ed204afcdd481fcb2648e678eb417853`。固定 rog、公开 `/home/qian-qi/.local/bin/hepta-kaggle-account`、`["qiqian","batch","quota"]`、180 s、1 GiB、单 CPU 配额、nice 15、新独立 key；不包含 token、账户覆盖、scope 改动、state-dir 覆盖、submit/create、runtime 选择或任意 Python 代码。

该命令与 evaluate 的首个 Kaggle provider 调用同形，但保留正式 batch CLI 的脱敏错误字段。若 HTTP_ERROR 仍发生，完整 stdout 可区分 refresh / introspect / quota，并结合 HTTP status 定位层次；只要服务端没有给出证据，就不进一步宣称缺少何种权限或认证已失效。单账号结果不能自动外推其他两个账号。

`quota` 的账号 loader 可先进行常规 OAuth refresh：公开 `ordinary-account-readiness-diagnostics-29c21622-v2/account_launcher.py` 17–42 在 token 临期时调用正式 refresh RPC，成功后原子更新同一选定账号的凭据。因此此请求不是纯文件只读取证。根已明确该常规刷新属于用户授权的正式 HeptaRuntime 使用范围，但本代理仍只交请求，由根审核派发；不自行调用，不改账号/权限/allowlist，不复制或输出凭据。

原 transport 单 RPC timeout=45 s；此请求最多依次发生一次 refresh、一次 introspect、一次 quota（无自动 HTTP 重放），正常顺序 RPC 上界为 135 s，外层 180 s 仍是有限失败界而非必然成功承诺。若外层结果未知，只按原 key/job 查回，不换 key 反复探测；保留完整 start/status/stdout/stderr/terminal 原件。

## 根随后取得的实际结果

根按完全相同的 350 B normal 唯一派发 job `1a2c74eb2f2-49c7-233b0`，exit 1、complete/durable。完整 stdout 240 B / SHA256 `fe751987fadb594eccce20cd7c7a6ef97007a6aa2df92a89604236a94b671447`，stderr 0；HTTP_ERROR 的具体字段为 rpc_action=refresh、http_status=401、api_error_code=401、api_error_status=UNAUTHENTICATED、remote_effect_unknown=true。完整原件与 bytes_hex 还原结果在 `root_quota_actual/`。这定位了 qiqian 的认证刷新层失败；没有进入 notebook 创建，不外推其它两账号，不再次刷新重试。原 `QUOTA_DIAGNOSTIC_CONTRACT.json` 保留准备时 actual=null 的原意，由独立 READBACK.json 记录此次真实结果。

没有申请云 runtime、借用已有 runtime或科学执行，也没有修改服务源码。官方 loader 的 refresh 尝试与 remote_effect_unknown=true 如实保留；本代理未读取或复制任何凭据正文。
