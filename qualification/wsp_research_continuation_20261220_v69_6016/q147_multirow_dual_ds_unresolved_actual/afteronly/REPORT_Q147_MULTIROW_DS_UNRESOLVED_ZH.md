# Q147 多行 D-dual：运行完成，1000 次单纯形迭代后仍未取得可精确化的支持

## 1. 本次结论与执行身份

本次独立请求 `wsp601614-q147-multirow-farkas-20261221-v1` 正常完成，完整输出已保全。它的科学结论是 **UNRESOLVED_NO_ELIGIBLE_SOLE_FLOAT_SUPPORT**：唯一 HiGHS dual-simplex 调用达到预先固定的 1000 次迭代上限，实际返回没有完整乘子向量，所以没有启动 Bareiss 消元、独立有理数伴随核验，也没有得到 O、E 或 D 层的不可行证明。它也没有给出原问题可行的证明。

根节点记录了唯一启动 `339d38 / session 8152` 和终态 `01b2bc / exit 0`。父监督器的 `overall_passed`、`scientific_completed`、`collection_complete` 均为真，`timeout` 与 `unknown_launch_outcome` 均为假；科学结果和入口记录均没有错误或 audit 拒绝。这里的“运行通过”只表示冻结流程及留存要求完成，不能替代目标数学结论。来源：[根工具原件](../root_review/V69_Q147_Multirow_Root_Tool_Originals.json)、[PROCESS](../actual/PROCESS_RECEIPT.json)、[RESULT](../actual/RESULT.json)、[ENTRY](../actual/ENTRY_RESULT.json)。

本次没有新 Q147 末点、RN32 模型工件、Actor、forward、H、B 点积、价值 DP、native 或训练调用；也没有重跑旧 primal LP 或旧同／反法向扫描。[实际完整计数](../actual/COST_AND_COUNTS.json)

## 2. 冻结问题是什么

沿用保存的同一批 18,545 条法向：

- 13,165 条旧活动约束；
- 5,086 条六根恢复计划的新比较约束；
- 原外盒的 147 条下界和 147 条上界。

所有模型、固定 F64 B49、原参数盒、旧 margin、新 strict/weak 意义和原 RN32 cushion 均保持原身份。本次没有修改线性合同，也没有把另一路新世界、表示混叠结果或 Fresh6 纳入它。

用原方向写 \(a_i^\top q\ge c_{D,i}\)，数值提议仅在 D 层构造：

\[
\min_{\lambda\ge0}-c_D^\top\lambda,\qquad
A^\top\lambda=0,\qquad \mathbf1^\top\lambda=1.
\]

保存的旧矩阵是 \(-A\)，将它用于零等式不会改变可行集合。数值数组为 \(148\times18{,}545\)，其中 147 行是法向等式，最后一行是归一化。原 primal 的 \(\tau\) 列不进入这些法向；原 strict 角色在来源与后续精确分层中保留。

O 表示原行为 RHS 和原严格性，E 表示加入可证明储存 cushion 的精确 RHS，D 表示在 E 基础上向保守方向转为实际求解器 F64 的 RHS。数值求解只提出一个支持。若其唯一完整有限返回中全部严格正项形成至多 148 行支持，后续才按冻结顺序做一次精确消元，再从原字重新解码做独立伴随、归一化及 O/E/D 判定；这些步骤不能由近似 LP status 或 tolerance 代替。完整方法及代码：[方法](../preparation/METHOD_SOURCE_ONLY_ZH.md)、[dual_proposer.py](../preparation/source/dual_proposer.py)、[exact_support.py](../preparation/source/exact_support.py)、[verify_farkas.py](../preparation/source/verify_farkas.py)。

上一轮 18,545 行同／反法向扫描没有找到一行或二行障碍，提供了研究多行组合的合理依据；它并不保证更大的支持存在，也不保证原系统可行。

## 3. 唯一真实返回

