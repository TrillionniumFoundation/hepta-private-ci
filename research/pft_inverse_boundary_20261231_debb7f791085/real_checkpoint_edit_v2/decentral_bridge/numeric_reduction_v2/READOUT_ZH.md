# 实际特征降维数值修复 v2

## 结论与适用范围

在两份已经冻结的真实 scorer.3 特征上，保留原来的保护秩 112、降维宽度 224 和所有输入身份后，**对保留的 SVD 左奇异向量作两遍保护空间补投影，再作 thin QR**，消除了本次降维的主要数值泄漏。物理增量与独立完整零空间 augmented-lstsq 解的真正相对 L2 差从 1.05485% / 0.817627% 降至 3.82966e-11 / 5.02160e-11。

这是一轮真实完成的、仅用存量特征的 **FP64 软 L2 数值诊断**。本轮没有加载模型、运行 forward、训练、调用 Torch、构造 Typed 记录或执行物理分布式工作者，也没有严格 margin、F32 模型动作、独立泛化或部署接受结论。两个父版本分别计算，没有混用因子或结果。

执行结果见 [actual_run/RESULT.json](actual_run/RESULT.json)，冻结源码见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)，约束见 [PROTOCOL.json](PROTOCOL.json)。

## 原问题与最小修复

原实现先计算 PH = H - QK(QKᵀH)，再从 PH 的 SVD 保留 U。当 PH 中的小奇异方向接近减法消去误差时，U 内的保护空间分量会被相对放大；低维 normal 方程自身的残差很小，并不排除物理空间的保护泄漏或梯度不正确。

修复在原 SVD 秩选择完成之后执行：

1. U ← U - QK(QKᵀU)，共两遍。
2. 对结果做 reduced QR，取正交基 U；检查 R 的最小奇异值仍大于原形式 rank_atol + rank_rtol × 最大奇异值。
3. 若丢失任一保留方向，直接失败，不减少 q、不重新挑选方向。
4. 按新的 U 重新计算 B、metric、observation、prior_point 与 offset。

rank_atol 和 rank_rtol 均维持 1e-12。两父的 QR R 最小奇异值分别为 0.999999999999987 和 0.9999999999999933；保护秩和 q 完全保留。没有用增加秩容差来掩盖误差。

模块沿用原来的 ReducedProblem 精确类型，避免无关的 Typed 接口类型变化；原 block_l2_v1/protected_reduction.py 未修改。

## 冻结问题与独立比较

每个父版本使用 H ∈ R^(768×224)、K ∈ R^(768×112)，来自 32×7 训练选项和 16×7 保护选项。目标沿冻结 runner 的规则，由已保存实际 FP32 全 forward logits 转为 FP64，只把训练真类提高至其原值和“最大竞争类 + 0.01”两者的较大值。r 是该目标与理想 FP64 父行（包含真实 base、父 B@A 与 base bias）之间的差。

本轮解的是

    minδ  1/2 Σᵢ wᵢ (Hᵀδ - r)ᵢ² + 1/2 ||δ||₂²
    s.t. Kᵀδ = 0,

其中每一项 wᵢ 是独立存储的 FP64 float(1/224)，总和仍为 0.9999999999999997，没有块内重新归一化；physical_prior = 0，regularizer = 1。

独立比较从 Kᵀ 的完整 SVD 构造 656 维零空间 N，并直接求堆叠矩阵 [sqrt(W)HᵀN; N] 的 least-squares 解。它不使用新的 B、低维 Gram 或低维 normal 解。两父 augmented 系统秩均为 656。

terminal 和三份 NPZ 全文件 bytes/SHA 固定；通过旧 input_contract 复核两父 binding、原 4/6 tensor mask、32/16/1 分组与训练标签来源、无保护/开发标签。H、K、r、weights、prior 五组数组 identity 与恢复后的同输入旧算法重建记录逐项相同。原历史完整 TRACE 已丢失，本轮使用明确注明来源的独立重建 TRACE 作为数组 identity 对照，不把它称为原历史 TRACE；相关六份原投影/上下文/stat 工件已与历史完整 SHA 逐项相同。

## 数值结果

