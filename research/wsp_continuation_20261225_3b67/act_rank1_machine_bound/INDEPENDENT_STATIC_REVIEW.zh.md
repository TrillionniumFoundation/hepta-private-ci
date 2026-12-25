# ACT rank-one 界：独立静态审查

结论：冻结算术合同下未发现阻断公式或独立oracle的错误。已向root报告可单次执行68合成案例×4算序。本审查只读源码并ASTparse，没有执行bound、qualify或模型。

`T=D+e1`与`E=T+e2`给`|e1|≤u|D|+σ`和`|e2|≤u|W+T|+σ`，因此合成误差恰为`u|W|+u(2+u)|D|+(2+u)σ`；Frobenius三角不等式及α<1给R。rank-one恒等式成立，不适用于rank-two因子消去。

最多n节点的绝对舍入树由`(1+u)^n≤1/(1−nu)`及`nσ/(1−nu)`覆盖，乘积绝对值和再用Cauchy界。每路外层满足`|q_i−s_i|≤(1+u)^2|b_i||t|+u|s_i|+(2+u)σ`。两路相加和`B1||a||≤sqrt(2)||D||`得到M；大B放大下溢项和最终logit舍入均保留。

sqrt_upper以整数平方根及精确有理比较向上取格点，微小正数和大数仍向外。组合使用Fraction。独立oracle在正有限F32格点二分、精确距离比较、偶尾tie，再恢复符号；Fmax上方半ULP阈值正确。struct取得的F32可精确转为F64再Fraction。Fraction不保留零符号，但本资格只验证实数margin和argmax，不能宣称零符号字节一致。

四种点积路径和固定fixture符合2d节点上界。首例merged norm为0但unmerged间隔2^-25且选择1，静态计算与源码断言相同。不可达条件严格性正确：目标1为m+M≤0，目标0为m−M>0，tie选0。

已核全部冻结pin：DERIVATION 925c74bd…，bound f630d5d6…，qualify 90c86a83…；协议1150B SHA`d5978652e773a2bca2baa98cbe93cf84a79fc6318b8ae73ca1cddee0cfb7e615`。实际后端的RN-even、渐进下溢、禁用FTZ/DAZ/低精度乘法、有限中间值、固定输入及base logits，仍是调用者必须建立的条件。合成成功不是CPU/GPU/BLAS合同证明，也不建立真实merged预算或模型质量。

Ogita/Rump/Oishi的作者PDF已打开核对出处：https://www.tuhh.de/ti3/paper/rump/OgRuOi05.pdf 。该文是标准浮点背景来源，rank-one组合界是当前推导，不能称论文证明Hepta实现。真实预算须来自向外计算，不可直接使用norm_report显示小数；概率导出和外部动作需另核调用链。
