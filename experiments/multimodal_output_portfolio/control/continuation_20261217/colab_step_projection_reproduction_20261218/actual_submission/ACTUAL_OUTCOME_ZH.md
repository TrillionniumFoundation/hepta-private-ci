# 新 Colab reproduction：原业务请求已提交，科学执行仍未确认

业务 request_id：ndu-generator-step-projection-20261218-reproduction-v1。
冻结 wrapper SHA256：6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866，来源准备提交 6aee2ae5488d5a9a3dedc758c91972127f570bf6。本次是明确的新 reproduction，不是旧 20261216 attempt2 的十九件原数据回收；不得替换旧缺失数据或增加独立 seed 数。

正常 plan 在 2026-12-18T09:10:17Z 返回 PLANNED，qiqian / Colab T4 可用，无分配阻断。原 plan stdout 2457 字节、SHA256 6fa81a1419c978a3b21c767020ab1fb8853c1079ebf8193ac93633eb19e2db21。

唯一 execute 由 H job 1a288720010-774e-4ce0 启动。正常 provider 已确认原 allocation/bind/submit_local，绑定 adapter job a21fb569-6f02-4442-bbbf-7edd99090b06、endpoint gpu-t4-s-ft-usc1f2-35xy718hltmeg、kernel 96691c19-59a3-4131-abaa-b65584dbee0c、session c65e96d6-c201-4e70-b86a-b5467d1a0f0b。run 观察超时后，2026-12-18T09:32:36Z 的原业务状态为 RECONCILIATION_REQUIRED。

外层 CLI 的 exit 0 只表示返回了上述业务记录；不能推断 kernel 已执行科学源码、运行成功或有十九件输出。execute stdout 原件 5424 字节、SHA256 53e034263f5e720dc35a0eba7a863c29a084f6669797c5aedde02c636289ec54。此刻 scientific_execution_observed=false、scientific_completion_observed=false、artifacts_collected=false。

后续均为对同一业务 ID 的正常 inspect，无 execute/allocate 重发。管理 job 1a28876a978-774e-4d0e、1a28882dba0-774e-4d80、1a2888aca7d-774e-4ded 的未知启动已分别用正式 retire_unobserved 接口建立未来启动 fence；它们历史执行仍未知，未声称 business effects reverted 或历史 quiescence。三份原返回在 native 目录。

在新的 authenticated host_health 返回 healthy（1.239 秒）且第三份 fence 确认后，正常 inspect-v4 job 1a2889c6bfa-774e-4eb5 仍返回 launch_unknown。该事实支持管理启动通道仍不稳定；不支持改变 provider 业务状态。没有修改 credentials、router SQLite/锁、runtime profile 或权限来避开这一状态。

正常 inspect 是已读 CLI 对此 adapter 绑定的合法观察路线。源码中 allocation 的 reconcile 分支适用于没有 adapter_job_id 的记录，当前不适用。只有原绑定被正常协议观察为 terminal 且 cloud_execution_stopped=true，才进入 collect 并复核完整原件。当前十九件输出不可记成成功；用户原目标仍开放。
