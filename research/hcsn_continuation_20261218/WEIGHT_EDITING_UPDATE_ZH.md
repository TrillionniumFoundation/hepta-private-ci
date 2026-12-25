# 权重编程、直接求解与 HCSN：2026-12-18 更新

## 新的一手证据

12 月 16 日的预印本 [Tool Use and Reasoning are Key to Weight Space Programming
with Open-Weight LLMs](https://arxiv.org/html/2612.27474v1) 评估了 14 个开放权重模型。
作者发现不同任务的可靠性差异很大；外部计算工具与推理预算会影响成功率，部分
任务还使用从 32K 到 128K token 的追加尝试。这是新实验报道，尚未作为已发表
期刊或会议结论使用。它支持把可验证计算交给工具的工程方向，没有证明免梯度的
整体训练成本更低。

11 月的 [Exploring Weight-Space Programming](https://arxiv.org/abs/2611.09382)
同样是预印本，其 16 条编辑轨迹和跨任务迁移实验针对已有模型的适配。它为有语义
的局部权重程序提供参考，不能直接推出从零学会全部表示的复杂度。

已发表的 [A Unified Framework for Model Editing，Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/)
将 ROME 的等式约束与 MEMIT 的最小二乘编辑放在共同的保持/记忆目标下，并提出
批量等式编辑 EMMET。可解的是给定键和修改目标之后的更新问题。

12 月 17 日的 [Beyond Training in Human Activity Recognition](https://arxiv.org/html/2612.29121v1)
比较了 LLM 写入 CNN 权重与监督训练；作者结果没有显示从零权重编程普遍优于
梯度训练。该文采用的 6 通道窗口、数据处理与本仓冻结的 9 通道 subject-disjoint
划分不同，其准确率和时间不能直接拼接到本轮 HAR 表格。作者能源估计也不是
本任务的实测功耗。

这些来源在本轮只用于方法判断，没有把他人的结果写成 Hepta 复现结果。

## 解析单元怎样给直接编辑提供结构

HCSN 的收益在于把某些中间目标变成明确逆问题。例如已经执行的
[控制器辨识](controller_learning/RESULTS_ZH.md) 在已知物理量、冷态和完整边界
观测时恢复 14 个参数；新增[四通道推导](affine_identification/THEORY_ZH.md)在
两次事件子域给出局部物理参数逆解。两者都明确列出输入监督，避免把隐藏目标
的获取从学习问题里消去。

给定固定特征键 K、希望输出变化 R 和正定保持度量 Omega，问题

\[
\min_\Delta\operatorname{tr}(\Delta\Omega\Delta^T),\qquad \Delta K=R
\]

在 K 满列秩时有唯一最小范数解

\[
\Delta=R(K^T\Omega^{-1}K)^{-1}K^T\Omega^{-1}.
\]

证明只需对带矩阵乘子的 Lagrangian 求驻点，再代回等式。若要求严格保持
旧特征子空间 Q，令 Q 的列正交、P=I-QQ^T；最小 Frobenius 范数解为
Delta=R(PK)^dagger，前提是 R=R(PK)^dagger(PK)。旧特征已张满全部输入空间时
P=0，非零更新不可行。把奇异逆替换成任意数值正则不能仍宣称严格满足原约束。

这些式子是条件线性代数，适合读出头、局部控制器和给定目标的校准。隐藏表示
会随更新而变化时，键矩阵也会变化；一次旧键上的精确解不能保证整个非线性网络
仍满足同一约束。原始输入与语义标签也不唯一确定每层 K、R。

## 本轮训练比较具体检验什么

冻结的 [HAR 协议](task_benchmark/protocol_v1.json) 比较四种标签监督模型，另设
固定随机 HCSN 特征上的 ridge。Ridge 没有 backward 调用，学习的是读出；它
不是 LLM 编辑器、EMMET 复现或免 BP 的全表示学习。这样可以直接测量固定解析
特征提供了多少可用信息，以及为改善表示付出的 BP 成本。

模型成本包括其全部训练/验证、特征提取、五项候选解、选择和存储。源恢复、导入、
下载、数据重建和归一化是 seed 共享成本；首次解析资格和云端分配/回收/释放成本
分别保留。首次达到固定验证阈值的实际时间，与完整 40 epoch 时间分别报告，
不会把训练完成后选中的某个 epoch 当作已经实施过的早停。

若进一步运行 LLM 权重编程，完整费用还必须加入目标构造、编辑器推理、全部
候选及失败尝试、验证和保持测试。直接更新的时间优势需要在同一质量和保持目标
下满足

\[
T_{targets}+T_{features}+T_{editor}+\sum_{candidates}(T_{solve}+T_{validation})
+T_{checks}+T_{IO}<T_{BP,total}.
\]

本式是成本分解，当前没有任何结果能把未知项自动设为零。可复用的结构程序可以
摊销设计成本，但应同时给首次构建和后续重复使用的费用。

## HIA 对应的实际工作

HIA 可承担已知公式的执行、状态/权重布局、域约束、可恢复更新和统一成本记录。
本轮已有实际 Q31 MAC/影子 VJP 的原生证据；当前安装仍缺完整浮点/张量 ABI，
机器细化也尚未支持该整数乘法指令，见 [native](native/README.md)。工具和执行器
帮助准确落实权重程序，不能替代缺失的学习目标，也不会从语言本身产生训练加速。
