# 非二次有限参数边界控制：首次执行前协议

2026-12-14。此文件在首次科学执行前写入。之后如出现错误，保留原始协议、源码和首次输出，修改应单独记录。

## 固定模型与信息

采用 THEORY.zh-CN.md 第7节模型：每 Cell 一个 {-1,0,1} 离散权重，已知对称三状态参考生成元，固定初态全0，输入x=1、目标y=1，beta=3/4。间隔log2的精确半群由三项谱投影有理式构造。每个case的终端likelihood是明确AND或OR结构，整体正下界epsilon解析可证。

| case | Cells | rate multipliers | steps | family | epsilon |
|---|---:|---|---:|---|---|
| one_and | 1 | [1] | 3 | AND | 1/16 |
| two_and | 2 | [1,2] | 3 | AND | 1/16 |
| two_or | 2 | [1,3] | 2 | OR | 1/32 |
| three_and | 3 | [1,2,3] | 3 | AND | 1/16 |
| three_or | 3 | [3,1,2] | 2 | OR | 1/8 |
| four_and | 4 | [1,2,1,3] | 2 | AND | 1/16 |

## 原验证判据

1. 精确核元素非负、每行和1、谱投影幂与直接有理矩阵幂一致。
2. 所有step与joint state，完整联合反向递推等于局部因子式，并保持解析正下界。
3. h变换的全部转移行和为1；实际前向分布等于reference forward乘h/h(initial)。
4. 全部有限路径的受控/reference概率比，精确等于终端g/h(initial)；记录路径枚举数量和总概率。
5. 通过只含局部势值的排己product聚合，逐条瞬时边速率与联合h变换完全相同；保留零factor处理。
6. 对每个snapshot核对精确backward generator作用、保持图支持和epsilon速率界；这是解析连续时间关系在精确时间点的检查。
7. 终端tilt、最优值与KL分解使用精确概率；log用80位mpmath作诊断，预定绝对比较余量1e-60，不把它称为机器严格界。完整路径KL的理论身份由telescoping证明，数值逐项链KL仅作独立诊断。
8. 同输入期望输出提升与(1-epsilon)Var/Z精确一致；记录另一输入x=-1的输出变化，不预设其改善。
9. 一个固定离散耦合反例：以two_and的共同核P0为基础，P=(7/8)P0+(1/8)C，其中C把任意状态送到(2,2)索引；steps=3。同一终端g下独立Cell旧公式必须与真实完整核不同，并满足telescoping及倾斜TV上界。此例不声称是原CTMC的离散化。
10. 一个控制族反例：一Cell终端g=(1,2,3)/3在T要求向右速率2与3/2，不可能由一个共享birth rate实现。

非法输入检查限定为错误rate/steps/epsilon/family/形状/非stochastic kernel与消息角色重复或缺失/epoch不一致；均需明确拒绝。没有把失败样本删除、修改lambda或改比较余量的分支。

## 执行边界

首次在当前研究执行器运行精确Fraction资格，输出与source manifest保留。代码审查后优先通过HeptaRuntime在Colab独立运行同一冻结源码。该有限模型不需要大模型checkpoint、GPU或交易账户。仅在确有不同待验证风险时增加执行，不通过重复通过样本扩大计数。

完整费用分为局部矩阵作用、完整联合对照、路径枚举、数值log诊断、控制调度与回收；本资格不声称这些成本等于生产训练时间。
