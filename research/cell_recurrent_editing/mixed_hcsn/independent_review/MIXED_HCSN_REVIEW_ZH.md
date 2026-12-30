# Actual HCSN mixed-word 实验独立复核

审阅对象：`hia_compute_audit/mixed_hcsn_v1/` 的冻结源码、README、ROG result 和 fixtures。结论：可以保留该实验作为一个有限范围的实际模型验证与明确反例；它没有关闭生产 HCSN CellKernel、HIA native qualification、独立任务收益或 RSI blocker。审阅未修改实验源码或旧工作树。

## 核心复核

1. 实际 recurrence 与矩阵表达相符。upstream `model.py:49–72` 生成 triangular affine coefficients，81–90 行 sequential scan 先更新 boundary/readiness，140–153 行再输出当前 token hidden。`experiment.py:50–75` 形成的增广 A 与 C 保留了 gate、out、残差输入和 bias。`C_u A_u` 而非只用 `C_u` 的输出索引是正确的。

2. 精确空间算法的命题成立于其明确的算术层。固定单层、固定外生字母表、固定 body 与初态的精确系数模型中，所有 prefix state 的 span 是最小共同不变空间 V，所有 post-token feature 的 span 为 sum_u C_u A_u V。线性 head 编辑消去该 feature space 是保持所有有限输入词输出的充要条件。此处增广 feature 维数为 3，编辑维数是 3-rank(F)。

3. 我没有导入或执行原 `exact_spaces`，而是从已封存的 binary64 hex fixtures 重新枚举长度0..5的63个前缀，采用另一种 batch RREF 实现精确行消元，再直接检查最终基对所有 A 的封闭性。负例 state ranks 为 [1,3,5,5,5,5]，feature rank=3，head edit dimension=0；对称例 state ranks 为 [1,3,3,3,3,3]，feature rank=2，head edit dimension=1，(1/32,-1/32,0) 精确消去所有 feature。结果见 `MIXED_HCSN_INDEPENDENT_EXACT_REVIEW.json`。这独立验证了原精确闭包实现的关键结果。

4. 运行计数可独立核算：parity 两模型共11268 token；常量与混合反例514；正例原模型/编辑模型加外部输入11270；序列接续256；索引负控1；合计23309，40次forward。NumPy reference为11268 token；exact images为2×5+2×3=16。与 result 一致。

5. 已重算本地四个冻结源码文件的SHA256，全部等于 source_before/source_after；upstream 两文件的Git blob分别为 model `36f6c71d0b01cfab16bb28f2d6e22041587444cd`、config `2d8cece354840fc1aa952d3d54ea67e97fe9d892`，与声明来源相符。fixtures SHA256为 `cd93047002eeefbe2880db5fc4af70f337e32fcac43dfe0a9a21f4f1ce6ae381`，result SHA256为 `1776194af3c503621ef6e39f1ae5c06b78666f69d169c08f5302c1e816b67a5d`，均与报告一致。本审阅没有重新执行六项Torch测试，因此ROG6/6仍是原执行证据，不重复计为审阅者新运行。

## 已指出并修正的表述

`compile_maps` 与实际 Torch 路径共用 upstream 的 `affine_coefficients` 和 `normalize`。NumPy参考的独立性限于矩阵递推与输出重构，并不是通道公式、超越函数系数或连续动力学的第二oracle。双方若共用系数函数错误，parity不能检测。此意见已反馈给实验作者，作者已在README加入明确范围说明；冻结源码和原始结果未变。

我新增的精确 RREF 检查同样使用已捕获的系数，它独立于原闭包算法，但不应被称为独立系数oracle。

## 保留的边界

- 精确Fraction证明把已经舍入的binary64系数与初态视作精确有理数，不把sigmoid/exp结果或逐操作Torch recurrence变成精确计算。
- 负例实际观察的是 hidden 在(1,-1)方向的投影；正例确实拷贝并修改真实head后比较。README目前将两者区分清楚。
- 常量256步投影0与混合词[1,0]漂移约-0.06428支持“恒定输入检查不足”的反例；不能外推无限时浮点误差界。
- 正例实际head差最大2.7755575615628914e-17，不是逐位输出完全不变；报告保留该非零量正确。
- JSON hex保存的是同一进程的完整数值状态接续；不含独立进程、生产journal、版本/owner绑定或断电恢复证明。
- 单层外生有限词条件不覆盖多层状态依赖系数、body edit、闭环policy改变未来输入或动态路由。
- 实际执行是ROG CPU fallback；Colab allocation未知状态、Kaggle探测错误与HIA资格未完成应继续如实保留。

审阅结论不要求修改已冻结实验源码或放宽任何测试门槛。当前最有价值的后续不是延长同类小实验，而是明确系数oracle/生产状态契约，再完成真实普通运行的学习、独立评估、adoption和新代使用。

