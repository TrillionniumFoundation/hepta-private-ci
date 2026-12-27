# 两件真实 HCSNQ001 上的电路定位与干预

冻结来源为 [d48fa0c 的 166 参数 Rust 推理器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/codex-rs/hepta-neuron/src/hcsn_qvi.rs)、[同版训练导出](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/codex-rs/hepta-neuron/fixtures/hcsn_qvi)与[训练输入恢复程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py)。网络输出是手写数字十分类，物理观测为 Call 与 Risk。它没有 Put 交易接口、E6 的继续决策或 Laya 的 ACT。原八个单元各保留 40 个存活格、8 个不应期格与单独越界质量。保留旧版 B3、新边界坐标、显式 Euler 和 FIFO 语义，不混入后续反射版本。

1. 核对两件 Colab 训练导出的 1,526 字节实物。固定旧开发组 1,495 条，已见历史准确率 1,135 与 1,357。先独立实现前向，对照每个样本保留的完整 Torch 分数与首选，按原公开断言核验。复核原 Rust 时单列差异。官方测试不读取。已见开发数据不能充当独立新确认。
2. 分解原始与锚定件的前 76 个体参数及后 90 个读出。未作对齐的两个交叉移植均报告。逐件在不重训下单独关掉 Call、Risk、两通道、同单元反馈、跨层旧边界、归一化输入贡献，另分别改变重置坐标、再注入或不应期核对保守性。记录准确数、平均交叉熵、预测改变、最大质量误差、事件与释放量。关掉通道是干预消融，不能把模型格式拒绝的零增益说成合格编辑。物理定义保持与改变的结果分开。
3. 只用原始 fit 的 5,999 条进行读出干预。每个固定前端分别匹配另一个冻结检查点的十个分数，及直接拟合 one-hot 标签。按 fit 均值标准差归一化八个输出特征，加不惩罚的截距。固定目标为半均方误差加 0.0001 倍半平方斜率范数。比较正规方程、相同目标零初始化的 64 和 4,096 步全批自动微分，另比较使用同特征、交叉熵目标的 4,096 步梯度对照。梯度臂用 Adam，学习率 0.01。两种教师、标签及各训练端点不依据开发结果删选。将正规化折回真实读出，按原格式序列化，重载后再做前向并还原原件。冻结模拟梯度预算不表示所有算法的最优调参。
4. 新增定位针对有可信健康记录或已定义示踪干预的情形。测得真实参数的作用并不证明原模型有相应故障。基础质量只比较原始分布，不推断对真实交易策略有利。任何额外尝试、障碍和协议变化另记。