| 指标 | configured_parent 原版 | configured_parent 修复 | latest_retained 原版 | latest_retained 修复 |
|---|---:|---:|---:|---:|
| max abs(KᵀB) | 4.2038612e-6 | 2.0650148e-14 | 3.0074660e-6 | 3.0198066e-14 |
| max abs(QKᵀB) | 5.6343147e-8 | 1.6653345e-16 | 4.0322392e-8 | 1.4831886e-16 |
| max abs(Kᵀδ) | 2.8636530e-11 | 1.9380114e-18 | 1.7308672e-11 | 1.8024861e-18 |
| ||δ - δ_full||₂ | 2.1792284e-6 | 7.9117828e-15 | 1.6833181e-6 | 1.0338394e-14 |
| 真正相对 L2 差 | 0.0105484522 | 3.8296610e-11 | 0.0081762729 | 5.0216019e-11 |
| 原问题投影梯度 max abs | 3.6108342e-7 | 2.6419839e-15 | 2.5008594e-7 | 2.1588634e-15 |
| normal 方程残差 max abs | 6.7762636e-20 | 2.0328791e-20 | 5.4210109e-20 | 1.0164395e-20 |

两父修复后的目标值分别为 0.14314160666514894 和 0.14208807265791865，与对应完整零空间解在本次 FP64 结果中逐值相同。此处“相同”是本次浮点观测，不是超出机器精度的实数证明。

真正相对误差明确使用 ||δ - δ_full||₂ / ||δ_full||₂，分母非零。历史 RESULT 中名为 physical_delta_relative_l2_difference 的字段实际使用 max(1, ||δ_full||₂) 作分母；本轮没有沿用这个误导名称，也没有改写历史 RESULT。原记录及其更正解释保持原样。

## 非零 prior 公式的静态核对

设 P 是精确的保护正交补投影，a=Pp；U 是修复后正交基，B=UT，其中 T 可逆。取 z0=T^-1 Uᵀa，d=a-Bz0，则 δ=d+Bz，d 与 B 的列空间正交，且

    ||δ-p||₂² = (z-z0)ᵀ(BᵀB)(z-z0) + ||p-a||₂².

因此正确的低维 metric 仍为 BᵀB，prior_point 仍为 z0，数据目标必须使用 r-Hᵀd。代码在重投影/QR 后重新计算这些量，没有保留旧基下的坐标。

这一段是公式与实现的静态核对；本次实际输入 prior 为零，没有额外进行非零 prior 数值实验，也不把有限精度的一次 anchor 投影当作任意尺度 p 下的严格保护证明。秩截断存在时，完整 representer 等价还依赖所保留空间确实覆盖所需 PH；本轮 q=224、没有丢弃 feature 奇异方向。

## 执行与资源证据

新进程正常结束，exit 0，状态 COMPLETED_BOUNDED_NUMERICAL_DIAGNOSTIC。

- entry 至结果构造 wall：1.6313288109995483 s。
- entry CPU：1.5540220489999998 s；完整进程 CPU user+system：1.775871 s。
- 峰值 RSS：77,856,768 bytes。
- CPU soft/hard：30/31 s；wall alarm：60 s；AS：2 GiB；单文件：8 MiB；单 CPU affinity、数值库 1 线程。
- Python 3.12.16、NumPy 2.3.5；版本和线程库实况在 RESULT 中。
- 全部 0：新模型加载、forward、训练、Torch import、Typed 操作、物理工作者。

这些成本不含最终文件序列化及控制器开销。原版探测成本含 Typed 失败操作，本轮没有 Typed 操作，不能拿两个总耗时直接宣称算法加速。

## 恢复谱系与可公开身份

executor reset 前的未执行 7036-byte v2 草稿未恢复。本轮按同一最小修复规则重建为新的 7160-byte 源文件，**不声称其等于丢失草稿**；新源码先冻结后执行。checker 也属本轮新冻结文件。

| 工件 | bytes | SHA256 |
|---|---:|---|
| protected_reduction_v2.py | 7160 | b8b0a350948c30ec7a730e4421cc5108f65981ddb8c7eb7964440b81230bb9ca |
| check_actual_features.py | 24160 | 0279694fe6f075df443a626957363ed5027d59185f20bfd5f367d86a294a1b75 |
| SOURCE_MANIFEST.json | 1646 | b1cd3b0a65e77f86a73f1c58c82a1eed5474eb09cb67927332a5a2ecd19075c2 |
| actual_run/RESULT.json | 15034 | 735c010e417b80880fd819ba174c93bd5539f2022b231ebf203f607dc29721e6 |
| 私有 actual_run/TRACE.private.json | 5231 | e71417010d5b7afb4d404af2ccdd63d2abca9c9f3ff602c8c20a81726308fc93 |

源码和聚合结果可公开；TRACE、输入 NPZ、私有原始投影与回执不随公开白名单发布。

## 仍未由本轮覆盖的条件

这次修复与源 Gram V2 是两项独立证据：源 Gram 实际记录来自旧基，修复后的新基尚未构造自己的 Typed 记录。不能把二者拼成“新基到 Typed 再到模型的完整管线已通过”。此轮也没有完整 q224 Typed 求解、全部 840 块、物理去中心化、F32 实际模型编辑接受或真正独立 holdout。
