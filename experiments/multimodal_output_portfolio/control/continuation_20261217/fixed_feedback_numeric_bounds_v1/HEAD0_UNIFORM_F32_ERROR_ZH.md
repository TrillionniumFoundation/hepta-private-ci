# Head0的统一binary32 logit误差界与margin/R8桥接

范围：在显式浮点运算条件下推导统一E；不宣称当前PyTorch/BLAS内核已符合。接5706ecbb81a5efed9fa5b144214befdde1b51cdc的R8必要界，不改变其中心X=95899…、accepted基线ef11…或Q2实际门。
本文只读原始文献/官方文档并推导；无H、模型、AST、候选或ref执行。

## 1. 精确对象与必须成立的运算条件

每个logit的精确对象为ℓ=Σ_{j=1}^{16}w_jz_j+b，所有输入是已保存有限F32词的精确有理值，|w_j|,|b|≤4、|z_j|≤1。
这是17项和（bias视为b·1），故Σ|w_jz_j|+|b|≤68。上游tanh/encoder/反馈误差不在本界内，必须另外保证输入词就是这些z。
设每个logit的计算图把17项各使用一次，只作这些乘积及任意二叉求和归约，允许把乘加融合为正确RNE FMA；不复制/重缩放项。
最多17次乘法（含保守计入b·1）及16次加法，共M≤33个舍入节点；任意输入项到输出的舍入路径长度≤17。
标准16项dot后加bias仅32节点；采用上面的33计数同时覆盖显式增广17项实现。融合FMA减少节点/路径，不会增加本上界。
每个节点使用IEEE binary32 round-to-nearest ties-to-even；不含BF16/TF32/FP16、autocast、量化乘法、近似分解或超出上述图的fast-math变换。
任意归约是上述直接项的任意二叉括号/顺序，不等于任意数学等价程序。若多一层有误差的转换/缩放或更多项，必须重计n/M。
全为有限小输入；按部分和树归纳，中间值远小于binary32溢出阈值。不得把NaN、Inf、溢出、饱和或异常重写算作普通舍入。
FMA一次舍入的语义与FTZ对输入/结果的处理有官方定义[S1,S2]；它们不是当前被选中内核的运行证据。

## 2. 普通舍入与subnormal绝对项

写u=2^-24、ν=2^-126（最小正normal）、η=2^-150（最小subnormal间距的一半），并令γ_n=nu/(1−nu)。
对正确RNE且gradual-underflow的单节点，可以写fl(t)=t(1+δ)+e，|δ|≤u、|e|≤η。
证明：normal区使用相对间距界；subnormal区间距恒为2^-149，取δ=0并用半间距绝对界。不能在整个subnormal区只用相对误差模型。
沿每条路径乘上至多17个(1+δ)，其偏差≤γ_17；此乘积引理见Higham原始讲义Lemma2.1[S3]，不要求舍入误差独立。
各本地绝对误差最多经17层放大，放大因子≤(1+u)^17≤1/(1−17u)。于是
\[
 |\widehat\ell-\ell|
 \le E_{\rm gradual}:=68\gamma_{17}+\frac{33\eta}{1-17u}
 =\frac{1156+33\,2^{-126}}{2^{24}-17}. \tag{1}
\]
证明也覆盖负项/强抵消：使用的是原项绝对值之和68，不是可能接近0的最终|ℓ|。正确FMA可以更紧，但本文不借未经核实的融合路径缩小n。

## 3. 允许输入/结果subnormal刷新时的保守界

本节额外允许每个算术节点把subnormal操作数、结果中的任意一部分刷新为带符号0（FTZ/DAZ）；normal算术仍按第1节RNE。
刷新一个subnormal值造成的绝对扰动<ν。乘积wz的输入刷新扰动≤4ν+ν=5ν；加法≤2ν；FMA wz+t≤6ν。
对刷新后的精确结果做RNE，再可能刷新结果，合并为相对原节点精确结果的模型：
\[
 \widehat t=t(1+\delta)+e,\quad|\delta|\le u,\quad
 |e|\le6(1+u)\nu+\eta+\nu=(7+7u)\nu<8\nu. \tag{2}
\]
这里t是原节点、原F32操作数的实数运算值；FMA乘法操作数仍是有界w,z，累加器只作相加。
(2)覆盖输入与输出刷新同时存在，也覆盖只启用其中一种；不能只补输出刷新而漏掉DAZ或中间累加器输入刷新。
用同一33节点/17层路径展开，
\[
 \boxed{
 E_{\rm flush}:=68\gamma_{17}+
 \frac{33\cdot8\nu}{1-17u}
 =\frac{1156+33\,2^{-99}}{16777199}
 <\overline E:=\frac1{8192}.} \tag{3}
\]
这是有理上界，不是经验均方误差。最后不等式直接交叉相乘：
8192·1156=9469952，16777199−9469952=7307247，而8192·33·2^-99=33·2^-86<1。
(1)比(3)小；因此不确定gradual或按(2)刷新时可统一采用保守的Ebar，但是否只存在这两类运算语义仍须核实。

