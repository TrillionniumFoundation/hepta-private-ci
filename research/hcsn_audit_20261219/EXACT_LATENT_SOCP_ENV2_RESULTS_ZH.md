# Exact-latent SOCP ENV2：原数组独立复核与运行异常恢复

## 结论

冻结面板的 **12 个案例均符合各自预定结果**：6 个候选接受、4 个原始锥问题不可行、2 个输入拒绝。独立原数组审核完成 **1,096 项检查，0 项失败**；172 个被读取的原始源码、结果和依赖文件在审核前后保持相同哈希。审核未调用优化器，未重新执行科学面板。

原驱动程序的最终状态仍是 **exit 1**，其运行完成门为 false。最后一个案例标识 nonorthogonal_Q 的原输入分片和摘要已经落盘，但全局审查分片保存器只接受小写名称，最后一次保存因此抛出异常。第 12 个审查分片、全局审查清单和驱动最终汇总没有产生。独立恢复没有补写原输出目录，也没有把原运行改称 exit 0。

本轮是数学微型资格。one_population_hcsn 使用已冻结 V3 的两事件解析算子；没有数据训练、留出集、模型规模对比或 BP 耗时基准，也没有执行新平稳 QVI 双通道训练。

## 身份与环境

| 对象 | 身份 |
|---|---|
| 数学冻结提交 | 032e6bc920dbe1d3811bfc7d98e325ec35ebd568 |
| 数学 manifest SHA256 | 28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c |
| ENV2 冻结提交 | 3c55c533837ed2e765ff6923cb326d56b4f0bb20 |
| ENV2 manifest SHA256 | 8559eaea282567a3a9a3bcf3fcd6a05bbbd4f18252acc80362021a5a7ccb5371 |
| 唯一 ENV2 科学进程 | 1a28d0b0637-774e-79b9 |
| 独立审查进程 | 1a28d11d3f9-774e-7a13 |
| 原数组归档进程 | 1a28d2139f2-774e-7a90 |

首次环境尝试缺少 cffi，在任何案例开始前失败，原记录已经保全。ENV2 只补齐固定官方 cffi 2.0.0 / pycparser 2.23 wheels，使用新隔离 vendor 和输出目录；原数学协议、案例、阈值、算子和求解器版本保持不变。执行使用 CPython 3.14.4 / Linux x86_64、Clarabel 0.11.1，没有系统安装或 pip 调用。

运行限制是 600 秒、1 CPU、1 GiB，设置 OPENBLAS_NUM_THREADS=1 与 OMP_NUM_THREADS=1。独立审查进程实测一个线程、所见 OpenBLAS 池均为一个线程；这一观测只描述审查进程，原科学进程没有新增追溯性的线程实测。

## 六个接受案例

所有接受案例都使用 α=1，每例只生成一个实际候选。CE 是案例内平均交叉熵；表中值由保存数组独立复算。

| 案例 | CE 初值 | CE 终值 | 最小真实 margin 增益 | 半 slack 最小比例 | 累计预算范数 |
|---|---:|---:|---:|---:|---:|
| scalar_budget_optimum | 0.693147180560 | 0.513015252401 | 0.399999999997 | 0.900332005376 | 0.199999999999 |
| scalar_half_slack_optimum | 0.693147180560 | 0.105360515658 | 2.197224577339 | 0.499999999999391 | 1.098612288670 |
| protected_positive | 0.693147180560 | 0.513015252401 | 0.399999999996 | 0.900332005376 | 0.199999999998 |
| budget_boundary_inward | 0.913015252400 | 0.513015252402 | 0.799999999996 | 0.818730753079 | 0.199999999998 |
| weighted_budget | 0.693147180560 | 0.598138869382 | 0.199999999999812 | 0.950041625042 | 0.199999999999812 |
| one_population_hcsn | 1.386294361120 | 1.298875033316 | 0.098249102109 | 0.912803517471 | 0.249999999998 |

scalar_half_slack_optimum 的保存比例比精确 1/2 小约 6.09×10⁻¹³，依据原冻结 10⁻¹² 浮点容差通过；不能写成浮点实现严格满足比例 ≥1/2。HCSN 案例平均 CE 降低约 0.08741933；这一结果支持微型案例的可实现性，泛化仍未测量。

## 六个负对照

