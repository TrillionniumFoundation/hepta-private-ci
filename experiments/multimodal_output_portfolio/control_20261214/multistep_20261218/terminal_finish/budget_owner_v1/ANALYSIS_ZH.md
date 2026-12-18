# 共享路径预算所有者：实际合约结果

## 结果

源码 [8806759cff956b29004f8f76fea5afb338e25a45](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8806759cff956b29004f8f76fea5afb338e25a45) 与一次执行入口 [76676df5a08715c5fa145f5ad26e2aceb655e216](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/76676df5a08715c5fa145f5ad26e2aceb655e216) 均在执行前发布。逐文件读回与本地执行字节相同。

2026-12-18 11:19:11.132441–11:19:11.732548 UTC（纽约 06:19:11），12 个登记情景实际全部通过。外层 exit=0、未超时，墙钟 0.600046975 秒，程序体墙钟 0.379649878 秒、CPU 0.255054918 秒；没有导入 Torch。5 个绑定源码文件运行前后完全一致。这里的 entry/complete 是受管 callable 与独立 stub 实际进入/返回的计数，不是真实 decoder NFE 或模型性能测量。

## 已解决的实现问题

旧 `TerminalAction` 和 `FixedIntegrator` 的消费状态分别保存在单个包装器实例中；不同包装器可以代表同一条生成路径，但实例状态自身不会共享路径预算。新增 owner 将预算与 path_id 绑定，并让别名、同进程 checkpoint 恢复、模块别名导入和 reload 都访问同一份权威账本。

| 实际情景 | 观测结果 |
| --- | --- |
| 调用前保留终端预算 | cap=4、reserve=2 时，continue allowance=3 被拒绝，独立 stub 进入次数保持 0 |
| 新包装器与浅/深复制 | 两个 continue 后，所有别名均看到 entered=4、剩余=2 |
| 当前 checkpoint 恢复 | 继承 prefix=2，再执行 4 个新增调用后，总 entered=6；恢复没有重置预算 |
| 同状态哈希、旧 revision | 即使输出状态字节未变，旧 checkpoint 与伪造 revision 都在新调用前被拒绝 |
| callable 进入后失败 | entered=2、completed=1、status=failed；已经进入的费用保留 |
| 输出验证在暂存 commit 后失败 | entered=completed=2，状态仍为原状态，路径关闭为 failed |
| 未 commit 或调用未完成 | 已进入费用保留，路径不能再恢复消费 |
| 付费终端和零新增调用终端 | 前者总调用 2；后者继承 prefix=50、新增=0；两者均永久 closed |
| 额外 allowance 越界 | 第三个调用在函数进入之前被拒绝，独立计数保持 2 |
| 两线程争用同一 checkpoint | 实际一个 claimed、一个 rejected，只有一个 stub 调用 |
| 模块别名与 reload | 保留既有路径的费用与 revision |
| 新进程从 JSON checkpoint 恢复 | 明确拒绝；新进程不能通过 checkpoint 自动创建预算 |

完整操作序列保存在 [CASES.jsonl](results_v1/CASES.jsonl)，不是仅保留总通过数。每个情景使用独立 path_id；所有已关闭路径的墓碑继续留在当前进程中。

## 与实际生成器的关系

这一结果给出了部署控制器需要的同进程预算基础：动作必须在执行前 reserve；每个 decoder 分支进入时扣费；成功返回单独记录；输出状态先验证，再在无异常退出时公布。拒绝数值更新并不会退还已经付出的模型调用，终端交付后不能通过另一个包装器再消费同一路径。

真实模型接入仍需把受管 callable 边界放在真实 decoder forward 的入口，并独立对照原 meter 的 entered、completed 与 Linear MAC。将一次 CFG pair 包装成一次调用会低估实际费用；新的适配器必须分别记录两个 decoder 分支。

本 owner 由可信应用管理 path_id、prefix 费用与状态绑定。不同 path_id 是新的明确预算分配，不能用它代表同一路径的免费重开。它未实现跨进程共享或崩溃后的耐久恢复；新进程恢复拒绝是本轮的实际行为。后续需要跨设备执行时，还必须将分配、dispatch 意图、entry/complete 回执、未知执行状态与后端幂等操作写入耐久协议。上述 12 项结果不能代替这项实现。

源程序使用 Python 3.12 过程内锁与注册表。已经通过的 HIA 标量预算 gate 仍负责另一层动作合法性计算；本轮没有把 Python owner 移植到 HIA，也没有重新运行那些原生 gate。
