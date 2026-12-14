# Colab 原任务恢复与释放说明

初始清理记录截至 `2026-12-14T01:48:57.275324+00:00`；最新单次官方后续核验为 `2026-12-14T02:27:16.610210+00:00`（America/New_York 的 2026-12-13 21:27:16），释放仍未确认。
恢复前需要 owner 在 ROG 的既有桌面会话解锁原登录 keyring；不要求在聊天中发送口令或 token。

## 保留的原始身份

| 项目 | 值 |
|---|---|
| Operator host 别名 | rog |
| Provider / account 别名 | colab / qiqian |
| Router request | hcsn-colab-gpu-smoke-20261213-v1 |
| Provider request / provision key | hc-1ec36174d74ec23ff77f9d0494dcc5c3db91bf2b |
| Router intent digest | c65b579917b9ffa3e2d68456497478cae95237dc491dcd7579343d0101f224de |
| Profile hash | 68a0c1fe02adb4e004b274ba23a9034419ee58e02d701565345247b4abe2e496 |
| 原 smoke adapter job | f02a6cb5-f5d4-4496-9923-231285d0aa9a |
| 已取消 contact adapter job | 38e9de9d-f755-4554-8b27-ab9f88649d34 |

Runtime、kernel、session 的原始绑定与 ownership 证明完整保留于
`colab_smoke_execute.receipt.json` 和 `colab_cleanup.receipt.json`。
不得将原请求改绑到另一个账号、runtime、kernel、session 或 runner。

## 哪些工作已经完成

- 原 smoke 为 `succeeded`，真实 T4 设备与梯度诊断通过，产物及原日志已经官方 collect 验证保留。
- 两次输入传输任务均为 `succeeded`，完整 340175 字节 NPZ 的 SHA 与本地原 fixture 相同。
- Contact job 的两次官方 run 调用都在发起云执行前遇到 `AUTH_KEYRING_LOCKED`；确认
  `submit_attempts=0`、`dispatched_at=null` 后，官方 cancel 返回 `cancelled`、`local_only_cancel=true`。
- Contact 计算没有运行。没有 `cloud_contact_result.json`，不存在 contact PASS 或 FAIL 的科研结论。
- 原 router release 尚未确认；`effects.release.status=unknown`，错误为 `AUTH_KEYRING_LOCKED`。
  控制脚本退出码 0 仅表示它记录完各步结果，不代表 release 成功。

## 解锁后的官方入口

后续核验仍只操作同一原 router request，执行一次 `inspect → collect → inspect`。`collect` 继续返回 `AUTH_KEYRING_LOCKED`，release 为 `unknown`；没有新 cloud job、资源分配、科学执行或自动重试计划。原 receipts 保持不变，完整追加证据见 [colab_cleanup_followup.receipt.json](colab_cleanup_followup.receipt.json)。

在同一 ROG operator 用户下，先读取原请求：

```bash
~/.local/bin/hepta-compute inspect --request-id hcsn-colab-gpu-smoke-20261213-v1
```

再次核对原 ownership、profile、provider request 和 `effects.release`，再由同一请求的官方
collect 入口协调产物与释放；该命令不重新执行科学源码，也不新建 GPU 分配：

```bash
~/.local/bin/hepta-compute collect --request-id hcsn-colab-gpu-smoke-20261213-v1 --max-bytes 65536
```

必须保存新的完整回执，并从原 owned resource 的明确 release / terminal 观察确认释放。
若官方协调仍报告 unknown、需要额外原资源观察或拒绝继续，应保留原状态并按部署管理器
已有接口核验；不能通过改 ledger、删除 binding、伪造 receipt 或创建替代 request 来消除 unknown。
这里没有预先断言解锁后 collect 必定成功。

已经取消的 contact job 不再 run，也不改写为成功。科学诊断只能在释放及可用资源状态明确后，
保留原 fixture、源码 SHA、样本与精度门槛，建立新的清晰实验身份；不能把它冒充原任务的重试结果。

## 控制进程异常的记录

一次清理控制进程 `1a2723b7429-10ced-15a52` 返回 launch_unknown。对其精确 request digest
调用官方 `process_retire_unobserved` 后，得到 `future_original_launch_fenced=true` 和
`retirement_publication_confirmed=true`；历史执行仍为 unknown。
该控制进程不能重放。后续独立核验控制进程 `1a2723cf84b-10ced-15a65` 已确认原 contact
本地取消和原 router release 的上述 unknown 状态。
这些控制进程身份不改变任何原 Colab request 的身份或状态含义。

所有当前证据都在 `colab_*receipt.json`、`colab_gpu_smoke_result.json` 和
`colab_contact_input_manifest.json` 中；没有为等待解锁创建自动轮询或长时间保活任务。
