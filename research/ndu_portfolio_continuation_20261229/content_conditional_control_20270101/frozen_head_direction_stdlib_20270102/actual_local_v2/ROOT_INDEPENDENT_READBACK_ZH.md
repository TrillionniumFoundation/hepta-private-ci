# 原共同 NDU 零头方向：实际计算与独立读回

## 实际结果

冻结 `e66f06baa6fb3596b5e6eae2ebd1b215b8710dc594069578223e7de154f6ab38` 的一次新执行完成。它使用原 e470 rank8 的 64 行 train hidden、fullfit 末层与有符号 PCM，计算保存 F64 字所定义的精确实数目标，没有重跑旧模型或 OOF。

原共同目标的 image 支持为 [-4,0]。在该支持内，对任何合法的固定 image atoms，零头朝原 fullfit 方向的 F 导数均严格为正，区间的显示近似为 [3.9625167953391734e-7, 4.937403367762195e-7]。所选 dyadic 步长为 **alpha=1**；理想实数 train 目标的 F 改善下界约 1.9812583976695867e-7，U 改善下界约 1.93293502211667e-7，平均 speech MSE 下降下界约 9.74887675019522e-7。严格符号及下界使用原件中的精确分数；这些小数仅供显示。

**alpha=1 对应同一份已在旧 validation 被拒绝的 rank8 fullfit。** 本轮没有产生新权重，没有执行新的 validation/test，也没有采用该模型。旧 fullfit 的 train 改善与 validation 退步继续同时保留。训练方向的正号说明该冻结训练目标尚可由此方向改善，不证明跨说话人泛化。

更窄 [-5/4,-1/4] 支持的第二报告保持条件性，实际资格开关为 false；其较强下界不代替上述主报告。当前计算也没有把精确实数的仿射和 tanh 目标升级为 Torch/NumPy 舍入执行的完整误差资格。

## 工作与执行

实际完成 270336 个保存字的解释、219723 个有效 logit 坐标和 14062272 个整数点积项，64 个训练行、2 个支持报告、16 个二次式检查点及 16 次有理区间商；3652 次心跳。模型、tanh、fit/SVD、NDU 逆根和权重写入均为 0。

科学段 9.071337369998218 秒；监督段报告 10.85390119 秒，两者为嵌套范围。实际终态 exit0，完整进程树 ECHILD 回收；完整监督原件另随本次执行归档保存。此次为 Python 3.12.16 标准库执行，未导入 Torch 或 NumPy，也不是 Colab/GPU 运行。此前 27f80996 失败及云请求的未确认状态分别保留。

## 根代理独立读回

[独立读取器](root_aggregate_readback.py)只读取原 RESULT 与私有64行聚合，不导入候选数学核，不再计算 hidden logits。与 v1 读取器的差分仅为结果及读回收据的两个 schema 字符串升级为 v2。

实际45项检查全部通过：独立计算均值、E[y²]−E[y]²、A/B，核两支持的一二阶界、方向符号、dyadic 步长、Taylor 增益、mask、心跳及完整工作账。[完整收据](ROOT_AGGREGATE_READBACK_V2.json)与[结论投影](ROOT_CONCLUSION_V2.json)保留严格分数和范围。独立检查没有重做14062272个点积项，不能替代对原输入→聚合计算源码及执行的审阅。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| RESULT.json | 65717 | ffc88154c9beafc9bec34294b42100e347f0d3bfc693ed22b3e62605abb3b577 |
| EXACT_TRAIN_RAY.private.json | 17400 | 1138f1bba9f4a60713d6f8887bf431ff1d68ec3761b310aff5dc03b71d738500 |
| ROOT_AGGREGATE_READBACK_V2.json | 10112 | 43ea4c3af02a5459002d6e835957f9cfa28ed1545943ff8ee3ad7138adcbe0cd |
| root_aggregate_readback.py | 10945 | 4e8249a603b9c1e4e90acea75e97a307826a66088b0f0969fbc2c49747ff242c |

## 接续工作

下一缺口是原跨说话人 OOF 缓存上的真实 NDU 方向或组合，以及可采用候选的独立输出质量和执行费用。先恢复并绑定原缓存字段，再冻结新的计算；旧 OOF 和已暴露 validation 不重命名为新 holdout。输入块校验修复、精确方向计算和训练收益证明已经各有原件，后续不再将它们列作未执行。
