# LIF 同权重重放失配：一个贴阈值决策的数值诊断

原 GPU 与原 NumPy replay 的代码、权重、结果和预定 $2\times10^{-4}$ logits 门槛均未改变。该门槛在 seed 64019 的 LIF 臂仍记录为失败；下面的诊断不能把失败追溯改写成通过。

## 定位

读取冻结的最终权重、FP32 归一化坐标与 GPU logits，不使用分类标签、不做训练或参数选择。独立重算全部 3498 个输入后，唯一超过原门槛的是第 1152 个输入，最大 logit 差为 0.05457127094，类别 argmax 没有分歧。

在这个输入的 token 3、substep 3、neuron 3（均为零起始索引；microstep 15），NumPy FP32 算得

$$
v_{\rm free}-0.5=0.
$$

因此原来的大于等于比较选择 hit=True。这个分支位置是整批输入全部 32 次子步、24 个神经元中唯一恰好等于阈值的位置。

把 sigmoid 的乘除次序分开、把 bias 改成最后相加，以及使用同一冻结 FP32 输入/权重提升到 FP64，都没有消除原来的最大失配，类别仍全部一致。这些变体只检查数值敏感性，不作为新的部署规则。

## 一个决策的反事实检查

进一步只在上述单个位置把诊断用决策反转为 hit=False，其余操作、输入和权重保持不变：

| 数值量 | 原 NumPy replay | 单决策反事实 |
|---|---:|---:|
| 全部 3498 输入的最大 logit 差 | 0.05457127094 | $2.98023224\times10^{-6}$ |
| 第 1152 个输入的最大 logit 差 | 0.05457127094 | $6.25848770\times10^{-7}$ |
| argmax 类别分歧 | 0 | 0 |

这强烈支持“GPU 与 CPU 的舍入差使该贴阈值 hard branch 不同”这一解释。GPU 原运行没有保存逐子步状态，所以本诊断是间接归因，不能断言已经逐个 GPU kernel 验证了发生位置和符号。

反事实不是修复后的模型，不进入任何精度或速度对比，也不改变原模型使用的阈值、比较规则或测试结果。代码明确把它标为 diagnostic only。

## 结论范围

原模型的全部类别判断在此次跨平台重放中一致；其逐 logit 数值一致性门槛未全部通过。浮点位级可复现、类别可复现和严格 logits 容差是不同合同。这个案例显示 hard 分支可以把很小的中间舍入差放大为有限的最终 logits 差；不能据一次 argmax 一致就宣称数值完全一致。

完整记录见 [lif_numerical_check.py](lif_numerical_check.py) 与 [lif_numerical_results.json](lif_numerical_results.json)。其源码摘要包括原 replay、GPU result 与 prediction archive，可检查冻结对象未变。

从仓库新 clone 后，在本目录先运行 python reassemble.py，按 [分片清单](artifacts/manifest.json) 重组原始 result.json 和 predictions.npz，再运行诊断。分片是精确字节拆分，重组后的内容 SHA 与本诊断记录一致。
