# 有序 rank-one 累加：独立修复版本的固定协议

这是原 `StreamingRidge` 的小幅研究修复。原版本的批量 `design.T @ design` 在已执行环境中得到不对称 Gram，随后被自己的严格检查拒绝；旧实验仍是失败。这里修改同一个实际 producer，继续调用原 BatchedFlow、原 active readout、原状态和成本日志、原 propose 求解与原严格 validator。

## 修改与身份

producer 的数值修改只有一个：每个 batch 按行顺序先物化 `torch.outer(row,row)` 和 `torch.outer(row,target)`，再分别加入 Gram / cross。另把 learning-rule 身份改为 `hepta.hcsn.learning-rule.closed-form-readout.v2.ordered-rank-one`。所有原 finite、计数、严格对称、正定性检查保留。

`REPAIR.patch` 给出原 producer 和 replay harness 的精确差异。完整输入在 `INPUTS.tar.xz`，逐文件 SHA256 在 `INPUT_MANIFEST.json`。其中额外保留一份完全未改的旧 backend，只为用旧规则解码原 fixture 的参数和配置；新的运行不接续旧 Gram、controller 或 cost journal。新 StreamingRidge 从零统计量和每个 episode 的原始状态开始，使用新 source manifest、new RULE digest 和新 epoch。

wire layout 没有变化，不表示来源身份可以互换。3ffe consumer 的旧 producer pins 不自动接受本修复；本次没有运行或声称通过任何 owner admission。自行生成的 request / source IDs 仅是这个固定 unit harness 的绑定，不是外部源认证证明。

## 对称性条件论证

设当前 Gram 为逐项相同的对称 FP64 矩阵，当前有限设计行是 z。物化的单个乘积 `fl(z_i*z_j)` 与 `fl(z_j*z_i)` 在同一确定性 CPU FP64 乘法规则下相同。两个位置随后都执行同一舍入加法，所以新 Gram 的两个位置仍相同。初始全零矩阵满足条件，对固定行序归纳成立。严格 validator 继续验证最终实际结果。

这是对指定操作顺序的条件论证，不是对任意 BLAS 实现或任意分区重组的逐位等价证明。分片先分别累加再相加改变了加法分组，因此可以有 FP64 位模式差异。原 BatchedFlow 的 batch 宽度也可能改变浮点特征，完整 baseline 和 partition 特征必须分别保留。仍采用原冻结的 `1e-10*(1+max(abs(a),abs(b)))` 数值比较阈值，不依据结果调整它。

按行累加也不保证所有尺度下的已舍入 Gram 都正定；原 Cholesky 检查保留，病态尺度或过小 ridge 仍应失败。此修复没有声称更高训练吞吐；逐行 Python 调度可能更慢。

## 本次执行的固定范围

`FROZEN_PROTOCOL.json` 在任何修复版模型执行前保存。仅重新使用原 fixture 的四个 unit rows、相同输入、相同冻结参数、相同 ridge FP64 bits、相同合法 episode reset 与原 partition。baseline 的批宽为 2，两个分片的批宽各为 1；仍然是同一 CPU 主机上的独立冷进程，不冒称跨主机网络训练。

如果完整成功，本版本新增 6 次 observe、8 个 forward examples、3 次实际 propose 和 1 次合并方程求解；加上旧失败实验，共 11 次 observe、14 个 forward examples、5 次 propose 和 1 次合并求解。新 task episodes 为零，原有不同 unit rows 仍只有四个。所有前向重复成本明确保留。

合并只加 raw Gram / cross，在总矩阵上加一次 `λ diag(I,0)`，不惩罚 bias，不除以样本数。一次重复 source IDs、一次合法哈希但不同 observation-law epoch 的拒绝会分别保存拒绝前后 accumulator 身份。这个 harness 内原子赋值及已声明 IDs 的去重，不等于生产系统的认证 owner 或多进程持久化原子事务。

完整输出必须有四个实际候选：baseline propose、两个 local propose、合并统计量的一次 solve。每个 local proposal 仍只拟合自己的两行。在共同全四行上比较它们的输出或目标值，不会把 local 拟合改称全数据最优。完整原始 FP64 位模式、成本、状态和拒绝收据随结果归档；失败也原样保留，不自动重试。
