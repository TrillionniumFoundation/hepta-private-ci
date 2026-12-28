# Colab v6 固定 runtime 缺失：实际源码与回执诊断

## 结论与边界

本轮失败发生在已安装适配器构造 `OfficialSDKProvider` 时：固定 endpoint 未出现在同一已授权账户的 assignment 清单中。它早于 `Ledger.claim`、远端 runner 和 kernel 执行。实际 SDK 没有把 HTTP 401/403、无效 JSON 或 schema 错误吞成成功空列表的分支，也没有按 CPU 或当前 endpoint 过滤结果。后续官方 inventory 返回 `runtimes=[]`、`assignments_count=0`，账户状态仍为 authorized。[1–4]

这些证据不能确定物理 runtime 因何消失。空清单不区分服务端回收、空闲失效、外部操作或服务端可见性异常；没有读取到删除事件。不要据此写成“已证实被删除”或“已证明空闲超时”。

原 job 现在已由 root 按精确原身份执行本地取消，状态由 queued0 变为 cancelled0，`local_only_cancel=true`，dispatch、worker 与 cloud receipt 字段仍全为 null；同一 job、payload、code、endpoint、kernel、session、remote directory 和创建时间逐项一致。此结论是“未派发排队任务已退役”，不等于“远端进程被杀”。本代理没有调用 provider mutation。[5]

## 触发位置与账户检查

已安装 job release 的 `hepta_colab.py` SHA 为 `906eb5d98e44274c1f2638aa90203293cb11ffc63c919eee7be942ace716f594`。`OfficialSDKProvider.__init__` 在保存的 runtime proxy token 缺失或不足五分钟有效期时，使用经过账户核验的 OAuth 凭据调用 `Client(Prod(), AuthorizedSession(...)).list_assignments()`。只有无法找到与 profile endpoint 完全相同的 assignment，才抛出 `fixed_cloud_runtime_no_longer_exists`。原 stdout 为完整 73 字节，SHA `f6f0caced5bac6cef6907b86d3168750b910b59c9eeac71de17d89c73a97d4b8`。[2,4]

账户 launcher 使用 alias 专属凭据与 provision profile，禁用该路径的旧 token 回退；profile 的账户、state file、endpoint、kernel、client session 与管理 journal 相互核对。provider 还用同一凭据的 tokeninfo 账户结果匹配 profile。实际 inventory、原 create 与 bind 里的账户一致。没有发现此路径将浏览器其他账户的会话隐式替入的代码证据。[1–3]

实际安装 SDK 的三源已完整读回并逐字节核 SHA：

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| client.py | 11772 | 7081d2c9decbc9a4cafb4ab89202c7e7a644f72bd74a7e846bffce5344839a06 |
| runtime.py | 14820 | 33e3daf0e2ccef3cfa94a1283e631f7da45b4310e91dc55de82e4b3cc9f005d0 |
| auth.py | 14145 | e1afbd014ed5cd660186cb5a7a5016592eca4964500054bbabf3b89f20d7dc74 |

它们位于 `/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages/colab_cli/`。`client.py` 的 `ListedAssignments.assignments` 是必需列表；`list_assignments` 直接返回 GET `/tun/m/assignments` 的该字段。`_issue_request` 对非成功 HTTP 抛异常，对 JSON/Pydantic schema 校验失败也抛异常；没有授权失败→空列表回退。空响应也不会成为有效空列表。SDK 自报版本为 `0.1.dev1+gd2d977949`；本结论依据实际安装字节，未声称已完成上游 Git 字节对照。[2]

`runtime.stop(shutdown_kernel=False)` 默认关闭连接，只有显式 true 才请求关闭 kernel；没有默认 unassign 分支。当前错误还未构造该 ColabRuntime。因而不能把这次失败归咎于本轮正常 SDK close 调用了删除。[2,4]

## 管理入口的实际路由

当前 schema2 dispatcher 的 `manage` 选择 `/home/qian-qi/.hepta-colab-releases/private-inputs-process-control-v1/manage_colab.py`，64212 字节、SHA `02d1441298864825d8cba9250393e8be90242a70667fbe334b66cddbc72640a6`。早先 d3b3… 文件属于 job release，不能当成这次 manage 命令的执行源。release map SHA 为 `65f82444a9db032f46ed329b7c1c2bfe61afe5992bff5b2151bbb2aba0174491`。当前 manager 及四个新增 stale-bound helper 原文都已保存。[1]