## 4. γ=1/256、1/128 margin与R8必要右端

令r=ℓ_a−ℓ_b，rhat为两份实际F32输出词的精确差；比较使用原词整数/有理数，不再引入一次F32减法舍入。
逐logit界给|rhat−r|≤2Ebar=1/4096。于是：

| 条件 | 可证明结果 |
|---|---|
| 精确实仿射r≥1/128 | 实际rhat≥31/4096>γ |
| 实际rhat≥1/128 | 精确实仿射r≥31/4096>γ |
| 实际rhat≥γ=1/256 | 精确实仿射r≥15/4096 |
| 要事前保证实际rhat≥1/128 | 精确实仿射r≥33/4096是充分条件 |

第一行只保证较弱γ门，不保证实际margin仍≥1/128；本文没有声称Q2已观察到任何一行的前提。
对同slot两个不同target、双向合法rival，实际要求每条gap≥m时，R8必要界中的相加右端为
\[
 \Gamma_{\rm nec}=2m-4E_{\rm flush}\quad
 \text{或更保守地 }2m-4\overline E. \tag{4}
\]
若m=γ，则可用15/2048；若m=1/128=2γ，则可用31/2048。
不能把目标logits间距、求解器实数约束和最终actual检查门三个不同数值都写成γ。旧式2γ−4E精确对应最终actual门γ。
沿5706文的ε=2^-149整数表示，采用Ebar后，弱γ门的pair Q改为[15·2^287−A·D_int]_+；强1/128门改为[31·2^287−A·D_int]_+。
随后仍用2^-298 Q²/(2ΣD_int²)，槽内max、槽间sum。只有严格>64才排除R8；≤64不能证明存在解。
在第1–3节后端条件均已证、特征固定、所有最终C都在盒内时，此界对整个候选域统一，可以把实仿射排除提升为该actual F32门的排除。
后端条件任一未知时仅保留条件定理，不能把Ebar登记成实际已经认证的误差，也不能据此删掉真实F32/UTF8/全树验收。

## 5. 真正还须核实的后端事实

1. 保存/传入的是同一F32 w,b,z词，真实linear宽度16；bias只加一次；没有上游特征或反馈差异被藏入本E。
2. 本次设备、PyTorch build、实际BLAS/oneDNN/CUDA实现、调用形状与dispatch；tensor.dtype=float32不足以确定内部乘法/累加精度。
3. 实际所选算术确属第1节直接17项图及n≤17/M≤33，FMA遵循一次RNE；编译/运行路径无更低精度分解、autocast、近似乘法或其它未分析变换。
4. 对执行这些操作的线程核实RNE和subnormal模式；若刷新，规则不超出(2)。只调用set_flush_denormal或读一个默认值不能证明全部工作线程/不同backend[S6]。
5. actual gap检查取有限输出word的精确差；所有候选均通过最终盒门。若采用其它gap计算、其它box或更多项，重算界。
6. 这些是统一算法/环境事实，不是“测几个logit没有超界”。PyTorch文档明确跨平台及batched/slice不承诺逐位相同[S4]；CPU float32内部也有可选BF16/TF32路径，Linear会受影响[S5]。
7. 当前未收实际内核证明或执行上述核实；backend_conformance、actual_uniform_E、实际R8排除结论均为null。不会以已知旧CPU版本或deterministic选项补成true。

## 原始文献/官方来源

[S1] NVIDIA, Floating Point and IEEE 754 Compliance, CUDA12.2文档§2–4；仅作binary32/RNE/FMA语义来源，不作本任务kernel证明：
https://docs.nvidia.com/cuda/archive/12.2.2/floating-point/index.html
[S2] NVIDIA, PTX ISA8.2，§9.7.3.5–6；明确fma.rn及输入/结果FTZ语义：
https://docs.nvidia.com/cuda/archive/12.2.2/parallel-thread-execution/index.html#floating-point-instructions-fma
[S3] N. J. Higham, Notes on Accuracy and Stability of Algorithms in Numerical Linear Algebra, Report333（1998），Lemma2.1；γ_n乘积引理：
https://nhigham.com/wp-content/uploads/2023/10/high99n.pdf
[S4] PyTorch2.14, Numerical accuracy，数值非结合及批量/逐片差异：
https://docs.pytorch.org/docs/2.14/notes/numerical_accuracy.html
[S5] PyTorch2.14, MKLDNN backend，内部float32精度选项及Linear：
https://docs.pytorch.org/docs/2.14/notes/mkldnn.html
[S6] PyTorch2.14, set_flush_denormal，CPU denormal开关的支持范围：
https://docs.pytorch.org/docs/2.14/generated/torch.set_flush_denormal.html
本文有理常数和(1)–(4)是以上明确条件下的自行推导；未复制代码、未实验验证内核、未修改Q2源码/门/预算。
