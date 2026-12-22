# 下一步人口传播诊断的最小原始记录合同

本文是新增数据需求，不是已有记录、已启动实验或已完成证明。现有 upper32 原归档和首版/本次 NPZ 缺少完整逐时 48 维人口与自由运行 b/v。不得从平均/最终 features 填造这些量。

## 1. 先确定要验证哪一个对象

**A：已运行候选的实际路径传播诊断。**固定实际候选、同一外部输入和 source 版本，研究 e_next = T e + (T − T*)p*。最低信息是 p*、两条路径的 transition 输入，以及初始差；若要逐步与实际误差直接比较，还需要实际 p。由实际执行之后才有的 b/v 构造 T，是事后解释，不是免运行候选的预先证书。

**B：能在有限误差域内有效的闭环上界。**除了 A 的参考原始记录，还须明确整个状态 tube、每个算子的有效导数/差分界、误差归一化及质量/舍入预算。必须证明递推保持在 tube 内。点态 Jacobian、单一观测路径的加权矩阵或成功候选集合，不足以证明全域有限扰动结论。

## 2. 共同身份与原始记录

每条记录必须包含固定 source/build/算子 schema 身份、round/candidate/sample/label/upper-cell/time 索引、实际 installed theta 和对应原残差身份、dt/网格/age/边界域。保留调用顺序：时刻 n 的 b、population、controller/field observation，所用 v，b_next，以及 law_step 后的 population。不能把 n 与 n+1 混用。

| 字段 | A 的用途 | 记录要求 |
|---|---|---|
| reference p*_{0..80}，每个 upper cell 的 40 active + 8 age | 给 (T−T*)p* 真实人口权重 | 原始 f64 little-endian；48 坐标、顺序和时刻明确 |
| 实际自由与 reference 的 b_n、b_next、v_n | 构造两个真实 transition 参数序列 | 原始 native bytes，不从归一化 feature 逆算成“原值” |
| 初始人口及初始 boundary 差 | 有限时域传播的起点 | 即使设计为相同，也保存并验证 |
| 反射/reset 的实际输入与分支 | 确定 B3 四点、边界反射与 age 释放顺序 | 有 source 身份与 gap/bin/branch；不能只给最终均值 |
| 每步人口 sum、L1、最小值及 native 校验结果 | 确定零质量差、非负性和实际容差 | 由完整记录可重算；保留原校验状态，不改 accepted tolerance |
| 自由 p_{0..80} | 与每步真实 E、forcing、符号抵消直接对照 | 若此比较属于目标则必须保存；缺失时明确不作此比较 |

只给某条路径的最终 population 不能支持中间实际 occupancy 或逐步校验。只给数值 T 也不足以证明它来自对应原始状态；至少应绑定原始 b/v、算子版本和构造规则。反过来，如果以已存 b/v 和固定 source 离线重建 T，必须如实记录新增 transition-matrix 构造次数与计算成本，不能称零算子工作。

对当前固定 24×32 个 reference 样例、4 upper cell、81 时刻，保存 reference population 的原始 f64 体量约 95.6 MB；全部 192×32 个候选的自由 population 约 764.4 MB，未含 b/v、索引和压缩。A 若只检查 reference 加权 forcing 的界，未必需要全量自由 population；如果要声明对每一步实际人口误差进行验证，则不能省略它。数据量估算不构成新资源申请或已执行任务。

## 3. B 还缺什么

需要给出并核查完整有限扰动域：population 的非负/质量约束、b 和 v 的范围、encoder/normalization/字段 schema、reset 支撑与 reflection 分支、controller sigmoid 及实际参数的范围。若使用时变权重 w_n，须同时绑定它们及跨时间的范数换算，不能只报告某一步最优加权范数。

对每步矩阵乘积，必须保留非齐次顺序与所有 forcing 项。不能将各步谱半径相乘代替有序乘积；不能因为 population 冻结参数通道混合就假定联合 feedback 收缩。25 步统一 minorization 太弱，binary64 的 1−epsilon 等于 1；后续若改用更紧实际乘积，应明确它是实际路径数值诊断，或另外证明对整个 tube 的有效上界。

严格 native 资格还需要向外数值包络：字段公式/近似分支、矩阵条目、质量差、符号和四舍五入误差都要纳入。只有普通 f64 数值与保存数据的一致性，仍然只是诊断。

## 4. 接受门与范围

预先固定全部候选、输入、方法和成本，保留失败与缺失；不得按发现的结果缩小 tube 或选成功路径。若只得到更小的事后解释误差，不宣称改进了原训练或可部署候选。若有限域条件仍不满足，输出精确失败条件；不把 BP 替代、模型自组织、任务收益或 independent-dev 泛化作为该诊断的结论。
