# 整数 RNE oracle（符号说明，0执行）

有限binary64精确写为n·2^e。subnormal用e=−1074；normal用带符号n=2^52+fraction，e=expbits−1075。加法移至较小e后精确相加；乘法精确乘n并加e。

对非零结果令L=bitlen(|n|)−1+e，格点指数q=max(L−52,−1074)。q>e时用2^(q−e)整数除法；余数超过半格进位，恰半格只在商奇数时进位；其余情况左移。这同时给normal与gradual subnormal的ties-even，未借用host浮点舍入。

舍入为0时保精确非零值符号；精确零加法仅−0+−0为−0，其余RNE抵消为+0；零乘法符号异或。normal商进位成2^53时右移一位并用已计算的新exponent。超最大exponent给signed Inf，再由叶arithmetic门拒绝。输入nonfinite直接早返。内部Inf/NaN传播只用于finite overflow后的原算序，不产生对外nonfinite成功值。

有限加法的指数差至多2045，精确对齐整数保守≤2099bits；乘法mantissa≤106bits，指数∈[−2148,1942]。舍入divisor/half/shift均在8192bit帽内。报告bit_peak是显式追踪中间量，不冒称Python VM全部内部操作。

固定菜单有residual31、slope21、scale7 11次oracle，共63；24次在输入nonfinite门早返。其余16×4+12×2+11×7=165个逻辑add/mul。33个形状/ABI拒绝不调用oracle。这里只是源级预计，实际counter必须另记录。

R02固定A=1+2^−27、x=1−2^−27、C=−1、ell=1、rhs=0。精确乘积1−2^−54是下邻值与1的中点，RNE独立乘法得1，再加−1得+0；融合表达式留下−2^−54。该行区分本叶被错误融合的可见差异。S05对真实零residual提前返回，不能调用slope。

本参考不计算logcosh/tanh/exp/log1p/expm1/hypot，不求根、不生成partial或模型tape。复用到更高层仍须原profile/forward/row身份、费用/单位/clock、完整联合covariance及拒绝顺序。全局精化或全输入IEEE实现证明不是本有限资格的结论。
