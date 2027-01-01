# R5 唯一请求：观测待恢复

冻结科学源：`a0f26b0d7d3348697b6d3c2f37f0d4451416f6e7`。此记录对应唯一请求 `hcsn-nonnegative-posterior-a0f26b0d-20261231-colab-v1`，是截至 2026-12-31 10:59:57 UTC 的历史观察快照，**不是科学结果**。后续若恢复，须另保留终态，不能覆盖这次缺失观察。

## 已核实与尚未核实

Fresh Colab 复核曾给出一个普通 CPU 可用槽位；Kaggle 三个账户均返回 HTTP 401。正式 plan 核对同一 runner SHA256 `1335db9103adac27f99cb8ae384268d66b0e33a1034fd4f449b71186d9048026` 后，仅提交一次。

原 provider job 为 `d6274ae5-16fd-4f44-bc77-5d26193f0a6a`。控制器 execute 进程正常退出，但返回 `RECONCILIATION_REQUIRED`，不能据退出码 0 断言科学完成。原任务只读账本显示 `submit_attempts=1`；dispatch 后首次观察错误为 `RuntimeError`，后续正式 status 缺少远端 `status.json`，返回 `FileNotFoundError`。该任务的本地 iopub 文件不存在。

官方 collect 返回 `REMOTE_COMPLETION_UNCONFIRMED`。没有取得原科学 ZIP、solver 状态、F32 字段、对偶/Farkas 或独立 checker。因此实际 LP/核心执行次数均记为 **null / 未知**，不能填写 2 或 0，也不能将其称为数学不可行、超预算失败或成功编辑。

官方 manage reconcile 同时确认此 key 的 runtime、kernel 均归该请求持有，分别提交 1 次，状态仍为 `bound`。**尚未确认终止和释放**。缺文件本身不证明历史执行未发生。

## 保持的边界

冻结任务仍是两个表示各至多一个 LP、原 354 条 TRAIN 约束、旧 24 列权重逐位锁定、12 个非负反对称 q residual、预算 4。没有修改科学源、目标、RMS、solver 或门；没有读取旧验证集、换 seed、过滤重放、再拟合或另发 ROG 科学回退。

科学预算仍为主程序 90 秒、独审 90 秒、合计 180 秒、外监督 240 秒、单 CPU、包装器与唯一 worker 合计软 AS 1 GiB。它们是已提交源的固定条件；在原终态回执缺失时，不把它们说成已实测执行完毕。

后续只恢复原 request 的 inspect/collect。不得因状态未知重放 payload，也不得改账本、运行器、dispatcher 或释放其他任务。此次收集失败与此前 R4 的真实科学失败分开；原 R4 结果保持不变。

可机读、已去除账户身份和会话地址的记录为 [PENDING_EXECUTION_V1.json](results/PENDING_EXECUTION_V1.json)。完整原控制回执保留在授权 runtime 的原 durable process 身份下。该文件披露控制记录的筛选范围，不冒称是未删节的原 provider 回执。
