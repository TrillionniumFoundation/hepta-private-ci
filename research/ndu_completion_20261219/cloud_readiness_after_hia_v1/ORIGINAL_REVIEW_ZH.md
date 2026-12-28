# 三臂 HIA 基准后的官方云 readiness 原始观察

## 结论与范围

本次只沿当前正常 `hepta-compute evaluate` 启动两次独立观察。Colab / qiqian 仍返回 `AUTH_KEYRING_LOCKED`。Kaggle 的 qiqian、sunfo、tomas 三个配置账户均返回 `HTTP_ERROR`，没有 HTTP 状态码或更细的 failure diagnostic。两次 H 都是退出 0、完整持久化、stdout/stderr 双 EOF；这证明观察器完成，不证明云资源就绪。

没有运行 allocate、bind、plan、execute、submit、release、unlock 或修改凭据的命令；没有新增模型、encoder、拟合、科学入口或训练。配置账户列表由正常 Router 读取，不由本次猜测别名或替换路由；没有账户轮换、Tomas 授权借用或 adoption 执行。普通 evaluate 可能按原实现初始化或访问本地 state/lock/观察记录，故不声称进程零写入。

## 新的真实 H

| 项目 | Colab | Kaggle |
| --- | --- | --- |
| Host | rog | rog |
| H job | 1a2ba2d7beb-49c7-2301 | 1a2ba2dc3ea-49c7-2315 |
| 原请求 digest | 710b8de03126bd5d0d8a36c31a9634e298dba9ced73f7bd5bb63829207b38fa3 | 7ff40e5b03ad0df0dcc2bab45d857951f160b758f1f8be41ea245785e532ff7f |
| 固定 key | ndu-cloud-readiness-post-hia-benchmark-colab-282018-v1 | ndu-cloud-readiness-post-hia-benchmark-kaggle-282018-v1 |
| stdout | 466 B / b702c814293f36057a1c94bba286601fb813625f5173e403f22a9fc56e39193a | 926 B / c34a796af34a3f66fcd8f35ec3c46834c9514904b69efcd52ae1dc183a2e7326 |
| stderr | 0 B | 0 B |
| evaluate 原返回 elapsed_seconds | 0.937 | 3.453 |
| 当前 ready | false | 三账户均 false |
| 具体阻断 | AUTH_KEYRING_LOCKED | 三账户均 HTTP_ERROR |

原始观察时间保留在各 stdout 的 `observed_at/completed_at` 字段，作为宿主原返回，不以其替代用户会话的当前日期。H 的 request fingerprint 超过 JavaScript 安全整数范围，原 MCP JSON 文本完整保留；本次不以解析后的该数值作身份键。身份用 job id、稳定 key、完整 args 和原 request digest。

## 入口与来源

已完整恢复既有 provider source bundle `be6b5ede3e080c5fa07ecbd1c156c6b12e97933b`（2,148,381 B，SHA256 `aa1684dc8ebadacff06e50718418f27e46ab7a7f4a5eb34519f7546a7c0ac379`），并逐一核全部 41 个成员。不重新执行其中任何旧 CPU600 task/plan/execute。

本次普通只读文件工具取得现行 launcher 全文：`/home/qian-qi/.local/bin/hepta-compute`，470 B / `bb872d00d0b7139d972d196c0e0059423713bf722ee77c5247d44f21dcb00d85`。其正常入口固定到 sdk-20261109-v1 的 venv Python，使用 `-I -B` 和 v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py 的 `compute` 模式。没有调用其 diagnose-inputs 分支。

当前 bootstrap 全文 4,523 B / `460f386f11e9d3fbc17c018095e80c6fa315fe5e4c77fd8ecdc431b4acd0ddb4`；当前 runtime-files.json 全文 2,355 B / `7bbfd9f861dd2340c0c963c1b6ca68023fd1a87d8d8d241be888a9b6171bf9ed`。manifest 中 base `a320e54d…` 与 adoption `81da653d…` 均接上恢复的完整原源码。原 bootstrap 在 import 前核所有固定 manifest 成员，没有删减身份门。

Colab 请求指定 qiqian；Kaggle 请求不指定 account，因此正常 Router 按已配置账户进行一次整体观察。两请求都为 `--accelerator cpu --timeout 120 --json`。这里的 120 秒是 readiness 所询问的计算需求时长，不代表提交了 120 秒计算。每候选原 provider 子调用的默认超时为 90 秒、至多先后两个观察；外 H 固定 210 秒、512 MiB、CPU 100%、nice 15。两个 H 顺序启动；只读 status/read 最多两并发。

## 原始日志和验证

本包保存两个完整 REQUEST、原始 start/status/read 工具响应、stdout/stderr、当前 launcher/bootstrap/manifest 原文与工具响应、frontend 的首末 file_info、恢复 source pins、审阅源码和 87 项已实际完成的 V8 接合检查。没有重新运行云观察来校验结果。

launcher、bootstrap、frontend 的首末完整 file_info（含 version/metadata/SHA）相同；manifest 完整读的 version/bytes/SHA 与末次 file_info 相同。直接读取安装目录 base.py 的一次 file_info 返回 `INVALID_ARGUMENT`，无元数据；该失败原件保留，不称 source hash 不同，也不称直接读取成功。base 的接合证据是已恢复完整原字、现行 manifest 与正常 bootstrap 的逐成员执行门。

审阅逐项核请求/原 key/原 H 关联、reused=false、无自动重试、H0、complete/durable/terminal、无 timeout/cancel、两流尺寸、hex 与 text 原字一致、空 stderr、无 truncation/error、原公开 schema、各实际账号/阻断，以及来源身份。审阅只是原件与接口核验，不增加科学调用。

## 与历史观察的区别

Root 提供的历史 Colab H `1a2b98cf94d-49c7-16c9` 曾返回 AUTH_KEYRING_LOCKED；历史 Kaggle H `1a2b98f17ce-49c7-16d8` 曾给各账户 HTTP_ERROR。本次有新的 H 身份和完整新日志，阻断类别仍相同。旧结果没有被覆盖或冒充本次结果。

`authenticated=false` 在本实现也是尚未完成正面认证确认时的初值；不能把它单独升级为“账号失效”。Colab 给出了 keyring 锁定阻断，本次未尝试解锁。Kaggle 未给状态码，因此不能推断这次必为旧 401、认证过期、网络故障或任何单一根因。本次没有拿到可靠 eligibility、quota 或 assignment 值；不能沿用先前可用配额/空 runtime 的结论。

## 后续边界

两 provider 当前没有可直接执行新模型任务的 readiness 接受结果。若以后需要处理认证问题，应走各 provider 的原官方授权流程并另记新观察。本次不实施该变更。HIA 三臂基准已独立封存为 `311b4025d82001e4af967944a439822951ff03cd`；此云观察不修改其测量，也不将本地 kernel 加速外推成云端或整体模型吞吐收益。
