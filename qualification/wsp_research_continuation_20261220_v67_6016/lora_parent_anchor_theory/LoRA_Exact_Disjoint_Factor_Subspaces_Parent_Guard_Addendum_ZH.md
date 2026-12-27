# 已保存精确因子秩的推论：父硬保护与联合 rank-4 容量

## 1. 原件、事实和本次复核范围

本次全文读取了 [S1] 的实际结果原字：`EXACT_FACTOR_RANK_RESULT.json`，2,428 B，SHA-256 `b4a352b3aae7bdfdded356536688cbbc437a0ba558b338b50feec2af0b82c147`。结果记录 status=PASSED；scorer.1 的父 B、当前 B 均秩 2，拼接矩阵秩 4，父 A 与当前 A 均秩 2。结果给出各非零 minor 的完整整数及原行列索引；其保存计数为 4,692 字、112 次整数乘、5 次 minor 检查，整数最大位长 562。保存的模型前向、协方差计算和参数写入均为 0。

结果所记 parent SHA 为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`，child SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。这里按原字段记录身份，不将其重新命名为另一类工件。

本附录不重算 minor 或矩阵秩，不读取激活，不形成 guard 二阶矩。以下以该保存结果的精确秩为前提作纸面推导。它也不把 scorer.1 的结论推广到结果仅记 B 非零的 scorer.3。

设共同编辑的四个输出坐标中

\[
B_c,B_p\in\mathbb R^{4\times2},\qquad
A_p\in\mathbb R^{2\times d},\qquad D_p=B_pA_p.
\]

实际应用须满足同一 base、同一编辑输出行、共同输入坐标与相同更新语义。非零缩放可以吸收到 B 中，不改变以下秩与子空间结论。不同 base、行嵌入或输入选择须先按 [S2] 对齐完整物理目标，不能直接套本附录。

## 2. 两个输出列空间没有非零交集

令 \(U_c=\operatorname{col}(B_c)\)、\(U_p=\operatorname{col}(B_p)\)。拼接列的先后顺序不影响秩。保存结果给出

\[
\dim(U_c\cap U_p)
=\operatorname{rank}(B_c)+\operatorname{rank}(B_p)
-\operatorname{rank}([B_c\ B_p])=0.
\]

所以 \(U_c\cap U_p=\{0\}\)，且在这四个输出坐标中 \(U_c\oplus U_p=\mathbb R^4\)。这是直和，**不要求两个子空间彼此正交**。

父 B 满列秩，因此是从二维系数空间到输出空间的单射。父 A 满行秩进一步给出 \(\operatorname{col}(D_p)=U_p\)，所以完整非零父更新不能由固定当前 B 表示。这与原结果的 `whole_parent_update_outside_fixed_current_B_class_proved=true` 相容；它不是对实际 guard 样本的不可行证明。

## 3. 硬父保护的必要充分条件

仅考虑结构约束和父保护

\[
X\in U_c\quad\text{逐列},\qquad XK=D_pK=B_pA_pK.
\]

**命题。** 上述约束存在解，当且仅当

\[
\boxed{A_pK=0.}
\]

证明：若有解，XK 的每列既在 \(U_c\)，又在 \(U_p\)，因而都为零；B_p 单射再推出 \(A_pK=0\)。反向若 \(A_pK=0\)，取 X=0 即满足这两项要求。命题不要求 K 满列秩。

该充分性只针对本节这两类约束。若再要求新方向精确保留、非零位移、参数盒或其他硬门，仍须核 [S2] 的完整相容性；不能以 X=0 的存在证明那些附加要求。

父 A 的秩 2 给出 \(\dim\ker A_p=d-2\)。在 d=768 的共同输入合同成立时，该维数为 766。实际保护方向可能全部落在这个核内，也可能没有；保存的因子秩没有回答这个统计问题。若另有合法证据表明 \(\operatorname{rank}(K)>d-2\)，才可由维数推出 \(A_pK\ne0\)。本次没有测量 K。

## 4. guard 误差下界何时严格为正

记 \(P_c=B_cB_c^+\)、\(Q_c=I-P_c\)，以及

\[
L=Q_cB_p,\qquad G=A_pC_gA_p^T\succeq0.
\]

L 满列秩：若 Lv=0，则 \(B_pv\in U_c\cap U_p=\{0\}\)，由 B_p 单射得 v=0。因此 \(L^TL\succ0\)。

[S2] 的不可消除父 guard 误差为

\[
E_\perp=\|Q_cB_pA_pC_g^{1/2}\|_F^2
=\operatorname{tr}(LGL^T).
\]

于是得到无分布假设的等价关系：

\[
\boxed{E_\perp>0\iff A_pC_gA_p^T\ne0.}
\]

证明：L 单射给出 \(L A_pC_g^{1/2}=0\iff A_pC_g^{1/2}=0\)。而一个矩阵的 Frobenius 范数平方为零，当且仅当其为零；\(G=(A_pC_g^{1/2})(A_pC_g^{1/2})^T\)。因此 \(E_\perp=0\iff G=0\)，对非负量取补即得严格正性。也可用 \(L^TL\succ0\) 与 G 半正定证明其迹严格正。

没有把两个不正交子空间当作正交子空间，也没有声称 \(E_\perp=\operatorname{tr}(G)\)。下界大小还依赖两个子空间的几何关系；可写符号界 \(E_\perp\ge\lambda_{\min}(L^TL)\operatorname{tr}(G)\)，但本次未计算该特征值或 G。

可能的零下界包括 \(C_g=0\)，以及 \(\operatorname{range}(C_g)\subseteq\ker A_p\)。若未来取得 \(C_g\succ0\)，父 A 秩 2 将推出 \(G\succ0\) 和严格正下界；这仍是条件命题，不是现有实际 guard 的性质。

## 5. 联合固定基可去除哪一种容量障碍

在共同四行与共同输入合同下，令

\[
B_J=[B_c\ B_p]\in\mathbb R^{4\times4}.
\]

它可逆，因此任何这四行的实数有效矩阵 X 均有唯一因子 \(A_J=B_J^{-1}X\)。当前更新可由 \([A_c^T\ 0^T]^T\) 表示，父更新可由 \([0^T\ A_p^T]^T\) 表示。联合基因此去除“父输出在固定当前 B 列空间之外”这一结构障碍；仅父 guard 目标的实数误差可取零。

它没有消除新、父目标在同一输入方向上不一致的核冲突。例如同时要求 \(XN=D_cN\) 和 \(XK=D_pK\) 时，仍需 \(\ker[N\ K]\subseteq\ker[D_cN\ D_pK]\)。参数预算、存储、实际后端、其他层和 NDU 条件也没有由此自动成立。

从 rank 2 增到 rank 4 是独立容量变更。若按当前四行、d 个输入稠密保存，A 多 2d 个标量，B 多 8 个标量；d=768 时共增加 1,544 个标量，若均为 F32 则参数负载增加 6,176 B。该记账不是实际生成或安装结果。父列作为固定数据复制与训练更多参数也是不同操作，后继合同应分别报告。

LoRA 若采用随 rank 变化的缩放，不能只改 rank 而保持其他字段后声称有效更新不变；须把实际缩放并入基或相应配置。即使实数堆叠表示完全相同，增加乘加维度也可能改变 BLAS 归约、舍入或零字，因而不能直接宣布新模块原字行为等同旧模块。

## 6. 可发布结论与未做的工作

目前可以发布：已保存精确秩证明 scorer.1 的父、当前二维输出子空间无非零交集；在同 base、同行、同输入的固定当前 B 合同下，父硬保护等价于 \(A_pK=0\)，父 guard 下界严格正等价于 \(A_pC_gA_p^T\ne0\)。联合 rank-4 固定基可以移除该输出表示障碍，但增加了容量。

目前不能发布：实际 guard 一定不可行、实际下界已为正或有具体大小、rank-4 候选已经形成、实际模型或 NDU 已通过。上述对象均未计算。本附录没有修改 [S2] 的已保存正文，也没有修改当前云实验。

### 来源

- **[S1]** `EXACT_FACTOR_RANK_RESULT.json`，2,428 B，SHA-256 `b4a352b3aae7bdfdded356536688cbbc437a0ba558b338b50feec2af0b82c147`；本次仅全文读字和核文件身份，没有重算 minor。
- **[S2]** `LoRA_True_Parent_Anchor_Hard_Protection_Independent_Appendix_ZH.md`，13,647 B，SHA-256 `6886a95dd334b4bb74dbe37f92a66808ede3af772e69e412a985624a55913862`，保持原字不变。
