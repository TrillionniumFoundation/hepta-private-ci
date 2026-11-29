# 共享 HCSN readout 的度量结构：已完成数值复核的含义

原函数严格使用同一个 `W` 处理音视频特征和文本特征：

`12 * normalize(av @ W) @ normalize(text @ W).T`。

在实数算术中，令 `M = W Wᵀ`，每个 logit 等于

`12 aᵀ M t / [max(sqrt(aᵀ M a), eps) max(sqrt(tᵀ M t), eps)]`。

原 W 是 96×256，而 M 是 96×96 对称半正定矩阵，只有 4,656 个独立对称分量。因为 256 不小于 96，原 W 可以表示所有 96×96 半正定 M；这项参数化没有降低原函数类的容量。对 W 右乘正交矩阵不会改变 M。正尺度不变性另有前提：当 normalize 的 epsilon floor 被激活时，它并不普遍成立。

## 实际执行结果

封存的 `METRIC_RESULT_V1.json` 为完成结果，SHA256 `cefc56762eadbc7d718a41757f17d39a919f6a6e1888a0c4f2fd910e5943c8ef`。原启动请求曾未返回，但 STARTED 和完整 RESULT 已取回，未重新启动。这里没有声称已观察到操作系统退出码 0。

实际运行使用 ai395 上原 Python 3.14.4、Torch 2.13.0+rocm10.0.0、NumPy 2.5.2，CPU、单计算线程和单 interop 线程。结果记录的 **4.870320009 秒是程序内部墙钟，含 import 和输入身份检查**，不是独立 process CPU 时间，也不是训练时间。

对三个原始 seed，各读取 4,984 个 train 行、1,147 个 dev 行、72 个 text 向量和原 W0。合计 18,393 个“seed × 数据行”位置、1,324,296 个 logit；这些不是 18,393 个独立的新样本。没有解码标签或 held 数组，没有训练、编码器 forward、checkpoint 写回或采用授权。完整 NPZ 文件参与字节散列，因此“未使用 held”不能解读为不曾读取包含 held 内容的存储字节。

| 观察 | 实测值 |
|---|---:|
| FP64 Gram / QR 对原 FP64 readout 的最大 logit 误差 | ≤ 2.4869×10⁻¹⁴ |
| 紧凑 QR32 对原 FP32 readout 的最大 logit 误差 | 1.23978×10⁻⁵ |
| 上述真实输入的 argmax 变化 | 0 |
| 实际输入的最小原投影范数 | 7.6917592203 |
| 实际输入在 epsilon 以下的范数数目 | 0 |
| 原 M0 的最小特征值，三个 seed 的最小值 | 0.12861058865 |
| 双侧解析 Jacobian 的最小有限差分相对误差 | 6.9473×10⁻¹¹ |
| 人工 rank-deficient / near-null 反例的 Gram 误差 | 0.0083094366 |

QR 的代数正确：若 `Wᵀ = Q R` 且 Q 的列正交，取 `Wcompact = Rᵀ`，则 `Wcompact Wcompactᵀ = W Wᵀ`。本次仅在内存中调用原函数比较临时的 96 宽因子；没有生成符合原 96×256 部署 schema 的新 checkpoint 或运行正式采用流程。

结果中的 `bitwise_equal_elements` 字段实际由 `torch ==` 计算，是数值相等的元素计数。它不证明跨 dtype 的字节相同，也不区分 +0 与 -0。真实输入的零 argmax 变化同样不证明准确率保持，因为这次没有读取标签。

rank-deficient 反例表明，直接用 Gram 二次型计算范数可能遇到消减误差；`clamp_min(0)` 不能把这种误差变成普遍的数值等价保证。原程序明确保留 `unconditional_floating_point_substitution_qualified=false`。

## 尚未解决的训练问题

等价因子分解没有产生新的学习结果，更不能说明一次权重写入替代了 BP。原双侧 cosine 的分子和两个归一化分母都会随参数变化。解析 Jacobian 必须同时包含音视频侧和文本侧的导数。

原 task_bp32 的目标还包括

`R(W) = [||W-W0||² + 1024 ||A(W-W0)||²] / (N × 256)`，

并以 `Wdeploy = W0 + 0.25 (Wraw-W0)` 部署。这个朝向相关的 penalty 和插值规则不能仅由 raw M 恢复。把它们换成任意 M-ridge 或随意的 QR 因子，会改变训练问题或部署行为。后续探索必须保留原 task_bp32 reference，并把规范因子本身单列为方法变化和控制。

本目录中的 runner、protocol、result 是原封存字节的副本；独立审查没有修改脚本，也没有运行第二次实验。新优化方案应在数学交叉审查、协议冻结和 train/dev 选择规则固定之后执行，并完整计入矩阵分解、PSD 可行性、候选评分、原形状写回和真实基线训练的成本。既有 held 数据只能作为探索复核，不会变成新的盲测。
