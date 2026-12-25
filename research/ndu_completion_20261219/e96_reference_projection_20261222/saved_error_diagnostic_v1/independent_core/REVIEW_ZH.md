# 保存值误差诊断三个小核的独立静态审阅

## 结论与范围

在本轮完整读取的三个小核及明确依赖内，未发现确定的数学或成功路径阻断。此结论限于 SOURCE ONLY：没有导入、AST、运行候选、读取活动科学输出、解码 NPZ、执行模型、AD、LP、exp/log 或派发 H/Git。
本轮 10 个文件合计 57,624 B，首末完整文本、长度与 SHA256 相同。核心清单为 b0621637f6a3a0b0c3e4c2417e2e469c9eac3df89a71c54926060fe248794f25；全部读取身份见 READ_IDENTITIES.json。
本包仍不具备真实外层 H/来源/完整行 join/有限资格/文件 IO 的执行闭包；SOURCE_BINDINGS 中这些实际结果保持 null 是正确的。本审阅不把尚未提交的薄入口记为通过。

## 已核对象

| 文件 | 字节 | SHA256 |
|---|---:|---|
| saved_error_budget.py | 6869 | c91e9302715231de5ae3a9bdfacf53a3f59b12ddfd12a682a707c351a5af5fd5 |
| saved_error_math.py | 5282 | a19899b7e31a44d74a35e0608375dfe860eb99deb3c4b56ba25f58e1e45edd00 |
| saved_error_mac.py | 4834 | e4b5aa32a445041e5dcb4f339ab5797e4106a509398b77e3d824cd67f3e1b669 |
| CORE_CONTRACT_ZH.md | 4428 | d8aecab197b0746577bc1963f690dbfed51be594e18ed753362d6f41607c6061 |
| SOURCE_BINDINGS.json | 1672 | 5805957d2151cf88b093ce0e69b3d6a4ca4f7368a7dd73c0833aec8fe38c21dd |

另核原 hard_mac_actual.py、positive_midpoint.py、staged_root.py，以及固定 endpoint runtime v2 的 e96_saved_rows.py。只读后者的冻结源码，未读 science_run_v1。

## 根矩、实际预测与 log 变换

1. decompose 消费的是实际保存位移对应的 p，不是理想未舍入方向；p/4 为同一有理值精确除四。正的两端 moment 下端是 ratio 的实质前提，必须由入口先解析原有序 160-bit 区间。
2. Y=[L1/U0−1,U1/L0−1] 正确包含真实相对矩变化。G−p、−Y/5−p、C−G 和 G−p/4 均采用向外区间减法，没有把相关量误当独立抽样。
3. K=G+Y/5 与非负半轴相交包含 (y−log(1+y))/5。若 a=max(|Ylo|,|Yhi|)<1，再以 a²/[10(1−a)] 截上界成立；空交集会拒绝证据，不写成零余项。
4. 此 K 只隔离最终 log 变换。字段明确没有分离模型参考曲率、AD 误差或参考到实际的桥接误差。未消费完整 g 时不得补报 g·e。

## 完整 512 顶点与未计算传播

固定集合确为 (511/512)uniform_512+(1/512)simplex_512。三个 hard 向量符号分别为 −Deltaquality、Deltapixel、DeltaMAC；每组长度必须为 512。
hard_support 的 [511 sum(h)+512 max(h)]/262144 是该集合的精确支持值，等于零允许非增；所有并列最大输入索引保留。
每个顶点的候选/基线矩比使用同一权重。分子下端配分母上端给 lower，分子上端配分母下端给 upper；再分别取 512 个最大值得 rL≤rmax≤rU。
rU<1 证实最坏根增益严格正；rL≥1 证实该最坏增益不严格正；区间跨一保留 None。
由 1−x≤−log(x)≤1/x−1，(1−rU)/5≤Gworst≤(1/rL−1)/5 对所有正 ratio 均成立；上下界不要求 ratio 小于一，没有新增 log。
moments=None 时 root 保持 null/not_evaluated。已知 hard 失败可以令四条件合取 false，但不会伪造 root=false；三 hard 全通过而 CE 未评时整体仍 None。

## 保存 q+ 与归一化 MAC

