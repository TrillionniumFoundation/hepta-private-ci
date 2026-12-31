# Uniformization 32 候选与 9 参考：独立运输协议 V2

状态：SOURCE_ONLY。本文只固定新任务的运输、环境、期限和收取，不把预计输出写成实际通过。原资格 46 个 payload 与 4 个元数据文件逐字复制，原候选六 payload、独立参考和全部历史身份不变。来源为已完成 Trainable42 V2 的运输；逐文件原稿与精确差分另存 history，原源码不覆盖。

## 单次执行与准入

稳定请求为 `ndu-uniformization41-ca8ebade3ce1-v2`。只允许正常 HeptaRuntime Colab public-ml-600s-work1g-art32m-v1 的 plan、正式准入后的一次 execute、同请求 collect 和自有资源正常释放。所有路线合计最多一次科学执行；失败、拒绝、未知均保留，不修改旧 UNKNOWN，不换 key 重跑。无外部数据输入，无凭证嵌入源码。

原科学 CLI 由冻结 q_entry.py 的 AST 交叉核为四项：`--source-root`、`--source-freeze`、`--source-freeze-sha256`、`--output`。固定 Python 3.12；运行前必须逐字核当前 `/usr/bin/python3.12` 与已保留环境观察的二进制 bytes/SHA。该历史环境原件沿用原文件名 TRAINABLE42_ENVIRONMENT.json，不能改写成当前观察。实际不匹配即 0 科学并保留错误，不安装或替换环境。

## 期限、资源和首次异常

单 CPU affinity，科学和 driver 都是 AS 512 MiB。科学单文件 FSIZE 2 MiB；driver 的 ZIP 文件上限 32 MiB。科学 phase 240 秒，每调用 5 秒，41 次各自帽之和 205 秒。科学监督在 260 秒触发终止，含清理的树验收不得超过 270 秒；driver 含最早 public entry、解包、准入、科学、完整归档和末次 stdout flush 后检查，共 285 秒；provider 外层 300 秒。public 解包自身须在 10 秒内返回，科学启动前总已耗时间须小于 15 秒。

原科学 J 为最大 Poisson 索引，J=32 表示最多 33 项，原资格正例合计 153 项。这里不改变 J、M、输入、阈值或参考 K64。没有 NDU 非线性根、模型、native、FD 或 AD 调用。

沿用已审的 `completion_supervisor.py` 原字节和首次异常保存机制。副异常只作诊断；清理仍尽力执行。无 PID 证明时 scientific_process_created 为 null。只在 own 整树达到 ECHILD 后读取原件或归档。cgroup 聚合内存没有证明，不能把 AS 或请求写成聚合已通过。

## 精确科学文件集合与状态

builder 从原 q_contract.py 的字面 POSITIVE_IDS、REJECTION_CODES、CONTROL_NAMES 生成清单，并与原预算 JSON 的完整 normal_names 一致核验，禁止按扩展名泛收。正常科学文件恰为 66 件：16 控制、32 候选原件、9 参考原件和9比较。失败额外只允许 FAILURE.json；全部原始 partial 和失败留存。科学原上限仍是128文件/32MiB/单件2MiB，实际声明正常66或失败至多67，不能将上限改成补跑空间。

32候选先封存输入、原件、64事件前缀并逐字回读，之后才导入9次独立原Q/D/h参考。result_checks 仅检查现成原件的SHA、计数、事件与状态联结，不导入或再次计算候选、参考或矩阵。

科学 PASS 必须对应原 exit 0，且所有原上端覆盖门通过。原参考保守上端未覆盖时，资格正常完成但返回 INCONCLUSIVE/exit 2；运输允许完整封存这个非零科学结论，原 supervisor.passed=false 保留，scientific_passed=false，最终外层仍exit2。它不构成科学通过，不能改次数、degree、误差门或自动补算。异常和 partial 返回原失败，并仍尽力完整收取。

正常科学之外有 CHILD_GATE 和两条科学原 stdout/stderr，得到69个 pre-receipt 原件；RUN_RECEIPT 与 inclusive ARTIFACT_MANIFEST 后总71个 actual 文件。最终成功还要求真实 provider exit0、ECHILD、两ZIP逐成员CRC/SHA、完整集合、实际平台两日志与全部容量回读。任何较早 passed_before_final_exit 都只是暂定字段。

## 原件交付

保留两个 ZIP_STORED 容器 `UNIFORMIZATION41_EVIDENCE_00.zip` 和 `UNIFORMIZATION41_EVIDENCE_01.zip`，另有 `UNIFORMIZATION41_DELIVERY.json`。未使用第二组为合法空ZIP，不伪造科学文件。ZIP各自≤32MiB、总body分组有固定边界；包括 source、RUN、所有原输出、失败、资源与监督。原 worker 文件不因归档删除。

科学32MiB只是科学输出帽；完整actual、静态原件、重复ZIP、delivery、public entry、host输出，以及平台stdout/stderr另见容量表。未来逐文件读回是验收的一部分，ZIP URI本身不代表已解压或校验。

## V2 来源与旧计划

新资格只修 q_entry.py 两个错误路径，将完整 exists 与条件写入放入 Failure.attempt；45 个其它 payload 与候选、参考、66 名单和全部数值门逐字不变。逻辑 V1 schema 与四元数据文件名保留，独立目录及新 SHA 明确区分版本。

V1 已正常 plan，但 execute=0、effects/receipts 为空；原计划与原 PASS 审阅保留，并附 ROOT 更正及 General 新 delta。正式 CLI 没有普通 cancel，保留旧记录并沿正常900秒预约过期/新V2准入，不调用私有 close、不修改 ledger、不处理其它 UNKNOWN。新的 source/RUN 不借用旧计划。

7 个运行运输模块、PUBLIC_ENTRY 模板和容量表沿 V1 原字节；transport_binding 只换新 request 与科学 freeze SHA。builder 只换这些绑定、三个 H 稳定 key 及等待最终授权的说明。实际仍须最后 RUN 门；该 source-only 构建不执行候选、参考或 provider。

## V3：前置文件名包装修正

原 V2 的唯一正式 provider submit 在 load_binding 的 PREREQUISITE_NAME 门失败，未尝试科学启动；81 原件、三份失败控制记录、完整平台日志和只读 713 项验收均保持。该失败不属于数值 INCONCLUSIVE，也不构成 NDU 结果。

本版保留运行端 endsWith .json 的严格门。原 1,910 B Q_ENTRY_REVISION_V2.patch 以 UTF-8 原文连同精确 bytes/SHA256 放入 JSON envelope；新构建器逐字还原该字段并核原身份。旧原 patch 仍在 V2 历史和原失败归档中，不被覆盖。

构建器还把当前 load_binding 的实际文件名谓词独立提取为 AST，并与所应用的谓词逐结构比对；全部 RUN prerequisites 均须通过同一名字域，原 V2 patch 名必须被拒绝。此回归只做元数据检查，不导入候选/参考/科学模块。50 科学源、32+9 调用、所有数值门限、资源帽和监督实现不变。

新 request 为 ndu-uniformization41-ca8ebade3ce1-v3。V1 science 0，V2 原件证明 science 0；跨版本科学调用任务仍最多一次。V3 当前只有源码/metadata BUILD，正式 plan/execute/collect 必须等 ROOT 最终差异门。任何 UNKNOWN 不换 key、不重放。原 V2 provider failed 与新只读验收 succeeded 分别保留。
