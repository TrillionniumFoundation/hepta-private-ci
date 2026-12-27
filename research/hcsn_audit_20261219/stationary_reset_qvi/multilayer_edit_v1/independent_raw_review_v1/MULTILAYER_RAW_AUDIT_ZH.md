# 三层有限权重编辑：独立原数组审核

## 结论与身份

唯一独立审核完成 **13,113 / 13,113 项检查，0 失败、0 异常**，完整重建原生产者的 **1,706 个门**。全部 **228 个原始 NPZ**、72 份实际网络状态、编辑矩阵、谱和完整诊断均参与审核。恢复目录的 **283 个文件前后 hash 一致**：282 个归档原文件（包括两份静态审阅）加一份成员身份索引。此前 280 的口径不包含两份静态审阅和索引。

这支持固定三层有限编辑实现与保存证据的一致性；不等于终标签训练、泛化或训练速度优势。满秩约束下的零编辑没有被列作非平凡成功。

| 对象 | 冻结身份 |
|---|---|
| 原生产源码提交 | 9f6b39f23341ff44ccf19bbea621586f0fdecd11 |
| 原源码 manifest SHA256 | 6a34125b665ce814428ce9a17484d619a1cffe28ec0f69074ec5126ece6f0e45 |
| 原始归档发布提交 | 3bb88e6ba17436116d129e95606039edd0c512de |
| 原始归档 Git blob | b088d66078d643bc26bc08e9eaffda66abb82248 |
| 原始归档 | 443,217 B；SHA256 06d4acf914494d46400c58931bb4b68ca1da405f6546f7116559f1fe516fbb9c |
| 独立审核源码 SHA256 | f03fcb1649026496e497c07a40dd9cba7a555cc71e0034cfc1928c9969ad6cfa |
| 独立审核 manifest SHA256 | 3ee37266802677294ee121e2ca83de2be1f3c713fc26095db2a3ac0147d208d9 |

原始包位于固定提交的 [multilayer_edit_original_results_v1.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3bb88e6ba17436116d129e95606039edd0c512de/research/hcsn_audit_20261219/stationary_reset_qvi/multilayer_edit_v1/multilayer_edit_original_results_v1.tar.gz)。审核主证据为 [summary.json](results_v1/summary.json)、[all_checks.json](results_v1/all_checks.json)、[reconstructed_producer_gates.json](results_v1/reconstructed_producer_gates.json)、[receipt.json](execution_v1/receipt.json)。

## 方法与独立性

[verify_saved_multilayer.py](verify_saved_multilayer.py)、[AUDIT_PROTOCOL.json](AUDIT_PROTOCOL.json) 在执行前完成 AST/compile 检查，按 [AUDITOR_SOURCE_FREEZE.json](AUDITOR_SOURCE_FREEZE.json) 冻结并保存 Git blobs。编写审核器前已观察原报告、文件结构与部分标量；这是冻结方法的事后证据审核，不是盲测。

审核没有导入被测 library/core/driver，没有调用 SVD、伪逆、线性求解、Lambert W、求根、编辑求解或训练。两个独立核对路径如下。

**80 位初等函数参考。** 从每份保存参数和输入的同一组 binary64 值开始，直接计算
\[
q=Bx+b,\quad v=Dx+d,\quad z=e^q,\quad
\xi=\log[z+\operatorname{expm1}(-z)]-v,
\]
\[
\log P=\log(1+z)-z,\qquad
\eta=\log P-\log[-\operatorname{expm1}(\log P)].
\]
每层重新使用前一层的高精度输出，不复用原生产者的下游 \(q\)。同时在每层保存的传入状态上独立计算局部参考，分开观察本层误差和上游舍入传播。旧 head 也从高精度末层直接计算。保存 **72 个完整网络参考、216 个局部层参考、10,944 次 cell 初等计算**的 float64 对照、80 位字符串和误差。80 位是工作精度，未作区间认证。

**固定结构的解析矩阵参考。** 本面板 \(X\) 为四个坐标基及负值，\(Q=e_4\)，因此
\[
P_R=\operatorname{diag}(1,1,1,0),\quad S=P_RX,\quad
SS^\top=2P_R,\quad S^\dagger=\tfrac12S^\top.
\]
固定 ridge 参数 \(\gamma=1/4\) 的编辑直接为
\[
R_\gamma=\frac89P_LMP_R.
\]
约束矩阵列正交，奇异值用 \(\sqrt{\operatorname{diag}(A^\top A)}\) 排序核对，不重算 SVD。保存的零空间基另检正交性、核条件和投影恒等式。原目标残差、左投影不兼容分量、受保护输入冲突和原完整目标值全部保留。

所有保存参数、实际状态、辅助预测、差值、参数 hash、case 摘要与全局摘要交叉核对。原 1,706 个门的名称、顺序、状态和数值指标完整重建；13,113 是证据检查总数，不是同样数量的独立科学实验。

## 误差

| 项目 | 最大绝对差 |
|---|---:|
| 全链 80 位参考与保存状态 | \(1.7763568394002505\times10^{-15}\) |
| 保存传入状态上的局部 80 位参考 | \(8.881784197001252\times10^{-16}\) |
| 保护有效时有限 Call 传播公式 | \(1.186550857568136\times10^{-15}\) |
| 保护有效时 risk-logit 变化 | 0 |
| 受保护输入各层通道变化 | 0 |
| 受保护输入旧 head 变化 | 0 |