tables 完整核每端 141 个节点、570 个 counts、节点唯一位置、Q=2^52 总质量，以及 actor1/actor2 掩码。
两端 p0/pt/actor0/actor1 counts 与 input_hex 均要求完全相同。固定原语中只有 I→IT 影响此窄差值，增量单位为 3200 个注册路径 MAC。
每前缀 w=c_p0*c_actor0,I/Q²，q=countT/Q，pi=weightT/total_weight。保存权重的正支持、总质量容差和有限 binary64 公分母界逐项核对。
代码逐端实际检查 |q−pi|≤3/(2Q)，并要求 3200 sum w(q1−q0) 与独立传入的完整 cheap MAC 差完全相等。仅冻结权重不能替代这些实际 counts 门。
归一化项先在单前缀内精确形成，再用整数 divmod 对负数也正确向外投影到 160-bit 网格，之后累加整数端点。没有跨输入累加异分母 Fraction。
paired 量化残差与 ±9600 sum(w)/Q 相交；未把投影区间中点当精确值，也没有把剩余差命名为纯曲率。
这些核消费的是已由原父检查器闭合的编译节点：不重新从 input_hex 编译 weights/counts，不重新枚举全部叶成本。后继入口必须真实绑定该原父闭合与完整原件；本审没有替它完成这种准入。

## 位界与计量

returned Fraction 和显式整数检查帽为 16384 位。该合同明确不把 Fraction 内部临时整数、gcd、比较、解析、hash/codec 视作这些标量计数。
在声明的输入界内，单前缀两权重分母乘积至多 2176 位，加上 104 位上游 dyadic 因子和常数仍低于 4096；投影再乘 2^160 不会逼近返回帽。
根矩 ratio 与固定 512 顶点组合的整数长度约为 4096+18 位；与 8192 位 p 相加后的保守长度低于 12350。
a<1 时二次界约分后为 n²/[10d(d−n)]，n、d 来自同一 Y 端点；分子、分母均远低于 16384。cheap 输入为 dyadic，因此支持值累加的分母由最大二次幂控制。
所有标量运算先登记 attempted，形成并检查合法返回值后登记 returned；越帽不会被写为零结果或不可行证明。
Work.first_failure 是 reject 路径的首个算术失败；格式 need 或外部 checkpoint 异常仍必须由薄入口的实际 primary_error 保存，不能仅以该字段为 null 声称无失败。

## 按源码逐调用手核的成功路径计数

下表不包含入口解析、调用者聚合、IO 或资格夹具；abs 的负值支路取保守最大值。

| 函数与输入 | Fraction 返回上界 | integer_operations | input_integer_checks |
|---|---:|---:|---:|
| mean_grid，512 个已解析区间 | 0 | 1027 | 1029 |
| decompose，完整两端矩/增益/p | 33 | 0 | 16 |
| hard_support，512 个已解析 dyadic | 517 | 0 | 2 |
| robust，CE 未计算、完整三 hard | 1551 | 0 | 6 |
| robust，完整 512 配对矩及三 hard | 2581 | 8192 | 10248 |
| paired，单输入两端完整 141 节点 | 180 | 1320 | 2678 |

paired 的两端 counts 检查贡献 1140 个整数加法及 2280 个检查；每个前缀另最多 17 个 Fraction、18 个整数操作、39 个检查；前后固定部分另 10 个 Fraction、8 个检查。
这些分项足以用于后续完整调用界，但不将本表等同于尚未冻结的整个 capsule 上界。8M/32M/64M 三帽原样保留；后继必须给全部解析、每 trial 调用次数及原件最终复读范围。

## 后继准入仍需核的明确接口

- 真实外层完整收尾、失败身份、来源和原件首末 pin；不能以 SUMMARY 的旧三门字段替代 DECISION 五门。
- 逐行完整 ID 顺序、TRACE 与独立 CE_TRACE 的 payload/角色/ID join；物理 TRACE 的 CE=null 不表示独立 CE_TRACE 也未评。
- 有序区间、positive moment、reduced Fraction 和 dyadic/位帽解析必须在调用这些小核前完成。
- 未评 CE、缺件、预算中断与真实科学拒绝分开；旧失败与所有负行保留；新诊断不改变 24 槽、八步或首过选择。
- 文件读取/解压/输出/时间及全部 scalar 调用界、首错与 cleanup 保存仍待薄入口审阅。

以上均为静态源码及数学审阅结论，没有实际诊断数值或运行结果。
