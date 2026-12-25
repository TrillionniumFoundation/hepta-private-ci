# FP32 物理安装后的目标误差界

状态：在新校准和最终测试前预先指定的解析诊断；不改变任何候选选择、收敛门槛或最终质量门槛。本文件与脚本在执行容器清理后从已审阅的推导重建，最终字节以本次冻结为准。

## 1. 对象与假设

固定冻结骨干、训练隐藏状态矩阵 H（n 行）、保护隐藏状态矩阵 P（m 行），以及完整词表的原始 logits。只允许已固定类别集合的输出头增量 Delta。交叉熵仍使用完整词表，未写类别由精确的固定 log-sum-exp 项保留。

令 `J(Delta) = mean CE(z_i + h_i Delta, y_i) + beta ||P Delta||_F^2/(2m) + lambda ||Delta||_F^2/2`，其中 beta >= 0、lambda > 0。训练已记录浮点理想点 Delta、梯度范数 gnorm、目标值 Jideal 和强凸性界。物理安装读回的 FP32 权重对应增量为 Delta_f，E = Delta_f - Delta。所有公式均指这些固定数值作为实数时的目标；FP64 实现报告是数值诊断，不是带向外舍入的区间证明，也不包含再次执行骨干及 FP32 GEMM 的舍入误差。

## 2. 曲率界及证明

任意 softmax 概率 p 的协方差 C = diag(p) - p p^T 满足 `0 <= C <= I/2`。可由每行 Gershgorin 区间上界 `2 p_j (1-p_j) <= 1/2` 得到；限制到可写坐标保留该上界。

沿 Delta + t E 对交叉熵二阶 Taylor 积分，得到 `CE(Delta+E) - CE(Delta) - <grad CE(Delta), E> <= ||H E||_F^2/(4n)`。二次惩罚的 Taylor 余项是精确的。因此

`J(Delta_f) - J(Delta) <= gnorm ||E||_F + beta ||P E||_F^2/(2m) + lambda ||E||_F^2/2 + ||H E||_F^2/(4n)`。

又因 J 为 lambda 强凸函数，`J(Delta)-J* <= gnorm^2/(2 lambda)`。相加得到安装后全局最优性误差上界：

`J(Delta_f)-J* <= gnorm^2/(2 lambda) + gnorm ||E||_F + beta ||P E||_F^2/(2m) + lambda ||E||_F^2/2 + ||H E||_F^2/(4n)`。

这条界不要求安装点再次达到原训练梯度门槛；该门槛保持原定义，安装梯度仅作诊断。界本身也不能替代独立留出数据的质量和保护验证。

## 3. 固定单个隐藏向量的输出扰动

对任意固定隐藏向量 h，扩展到全词表的 logits 变化 v 仅在可写类别非零且 `||v||_2=||hE||_2`。交叉熵对 logits 的梯度为 p-e_y，范数至多 sqrt(2)，所以 `|NLL_f-NLL_ideal| <= sqrt(2) ||hE||_2`。

log-sum-exp 的 Hessian 同样至多 I/2；两个方向的 softmax KL 都是它的 Bregman 差，分别至多 `||hE||_2^2/4`。这些是理想点与安装点之间的固定隐藏状态界，并非相对 parent 的最终保留门槛。

## 4. 可复核的实现约束

脚本使用已有训练缓存和报告，不导入模型、不读最终测试数据、不重新计算 CE 梯度，也不重新选择候选。它必须核验：原 selection、Newton 训练 seal、独立审计、缓存和新校准 selection 的 SHA；原训练 NPZ 与新校准 NPZ 的理想 Delta 和 classes 逐项相等；安装增量的 array SHA 与实际安装记录一致。array SHA 使用原 v5 runtime 的 `dtype + ':' + repr(shape) + '\n' + contiguous bytes` 规则。所有输入在末尾再次核验。

记录已完成安装的每个候选；没有安装原件的候选明确标为 unavailable，不能当作通过。把上式的 Taylor 增量界与已有安装目标值比较，容差固定为 `1e-10 * max(1, abs(Jideal), abs(Jinstalled))`。该容差仅用于数值一致性检查，不改变训练、校准或最终测试的门槛。

本诊断安排在两个最终评估进程之后执行，实际 wall、CPU、RSS 独立入账，不干扰评估计时。不以缓存求解时间宣称端到端加速。
