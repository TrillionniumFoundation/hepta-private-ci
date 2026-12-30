# 同一云 request 的后续只读核对

唯一 request：`b949-quadratic-frozen-four-seed-20261230-v1`。科学执行器仍冻结于 `1cc334c71f2557b39644bdf414c53b14d0921904`。没有更换请求、账户、训练输入、候选或协议。

最近实际 inspect_04 的回执时间为 2026-12-30 19:14:37 UTC（纽约 14:14:37）。CLI exit 0 / ok true，但 owner 状态仍是 RECONCILIATION_REQUIRED；远端 observation 为 unknown / ConnectionError，cloud_execution_stopped=false，submit_attempts=1，artifact_manifest 为空。无法由本地时间经过、CLI 成功或已配置 timeout 推断远端完成、停止或未开始。

| 后续正常入口 | 实际结果 | 控制端耗时 |
|---|---|---|
| inspect_02 | 同一 request 仍 unknown / ConnectionError | 4.695324150 秒 |
| collect_02 | exit 2，REMOTE_COMPLETION_UNCONFIRMED，无科学 artifact | 7.869408297 秒 |
| 原账户 evaluate | ACCOUNT_OR_REQUEST_BUSY 短路，未获得新鲜远端 readiness | 0.123141124 秒 |
| inspect_03 | 同一 request，submit_attempts=1，仍无法确认远端完成 | 4.629086051 秒 |
| inspect_04 | 同一 request，submit_attempts=1，仍 unknown / ConnectionError | 5.465025052 秒 |

上述是控制命令耗时，不是训练或模型推理成本。真实 hidden preflight、四 seed 拟合完成数、质量指标、运行秒数及远端费用均保持 null/未知，不填成零或成功。

## 一项回执解释修正

最初 same_binding_readiness.safe.json 将缺失的 identity_digest 与原计划作比较，生成 same_account_identity=false。原返回仅有 ACCOUNT_OR_REQUEST_BUSY，没有 identity_digest；并且请求的账户与原计划一致。same_binding_readiness_interpretation.safe.json 保留该更正：身份比较应为 null，不能据此声称换账户或凭据撤回。原始回执和修正都保留，不覆盖失败记录。

## 执行器重建后的原输入恢复

共享执行器重建后原本地目录消失。已从固定 `deb42739c70f2d02ba140062e737176cae9b0d80` 的 Git blob 恢复同一 28 项白名单；逐项 bytes/SHA256 均匹配，共 1,908,494 B。没有重建权重、替代 seed、重新拟合或增加 hidden/test 使用。

当前本地索引是 `/home/agent/hepta-continuation-20261230/representation/quadratic_original_recovery_20261230_v1/ORIGINAL_INPUT_ABSOLUTE_INDEX.json`，SHA256 为 `0e569cdca8bc358227b5fdcc59ecf017cb533ed9039afb8ea799a1da30bee2fc`；它记录恢复时的绝对路径，并受执行器后续生命周期影响。REHYDRATION_RECEIPT.json 单独记录这次文件恢复，forward=0、fit=0。

原输入阻塞已经解决。云端执行状态与科学结果收取阻塞仍未解决；这份核对不替代被冻结的真实四 seed 执行。

## inspect_04 的本地执行控制与远端状态分别记录

该只读 controller job 的启动已确认。随后 h_process_read 与 h_process_status 均返回 `direct SSH original deadline expired; no automatic retry`，没有确认 supervisor 的最终状态。之后定向读取同一授权任务目录中已经存在的 inspect_04.safe.json 成功：914 B，SHA256 `5e9bea958a1bd26877b71314993fe4037ab675091f583d37029e61f0620939eb`。CLI exit_code=0 来源于这份实际小回执，不能当作 supervisor 或远端训练完成证明。

这里的 h SSH 控制错误与回执内远端 `ConnectionError` 是不同层次的事实。没有因任一不确定状态重投云任务、改 request、轮换账户或修改权限/超时策略。本提交仅保存之前已读到的回执，没有新启动 inspect、fit 或其他实验。
