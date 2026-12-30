# 四模态 NDU 实际资格运输合同 V1

本目录只组装和监督已审资格；不修改 57 份科学源码、模型、目标偏好、H36、预算、阈值、选择规则或权重。组装阶段只做原件读取、SHA-256、逐字复制、压缩和 AST 解析，零候选导入、零原生执行、零神经调用、零训练。实际科学由 runtime 唯一执行，须先获得根代理对完整 RUN 与运输源码的审查。

## 1. 输入与原件

SOURCE_FREEZE_V1 是 bd237009b1c0d552080c0d95e118901d81063a76a41a9c0e1b876017c9e1bada。57 个 canonical 路径依 SOURCE_LOCATIONS 读取，不改变 qualifier 的 parents[4] 仓根约定。15 个真实私有输入保持 1,605,515 B；不得换权重、增添未来原始样本、重取数据或生成替代数据。

原七依赖 manifest 是 01eb8452da59f16fc3c5a34564f5a20795406c6098eaa798da5e464871865965。原生程序是本轮通过资格的 progress_tail_ndu_probe，23,773,000 B，SHA cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4，不能替换为旧有限 DAG 程序。其余六项是精确的 source freeze、原生完整资格、native seal，以及 functional source freeze、完整资格、运行回执。

执行 manifest 仅把七个绝对路径改为独立工作目录中的逐字副本；每件 bytes/SHA 和 native_identity 全部不变。原 manifest 与路径修订单一起保留。ELF 不内嵌公共 Python 源，不 strip、不拆分规避入站限制。

## 2. 已知资源兼容性

本轮 installed-profile 证据逐字绑定 RUN。正式 Colab CPU600 私有入口的单件 4 MiB、总计 8 MiB 和 16 件帽不兼容本次 22 件输入；原生 ELF 单件已超限，且该合同没有实际 aggregate cgroup。账户 ready 不等于本任务合同满足。UNSUBMITTED_PRIVATE_INPUT_MANIFEST 只记录未提交的输入布局，不能被称为正常计划已拒绝或已分配。

ROG 候选固定独立实际输出根。driver 在任何模型进程之前核 /proc/self/cgroup、memory.max 精确等于 2,147,483,648 B、自己确在成员表中；失败即停止。科学后再核相同限额。此门和权威外层执行回执共同支持整树限额，逐进程 AS 单独报告。

## 3. 唯一科学命令

完整 argv 由 RUN 与 packet 冻结，执行 qualify_ndu_joint.py --mode full，传独立 repo、old/video 输入目录、原科学 freeze、执行七依赖 manifest 及其实际 SHA。

允许 1 或 2 个实际 affinity CPU；Torch threads 2、interop 1；科学进程继承 AS soft/hard 均为 2 GiB。内部全阶段 180 秒，子 crash/resume 各最多 60 秒且受父 remaining 限制；原生内部 30 秒 / 10,000,000 work units，外部 45 秒。完整科学树由原样 ff8dcce9 Linux subreaper 限为 240 秒；运输清理、封装时间另记，不能借此增加科学预算。

## 4. 原样执行 A / B / C

A 正常执行，B 在已提交边界真实 exit 74 并由全新进程恢复，C 是已收费的错误版本原生调用。预期原生启动恰 3 次：成功 2、失败 1；恢复调用 0。B 的故意崩溃没有正常 SOURCE_AFTER / ENTRY_RECEIPT，不能因此错误拒绝其保留证据。

顶层门读取 execution_complete、core_functional_passed、两条实际模型路径、3 次调用、0 训练、源与参数/RNG不变等。TAIL 覆盖是独立字段；若实际最优计划未走 TAIL，保留 coverage_complete=false，不修改偏好、不强行选 TAIL、不把覆盖缺口改写为通过。不能声称最优计划必然完成四个独立请求。

## 5. 树停止与失败

薄入口只启动独立 driver，不在 notebook 里修改 rlimit 或成为 subreaper。原样 supervisor 同时处理主进程先退出和子孙仍活，达到内核 ECHILD 后才能读取、hash 或归档科学日志/结果。若无法确认整树静止，只写新的失败清单并拒绝 artifact I/O；外层唯一执行器承担最后停止，不重跑科学。

普通异常的 FAILED、partial JSONL、实际已保存 Tensor 与 owner DB 原件保留。硬 kill / pending 执行不明时不声称能重新确认物理费用，也不免费重放。

## 6. 公私归档

公开包仅包含精确公共源码/声明、固定 42 个结果路径、已静止的四个监督日志、supervisor/cgroup/运输回执。数值 input.tsv、stdout.tsv、stderr.log、NATIVE_RECEIPT 只来自 normal、crash/native、failed 三个明确目录。它们不包含原始模态输入。

所有非白名单结果默认私有，包括 SQLite、state bytes、权重、真实 Tensor、fresh 输入、resume request、16 个 decoder mutant 原文及其完整 observer 快照。公开 Q 只保留已审计的拒绝记录及身份。不得发布 raw provider lease key/token。

ZIP CRC 全检。原 ZIP 保留私有目录，超过 4 MiB 时只作最多 2 MiB 的输出 byte parts，并核重组 SHA；这是输出取证封装，不用于绕过输入帽。总输出帽 96 MiB。封装失败不重跑模型，也不丢弃已完成科学原件。

## 7. 结论边界

这是四个独立真实请求上的固定 completion/holding 偏好及真实 owner 控制资格；不是同一语义 context，不是新的感知质量优势、端到端训练改进或全模态 foundation model 结论。full setup 价值审计与新增 baseline 比较属于后续独立冻结阶段。
