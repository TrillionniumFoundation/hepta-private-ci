# 标签感知保护单步：独立静态数学审查

审查日期：2026-12-27（America/New_York）。审查对象为 [LABEL_AWARE_PROTECTED_SINGLE_STEP_ZH.md](LABEL_AWARE_PROTECTED_SINGLE_STEP_ZH.md)，审读版本 SHA256 98545a9ebed37dcad836da1736b26e1307d730d605d5931e944b36d73702d87c。这里只做推导与来源口径复核；未读取新 validation、运行模型、计算 logits/梯度/谱或构造候选。

## 结论

完整审阅 §§2–11，未发现阻断所述精确算术定理的实质错误。§11 的全部可行域等价、相对 Parent 范数不增加和一次投影梯度下降可以同时成立。该结论条件于固定真实起点头、固定 hidden/labels、正确 anchor 子空间和足够保守曲率。它是标准约束凸 CE 的一步，不是新通用优化算法，也不是未知权重反演或新文章质量已通过。

## 已逐项核对

1. **受限光滑性与标签梯度。** G=(P−Y)ᵀH/n、S=GΠ 的方向/归一化正确。完整 softmax Hessian 的算子范数不超过1/2；D=DΠ 给二阶型≤||HΠ||op²||D||F²/(2n)，全局有效。§3 的半径截断方向是该二次上界问题的最小点；并未声称一次步一般求解原CE的全局极小。

2. **可行集合没有被额外缩小。** 令 E0=W0−Wp、Q=I−Π，anchor约束 W'Aᵀ=W0Aᵀ 等价于固定 Q 分量。全部可行头写成 W'=Wp+E0Q+N、N=NΠ。正交性给 ||W'−Wp||F²=||E0Q||F²+||N||F²，所以原总范数预算恰好等价于 ||N||F≤||E0Π||F。A可秩亏，证明不要求40行独立；不能把数值截断自动视为精确零空间。

3. **球投影不等式方向。** Y=N0−ηS，N1=ProjC(Y)，dW=N1−N0。由〈Y−N1,N0−N1〉≤0 得〈S,dW〉≤−||dW||F²/η。代入受限光滑上界，得到 F1≤F0−(1/η−L/2)||dW||F²；η=1/L时为下降L||dW||F²/2。即便S非零，边界球投影也可能返回原可行点N0；零步对应此凸约束问题的一阶最优性，不表示NLL为零。

4. **退化分支。** R=0、S=0或精确L=0返回原头合理。Y=0应令N1=0，不能误报必然零更新。非有限值不得用临时半径/曲率修补。理想零步与浮点下溢导致的零读数应在实现中区分。

5. **有限精度与greedy。** §5 的CE Lipschitz常数√2、平均误差系数√(2/n)正确。F32一次正确舍入的相对误差及subnormal项只约束该cast，不涵盖前置候选运算或kernel。§6的实际分数差含提议残差、store误差、两侧hidden偏差和两侧head算术误差；margin>2ε保证唯一argmax保持。完整greedy归纳必须覆盖每一个正确前缀并固定解码/EOS语义，不能只保护最后状态。

6. **分片条件。** 词表块不重叠时梯度平方范数可加，softmax仍需共同MAX/SUM，球投影必须用共同系数。数据行分片的梯度在相同坐标相加，局部平方范数之和不能替代合并梯度范数；feature Gram则可加。文中通信量明确为理想树形all-reduce标量payload，未冒称真实网络速度。

## 对拟实现 N 坐标与 Frobenius 曲率的核对

若 N 的列精确正交且张成ker(A)，写 B0=E0N、GN=(P−Y)ᵀHN/n。由于Π=NNᵀ，R=||B0||F=||E0Π||F；更新可写 B1=Proj球(B0−ηGN)，W1=W0+(B1−B0)Nᵀ，与§11完全相同。

预先选
\[
\overline L=\frac{\|HN\|_F^2}{2n}
\ge\frac{\|HN\|_{op}^2}{2n}
=\frac{\|H\Pi\|_{op}^2}{2n}=L
\]
而不做曲率SVD是合法保守版本。η=1/overline L时
\[
F_1\le F_0-(\overline L-L/2)\|dW\|_F^2
\le F_0-\frac{\overline L}{2}\|dW\|_F^2.
\]
不需要据数据另选超参数；anchor子空间的建立和完整梯度费用仍需记录。普通浮点计算出的N或Frobenius范数不是自动具有向外误差包络的精确对象：须保存正交/anchor残差、原目标独立验收及实际F32预算；不能把上述实数不等式写成所有浮点门已通过。

## 小项口径澄清与来源

已建议作者在§5式(14)显式定义 R+ 相对理想 W+Δ、R−相对原W的固定-H logits，因此R+包括候选/store误差，避免实现误将其仅理解为量化头上的kernel误差。该建议澄清符号，不改变所述数学界。另建议§11直接列出上述overline L版本，便于与拟实现合同对应。

原AQ/direct的40锚点必须绑定CONSTRUCTION原数组；实际AQ F32值转F64和Parent的磁盘/加载dtype身份要按输入合同固定。原F32 cached Parent train_z不能偷换成物理F64 Wp h，且不能当AQ起点概率。已有源查重和不同目标基线见 [AQ_SOURCE_CONTRACT_REVIEW_ZH.md](AQ_SOURCE_CONTRACT_REVIEW_ZH.md)；未来排除集见 [EXPOSED_COHORT_REVIEW_ZH.md](EXPOSED_COHORT_REVIEW_ZH.md)。本审查不改变原AQ fresh8的mean/worst2失败，也不预报新候选或未来队列成功。
