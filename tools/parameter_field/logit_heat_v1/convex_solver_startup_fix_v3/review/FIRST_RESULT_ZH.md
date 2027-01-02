# 固定 gate 的凸 logit 参数场：首次真实结果

本次把原 digits 的同一组固定 Q24 Gaussian gates 从概率算术混合改为 `softmax(Phi @ B)`，使用明确的梯度和 Hessian Newton 求解。它达到历史同特征 softmax 基线的质量，集中式与两个逻辑分片的结果在 binary64 舍入量级内一致。它没有恢复历史大模型全部权重，也不是无梯度、无迭代或多机提速结果。

## 输入、目标与唯一性

原 1,347/450 train/test split、8 维 gate、10 个类别和整数单位权重全部不变。数据 SHA256 为 `96fd374d610fe583b67dd76c5f95d68771933feb4d67f9719262c1d2fe4896a3`。没有重新训练 centers/encoder、调整特征、读取 test 后改停止规则或重拟合 sklearn。

固定的目标函数为

\[
F(B)=\frac1{1347}\sum_{i\in\mathrm{train}}-\log\operatorname{softmax}(\Phi_iB)_{y_i}
  +\frac{\|B\|_F^2}{2\cdot1347},\qquad B\mathbf1=0.
\]

这对应本次引用的历史 sklearn 1.8.0、`C=1`、multinomial、无独立 intercept 的 L2 目标。这里直接写明归一化，避免把后来版本的 API 默认值混进比较。NLL 对固定特征的 logits 参数凸，正 L2 使目标强凸；因此同一冻结数据/目标存在唯一最优参数。行中心化处理 softmax 加常数的表示自由度。正则只在汇总全体原始统计并统一除以共同总权重以后加一次。

各分片可计算同一 B 下可加的原始总权重、loss、gradient、Hessian 或 HVP。每条消息绑定协议、完整数据、原样本 IDs、B 的精确字节、模式和可选方向。训练在一个 CPU 进程内依次执行中央路径和两个逻辑分片路径，分片大小分别为 337、1,010；它验证统计/参数一致性，没有测真实分布式网络。

## 保存模型后的质量

下表的新结果来自保存并读回的 B。历史结果取已有冻结报告/系数，均未重拟合。

| 模型 | train 正确数 | train NLL | test 正确数 | test accuracy | test NLL |
|---|---:|---:|---:|---:|---:|
| 原固定 gate probability-mixture | 793/1347 | 1.6698243511414381 | 266/450 | 59.1111% | 1.6853499500493878 |
| 历史同 gate sklearn softmax | 1037/1347 | 0.959288627910745 | 347/450 | 77.1111% | 0.9779672468444646 |
| 本次中央 Newton | 1037/1347 | 0.9592886704331249 | 347/450 | 77.1111% | 0.9779673104821799 |
| 本次两逻辑分片 Newton | 1037/1347 | 0.9592886704331252 | 347/450 | 77.1111% | 0.97796731048218 |
| 历史 pixel sklearn softmax | 1324/1347 | 0.12057482242968559 | 436/450 | 96.8889% | 0.14301330193218512 |

相对于原概率混合，本次同 gate 目标获得额外 81 个 test 正确样本，即 18 个百分点。这个差距说明原 readout family/约束是实质质量瓶颈；不能据此说所有质量距离已闭合。像素基线仍高 89 个 test 正确样本，显示固定 8-gate 表征还有较大限制。概率混合与 logit softmax 是不同模型和可行域，不能把结果说成同一受约束目标被更好地求解。

两条路径各执行 6 次 Hessian Cholesky/方向更新，全部预声明 full-step line-search 首次接受；最终梯度 Frobenius 范数约 `3.39025e-12`，低于预声明 `1e-9`。保存后正则目标均为 `1.2544325371940943`。中央/分片 B 最大差 `1.7763568394002505e-15`，概率最大差 `3.3306690738754696e-16`。相对历史 sklearn，目标差 `2.4802382370125997e-13`、概率最大差 `3.094019694893646e-7`，正确数相同；它们与历史停止残差差异相容，不是新的质量调参。

强凸性给出的 `||g||²/(2λ)` 在本次普通 binary64 计算中约 `7.74e-21`，只作为数值 residual proxy。程序没有给 transcendental 运算做向外舍入，因此不称严格区间证书。

## 实际通信与成本

最终保存了 14 次 query、28 份 worker request/reply pair，其中 13 次训练 query 加一次预声明最终 HVP 核验。逐文件独立解码确认双方收到同一 B 字节、原 ID 不重不漏、reply 模式/维数/权重与 request 一致。

| 字节口径 | 实际 bytes |
|---|---:|
| 一次分片输入 | 120,968 |
| requests，含 JSON/长度头 | 112,520 |
| replies，含 JSON/长度头 | 822,032 |
| replies 中 numeric payload，已含在上一行 | 728,768 |
| 输入 + requests + replies | 1,055,520 |

这些是实际编码并写盘的消息字节，不是测得的物理网络传输。原始统计可加，仍需要同 parent 同步、全局聚合和一次中央 80×80 Hessian 求解。当前实现没有去中心化共识、异步故障容错、跨机器吞吐或隐私保证。

Colab CPU 首次实际运行：中央 fit wall `0.044991279 s`，逻辑分片 fit `0.065164678 s`。含 admission、两次拟合、消息 IO、保存读回、独立及历史系数验证的 wall 为 `0.737403357 s`，CPU 为 `0.723753991 s`；从模块开始至写最终 result 前为 `0.859043077 s`，峰值 RSS `41,320 KiB`。其中核验 wall `0.569364321 s` 单列。路由调度、打包和收集不在上述科学时间内。环境为 Python 3.13.18、NumPy 2.4.6、threadpoolctl 3.8.0，OpenBLAS 单线程。这些成本与旧 PFT 的 exact rational/budget 工作范围及旧 sklearn 执行环境不同，不能给出公平端到端速度比。

## 失败保留与独立读回

第一次 cloud child 在执行任何优化前遇到 Python 局部 `independent` 遮蔽模块的入口错误，exit 1、child invocation 1、optimizer executions 0。原源码、freeze 和 stderr 均保留。v3 仅将该局部结果变量改名为 `independent_result`，原数值协议、数据、优化器和其他 14 份原文件逐字节不变；真实入口的 synthetic 回归在 IO/拟合前截停并通过。

成功科学结果为一个冻结 protocol 内的两个确定性 fits，不是一个 fit。结果 SHA256 `363d69ac476b0f7e77a0987e20a9036879fb9916e6cee5965334d895948cc056`，原始归档 SHA256 `0c33b633638a3839b585e93878e8bcd2c845ca32aafaed7370e58cf7a3e6b777`。

`verify_saved_outputs.py` 不导入优化器/core，用 Python `math.fsum/exp/log` 从最终 B 独立重算 train/test 概率、NLL、正确数、正则目标和梯度，并直接解码全部持久化 wire。22 项比较全部通过，结果在 `INDEPENDENT_SAVED_WIRE_READBACK.json`。该读回执行没有新 fit、候选选择或 test 调参。
