# Native renewal 原返回持久化修补

## 结论与精确来源

本包修补固定 main `0ee2e903989acacb471fdb183b163f6d6208fd88` 的
`tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`。
原文件为 16,323 B，SHA256 `ab376777bcba4ec0ebfcb76e96daa890f6d304d39044e8e612817e3149e05342`；
新文件为 29,230 B，SHA256 `48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf`。
基线树为 `676c713ae14facacf6a364e2d0ad8cfb23341744`。完整原件在 `original/`，修订文件及原依赖在 `source/`，唯一运行源差分为 `MINIMAL.patch`。

原问题有一个实际的本地基础设施复现：两个假 native 调用已返回，随后原输出范围门失败。原程序保留 FAILURE 与 traceback，但 `TRAJECTORIES.json` 尚未产生，没有逐调用的请求与原返回持久化前缀。这个复现不调用真实 ELF，也不改变或重判历史科学结果。

修补将逐个标量调用的同步记录放到原数值门之前。两个标量中的第一个返回不再等待第二个调用成功，第二个出错也不会丢掉第一个的原值。14 个预声明基础设施用例已运行一次，全部通过，共 198 个保存的检查、18 次 Python 假标量调用；真实 native 加载、模型、量化、RK4、Torch 比较、H、Git 和原科学重放均为零。

## 逐调用保全顺序

新增 `NativeReturnPrefix` 仅负责记录，不计算科学值。每个输出目录有一个独占创建的 `NATIVE_RETURNS.jsonl`。流程如下：

1. 新目录与 journal 创建后同步目录，写入并 fsync 来源 header。
2. 在标量调用前，先保存其函数名、准确参数、单调 call sequence 和调用位置。请求 fsync 成功才允许调用。
3. native 返回的原 Python `int`，或 Python 层原异常的类型、模块、消息、repr、完整 traceback，先写入并 fsync。
4. 成功的 fsync 才增加 durable records、bytes、outcomes 与链式 SHA。之后才允许原 `int` 转换、第二个标量调用及原科学判断。
5. 原全部数值判断完成后写 terminal，完整流读回验证顺序、请求/返回配对、canonical JSON、全部 bytes/SHA/EOF 与文件身份，关闭 journal 并同步日志，然后才写成功控制。

JSON 整数在 Python 中原样保存，无 JavaScript Number 运输或浮点转换。每条记录有 `sequence` 与 `previous_sha256`；request/outcome 另以 `call_sequence` 相连。调用位置区分 `trajectory/profile/initial/step`、`frozen_service/index` 和 `torch_comparison/dtype/index`。各状态、系数、函数参数及原返回均可定位。

记录上限是 26,000 条、单条 256 KiB、总量 64 MiB，控制文件上限 1 MiB。现有最大流程为 12,852 次标量调用，即 25,706 条 header/request/outcome/terminal 记录。上限是保全容量门，不改变数值误差阈值。若容量或任何保全操作失败，后续调用被禁止，原失败不被替换为成功。

## 失败与实际 normal 的区分

`durable_bytes`、`durable_records` 和 `durable_prefix_sha256` 只描述已经成功 fsync 的前缀。写入成功但 fsync 失败的尾部、半条写入及无法确认的字节保留原状，不删除、不补齐、不计入 ACK。

成功写出失败控制时，`FAILURE.json` 保存原失败 traceback、来源身份、已确认前缀、正在处理的请求，以及实际见到的返回/异常数。它还分开保存收尾和控制写入的次生错误。失败控制本身写不下时，原异常与次生信息输出到原 stderr；源码明确不承诺在不可写文件系统上仍可持久化全部信息。

当第二个调用抛出 Python 异常时，原 `native.calls` 仍遵循旧完整二元组计数，因此可能为零；journal 另如实记录一次已返回和一次异常。不能把旧 counter 当作失败前缀的实际标量返回数。

无法捕获的 C 进程崩溃或 SIGKILL 可能只留下已同步 request。该情况表示调用结果未知，不能制造 returned、terminal 或成功 normal。header/control 的 normal 状态明确标为外部来源；必须由实际执行系统提供终态与完整两流。

若 `QUALIFICATION.json` 已写出但其最终同步或读回失败，文件中可能仍可看到原 `passed: true` 科学字段；此时函数抛出异常，正常终态失败，且不能准入。未来消费者必须合取真实 normal 成功、完整两流、无失败控制、成功控制身份及完整 journal 关闭读回，不能只读单个 passed 字段。`scientific_checks_completed` 也只表示数值判断阶段完成，并非外层 normal 成功证明。

## 数学与调用接口边界

