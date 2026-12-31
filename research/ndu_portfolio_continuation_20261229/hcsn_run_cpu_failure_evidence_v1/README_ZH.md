# HCSN CPU 资格入口的故障证据保留修复

生产入口 tools/hcsn/qualification_20261229/run_cpu.py 已集成一项故障取证修复。17 项标准库夹具在固定候选上全部通过；本次没有执行八个真实科学资格入口，没有调用真实 Torch 模型、训练或原生数值探针。

## 修复了什么

子进程的 stdout 与 stderr 现在直接写入二进制日志文件。正常结束、超时、非零退出和部分写出后失败都保留原始字节。结果 JSON 缺失、格式错误、类型错误或含非有限数时，该 section 失败并保留其原文件；原本独立的后续 section 仍能继续留下各自证据。

入口预先建立失败状态并记录当前阶段及已经完成的源码身份。前置资格、进程创建、运行回执和 Torch unittest 包装发生异常时，外层摘要仍尝试保存已完成进度。SUMMARY.json 使用同目录暂存文件、flush/fsync 和原子替换；保存摘要再次失败时优先保留原始异常。

原有七个子进程入口、Torch 四测试门、两个 CLI 参数、180 秒子进程超时、数值计数和 receipt/binding 条件均保持原样。修改没有重新定义任何科学通过标准。

## 实际验证

唯一夹具执行 H1a2c42ffb70-49c7-1b291 权威退出码为 0，17/17 通过，记录耗时 1.1253008619969478 秒。实际 affinity 为一颗 CPU，逐进程 AS 限额 128 MiB；H 2 GiB 或其他实验的资源声明不适用于此夹具。实际请求的 H 内存为 128 MiB，回执没有将请求值冒称独立观测的进程树内存上限。

夹具覆盖正常二进制日志、真实 toy 超时、坏 JSON、非对象结果、非有限值、缺结果、非零退出、源码哈希失败、前置拒绝及异常、receipt 异常、创建进程失败、摘要 I/O 失败不遮盖原异常、部分失败后继续、Torch runner 包装异常，以及原 renewal 与 binding 门保留。Torch、NumPy 等在该夹具中只是标准库 ModuleType 桩；这不是一次新的数值或模型资格。

候选源码 SHA256 为 0432f6a12e070219bf42f56504ed99c9d5855d3d00b93d0212a259ff3c041dae，测试前后保持一致。独立集成树基于 0994c51b266e705eb1a9a6b07e2168c19358c9ea；just fmt 完成且未改变该候选，也未改动其他已跟踪文件。格式化后没有重复执行已通过的夹具。

## 手动运行夹具

fixture_run_cpu_failures.py 是需要显式提供候选路径的命令式研究夹具，未加入自动测试发现目录。在仓库根目录运行：

    python3 -I -S -B research/ndu_portfolio_continuation_20261229/hcsn_run_cpu_failure_evidence_v1/fixture_run_cpu_failures.py --candidate tools/hcsn/qualification_20261229/run_cpu.py

此命令仅适用于显式夹具验证；生产科学入口仍应遵守其原运行协议。

## 原件与发布前置条件

actual/ 保留原始 RESULT、资源、调用、执行包装、stdout/stderr 和权威任务状态；integration/ 保留源码集成差分、格式日志与回执；source_history/ 保留原生产文件、原 renewal 输入源、当时 AGENTS 与审阅差分。metadata/ 中 SOURCE_CANDIDATE 的 SOURCE_ONLY 状态是原始预运行历史，未被改写；实际执行结论以 actual/RESULT.json 为准。

生产文件唯一允许替换的旧 Git blob 是 3059b6d04504cf6063a60d76027182a98408ce32，对应原源码 SHA256 166b2feebc6f53c9d1f50c02b245d372bfb594ba1a33d7ac8d0a521ca8ca6ffc。发布器逐字核对该前置条件后进行普通 fast-forward，保留并发上游变化。研究证据目录使用全新路径，未把私人数据、权重、SQLite 或原生二进制纳入白名单。

该修复保证的范围是已审的 Python 异常与子进程结果路径。夹具未证明任意断电、存储介质失败或所有外部进程树故障均能完整留证；它也不改变此前科学结果、质量负结果或资源限制。