当前 `readiness()` 在账户核验后返回静态 ready/can_create；它不是固定 runtime 的在线检查。当前 `inventory()` 读取账户、assignment、consumption、eligibility 等信息，不分配 runtime。认证过程中可能正常刷新本地凭据；本代理未读取凭据内容。[1,3]

原 CPU bind 的更新时间至本地 job 创建相隔约 63 分 22 秒。它说明资源在代码恢复和部署期间等待了相当长时间，不能据此推定服务的超时阈值。新执行应先完成所有代码、来源审阅、前驱退役验证及部署，再在同一受控连续流程中创建、绑定和立即启动。[3,6]

## 原任务退役与实际成本

实际 v6 本地归档共 52 条事件；本次逐行重算 canonical JSON 与哈希链，核对终态 SHA，核对 8 个 command result 与各自 receipt、stdout/stderr 原字节。退出码为 `[0,0,0,0,0,0,0,2]`，全部本地进程组已有已知停止回执。最后一条只返回上述固定 runtime 错误，已知成功云任务数为 0。没有复用原 ROG owner0 响应。[4]

源码 `Ledger.request_cancel` 对 queued 分支在事务内写 cancelled；`Engine.cancel` 对 local 返回不构造 provider。本次 root 回执已经实际走完这条语义。`cloud_execution_stopped=false` 是没有云 receipt 的正常结果，不应为了满足某个通用“已杀远端”门而要求它为 true。[5]

v6 supervisor 总 wall 为 13.961346165975556 秒，8 个本地命令 wall 和为 12.601551853120327 秒、CPU 和为 4.898119 秒；后续 inventory/readiness/SDK 定位分别为 11.13264579209499、4.815083228982985、0.01589692709967494 秒，本地取消为 0.7765297729056329 秒。上述嵌套与分开时段保留原口径，没有相加冒充训练耗时或云计算耗时。[3–5]

## 后备资源范围

Colab 的 CPU NONE/STANDARD 实际 eligibility 为 true，只代表资格，不保证下一次分配成功。当前优先方案是一条新登记、一次创建、一次绑定、立即首运行的连续流程，遇失败或 unknown 保留原 key/identity 停止，不自动换资源。[3]

x230 已登记且只读硬件快照成功：i5-3230M、约 7.82 GB 物理内存，观察时约 5.99 GB 可用，无独立加速器。本次没有执行 Python/NumPy 或科学任务。science 已登记 rog/x230 pair，但当前 Colab transport 不可静默替换为 x230。[2]

Kaggle 的账户专属 batch CLI 与对应源码确实存在，具备静态 capabilities、账户 readiness、quota 等入口。本次没有调用 live auth/quota、分配或 notebook 写入，因此只能报告“已发现安装能力”，不能写成“当前已认证可运行”。无需无头登录。[2]

## 证据索引

1. `CLOUD_V6_CURRENT_CONTROL_SOURCE_READBACK.private.json`：当前 manager、四 helper、release map 原始读回。
2. `CLOUD_V6_PROVIDER_AND_FALLBACK_SOURCES.private.json`：实际 SDK 三源、Kaggle 三源、wrapper、注册与 x230 只读结果。
3. `CLOUD_V6_RUNTIME_DIAGNOSIS_01.private.json`：root 三条只读命令及原始 JSON。
4. `PHYSICAL_V6_STOPPED.json`、`PHYSICAL_V6_CLOUD_RUN_STDOUT.json`、`PHYSICAL_V6_ORIGINAL_KEY_OBSERVATION.json`，以及 `physical_v6_complete_actual/physical_ce_transport_run_v6/` 原始归档。
5. `PHYSICAL_V6_ORIGINAL_JOB_CANCEL.json`：root 的实际取消命令及结果。
6. `COLAB_CPU_V2_CREATE_RESULT.private.json`、`COLAB_CPU_V2_BIND_RESULT.private.json`：原资源申请与绑定回执。

所有引用文件的完整绝对路径、字节数、SHA 和本次局部核对结果见同名 JSON。原结果与冻结源均未改写。本报告没有新增模型前向、训练、科学测试或 provider mutation。
