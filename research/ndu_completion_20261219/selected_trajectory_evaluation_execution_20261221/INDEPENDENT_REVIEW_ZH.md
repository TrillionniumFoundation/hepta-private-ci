# 单轨迹训练后评估候选：独立静态审查

## 结论与范围

对九份科学源及修正后的四份执行源全文只读审阅，核对 11 份 Python 的 AST、候选文件大小与 SHA。发现并反馈了一处事件日志异常可能阻断已创建子进程清理的问题；作者已保留初版并作最小修正，二读未见剩余确定错误。此结论仅指所列固定源码的静态审查，不代表 export、score、进程清理或运行时门禁已实际通过。

本审核没有 import 候选、打开任何 NPZ、读取或哈希目标数组、生成样本、调用模型、运行评分器、创建候选子进程或发送信号。审阅者参与了较早 joint 评估评分器的编写；当前 selected 适配由另一代理编写，本次是分离的源码审读，不能称为完全作者独立的实现验证。

## 固定候选与已纠正问题

科学候选清单 SHA 为 `d562b4263ab186479fb9b4078703c045721ff69cbf1e21ef474a746e8d720922`，九源共 1181 行。原执行清单为 `b4dacfeac2772cdb117c442aea76b8f5826322584b23725604609061af460b3f`；修正版为 `6d5d884d79f4263d3bbfe0863a52e6fa4ae36e392d0b3d471097366999cece10`，四源共 483 行。最终 collect.py 为 `b38ff21ef18eef692bf0a0a2de1633b40adb0ddc5e523a8be94be81a48e52c9f`。

初版 collect.py 的 emit 直接执行 write/flush/fsync。若 Popen 已创建 leader 后日志发生 ENOSPC，Owner 回调抛异常，外层错误处理再次调用 emit 并再次抛出，可直接越过 terminate/reap/ECHILD。信号前的日志回调同样可能阻断 killpg。这不会制造真实成功退出，但会破坏失败路径的正常收尾，不能把初版写成从未有误。

修正版 emit 捕获日志 Exception，在内存锁存失败，避免异常传入 Owner；准备失败时不创建 leader，创建后失败进入既有收尾。末次事件及 journal.close 都纳入最终失败标志，成功 receipt 推迟到日志关闭成功后。内存事件与持久 JSONL 分开记录，日志失败整体返回非零。旧 Owner 字节、科学九源、900 秒等待及两个 5 秒清理窗口均未改变。磁盘无法写入时仍不能保证 RESULT 落盘；上游真实非零退出必须保留。

## 科学合同与隔离

checkpoint_gate 先绑定训练真实 H 终态、顶层完整清单、真实退出收据、collector/stage/science 三层闭合，再解码九个第 600 步参数。它逐 fit 核 600 条更新、1800 条事件、18 个 Adam 时钟、参数身份链、同 seed 初值及固定 normalizer；全局要求 5400 更新、691200 条 π 路径和 12 次完整训练诊断。新 state_identity 使用 shape/dtype/SHA 对象，已与实际生产该字段的源码交叉核对。只要求 changed_parameters 是可训练集合的子集，允许未访问 refiner 保持初值。

export 只接受训练、训练终态、公开输入和 reference 路径，未引入旧评分或验证目标参数。source/reference/输入与完整训练原件首末核验。score 在新 export 的实际退出收据、完整父子清单、全部策略/批次及 source/input 身份闭合后，才读取固定 359 行目标；随后仅复用固定旧 104 成员评分档的 48 组数组，核验旧真实 score 退出和相同 id/label。没有重跑旧模型或依据本轮目标选择检查点、模式、baseline。

`laws.py` 和 `paths.py` 与旧 joint 评估同名文件逐字节相同。本次仍完整读过二者。动态完整律为 STOP/T/TI/I/IT 五段 10/100/100/10/100 叶；TI 图像按新 token j，IT 图像按旧 token i。评分先逐叶计算 correct × (1−weighted MSE)，再按质量乘积求期望；没有把两个边际期望相乘。MAC/实际 STOP/forced STOP 的旧账本保持不变。

实际路径使用独立 generator 实例、batch-one Linear 记录及公开 RNG 配方，返回后才以树进行对照；完整树不决定真实路径动作。部署是预算 mask 后旧 F64 softmax 概率的首 argmax；标准坐标折回误差和 greedy 差异单独记录。它与训练 exp(log_softmax) 的差别以既定容差表达，不声称逐位相同。

## 完整比较库存

| 对象 | 固定数量与组织 |
|---|---|
| 新最终模型 | 3 seed × 3 arm = 9 |
| 新 law 批 | 9 × 6 = 54，359 行按至多 64 行分批 |
| 新实际路径 | 9 × 359 = 3231 |
| 新评分 / 旧评分 | 27 / 48 个 seed-policy-mode 数组 |
| 新 / 旧汇总 | 含 pooled 后 36 / 64 行；类别行 360 / 640 |
| 配对 | 4 seed 组（含 pooled）× 3 arm × 3 mode × 6 baseline = 216 |
| 配对类别 | 216 × 10 = 2160，全部严格正/负/零保留 |
| 训练—开发差距 | 3 seed × 3 arm × 初末 × 2 期望模式 = 36 |

stochastic/greedy 与静态 fixed 期望比较，actual 与静态 actual 样本比较；其他动态 baseline 保持同模式。pooled 在每个输入上分别先平均三个 seed 的左右值，再相减，未把 1077 行当作独立输入。没有 bootstrap、最佳模式或最快轮次选择。初始训练诊断与旧 initial_dynamic 开发值的数值语义差别明确记录；同 generator 的静态反事实也未冒称旧 trained static_T。

## 执行所有权与外部 H0

执行器绑定科学/外层两份 freeze、两个 publication、精确 CPython 身份、允许的参数集合和新输出目录。Owner 沿用 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`：默认 SIGCHLD、实际 sigaction、单线程、同 PID namespace、初始 ECHILD；持有未 reap 的自有 leader，再 group signal、真实 Popen.wait、最终 ECHILD。None 与 ECHILD 区分，未知 live 脱组后代不被假称已清理。

科学 driver 的真实 0、完整 manifest、fsync 和日志关闭后才可形成 EXIT_RECEIPT。该 receipt 明确只覆盖科学 driver，不是尚未退出的 collector。根任务仍须在另一次 score 启动前保存并核验上游 HeptaRuntime 的真实 collector exit 0、完整/durable 终态及原件清单；两阶段没有自动串联。900 秒是 owned driver 等待窗口，1050 秒上游预算另行设置，文件系统 I/O 没有因此变成绝对有界。

本次未执行任何故障注入或科学程序。所有结论仅绑定本目录源码快照、修正原件、静态身份报告和清单。
