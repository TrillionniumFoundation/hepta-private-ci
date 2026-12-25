# 公分母整数核：保留精确值，减少重复约分

前一 full-horizon v2 在冻结500秒CPU软限触发后留下两个完整输入与第三个不完整参考计算，不能称全部验收。本次不增加时限、不改变12输入、费用、eta、模型或状态机；只替换两种精确线性运算。

## 等式

对已约分分数向量 x_i，令 D=lcm_i denominator(x_i)，n_i=numerator(x_i)*(D/denominator(x_i))，于是 x=n/D 且 gcd(D,n_1,...,n_k)=1。最后一条由每个整除D的素数最大幂至少出现在一个原分母，并与该分数分子互素得到。

对矩阵 T=M/E、向量 y=v/G，有

```
(x T)_j = (sum_i n_i M_ij)/(D E)
x dot y = (sum_i n_i v_i)/(D G)
```

Python整数乘加无舍入。最终构造 Fraction 时约分，因此结果与逐项 Fraction 乘加严格相同，不仅浮点接近。33x33乘法的 Fraction 输出约分次数从最多1089项的逐项乘加，降为33个输出；点积降为1个输出。公分母构建仍含真实lcm/gcd成本，缓存只按完整精确输入分子分母键命中，并记录派发、命中、驱逐、整数乘加及最终约分。

## 保留的算法与验证边界

fast_compiler.Compiler 继承原 compiler.Compiler；原 normalize、backward、terminals、branches、historical_mass、bayes_values 和 strict tie 的函数代码均不改变，只 override advance 与 dot。因而同一代码仍走一次未归一化 factored max/sum 和一次逐分支归一化 Bayes 递归。它们共享这次明确限定的精确线性核、原转移核与状态机，不称两份独立环境实现。

v2已经完成的两个六步输入共10个动作的完整Fraction哈希，以及原alpha两步全部105输入中本次12个固定输入的哈希，作为事先绑定回归证据。不得用它们选择更有利的belief或目标。12例仍全部必要，任意缺失/预算失败仍使整体completed=false。

公分母分母65536位、分子131072位、整数运算262208位及1024项LRU缓存是显式实现守卫；原每个结果Fraction65536位守卫保留。出现守卫失败时退出并保留未完成，不截断、不近似、不更换参数。实际最大位长单独记录。新的缓存不复用任何旧求值结果、策略或PMF。

此实现减少算术重复，不能据此宣称全177收益、原159参数球可修复、或生产推理成本已满足。CPU、wall、编译/导出/两个算法及所有失败前置成本分别记账。
