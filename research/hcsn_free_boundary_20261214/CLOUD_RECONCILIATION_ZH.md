# 原 Colab 资源协调：2026-12-14 后续观察

本文件记录一次新的官方资源状态核验，保留前一天失败回执，不把历史失败改写为成功。

## 结论

原请求 `hcsn-colab-gpu-smoke-20261213-v1` 在本次官方查询中进入
`RETIRED_REMOTE_ABSENT`。官方证据在 UTC 2026-12-14 05:16:32.190335
观察到账号别名 `qiqian` 的 assignment_count=0，原 endpoint 不再处于账号分配中。
因此可以确认观察时原资源不再占用该账号。

这不是一次成功主动释放的回执。历史 release effect 仍保留
`status=unknown / AUTH_KEYRING_LOCKED`；本次 retirement 明确
`remote_mutation_performed=false`。
官方规则同时声明 `original_request_must_not_be_replayed=true`。

## 身份与原始证据

| 项目 | 精确身份 |
|---|---|
| 原 router request | hcsn-colab-gpu-smoke-20261213-v1 |
| 原 provider / provision key | hc-1ec36174d74ec23ff77f9d0494dcc5c3db91bf2b |
| 原 request digest | c65b579917b9ffa3e2d68456497478cae95237dc491dcd7579343d0101f224de |
| 原 profile hash | 68a0c1fe02adb4e004b274ba23a9034419ee58e02d701565345247b4abe2e496 |
| 本次 controller job | 1a272faffb0-10ced-16761 |
| 本次操作 key | hcsn-colab-owned-release-followup-20261214-v1 |
| 本次 controller request digest | 0e86288e22d48f057954f73397dad2cfff6c37467a037d5c9236d0ef07cedf6a |
| 官方 launcher SHA-256 | 66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef |

控制进程结束为 succeeded / exit 0；stdout 28913 字节、stderr 0 字节，
output_complete、output_durable、terminal_publication_confirmed 均为 true。
每次 CLI 输出的原始字节摘要保存在回执中；发布的 JSONL 已由控制进程脱敏。

| 顺序 | UTC 观察时间 | 返回状态 |
|---|---|---|
| inspect | 05:16:36.104453 | RETIRED_REMOTE_ABSENT |
| collect | 05:16:36.224021 | RETIRED_REMOTE_ABSENT |
| inspect | 05:16:36.317748 | RETIRED_REMOTE_ABSENT |

三次操作的请求/账号/摘要保持一致。第一次 inspect 已完成 absence retirement；
后续 collect 没有分配、执行或恢复旧科学任务，最终 inspect 确认同一终态。

## 文件与摘要

- `colab_owned_cleanup_20261214.jsonl`：控制进程完整脱敏 stdout，
  SHA-256 `5cebcf11506a3b2b3eed580f872b5d4faf09eb46d8e7ae43d5696f80a4269026`。
- `colab_owned_cleanup_20261214.receipt.json`：身份、完整步骤与明确解释，
  SHA-256 `0faa51627f178c61277f571b3fbc0c1487a76b8198929467566a521b8fecb1a2`。
- `colab_owned_cleanup_20261214.py`：该控制进程源码，
  SHA-256 `b6e77ceb2d1ca1525489cce822a462e0e9a6028971087941f8cb40e2aaf0bf3e`。
- `colab_official_usage_20261214.jsonl`：当前部署官方
  plan / execute / evaluate / inspect / collect 参数合同。

## 科学结论的边界

本次资源协调新增 GPU 分配数、科研执行数均为 0。
原设备 smoke 的成功仍只属于原矩阵/CDF 诊断。
原 contact job `38e9de9d-f755-4554-8b27-ab9f88649d34`
此前在 submit_attempts=0、未 dispatch 时取消，本次没有重放。

新算子资格检查使用独立 request
`hcsn-contact-tensor-gpu-20261214-v1`、独立 frozen source 和独立结果回执。
其结果必须单独报告，不能反向升级原来未执行的实验。