六个常量、原 Q24 状态域、系数域、收缩门、浮点误差门、RK4、量化、控制序列、工作量、Torch 比较及原 ELF 全部保留。`source/` 除该 Python 文件外的六件与 `original/` 逐字相同。没有重编译或替换 native artifact。

CLI 与公开 `qualify(directory, output, source_root=None)` 保持原接口。内部 `NativeRenewal` 构造器新增必需 recorder，`step` 新增必需 `location`；私有 `_qualify` 因新增必需 recorder 而显式要求 `source_root`。所有本文件实际调用点已同时接线。已有两个 explicit-gate 测试走 CLI，完整文件保留；本次独立矩阵验证了同一 `-O` 和已有输出拒绝行为，没有运行该原资格脚本。

`metadata/STATIC_REVIEW.json` 保存首次 30 项静态核对。另提供可重现的 `review_static_ast_v2.py`，只解析 AST，不导入候选：移除明确的 recorder/location 元数据与终态发布位置变化后，全部原科学函数与门结构一致。该只读检查实际通过 49 个谓词。

可重现检查器的 V1 曾遗漏私有 `_qualify` 默认值的上述显式 API 变化，比较失败；原代码、退出 1 和完整 stderr 保留在 `review_static_ast.py`、`static_proof_process_v1/`。V2 仅先核实这个默认值差异再做投影，保存于独立文件和结果路径。修补源码没有因此改动，14 例基础设施矩阵也没有重跑。

本次只闭合 native 标量原返回保全。没有将 Torch 原张量、RK4 中间阶段或整个 400 状态 NDU 图改为逐步保全，也不声明新数值正确性、性能、完整 NDU 资格或生产部署。

## 本地实际基础设施结果

完整入口、原 stdout/stderr 和结果位于 `test_process_control_v1/` 与 `infrastructure_actual_v1/`。矩阵父进程退出 0，实测 1.110153 秒，stdout 88 B、stderr 0 B；内层矩阵报告 1.064841 秒。14 个子测试各自退出 0。子测试中故意制造的 wrapper 失败仍为失败，并保留实际原 stderr；子测试退出 0 仅代表预期故障被正确观察。

| 用例 | 验证的实际行为 |
|---|---|
| B00 | 原版两假返回后门失败，原候选没有持久原返回前缀 |
| F01 | 两假返回成功，每次调用前请求及前一返回已同步 |
| F02 | 两返回后原门失败，两个原返回仍完整保全 |
| F03 | 原始越界整数先保全，再按原门拒绝 |
| F04 | 第一个调用异常，第二个不执行，原异常先保全 |
| F05 | 第二个调用异常，第一个返回保全，部分调用计数独立 |
| F06 | request fsync 失败，零假调用，无错误 ACK |
| F07 | return fsync 失败，阻止第二个调用，保存未确认尾部 |
| F08 | 原异常及异常记录 fsync 双失败，原 cause 与次生异常均保留 |
| F09 | terminal fsync 失败，不发布成功，不把未确认尾部当关闭 |
| F10 | 返回只写入半条后 ENOSPC，保留断尾并阻止后续调用 |
| F11 | 已有输出拒绝，原 sentinel bytes/mtime 不变 |
| F12 | Python `-O` 拒绝，未创建输出、未调用 native |
| F13 | 失败控制 ENOSPC，原失败仍抛出，已关闭 journal 和 stderr 保留 |

测试替换 `_qualify` 为明确标记 `fixture_only` 的假入口；通过 `NativeRenewal.__new__` 注入两个 Python 函数。真实构造器不执行，`ctypes.CDLL` 被拒绝 guard 替换，所有科学计算函数均被禁止调用的 guard 替换。实际 counters 为零，测试前后完整 source/original/tests 身份相同。

预声明父进程 wall 上限 55 秒、CPU 45/50 秒；子进程 wall 20 秒、CPU 15/18 秒；内存 512 MiB。仅一次固定矩阵，没有自动重试。后续 AST 检查和归档读回不属于第二轮基础设施矩阵或科学实验。

## 后续应用

根应先核对 `SOURCE_MANIFEST.json`、差分、两个原门和新保全接口，再将唯一变化文件按正式流程接入。此包未写 Git、未改 index、未修改 main 或任何旧成功/失败目录，也未发 H 请求。

每个 scalar 请求和返回新增 fsync，旧数值资格的实际运行成本尚未测量。旧执行预算不能据本次 18 次假调用被认定充分；未来正式运行应另冻结具体环境、外层预算和实际来源绑定。本交接不更改旧预算，也没有授权或启动新科学资格。
