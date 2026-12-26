# 统计量导入的精确数值边界：固定审阅方案

日期：2026-12-14。此目录是独立理论/来源读回工作，不修改既有数学源、原生 core、已冻结 native conformance 或任何 peer 执行记录。

## 问题与范围

原生 `HeadStatisticsV1::from_rows` 通过有界 Q24 行保证 Gram PSD；`compile_head_ridge_v1` 的精确残差参数误差界使用 `G+dI >= dI`。本工作研究仅接收 Q48 整数统计量时可实现的最小充分数值条件，区分数值接受、联合矩可实现性、真实来源与 ID 归属。

实施优先级：对称且逐行非负对角占优（本文 SDD 指 symmetric diagonally dominant，不指 scaled diagonally dominant）的 O(r^2) 精确整数门；一般 fraction-free Schur/LDL 仅给出完整算法和位数边界，不要求原生引入依赖。

## 已固定来源与读取

只读取此前真实 ROG/Colab peer packets、common、actual oracle 和已冻结 native fixture/manifest。源文件先逐字节核对 native conformance 的 INPUT_MANIFEST，并核 body/common/candidate digest 关系。数值部分用独立标准库 Fraction 矩阵乘法/消元，对 packet 中声明的可逆仿射映射作精确逆变换；不重建样本行，不再次训练或运行原实验。

固定读回项目：两个局部分片在本地坐标与 canonical 坐标下的逐行余量；各 n、Q48 可表示性、整数幅度与 bias 条件；canonical 矩阵/右端相加和 actual oracle 与 native fixture 的逐项一致性；所有 ID 的去重与分片数量。数值 PSD 门不声称认证语义映射或 source truth。

## 固定理论/小型算术核验

1. SDD 的平方和恒等分解、非负加法闭包与 ridge 残差界。
2. 最大 r=65、n=65536、Q=2^24、M=8Q、lambda_q24<=2^32-1 的整数位数；不根据实际输出放松。
3. 一个真实可实现但非 SDD 的全一 rank-one Gram，表明拒绝并非不 PSD；一个仿射换基破坏 SDD 的 2x2 精确例。
4. 一个通过 PSD/SDD、bias、rank 和粗幅度条件但没有整数行实现的 n=2 对角 Gram；一个 range(G) 不包含 RHS 的零特征例。
5. 分式消元的零对角语义、精确整除与 Hadamard 位数证明；不声称 i128 足以承载一般 PSD 分解中间量。

这些是新边界的有限推导和读回，不扩大旧结果测试网格，不发起云任务，不宣称已接通新的原生 API。新 API 由另一审阅分工实现后再对指定源作独立检查。

## 通过与失败记录

原始 first JSON 保存所有来源 SHA、全部余量/整数值与布尔条件；任一身份、尺度、相加关系或理论算术反例不满足即标失败，保留记录。此读回不依赖浮点 epsilon。若源包与 manifest 不一致，停止该数值结论，不替换源。后续文稿另写，不覆盖 first 结果。
