# 原对称实数 gate 盒的潜变量交换与16类归约

条件沿用主定理，两个latent标签没有事件费用或额外奖励差异。增加w端点为c与1-c，0<=c<=1/2；两个latent的image rate区间相同、speech rate区间相同。原独立[-4,4]实数logit盒满足这些条件：c=sigmoid(-8)，rate区间为[sigmoid(-4),sigmoid(4)]。

交换S(w,a0,b0,a1,b1)=(1-w,a1,b1,a0,b0)使逐mask raw、Z、p与A/B/C完全相同。S把w=c与w=1-c两组角点配对。c<1/2时只需评估w=c的16个rate端点组合，同时保留全部32角点的对应关系。c=1/2时weight维退化，原角点已最多16个；其他维退化可继续减少。

因此原状态级实数目标可表示为最多16个gate等价类，各自接连续allocation曲线。两latent的rate范围不同、费用带latent标签或weight盒不对称时，须保留通用32角点结论。

显式Fraction目标还可依据完全相等的(A,B,C)合并：四个二次raw系数只依赖这三个矩，所以等价覆盖全部x而非一个anchor。保留每个原角点ID到代表ID的映射。实数sigmoid端点的区间重叠不构成相等证明；可用符号交换对称性或保持未决。

这不声明Torch重排路径逐位等价；机器准入、共享网络及最终setup继续独立核验。16类减少固定目标的价值比较数，不把完整训练或decoder成本改写为16次。
