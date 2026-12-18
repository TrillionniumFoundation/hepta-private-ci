# 原 norm-CUDA Kaggle 请求：只读拒绝原因核验

## 结论

原请求 `hcsn-37ba-norm-cuda-20261207-v1` 的 Kaggle SaveKernel 原始响应明确为：

> Maximum batch GPU session count of 2 reached.

即这次提交遭遇该账户的 **GPU batch 并发 session 上限 2**。不是已证明的源代码错误、训练数值错误或 GPU 小时配额用完。原响应没有给出 HTTP 状态码，不能把它改写成 HTTP 429 或 403。

原事件原件 `events/000004.json` 的 SHA-256 为 `12f9ac3fc5127d8f0ee896cd07bea93116187a6818ed95685c2fcc3f9643a725`。它只有一个 `payload.error`，没有 kernel ID 或 notebook version。

这次核验没有向 Kaggle 发起新的 RPC，没有提交、重提交、账户轮换、取消任务、退休请求或改动远程源码/运行状态，也没有读取凭证内容。只通过 HeptaRuntime 的文件读取查看既有代码、原请求 ledger 和三个不可变事件；本地另存了这些原件及摘要。

## 原始身份与事件顺序

| 字段 | 原始观察 |
|---|---|
| Router 请求 | `hcsn-37ba-norm-cuda-20261207-v1` |
| Provider 请求 | `hc-8b71cbe238395a2cf25e45c9e904371d95a62a9b` |
| 账户 alias | `qiqian` |
| Notebook ref | `alexqipku/hepta-hc-8b71cbe238395a2-2f4014af602c6e2fffb9d3aa` |
| 既有 event 总数 | 5 |
| 原提交意图 | event 3，`2026-12-07T10:48:03.893232+00:00`，RPC `SaveKernel` |
| 原响应 | event 4，`2026-12-07T10:48:07.581038+00:00`，并发 GPU session 达上限 |
| 拒绝记录 | event 5，`2026-12-07T10:48:07.586790+00:00`，`remote_submit_rejected` |
| kernel_id / notebook_version | 均为 null |
| kernel_session_id / identity_verified | null / false |
| submission_state | `UNKNOWN` |
| remote_submission_state | `MAY_HAVE_BEEN_SENT` |
| remote_effect_unknown | true |

前三个当前相关原件分别保存为 `events/000003.json`、`events/000004.json`、`events/000005.json`。读取工具对每个文件提供独立版本标记、大小和整文件 SHA-256，见 `REMOTE_EVENT_MANIFEST.json`。它们不是跨文件原子快照，但事件由原 adapter 使用 exclusive-create 保存，不覆盖既有序号。

远程原 ledger 路径是：

```
/home/qian-qi/.local/state/hepta-kaggle-accounts/qiqian/batch/requests/
  hc-8b71cbe238395a2cf25e45c9e904371d95a62a9b/request.json
```

原请求仅出现一个 `remote_submit_intent`。本次读取没有新建第二次 submit，也没有创建其他账号的替代请求。

随后独立文件指纹读取确认原 `request.json` 为 2,747 bytes、SHA-256 `aa60d5165d9bab3acca7db3e4d0595b30c948ca4e9425bda1af0ca71dda0e866`；安全字段摘录显示 `identity_verified=false`、`kernel_session_id=null`、`remote_state=UNKNOWN`，最后更新时间仍为 `2026-12-07T10:48:07.587766+00:00`。摘录和文件指纹见 `REQUEST_OBSERVATION.json`，没有观察到成功的原执行身份。

## 为何上层只看见 PROVIDER_REJECTED

实际运行 release 为 `/home/qian-qi/.hepta-kaggle-adoption-releases/v12-colab-live-capacity-6660`。

`hepta_compute_base.py:462–477` 的 `safe_receipt` 将 `last_error` 缩减为 `code` 与 `type`，因此 router receipt 不保留底层错误 message。`kaggle_jobs.py:595–600` 则先将完整 SaveKernel 响应写成不可变 `remote_submit_response` 事件，再把 `response.error` 存入原 adapter ledger 的 `last_error.message`。本次通过这一已有证据链找到了具体原因，没有依靠重新执行提交来获取错误。

Router 的 `.local/state/hepta-compute/jobs/<request-hash>/` 只含 source/execution 文件并不代表 router 状态丢失：`hepta_compute_base.py:899–938` 将状态存于 `router.sqlite3` 的 jobs 表。其 adapter 则在自己的 `batch/requests/<provider-request-id>/` 保存 `request.json` 和 events。两种目录承担不同职责。

## 仍未消除的执行身份不确定性

本轮闭合的是 **原拒绝原因**。没有把 provider 拒绝偷换成“已证明原云端对象和版本完全不存在”。

`kaggle_jobs.py:576–580` 在提交前保留 MAY_HAVE_BEEN_SENT；收到业务级 error 后 `597–600` 保持 UNKNOWN。当前回执没有原 kernel ID、version 或 session identity，因此不能证明已运行，也不能证明无任何远程副作用。

原 adapter 的只读观测逻辑边界明确：

- `639–650`：对 UNKNOWN 的普通 status 不进行远端查询，只返回本地 receipt。
- `656–689`：只有发现不含错误且带完整原 ID/version 的 durable SaveKernel receipt，并核对 pinned source 后，才能归为原执行已确认。
- `690–706`：无完整 ACK 时，对原 notebook ref 的 Get 只形成候选观察。404 仍保留 UNKNOWN 且不授权重提交；相同 source 的 latest version 也不足以证明它是原执行。

本次仅审阅了这些现有实现，没有调用 resume 或修改本地/远程 ledger。父代理已有的 inspect 进程 launch_unknown 身份也没有被重建或替代。

## 配额评估为何不构成成功分配证明

`hepta_compute_base.py:1052–1068` 的 Kaggle probe 分别读取剩余 GPU 时长和 notebook 提交前置条件。`1128–1130` 明确输出 `quota_is_allocation_guarantee: false`，并禁止自动账户轮换。因此“29 小时以上余额、submission_ready”与后续 provider 的并发 session 拒绝并不矛盾；资源小时数不能证明当下有并发槽。

当前具体资源 blocker 是原账户在这次 SaveKernel 时的并发 GPU 容量拒绝，加上缺少原执行身份 ACK。没有证据显示这次 GPU 训练已启动或完成。已经本地完成的 moving-boundary 实验与该资源事件分开报告，不再提交其计划云任务。
