# HCSN 初态 signed Jacobian：独立存档复核

## 1. 结论与身份

**96/96 份点证书通过独立整数复核，未发现阻断发布的问题。** 它们覆盖固定表的 48 个不同 self block、每个两条原路径，排除在 `[-30,30]×K` 的独立放宽 Jacobian 族上用这两条路径的任何正权重获得统一一步因子 `q≤1`。它们不是 96 个独立任务样本，也不是实际非线性系统不稳定的证明。

已完整只读审阅 [检查器](hcsn_invariant_domain_followup.py)、[主说明](hcsn_invariant_domain_followup.md)、[回执](hcsn_invariant_domain_followup.receipt.json) 和 [结果](hcsn_invariant_domain_followup.json)。核对的身份为：

| 对象 | SHA-256 |
|---|---|
| 新程序 | `09d7e9935550398c5ccb7577b2273c39f5bb87e35cb040b94dbb1a17aa8acc32` |
| 完整新 JSON，1,804,811 字节 | `1cb114688ecd71c7aa5a82cb795e251392f834b6ef50c56d3cffab6b86881860` |
| 原 TABLES | `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79` |
| 保存的 A/A′ 紧凑编码 | `a639e6132e0c4e09c3b324273011d1c5a3249afd5d1318b8fc1cc913b83b0b50` |

原表 Git blob 为 `0993ee42752389f1f44ce81e382726c85e4392ec`，来自 carrier `5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b` 的 `qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json`。源模型、FP32 backend、区间核心和实数参考的对应关系见 [前一份独立审阅](hcsn_certificate_independent_review.md)。A/A′ 摘要也与此前已观察的 u=0 几何摘要相同。

## 2. 独立执行了什么

独立计算没有 import 新检查器、旧 contract/verify、NumPy 或模型。它从 Git 原字节自行拆解 binary32 的 sign/exponent/mantissa，直接构造 Fraction，没有浮点中转。六个 seed 的 parent recurrence 两两相同；独立重建的 48 组 self 三元组和全部 28 维 `c=F w_self` 均与存档逐项相同。

随后使用显式 27×28 的 P 和 28×27 的 B 做矩阵运算并核对 `PB=I27`，而非调用程序的 prefix 函数。保留原声明的区间舍入时刻，重建 `PAB`、`PA′s0`、`cᵀB` 后组成完整有符号区间。全部 96 个投影区间摘要、各下矩阵的 729 个元素、27 维整数证人、全部余量、支持数、最小分数和最大元素包络均与存档相同。

这是对保存包络的独立投影和整数证明复核。A/A′ 本身仍来自原已审区间核心，不是第二套独立求逆/指数区间实现，也不是形式化验证。

## 3. 数学与结果

`s0=(r,0,0)`，其中 `r[2]=1/4,r[7]=1/2,r[12]=1/4`，故 `m_active=1,age1=0`，确实在 K 内。u=0 时 g=1，因此

\[
J=A+(A's_0)c^T,\qquad PJB=PAB+(PA's_0)(c^TB),
\]

其中 `(cᵀB)_j=c_(πj)−c_(π(j+1))`，符号必须保留。源码和独立计算都是先加完整反馈，再取整个矩阵区间的绝对值下界；没有把 J 替换成被动 A，也没有把 A 的单项 `[0,1]` 范围套给 signed J。

实际检查的是 `0≤L≤|PJB|` 及

\[
100L_{\rm num}v-101\cdot10^9v\ge0,\qquad v\ge0,\ v\ne0.
\]

若正 w 满足 `|PJB|ᵀw≤qw`，则

\[
q w^Tv\ge w^T|PJB|v\ge w^TLv\ge\tfrac{101}{100}w^Tv.
\]

因为 `wᵀv>0`，必有 q≥1.01。转置方向是加权 l1 列和；v 是反证向量，不是范数权重。v 部分为零、部分余量为零均不破坏对 q≤1 的严格排除。

| 路径 | 已核组合 | v 正支持数 | 最小严格比值与位置 |
|---|---:|---:|---|
| `(0,…,27)` | 48/48 | 均为 27 | `6927020396606929/6637898500000000`，`65323_cell7_path0` |
| `(27,26,0,…,25)` | 48/48 | 均为 17 | `33304100971/28000000000`，`65209_cell7_path1` |

两项最小值分别约为 1.0435562394644824、1.1894321775357144，全部超过 1.01，未解析数为 0。NumPy 仅提名 v；整数不等式不要求该提名是精确 Perron 向量，也不依赖浮点谱半径作为证明。

## 4. 适用边界

本次使用 K 内真实初始化，补上了旧纯 age 顶点不在 K 的具体缺口。但是初态真实不自动证明 u=0 会在原 input/bias 与允许输入集合下发生。TABLES 只给 recurrence，本次没有实际输入实现的证明。

s0 位于 K 边界；命题针对完整零质量 Z 上的统一矩阵范数条件，不宣称所有 Z 方向都可由真实允许输入产生。它不否定 K 不变性，不撤销固定被动 `A(0)^16` 的正证书，不排除其他范数、多步乘积或保留输入/状态耦合的更小目标族。

实际逐操作 FP32、跨 Cell、异步、迁移、参数/拓扑改变、任务净收益与 RSI 都没有因此获得正证书，也没有被证明不可能。主说明保持了这些界限。

## 5. 本次成本

独立重算实际退出 0，自身 CPU **1.185069528 秒**，内部 wall **1.189697804 秒**；包含存档/原 TABLES 读取与全部投影、证人重建，不含 Git 子进程 CPU、源码阅读和报告写作。新增 geometry、NumPy 导入、模型 forward、fit、LP、episode、HIA/VM 与云任务均为 0。

这是与作者 run、同程序 check 分开的存档复核，不能混作一个运行或独立任务样本。此前一次工具调用在派发前中断，没有执行数值计算，不计为数值失败或成功。
