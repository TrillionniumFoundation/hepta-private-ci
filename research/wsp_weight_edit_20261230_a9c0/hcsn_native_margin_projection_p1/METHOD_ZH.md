# 原生 10 类间隔投影 P1：冻结数值协议

本独立组件计算每行欧氏投影到 C={t:t_y-t_j>=log(81), j!=y}。它不求 ridge、不改 checkpoint、不运行训练/选择，也不声称整个交替循环原生化。现有 R1/R2 科学协议、HIA 复制内核及 packed161 求解器均保持。

## API 与域（在新原生调用前固定）

`margin_project10_q28(scores:readbuf, labels:readbuf, destination:mutbuf, rows:usize)->u32`。三个非别名同步 borrowed-byte view，每个最多65536字节；rows 为0..819，score/destination 必须恰为80*rows字节，label为8*rows字节。scores 是行优先10列、little-endian signed int64 Q28；labels 是 little-endian uint64 0..9。score 每字在[-2^40,2^40]，即实数[-4096,4096]。gap 固定为 G=1179625963=ceil(2^28*log81)，其 Q28 值比 log81 大约1.1053e-9，不接受 caller 改门槛。

返回1成功、2形状/rows拒绝、3标签拒绝、4数值域拒绝。全部标签与score先验证，之后才写destination；任何这些Core拒绝均不修改destination。ABI拒绝与Core拒绝分开记录。零行仍实际调用内核。host 负责分配互不重叠owner、canary检查及Q28转换，不提供活动集或投影答案。

宿主将有限binary64 scores以nearest-ties-even乘Q后转int64。原生内部用精确i64进行最多9次最大未选错误类扫描；排序等价比较通过 `point*count > sum`，不先除法。停止后 level=sum/count，只在末尾以nearest-ties-even舍入一次，输出label=level_q、wrong=min(score,level_q-G)。同分优先较小类索引；无浮点、无梯度、无宿主求解结果输入。所有和与乘积绝对值<10*(2^40+G)<2^44，距离i64溢出边界充足；所有循环有固定10类或819行界。

## 精度与独立核验门槛

令s_q为输入量化后的向量，g_q=G/Q。精确实数投影的公共水平是一个分母1..10的有理数。最终公共水平舍入误差<=1/(2Q)，所有输出坐标误差也<=1/(2Q)，整数间隔始终>=G。独立参考枚举排序前缀大小0..9，用Fraction检查全部活动/非活动条件，再做有理数ties-even舍入，必须与native全部输出字严格一致。返回后的整数KKT检查要求：所有wrong margin slack>=0、dual>=0、互补乘积恰为0、stationarity/行和绝对缺陷<=5个Q28字单位。只把该离散舍入界称为近似KKT，不称精确实数KKT。

对原binary64输入和原log81间隔，非扩张性给输入量化L2误差<=sqrt(10)/(2Q)。平移 C_g=g e_y+C_0 给间隔扰动L2界<=2/Q，末次舍入再<=sqrt(10)/(2Q)。合计<(sqrt(10)+2)/Q<6/Q；与既有FP64投影比较固定逐坐标门槛6/Q=2.2351741790771484e-8。另给固定FP64参考舍入余量1e-11，不在观察结果后放宽门槛。

## 固定验证集与计数

真实集包含原R1 TRAIN1000父分数，以及原R2四个已冻结theta_128的TRAIN分数各1000行，共5000行。R2原脚本每轮末尾已经计算theta_128投影作为目标/诊断，因此这些是冻结终态对应的真实输入；不重建512步轨迹、不重新fit、不选择新lambda、不读3498历史TEST。宿主以原pen.features/pen.logits、原split、原TRAIN normalizer、已归档theta产生这些输入，随后冻结输入字节与身份，才执行native；FP64/Fraction答案仅用于独立比较。

边界集固定包含全类标签、已可行、全相等、各活动集大小、正负域边界、正负ties-even水平、margin的±1整数邻域；另用固定seed 20261230生成256行整域随机数据。测试一次819行最大批、合法零行、末字越界、末标签无效、score/label/destination长度错及rows=820，要求失败不改完整destination。所有实际调用、参考行数及失败计数分别保留，成功结果不表示全输入机器码证明。

构建使用现有HIA Core v9、direct x86_64 emitter、GNU ld链接与sealed native loader。固定loader及三个helper的既有manifest身份，另记录实际编译模块/源码/ELF身份。此有限依赖边界不等于完整Python/libc/kernel闭包。host不得向native传入已知投影输出；真实权重与逐样本输入输出仅私有Library归档。