MP 比较使用预定 \(5\times10^{-12}+5\times10^{-12}|y|\) 门；原网络、代数和非零变化门均未修改。0 是这批保存面板的实际观察，不能外推到任意浮点输入的逐位恒等。所有实数输入下的保护依赖另行陈述的矩阵条件定理。

## 正例与负例

| Case | rank / 零空间维数 | 实际 \(\|R\|_F\) | 原 ridge 解目标值 | 含义 |
|---|---:|---:|---:|---|
| guarded_nontrivial | 3 / 1 | 0.8314794193 | 1.3506944444 | 非零 Call 传至末层；全层 risk 和固定旧 head 保持 |
| risk_only_old_head_changes | 2 / 2 | 0.9749960430 | 0.7673611111 | risk 保持，旧 logits 明显变化 |
| full_rank_guard_forces_zero | 4 / 0 | 0 | 2.90625 | 约束强制零编辑，正确负例 |
| out_of_guard_risk_drift | 原拟合 3 / 1，应用编辑违约 | 0.9702360665 | 1.3506944444（加扰动前） | \(AR\) 最大残差 0.125，下游实际风险漂移与公式失配 |

第四行的目标值属于扰动前 ridge 解，不能当成实际违约编辑的拟合代价。

第一例在 \(t=1\) 的 train 输入上，各层最大 Call 变化约为 \((2/3,1,1)\)，probe 上为 \((5/9,5/6,5/6)\)；三层 risk、\(q\) 与旧 head 均保持。全部预定非零尺度 \(t\in\{1/4,1/2,3/4,1\}\) 都要求每层实际和预测 Call 信号严格超过 \(10^{-3}\)，没有仅以非零权重宣称传播成功。

第二例在 \(t=1\) 的 train 输入上旧 logit 最大变化 **0.22222222222222232**，probe 为 **0.3750000000000002**；对 \(x=e_1\) 独立核对 \(\Delta\ell_{\rm old}=-2t/9\)。这证明保持 risk 与保持旧任务 head 是不同约束。

第三例 \(P_L=0\)，只能 \(R=0\)，原目标残差最大 **0.75**，完整平方目标 **\(93/32=2.90625\)**。第一、第二例目标残差最大也都是 **0.5**。全部门通过不代表所有中间目标已精确达到。

第四例仍有 \(RQ=0\)，但故意破坏 \(AR=0\)。第一层 risk 保持；在 \(x=e_1\) 上下一层 \(\Delta q_1=t/8\)。在 \(t=1\)：

| 输入集 | 下游两层 risk-logit 最大变化 | 下游两层 Call 公式最大失配 |
|---|---|---|
| train | 0.2365324173；0.05290204775 | 0.2205402978；0.2405927007 |
| probe | 0.2957563281；0.06602639982 | 0.2684515368；0.2908497105 |

审核重算该例真实下游网络，没有把保护条件成立时才有效的 \(G_jRx\) 当作真值。它是代数约束违例，不是数值域溢出；受保护输入仍保持，因为 \(RQ=0\) 另行成立。

## 费用与执行

原面板一次执行：4 次 guard、4 次 ridge、12 baseline forward、60 path forward、60 解析预测。原回执与 stdout 核对得到：

| 原运行阶段 | 秒 |
|---|---:|
| guard | 0.0009892870 |
| ridge/SVD 阶段 | 0.0041118810 |
| 72 次实际 forward | 0.0505309110 |
| 解析预测 | 0.0044336750 |
| 代数检查 | 0.0289159910 |
| 原件 I/O，含最终摘要 | 0.3129955570 |
| 内部墙钟，含摘要 | 0.4289247130 |
| controller 墙钟，含启动 | 0.6168569520 |

原进程峰值 RSS **29,097,984 B**。独立审核内部墙钟含摘要 **4.8010220680 s**，controller **5.0414208030 s**，峰值 RSS **42,414,080 B**。Python 3.12.16、NumPy 2.3.5、mpmath 1.3.0，数值线程 1；审核 exit 0，stderr 空，0 次自动重试。

阶段、进程和 controller 时间互相嵌套，不能相加。它们不包含代码准备、恢复、传输、归档与人工审阅，也不是训练吞吐或 BP 时间比较。

## 恢复与范围

未执行的 /tmp 审核草稿在 executor 重建后消失。已发布原始归档按固定 SHA256 恢复，全部 282 原文件一致，随后在 workspace 重建、冻结并唯一执行审核。备用远程只做环境探针，没有另一份审核。静态准备曾把 Path.resolve 错匹配为禁用 solve，改用精确函数名后通过；没有执行审核器，历史保留于 [AUDITOR_STATIC.json](AUDITOR_STATIC.json)。

唯一审核的 87 个结果文件和 controller 回执完整落盘之后，workspace 才报告磁盘空间为 0。没有重跑、删除或改动原数组；本报告和审核归档改写到 /dev/shm 暂存，再立即保存为 Git blobs。

本审核关闭固定三层有限编辑实现的证据一致性问题，仍不覆盖：零 ridge、dual 或近截断阈值几何，多层同时编辑，从终标签产生合适中间目标，一般表征学习与泛化，相同任务费用下的训练优势，以及全部首次通过/折现计数/长期脉冲率保护。独立归档包括完整参考字符串、误差数组、检查与回执；原科学 NPZ 由固定身份的原始归档提供。
