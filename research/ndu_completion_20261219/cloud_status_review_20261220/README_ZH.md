# 旧云请求终态核对与一次新的资源发现

## 当前结果

正式 HeptaRuntime `hepta-compute evaluate --accelerator T4 --timeout 600 --json` 已唯一执行并完成，原生进程 succeeded、exit 0。provider 观察完成时间为 **2026-12-21 05:01:05.673768 UTC，即纽约时间 12 月 21 日 00:01:05**，实际资源发现耗时 30.867 秒。六个既有候选中 **0 个 ready**：三个 Colab 候选均为 `AUTH_KEYRING_LOCKED`，三个 Kaggle 候选均为 `HTTP_ERROR`。当前身份没有得到确认，故新的结果没有确认 GPU 配额、eligibility 或 assignment 状态。[完整脱敏结果](FRESH_RESOURCE_EVALUATION.json)

| 范围 | 本次实际观察 | 可据此确定的结论 |
| --- | --- | --- |
| 新资源发现进程 | succeeded / exit 0，完整 1648 字节 stdout、0 字节 stderr | 正式发现命令执行并保存完成 |
| 3 个 Colab 候选 | authenticated=false、ready=false、AUTH_KEYRING_LOCKED | 密钥环门未通过；资源可用性未确认 |
| 3 个 Kaggle 候选 | authenticated=false、ready=false、HTTP_ERROR | 当前探测失败；不能据此把可用配额填为零 |
| 原 v4 训练请求 | 仍缺原业务终态与费用/释放证据 | unknown 保留，不因新发现命令成功而改变 |

发现进程身份为 `1a296f90e77-d253-2579`，唯一 idempotency key 为 `ndu-cloud-status-20261221T0500-resource-evaluate-v1`；没有自动重试或自动轮换账户，也没有分配、提交、释放模型作业。请求参数没有引用原 v4 业务身份。`--timeout 600` 是对候选资源所需任务时长的评估参数；原生 supervisor 的时限另设为 240 秒，本次未触及。

这替代了此前数小时前的资源观察作为最新记录，但没有解释旧 v4 的历史执行。在纽约时间 12 月 20 日 20:17 的旧探测中，三个 Colab 候选曾 authenticated/eligible=true、active_runtime_count=0，之后在 keyring timeout/persistence 检查处被阻断；本次不能沿用那些旧字段。[此前资源观察](PREVIOUS_RESOURCE_OBSERVATION.json)

## 执行范围经过源码核对

先读取了实际安装入口、隔离 bootstrap、compute 路由、当前 Colab management 路由与认证 SDK、两套实际 Kaggle launcher、quota/readiness 实现及 transport，保留完整源码的字节数和 SHA256。顶层 `evaluate` 调用 `probe`，Colab 路径只请求 inventory/readiness，进一步读取 consumption、assignments、subscription 与 runtime specs；Kaggle 路径只请求 quota/readiness、现有登录的身份验证及配额查询。资源创建、模型提交与释放函数不在该调用分支。[源码身份与范围](EVALUATE_SOURCE_REVIEW.json)

认证路径不是严格只读：安装 SDK 可以刷新和持久保存既有登录凭据，或清理旧格式的 token 存储。最初限定“不得改 keyring”的审查阶段因此没有执行；在明确允许官方 SDK 对既有登录进行正常非交互维护之后，才执行上述唯一发现命令。没有读取或输出 token，没有改认证代码或配置，没有新建交互登录，没有把另一个账户用于替代原训练请求。公开投影不包含账户别名、邮箱、主目录、SSH 连接参数、原 endpoint、kernel 身份或启动 nonce。

## 旧业务请求与原生观察进程分别核对

已有研究收据中，能按 provider、业务 request_id 与源码身份对应的 Colab 业务请求共 10 个。9 个已保留 `COLLECTED`，其中 provider run 为 6 个 succeeded、3 个 failed；它们全部满足 `cloud_execution_stopped=true`、`local_only_cancel=false`、release `phase=released`，run 的源码 SHA256 与原 intent 一致，run 和 release 各提交一次。完整业务 ID、provider job ID、源码 SHA256 和原仓库收据文件身份见 [业务清单](HISTORICAL_BUSINESS_REQUESTS.json)。回收成功和模型运行成功在清单中分别记录。

剩余的 `ndu-adapter-train-cbdf-20261219-v4` 仍为 `RECONCILIATION_REQUIRED`、`submit_local=unknown`。原 provision key 是 `hc-3e7ddac0429a22b7d7c7ba4d19e01fbe99e0c632`，训练源 SHA256 是 `e5aaefe5feccaf40b48d37f61f81ae8e3fb18b820c086ccb5026fe33cf9df0d1`。原分配和绑定已确认，但实际更新数、checkpoint、GPU 时间、费用和释放历史仍未确认。

本轮对与 v4 直接关联的六个已有 operator job 做了正式 `process_status` 查询，结果见 [原生状态投影](NATIVE_STATUS_PROJECTION.json)：两个 observer 分别 failed/exit 2 与 succeeded/exit 0；两个 collector 为 `retired_unobserved`，只确认原启动 fence、历史效果仍 unknown；一个 controller observer 状态读取 SSH deadline 超时；原 inventory helper 的 job 目录不存在。这两次读取失败均未自动重试，也不解释为历史从未执行。

两个 observer 的日志完整重新读至 EOF，hex 字节、文本、长度、游标及 SHA256 一致。其中 5524 字节成功观察日志记录的是 **12 月 20 日 12:44 UTC 当时** assignment 列表和原 endpoint 匹配数量均为零。该历史观察没有确认原训练从未执行或已由本任务释放。本次把旧日志完整读回来，没有把它改写为新的 provider 状态。

## 证据保留与未解决事项

此目录只保存可公开的字段投影与说明；每份投影明确其时间、业务层级、来源文件身份和含义。完整工具返回、原生启动回执、stdout/stderr 原字节、所读源码以及原始私有路径均在任务原件目录保留，由根任务统一归档。公开 JSON 是派生表示，不冒充逐字节原工具返回；SHA256 绑定了对应原件。

已完成的是九个旧业务终态的归并与一致性核对、v4 已有观察进程的回读，以及一次新的正式资源发现。仍未解决的是 v4 的原始执行/释放历史，以及当前云资源发现被密钥环或 HTTP 错误阻断的原因。这里没有把查询成功写成训练成功，没有对缺失成本填零，也没有用新请求覆盖原 v4 身份。