本次方法固定为 `highs-ds`，`presolve=True`、`maxiter=1000`、`time_limit=20.0`，primal 与 dual tolerance 均为 \(10^{-9}\)，传入 `threads=1`、`random_seed=0\)。实际求解器返回如下，所有字段在支持过滤之前已完整保留。

| 字段 | 保存的实际值 | 解释 |
|---|---:|---|
| `status` | 1 | 达到迭代／时间类限制的 SciPy 状态；实际 message 明确为迭代上限 |
| `success` | false | 未报告成功最优末点 |
| `nit` | 1000 | 此次 dual-simplex 的实际保存迭代计数 |
| `crossover_nit` | 0 | 原返回值；本轮不是 IPM 对照 |
| `x` | null | 没有可供分类的 18,545 维向量 |
| `fun` | null | 没有保存的数值目标值 |
| `con`、`slack` | null | 没有相应返回向量 |
| `eqlin/ineqlin/lower/upper` 的 residual 与 marginals | 全部 null | 不能从缺失值构造或臆测对偶证明 |

实际 message 是：

> Iteration limit reached. (HiGHS Status 14: model_status is Iteration limit reached; primal_status is None)

同一个返回还保留了 `OptimizeWarning`：`threads` 与 `random_seed` 作为未被 SciPy 前端识别的选项被传给 HiGHS。没有删除该警告，也没有把它改写成新的求解失败。实际运行时线程与 fenv 门另外保存于前后 profile；本次未为警告再调参或重投。

没有完整 `x`，所以正、负、零和非有限分类计数都为零，意思是**没有向量被分类**。这不表示求解器给出了全零、全非负或空支持的有效乘子。没有生成 `SOLE_RETURNED_LAMBDA_18545.f64le`，没有使用截断、epsilon、top-k 或另一组支持。来源：[完整返回](../actual/DUAL_SOLVER_RETURN_ORIGINAL.json)、[支持资格记录](../actual/SOLE_DUAL_SUPPORT_SELECTION.json)、[after-only 核验](SAVED_RETURN_COUNTS_AND_COST_REVIEW.json)。

## 4. 实际完成了哪些工作

完整阶段链为 runtime → 来源及身份绑定 → D-dual 数组装配 → 唯一数值调用 → 唯一返回留存。每个阶段均有 ENTER/RETURN，随后正常 TERMINAL。没有精确支持精化或独立有理数核验阶段的 ENTER。[阶段原件](../actual/PHASE_EVENTS.jsonl)

| 实际计数 | 数值 |
|---|---:|
| 原行读取 | 18,545 |
| 从保存矩阵复制的 F64 法向词 | 2,682,897 = 18,251 × 147 |
| 从保存数值 RHS 复制的词 | 18,251 |
| 新装配的盒单位系数及相应 RHS 符号复制 | 各 294 |
| 归一化行系数 | 18,545 |
| 等式矩阵 F64 词 | 2,744,660 |
| 目标数组词／等式 RHS 词 | 18,545 / 148 |
| 完整数值输入数组文件 | 150：148 条等式行 + 目标 + RHS |
| 完整数值输入数组字节 | 22,106,824 |
| 数值求解开始／返回 | 1 / 1 |
| 精确消元／独立伴随核验 | 0 / 0 |

这里的数组装配确实发生，不能写成“纯读取且零计算”；它没有重算 H、模型头或逐行 RN32 reserve。after-only 验证只逐字核这些已保存数组的完整哈希和形状，不再次装配或求解。

来源映射也实际闭合：旧 8,202 个组的 13,452 个成员及新增 4,448 个组的 7,140 个成员绑定到原 CASE 顺序，原 `support_contract.py` 与共同编译器原件都经过完整身份核对。一个旧组涉及多个世界／状态时保留所有成员，不凭 H 相似性或“代表状态”猜来源。由于本次没有选出支持，不能把这些完整元数据绑定说成已定位了某个多行冲突。来源：[BOUND_DUAL_INPUTS](../actual/BOUND_DUAL_INPUTS.json)、[原始数值问题元数据](../actual/DUAL_ACTUAL_PROBLEM.json)、[bind_multirow.py](../preparation/source/bind_multirow.py)。

## 5. 成本：包含读取、装配、失败返回与归档

下表直接整理原保存成本，没有重算数学主体，也没有把已完成工作因结论未决而记为零。

| 边界 | CPU 秒 | wall 秒 |
|---|---:|---:|
| runtime_before_inputs | 1.623901818 | 1.625044727 |
| bind_original_rows_and_identity | 1.003738809 | 1.003284997 |
| dual_input_assembly | 0.392501451 | 0.393928817 |
| sole_dual_solver | 2.046953725 | 2.051197345 |
| sole_return_retention | 0（原计时值） | 0.000690825 |
| 五个命名阶段 CPU 合计 | 5.067095803 | 不把分段 wall 和其它边界混用 |
| worker 整体 | 6.106609528 | 6.113158183 |
| 父监督器 wait4 所见 child | 6.268090 | 另按父进程窗口记录 |
| parent 自 START 后、含归档增量 | 0.906303206 | 7.151720702（包含等 child 的总体窗口） |
| child wait4 + parent 增量 | **7.174393206** | 不将两者 wall 相加 |

worker 整体 CPU 比命名阶段 CPU 多 1.039513725 秒，包含相应阶段外的收尾、第二遍运行时／源核对及终态写入等。返回留存阶段显示 CPU 0 是原计时记录，不能据此宣称返回处理没有工作或免费。parent 的初始／最终 rusage 快照、归档前计时及归档后增量均原样保留；它们采样边界不同，不用归档前快照替代完整费用。

运行时共完成 8,282 次全文件哈希检查、553,528,130 字节，即原 4,141 文件清单的前后两遍。实际 solver 阶段约 2.05 秒 CPU；此次 message 与 `nit=1000` 表明停在预设迭代上限，没有证据称其触及 20 秒 solver 时间上限或 45/46 秒 child 上限。资源没有事后扩大。[成本与计数原件](../actual/COST_AND_COUNTS.json)、[父监督原件](../actual/PROCESS_RECEIPT.json)、[after-only 成本核验](SAVED_RETURN_COUNTS_AND_COST_REVIEW.json)。

## 6. 完整原件与复核范围

归档含 **545 个成员**。父层完整工作区有 **165 个文件、22,586,247 字节**，其中科学目录 163 个文件。after-only 已逐项核对：

1. 整个 ZIP 与父层记录的 SHA-256；
2. ZIP 目录与完整 OUTPUT_MANIFEST 的成员集合、CRC 读取、逐文件原字；
3. 所有留存工作文件与父层 retained_outputs；
4. 科学 OUTPUT_INDEX 与 RESULT/ENTRY 的闭合哈希、complete/fsync 标记；
5. 150 个保存数值输入数组的完整字节和声明形状；
6. 原结果、返回、阶段、计数、成本的相互一致性。

这些核验不导入科学目标、不读取新数据、不解码系数做新的 Farkas 运算、不调用 LP/Actor/DP。

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| 完整 OUTPUTS.zip | 59,013,823 | `e06fe5ef79abbb34fa97f25ecff2ccb2aba6d71e13b46a8a3866c3af1dc07c3c` |
| PROCESS_RECEIPT.json | 30,839 | `ede7c2c62fe3350d1f1b0fbd97c0b5d59d35112ccc9a5989bc4f7fc2acb8bf9c` |
| RESULT.json | 3,858 | `c3ed4cae1d4bea2c32b9ee6ab7476a8b7d94c3ae314ddec4193829f0c72c017d` |
| COMPLETE_BYTE_REVIEW.json | 581 | `d287976c07311ef27f069249454b93e1a6dcc82a9dc4074643ee28cb6166719b` |
| SAVED_RETURN_COUNTS_AND_COST_REVIEW.json | 6,391 | `a03cf19303dc9b091053f6eb71896bda6bfcac943d0e0d8a798ae563916ec6c7` |

完整实际归档与 PROCESS 均已在 Library 成功保存为 version 0，并核验本地身份属性。具体原始响应在 [ACTUAL_LIBRARY_ORIGINAL](ACTUAL_LIBRARY_ORIGINAL.json)，字节与属性核验在 [ACTUAL_LIBRARY_VERIFIED](ACTUAL_LIBRARY_VERIFIED.json)。完整私有矩阵、输入、模型与逐行原字不加入公开文本白名单；公开包保留其完整 pin、方法、源码、执行控制和结果摘要。

- 完整实际 ZIP：`libfile_fde3_f-51e6349fdd088191a87b854e83cd9441_8da960a3c0b48191a74898256d846263`。
- PROCESS：`libfile_fde3_f-b1844340c1f08191a3f4e1470491d5ee_8da960a3c0b48191a74898256d846263`。
- 完整 SOURCE_ONLY 准备包：`libfile_fde3_f-6b20fb3798f08191a8ad7a081b9c8953_8da960a3c0b48191a74898256d846263`；8,562,375 字节，SHA `e09292268869222e4cd19279d0c05a5f060efb9851fdca3395761ab8d5286b12`。

## 7. 这次未决留下什么问题

当前有效结论仍是：固定旧／新／盒线性合同没有被本轮证明可行，也没有被证明不可行。原 primal `status=2`、此前没有一二行障碍、这次 dual 达迭代上限，是三条不同的已保存观察；不能把它们拼成精确 F32 不可行证明。即使以后获得某一层的严格 Farkas 障碍，它首先只约束该层线性合同，仍须区分原 O 与更保守 E/D，不能直接断言完整 Actor、不同参数域、body 编辑或 NDU 都不可修。

根节点后续要求准备同一冻结 D-dual 的独立 `highs-ipm` 加 crossover 方法消融。它是另一个尚未执行的 SOURCE_ONLY 合同，保留本轮 `highs-ds` 的完整负结果与费用，不重发旧 key、不增加本轮 maxiter、不改目标、不更换支持门。IPM 迭代、单纯形迭代及 crossover 的内部工作不同，两个“1000”不能称为等工作量；应固定同样 CPU/wall/内存/一次调用上限，并分别报告原返回 `nit`、`crossover_nit`、完整返回字段及实际费用。官方接口能提供到什么计数层级，须按当前实际 SciPy 原源码另行冻结，不能臆造内部操作计数。

