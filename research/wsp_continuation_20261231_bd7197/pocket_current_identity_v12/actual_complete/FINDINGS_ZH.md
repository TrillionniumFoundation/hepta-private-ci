# Pocket4 当前训练与 checkpoint 身份复核

## 结论

本轮证据显示，**trainer 服务存活，但没有正在运行的训练任务**。控制器在纽约时间 **2027-01-01 21:22:01** 报告 `RUNNING=0`、`HOLD_NEW_TRAINING_FORWARD_WINDOW`。Root 随后在纽约时间 **21:31:50** 做了唯一一次受限只读观察：PID 3370 的起始身份前后相同，状态为 sleeping，线程数 1，主线程 children 列表为空。该进程实际运行 `historical_training.resident_resource_guard`，argv 指向已知 admission wrapper；wrapper 声明的 original config SHA 与本轮读取的配置原字一致。

这不是全机进程普查，也不是所有候选目录的本轮遍历。本文确认的是已配置父模型、控制器最新登记 child，以及这个已知 trainer 的状态；不据此推断线上 serving 模型或 canonical owner 已经采用该 child。

## 模型实际年龄与原字身份

| 对象 | 创建时刻（America/New_York） | 截至本次进程观察的年龄 | 当前原字结论 |
| --- | --- | --- | --- |
| 配置父模型 resume-real-v3 | 2026-10-06 22:11:42 EDT | 87 天 0 小时 20 分钟 | manifest 15,726 B、adapter 9,572 B 均等于研究固定输入 |
| 最新登记 child 8fe51f… | 2026-11-04 17:17:07 EST | 58 天 4 小时 14 分钟 | manifest 219,353 B、adapter 9,988 B 均等于固定研究 child |

父 adapter SHA 为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`；child adapter SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。四个文件先由 H file-info 读取，再由 Root 的固定路径观察独立读取字节并核对。读取前后每个已打开文件的 stat 身份相同；不同文件之间仍不构成原子快照。

child 的训练资料截止于 **2026-11-04 17:15:00.959 EST**。已保存的训练日志最后完整 `WORKER_COMPLETED` 标记为 **17:17:07.935 EST**，日志 mtime 为 **17:17:07.938973 EST**。整份日志为 327,716 B；本包只保存最后 65,536 B，首行可能是截断片段。全文 SHA 来自单独 file-info，不能把这个摘要加尾部副本说成已保有整份日志。

控制器仍引用原 job `c216bb…` 与原 `NO_FORWARD_TRIAL / NO_CONTINUOUS_OPEN_WINDOW_FITS` 回执。回执检查时刻为 **2026-11-05 06:52:00.349 EST**，不是本轮新前向试验。该 child 的 future observations 仍为 0；无前向窗口也不等于已经测出性能不佳。

## 当前等待原因与数据边界

已发布的当前 blockers 是可用内存低于 8 GiB、full memory PSI 压力、训练预算与完整前向窗口不能同时容纳。这些是控制器的已发布诊断，本轮没有重跑资源准入或完整主机诊断。

状态明确 `training_data_refresh_performed=false`、`rows_reserved=false`。因此 mature/new-mature 行数保持 **UNKNOWN**，不能从此次等待状态写成 0。

feed 在纽约时间 **21:22:15** 虽报告进程 RUNNING，却同时报告 `CAPTURE_UNAVAILABLE`、当前 segment **16 个 FAILURE / 0 个 QUOTE**、报价不新鲜，以及已知开市失败尚未恢复。本轮没有读取报价载荷，也没有重启 feed、Gateway 或训练服务。

## 任务与收益记录的正确解释

当前任务是未来 300 秒中间价区间的交叉熵 PRICE 训练：原 job 32 个独立训练行，4 epochs、每批 2 行、最多 64 个 PRICE 优化步，固定预算末态 checkpoint。另有最多 40 行、80 步的独立 ACT-only 辅助阶段，其目标是固定父回答是否正确时 ACT 或 ESCALATE；这不授予交易许可。PRICE 还使用同一训练行的条件多分类 Brier 校准。配置明确每个 job 重置 optimizer、从固定 parent 开始；114 个 COMPLETED job 不能解释成 114 次累积更新到当前 parent。

纽约时间 **21:27:29** 的 reward snapshot 包含 **5 条 execution 记录，其中 2 条为行为绑定的 value target**。两条 PnL 记录是五条 execution 记录的子集，不能相加称 7 条独立收益。另 3 条仅为记账观察，没有 model credit。五条全部 `policy_gradient_allowed=false`、`laya_on_policy=false`，其 behavior model ID 均不等于本研究固定父或 child。

这五条记录声明其已报告执行佣金齐备，但整体 `fees_complete=false`；EUR.USD 仍有已提交指令缺少成交或零成交证明。记录还排除 financing、tax 和其他未报告非执行收费。本文不公开金额、订单和账户标识；不把这份新鲜状态的时间当作每条历史收益的发生时间，也不补签完整金融 payoff 或 NDU 误差界。

研究中的固定 64 条已暴露诊断流与上述实时 PRICE/ACT 任务有不同的数据来源、标签时域、保护约束和作用链。离线字段消费者的比较不能直接成为当前 checkpoint 的新金融 holdout，也不能推出真实收益改进。

## 日志定位与保全

确切绝对路径在私有原件中保留。相对已绑定 resident task root 的位置为：

- 控制状态：`control/status.json`；收益状态：`control/rewards-status.json`。
- 原 job：`control/jobs/c216bb…json`；训练日志：`control/logs/c216bb…log`。
- 旧前向回执：`evaluation/c216bb…/no-forward-trial.json`。
- feed 当前状态：`input/status.json`。

只读成本分开记账：本 agent 完成 16 次 purpose-tool H 查询；Root 完成 1 次固定路径只读进程，实际读取 322,675 B、11 次 open 全返回，写 stdout 前 wall 0.003821428 秒、对应 CPU 区间 0.003212104 秒。它们不相加，也不充当整个 H job 的端到端耗时。外部 H 终态为 exit 0、完整持久、terminal confirmed；首次 status 查询的网络错误原样保留，随后完整终态明确。

本轮模型加载、tensor 解码、训练、forward、gradient、RNG、SDK、服务修改和 checkpoint 写入均为 0。私有工具原件是返回对象的 JSON 序列化，未冒称网络 wire 原字。旧 tmpfs 丢失和本地持久副本 ENOSPC 是保管阶段问题，已保留并从留存工具对象恢复，未重读远端或重跑科学。

## 来源

具体原件 bytes/SHA、时间、逐项身份和终态见 `ACTUAL_OBSERVATION.public.json` 与 `INDEPENDENT_SAVED_REVIEW.json`。本轮只利用冻结 v9/v11 源来定位已有文件与解释发布字段，未把历史观察时间替换成当前时间。完整私有保管位置另列 `LIBRARY_CUSTODY.json`。
