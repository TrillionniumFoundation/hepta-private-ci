# R5 保存行分析：未找到单行 Farkas，原 LP 请求仍待恢复

## 本次结果

这份结果属于新增的纯保存记录分析，源码先冻结于 `56294c9774ef14fb0fb5a409c592410b082750a3`，然后仅执行一次。它与冻结于 a0f26b 的原 Colab LP 请求分开。

| 原样保留的项目 | HCSN | EWMA |
|---|---:|---:|
| 原 TRAIN 约束行数 | 354 | 354 |
| 精确 rhs > 0 的行数 | 8 | 8 |
| rhs > 0 且全部 12 个 A_ij ≤ 0 的行数 | 0 | 0 |
| 找到单行 Farkas 见证 | 否 | 否 |
| 原 24 列 parent F32 字节一致 | 是 | 是 |
| 原 48 个 RMS 直接保留 | 是 | 是 |

结果是**没有找到预先指定类型的见证，模型可达性仍未判定**。结果 JSON 中 `restricted_stored_problem_infeasible=false`、`budget_four_infeasible=false` 等是“本次未建立这项证明”的标志；它们不表示已经证明可行。相邻的 `no_witness_does_not_prove_feasible=true` 明确这个范围。

## 精确检查说明了什么

仍使用原存储行的 A_ij = s_i(q_i,j,+ − q_i,j,−)，r_i = μ_i − s_i s0_i。对于 a ≥ 0，若某行 A_i 所有分量均非正而 r_i > 0，则 A_i a ≤ 0 < r_i。这一行就足以证明无预算限制下也不可行。

本次对两表示各扫描完整 354 行，没有满足上述条件的行。8 条需要正 rhs 的行分别至少有一个正投影分量。这意味着逐条看，每条都有一个能增加对应符号分数的 residual 方向；它没有说明同一个非负 a 能同时满足全部保护条件，也没有说明任何这样的 a 会落在预算 4 内。多个行要求的方向和预算可能相互冲突；本单位没有通过其他搜索检验这些问题。

此算法没有调用 linprog，不生成 candidate，不读取失联 LP 的中间状态，没有重新计算任何 q、核心特征或 RMS。所有差、点积和比较均把原 F32/F64 数值转换为精确 Fraction，保留两个输出分别转成有理数之后再相减。NPY 由标准库解码，不导入 NumPy/SciPy/神经模型。

没有见证，因此不存在可宣称通过的“自包含见证重构”。这里的完整扫描是一次实现的结果；原始输入和脚本都归档，可由独立审阅者重新核查。没有把一次脚本自身断言称为另一套独立证明。

## 成本和运行身份

- 保存行分析执行身份：`a56d1976-1d8c-4bc8-967e-2a6f25246183`。
- 包装器身份：`4e729090-ed87-4cef-a534-3139090a7fde`。
- 唯一 H 进程：`1a2cbca4836-13a23-3d04`，durable succeeded / exit 0。
- 平台：ROG 普通 CPU，Python 3.14.4；这是独立记录算术，不是原 Colab LP 回退或补跑。
- 708 条约束行的脚本算术耗时 0.087144 秒，含进程启动的分析耗时 0.164581 秒。固定源/原输入获取准备 23.730337 秒，整个监督任务 23.895400 秒。
- 1 CPU、256 MiB 受限进程组；分析上限 30 秒、外监督 60 秒。包装器/子进程分别观测到的最大 RSS 均为 31,576,064 字节，不能将两者误说成同一时刻的精确合计。
- **0 LP、0 optimizer、0 核心前向、0 filter、0 新 seed、0 留出解码、0 新字段**。两份旧 ZIP 作为完整原输入保存，但本分析只解码协议列出的 TRAIN、父字段、原约束计划与 q 成员。

归档 [STORED_ROW_OBSTRUCTION_V1.zip](results/STORED_ROW_OBSTRUCTION_V1.zip) 大小 1,567,170 字节，SHA256 为 `26d3643ef59d0132e6015702121bd415dd0c7b846458ef53cd7c303d3fdcdc7b`。归档内两份输入、两份冻结来源、JSON 结果和原 stdout/stderr 均原样保留。[STORED_ROW_OBSTRUCTION_ARCHIVE.json](results/STORED_ROW_OBSTRUCTION_ARCHIVE.json) 给出逐成员摘要；发布的二进制 Git blob 身份也与原文件独立计算一致。

## 原 Colab 请求保持未知

唯一原请求仍是 `hcsn-nonnegative-posterior-a0f26b0d-20261231-colab-v1`，原 adapter job 是 `d6274ae5-16fd-4f44-bc77-5d26193f0a6a`。原账本 submit_attempts 为 1，但没有取到科学终态、stdout/stderr 或 artifact。其实际 LP/core 次数保持 null，不能与本次零 LP 分析合并成已执行 2 次或 0 次。

在原 dispatch 后超过已请求外限的观察时间仍无终态时，已授权并调用一次官方原 job cancel。取消意图已持久化；返回仍为 unknown、cloud_execution_stopped=false、cloud_receipt=null，最新 refresh_error 是 ReadTimeout。因此不能断言 marker 成功送达、任务已停止或资源已释放。正常 release 会拒绝 unknown；close-unstarted 需要零 dispatch，故也不适用。未修改 ledger、运行器、dispatcher、profile 或 SSH，未重派科学 payload、未删除产物或强制释放。

取消后的最新观察保存在 [RECOVERY_OBSERVATIONS_V2.json](results/RECOVERY_OBSERVATIONS_V2.json)。此前 [PENDING_EXECUTION_V1.json](results/PENDING_EXECUTION_V1.json) 是保留不覆盖的历史快照。后续只有原请求恢复出正式终态才能继续正常 collect/release；避免重复相同的无信息查询。

原 R4 新数据上的 high-hazard 回退及全部既有失败仍保留。这个零 LP 分析没有修复未见任务保持，没有证明非负 residual 成功，也没有推翻先前允许负系数及旧权重变化的 48 维 TRAIN 可达结果。
