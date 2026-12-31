# 旧48-world诊断的存储执行附录 r2

原协议已在 `1072968eeecc3e8b850efd4ffe71e345740023f0` 发表，SHA为 `8dfc2f101e180eb71d4dd74ba598621f6183ded5576f6e1d010cfb82dde7cd9f`。原唯一r1控制第一次启动同步exit1：在创建runroot、解码模型、派发worker之前，被原25,165,824 B空间门拒绝。原runroot不存在，科学子进程、Actor、图重建、拟合均为0；`PRELAUNCH_FAILURE_R1.json`保留精确工具输出。它不是UNKNOWN，也不被追记成完成或静默重试。

## 唯一改变

本附录注册新唯一执行身份 `e044-v7-terminal-development-local-storage-r2`，runroot为 `/tmp/e044-terminal48-storage-r2`。旧r1不再启动。17份冻结源码（包括协调器）、输入字节、48个已暴露public、三个eta、算术、原动作/PMF双桥、CPU/wall/AS/单文件与完成输出上限、失败停止合同全部不变。**driver源差分为0**。新协议与旧协议的配置差分只允许key、runroot和本存储附录引用；执行前仍需本附录/新协议发布及逐字回读授权。

## 实际存储与保留边界

只读预检 `/tmp` 是独立tmpfs（device39），可用4,362,596,352 B；`/workspace` 是ext4，可用16,748,544 B。完整回执见`STORAGE_PREFLIGHT_R2.json`。tmpfs是临时存储，**不是durable文件系统**；任何数字都是观察时点，启动时原空间门仍重新检查。

六worker的完整压缩raw与聚合输出写入新/tmp目录。沿用代码里的`total_durable_output_bytes`等历史字段名，但在此附录下它们只表示新runroot的完成输出验收门：16MiB，另8MiB空间余量，不升级为临时存储持久性保证。单文件仍硬4MiB；失败时保留已有partial字节和真实exit，不能删raw、换数据或调阈值补成完成。

workspace在启动前以O_EXCL创建并fsync小型authority和唯一launch intent，保存确切argv、协议/源身份；随后保存工具终态和已完成控制收据镜像。镜像只包括START、PIPELINE_RESULT和七个阶段COORDINATOR_RECEIPT，合计上限256KiB，不复制大型raw。完整原件无论成功或失败，结束后立即打包逐成员核验并保存Library，只有Library返回完整file ID/收据后才声称已持久保存。若会话或tmpfs在Library保存前丢失，报告原件缺失和UNKNOWN，不允许重跑科学补造原记录。已有durable intent用于查原任务，不是完整原件已持久化的证明。

这是一项已明确未派发的科学任务在新预注册存储位置上的首次worker执行；不是用原key重派，也不复用任何旧科学结果充当本次诊断。无新远程任务、无生产部署。原r1失败永久保留。
