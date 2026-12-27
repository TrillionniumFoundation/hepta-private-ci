# ACT 局部编辑究竟保护了哪些行为

对[主干新增证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem)的复核，增量按[文件清单](direct_delta.json)列出。读回三档直接事件模型的 3 份原始 numerical_outputs.npz 和 3 份 head_edit.npz，分别绑定到主干 JSON 指定的 SHA256。这里利用已保存的全模型结果重算，后两次实验只改动缓存隐状态上的 ACT 读出。没有覆盖原始模型、训练，或将标量动作交给现实工具。

## 从原始数组复核

[复核程序](direct_arrays.py)逐档检查 84 个数组、4×6×32 的输入、张量清单、18 项状态、跨设备、时序、分块、并行、恢复、前缀和未编辑输出。跨设备一项另算，原 v1 汇总并未包含它。更详细的边界见[主干勘误](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/DIRECT_STEM_QUALIFICATION_V1_ERRATA.md)。没有从汇总通过反推每个数值检查通过。

|模型|参数实数个数|CPU 与设备的最大绝对差|消去当前输入后历史引起的最大隐状态差|七个头中最大历史差|
|---|---:|---:|---:|---:|
|0.1B|100824092|7.451e-7|6.464e-5|4.613e-6|
|0.5B|503687196|1.013e-6|6.170e-5|2.312e-6|
|1B|996692508|2.384e-6|7.001e-5|2.433e-6|

[完整读数](direct_arrays.json)保留每个头和每一位置。模型执行确实传递历史。七个读出主要对应声明的输入数值组合，不能从这些差值推出对长期记忆的有效利用。模型采用解析构造。参数数量、可重载与通用语义能力分别验收。

## 增加保护点为何仍有反例

原目标为最后一行的最后时点，即从零计数的 (3,5)。ACT 第一个分量加 $1/32$，容差 $2\times10^{-4}$。原先只保护 (0,0) 和 (1,2)，容差 $2\times10^{-5}$。三个模型各自都符合这个具体要求。将同一容差应用到未指定的其余 21 个位置，各有 11 个超限，最大影响约 0.01006。其余 ACT 分量、隐状态和其他六头在记录中保持相等。编辑一个权重行可以隔离输出，无法自动隔离作用场景。

[扩大保护集](protect_direct.py)把 23 个非目标位置都设为锚点。将常数 1 拼入隐向量，把它们排成矩阵 $A$，目标为 $k$。用 SVD 取行空间正交基。记 $v=(I-A^\dagger A)k$，若 $v^\top k$ 太小即拒绝，特别是把目标也加入保护集时。否则令 $\delta=v/(32v^\top k)$。在精确的子空间中 $A\delta=0$，$k^\top\delta=1/32$。可行解在核空间内，由柯西不等式知该方向范数最小。数值计算只对所选奇异值截断后的空间成立。三档数值秩均为 22。以二进制 F32 写出编辑行及偏置，重新读入后，CPU、顺序、并行、分块四组缓存的 23 个保护位置最大改变量均不超过 $5.97\times10^{-8}$。

[扩大保护集结果](direct_extended.json)同时显示未参与求解的反例。沿用原先用于验证前缀的输入，把后半段取负，在目标对应位置得到约 $-1/32$。这对因果前缀没有影响，却暴露了局部编辑在相反方向上的影响。

## 一个范数下界和一次定向修正

以顺序运行中的原目标隐向量为 $x$、取负后对应位置为 $y$、(0,0) 为 $z$。对仿射改变量 $g(h)=w^\top h+b$，恒有
$$
g(x)+g(y)-2g(z)=w^\top(x+y-2z).
$$
若原目标误差不超过 $\epsilon_t=0.0002$，且 $|g(y)|,|g(z)|$ 都不超过 $\epsilon=0.00002$，必有
$$
\|w\|_2\ \ge\ \frac{1/32-\epsilon_t-3\epsilon}{\|x+y-2z\|_2}.
$$
[复核器](direct_signed_residual.py)将记录的二进制浮点数精确转换为有理数，用整数平方根向下取界。比较分母使用扩大保护集后实际写出的权重差和偏置差的合并范数，较只计权重更保守。此界针对实数仿射增量，没有将浮点执行误差当作零来证明设备实现。

|模型|所需权重变化范数至少为|相对扩大保护集版本至少多少倍|单向限幅后取负后缀的最大变化|
|---|---:|---:|---:|
|0.1B|1.336240907|453|2.981e-8|
|0.5B|0.837872259|403|7.822e-10|
|1B|0.664536575|358|2.981e-8|

因此保留原头并另算 $\min(1/32,\max(0,g(h)))$。对原始增量在该区间内的点不变，所有负向变化归零，且输出有界。[结果](direct_signed_residual.json)保留目标和旧锚点。这项修正使用了已经看见的反例。它不会消除其他同方向输入上的误改，且全程没有独立任务价值信号。下一轮必须冻结新输入、应改变与应保持的边界，并通过完整模型前向重测。

## 复算

在单线程 NumPy 2.3.5 环境执行。QUAL 含主干上述修订的 direct_stem/remote_evidence/qualification 中三份 JSON。按[证据索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/DIRECT_EVIDENCE_INDEX.json)准备各档原始 numerical_outputs.npz 和同目录下的 head_edit.npz，RAW01、RAW05、RAW1 指向前三份数值文件。二进制原件留在证据主机，只有仓库中的 JSON 不足以重跑本项。新建输出目录以免误覆盖。跨线性代数库须重新核对舍入和行摘要。

~~~bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B direct_arrays.py "$QUAL" "$RAW01" "$RAW05" "$RAW1" | cmp - direct_arrays.json
python3 -B protect_direct.py "$QUAL" candidate-rows "$RAW01" "$RAW05" "$RAW1" > local-expanded.json
cmp local-expanded.json direct_extended.json
python3 -B direct_signed_residual.py "$QUAL" candidate-rows local-expanded.json "$RAW01" "$RAW05" "$RAW1" | cmp - direct_signed_residual.json
~~~