| 案例 | 原结果 | 独立复核内容 |
|---|---|---|
| duplicate_conflict | primal_infeasible | 重复输入的冲突标签；对偶分离与锥条件成立 |
| protected_collision | primal_infeasible | 目标与受保护输入冲突；不可行证据成立 |
| budget_boundary_outward | primal_infeasible | 预算边界向外提升不可行 |
| non_exposed_readout | primal_infeasible | 真类读出行无共同严格 margin 提升方向 |
| current_outside_budget | input_rejected | 初始权重违反累计预算，求解器调用为零 |
| nonorthogonal_Q | input_rejected | Q 非正交归一，求解器调用为零；随后全局审查分片命名失败 |

四个不可行案例保存的对偶分离值均约为 1。整个科学面板只有 10 次求解器调用，恢复、独立审核和归档新增求解器调用均为零。

## 独立审核覆盖

审核器直接读取保存分片，独立组装锥约束矩阵，未导入原编辑器或调用 Clarabel。它验证输入与冻结 fixture、分片哈希与完整清单、S/伪逆/行空间/零空间、真实 latent 实现与 Q 保护、有限步半 slack 盒、累计权重范数、primal/dual/KKT 条件及不可行对偶分离。

每个实际候选的算子输出、logits、类别概率、margin、CE、Armijo 门均重新从保存数组计算。原 HCSN 解析 Jacobian 与已保存中心差分也独立复核。源码、环境、native module 身份以及全部读取文件的前后哈希均一致。

完整记录：[EXACT_LATENT_SOCP_ENV2_INDEPENDENT_RECOVERY.json](EXACT_LATENT_SOCP_ENV2_INDEPENDENT_RECOVERY.json)。报告 SHA256 为 5a1fddc452955a7eaa51beed0c87938dff75c142c0b81527d042741a156876b6。原审核器及其完整来源哈希也包含在原始包中。

## 时间和记账限制

| 保存的时间项 | 秒 |
|---|---:|
| ENV2 源码与环境验证 | 0.001945603 |
| 补充依赖解包及 native import | 0.035916433 |
| 原数学 runner 子进程完整 wall | 0.314219981 |
| ENV2 wrapper 写最终摘要前 wall | 0.354733734 |
| 各案例已保存 artifact_io 阶段合计 | 0.016462345 |
| 各案例已保存 SOCP assembly 阶段合计 | 0.006006286 |
| 各案例已保存 solver setup 阶段合计 | 0.000576810 |
| 各案例已保存 solver solve 阶段合计 | 0.000420737 |
| 独立审查写报告前 wall | 0.069698701 |
| 原数组归档写回执前 wall | 0.023583112 |

子进程 wall 包括导入、案例执行、持久化及最终异常。案例快照保存于各自最终 manifest 之前，所以阶段合计只是局部成本下界；原全局最终账目缺失，不能伪造精确的完整分解，也不能把嵌套阶段再次加到整段 wall。依赖材料取得、源码准备、远程传输和 SSH 读取失败属于另外的工作成本，先前准备记录及本轮控制日志分别保留。这些微型耗时不构成相对于 BP 或其他架构的训练加速结论。

## 原始包和完整性

[exact_latent_socp_env2_raw_and_sources.tar.gz](exact_latent_socp_env2_raw_and_sources.tar.gz)：180,310 bytes，SHA256 为 f9fdedfe5057215e06b4930f06efd222ba5f1d7b343d6cb8510c371b30e659fe。

包内 117 个成员完整保留 **65 个原始 NPZ**：54 个案例分片和 11 个已成功保存的全局审查分片；并保留原案例摘要、协议、异常、wrapper 记录、19 个原数学/导入文件、10 个 ENV2 文件、独立审核源和报告。缺失的第 12 个全局审查分片没有冒充原件加入。

59 个第三方 vendor 文件的二进制载荷不放入此原数组包；完整原路径、尺寸、SHA256、固定官方 wheel 身份和来源仍在包内 manifest、运行环境记录及独立报告中。归档前后再次核对了全部 172 个原文件；本地传输校验固定读取版本、3 个块哈希、全包哈希和所有 116 个列明载荷成员。

完整回执：[EXACT_LATENT_SOCP_ENV2_ARCHIVE_RECEIPT.json](EXACT_LATENT_SOCP_ENV2_ARCHIVE_RECEIPT.json) 和 [EXACT_LATENT_SOCP_ENV2_LOCAL_RETRIEVAL.json](EXACT_LATENT_SOCP_ENV2_LOCAL_RETRIEVAL.json)。

后续 runner 修复使用独立版本，仅把审查分片名转为小写，案例 ID、数学和阈值保持不变。该修复及静态/序列化资格另行记录，不覆盖原冻结源，也不重跑已经完成的 10 次求解。
