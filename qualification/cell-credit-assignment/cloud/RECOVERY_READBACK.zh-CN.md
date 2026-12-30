# HeptaRuntime 云入口：旧任务的只读恢复核对

**本轮恢复了旧 Kaggle 状态查询的完整持久日志，但没有关闭云计算入口 blocker。** 已配置的主机能力、已存在的 `hepta-compute` 文件和旧查询任务的成功退出，都不能证明原云实验已经提交、完成，或当前账户具有读取该 notebook 的权限。

本轮原始工具观察经脱敏整理为 [RECOVERY_READBACK_20261214.json](RECOVERY_READBACK_20261214.json)。文件名沿用原请求的任务日期，实际读取时间单独记录于 `observed_at_utc`。更早的提交与权限证据仍在 [RECONCILIATION.json](RECONCILIATION.json)；此次没有修改原证据，也没有把其时间标成新的 provider 观察。

## 新取得的证据

| 观察 | 实际结果 | 能支持的结论 |
| --- | --- | --- |
| `host_list` / `effective_config` | 成功；7 个配置主机均为 operator，ROG 文件 / 执行能力开关开启 | 运行时仍有已配置的主机入口。能力开关不保证 SSH 稳定、路径可读或云服务权限 |
| ROG `process_list_page` | 第一页返回 `validation_pending=true` 和 pending cursor；按原 cursor 续读后收到源验证时间预算超限错误，无 partial inventory | 按分页契约跟进了同一观察；没有取得完整任务清单，不能推断旧任务不存在 |
| `/home/qian-qi/.local/bin/hepta-compute` 的 `file_info` | 成功：461 bytes，SHA256 `66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef` | 原授权路径存在一个可识别版本的普通文件；尚未读到其执行契约 |
| 同一文件的完整文本读取 | 工具拒绝，返回配置 / 文件 / UTF-8 / 预算相关的合并诊断 | 不能仅凭该通用诊断断言是哪一种原因 |
| 同一文件的固定 version、最多 1 KiB 二进制读取 | SSH helper exit 255，连接关闭 | 本次固定对象的小范围读取也未成功；没有读取 shim 源码或恢复执行协议 |
| 旧状态任务 `1a2734fd4da-10ced-16eef` | 当前 runtime 状态可读，为原任务 `succeeded / exit 0`；完整 stdout 1,485 bytes，EOF，无 stderr | 成功恢复原本地查询记录；不是新一次云服务查询 |
| 旧核对任务 `1a273500d08-10ced-16ef7` | 当前 runtime 状态可读，为原任务 `failed / exit 1`；此次日志读取因 SSH 连接关闭失败 | 旧失败任务身份仍可读，不能据此声称原来的 provider 权限已恢复 |

恢复的原状态日志仍记录 `submission_state=UNKNOWN`、`remote_submission_state=MAY_HAVE_BEEN_SENT`、`identity_verified=false`、`observed_remote=false`，且 `kernel_id`、固定版本和 session 均为空。其旧 submit 错误为 429。此前原账户核对记录的 `kernels.get` 403 保持为历史证据；**本轮没有新查询 provider，因此不能把它改写成当前重新测得的 403，也不能宣称现在权限可用。** 日志中的历史账户认证元数据已从新归档删除，它不能说明当前令牌或权限状态。

## 未解析的原异步读取

根代理此前使用 key `hepta-cell-r2-compute-shim-inspection-20261214-dbbcea-01` 发起只读 `operation_start`，未取得 `operation_id`。当前上下文也没有完整的原 typed arguments。由于相同 key 必须绑定完全相同参数，本轮将它记录为 `UNRESOLVED_IDENTITY`：没有猜测可选预算字段，没有冒用不同 key 重做该后台操作，也没有把它推断为未被服务器接受。

本轮直接进行的文件元数据 / 有界读取和既有任务状态 / 日志读取均为新的只读观察；它们不是对该未知异步操作的恢复证明。没有启动 shell、process 或新的后台 operation，没有提交 Colab / Kaggle 计算，没有修改运行时、账户、远端文件或权限配置。

## 关闭 blocker 仍需什么

首先需要稳定读到当前部署的 compute 执行契约及所要求的账户状态；不能用一个文件名或配置开关代替。其次，原 Kaggle 请求必须取得其真实 SaveKernel 确认，或在原授权账户下读到**原 notebook 的精确执行身份**，核对 source SHA、kernel id、固定版本与 session。仅找到相同源码的 latest notebook，或新建另一个请求，都不能解析原先的未知副作用。

Colab 此次没有取得新的执行契约或 provider 读回，既没有成功证据，也没有据此判定其整体不可用。本轮证据只能把“旧查询记录能否恢复”和“目前哪些只读调用不稳定”说清楚；云训练资源的可用入口仍待恢复，不能用另起一个长实验代替这一核对。
