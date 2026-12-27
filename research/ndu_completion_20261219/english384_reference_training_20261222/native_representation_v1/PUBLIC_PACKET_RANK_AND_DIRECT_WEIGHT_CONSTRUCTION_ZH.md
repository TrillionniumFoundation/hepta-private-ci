# 原始公开输入的精确秩与直接权重构造

## 已计算结果

本文件使用已接受 COMMON_CLOCK_GRAPH.json（6,376,979 bytes，SHA256 2f5501706b13eeb33b79fd33de6ee1b649a4e1fec7cec74093505a87f426df09）的全部240个 queried choice。完全相等的384维整数 packet 分别去重：左48、右48；32 controls 有5组。未调用H、encoder、fit、oracle、teacher或校准集。

左右48×384矩阵各满行秩；controls的5×32矩阵满行秩。两种独立算术核对：先用65521素数模下的精确整数消元，再对实际选中方形minor做BigInt Bareiss整除。左右完整行列式分别为275/273个十进制字符，余数1712/35850；controls余数25606。完整整数、原packet、对应gid和pivot保存在同目录PUBLIC_PACKET_RANK.json；不是浮点rank阈值结论。

模数通过逐除数检验；所有模乘小于65521²<2^53，V8 Number的整数运算精确。独立Bareiss每次除法都检查余数为零，左右各35,720次，最大中间整数911/907 bits。

## 从packet响应到原共享权重

令D_L为48×384原Q24整数矩阵，Q=2^24，X_L=D_L/Q。任意实响应向量h_L均有共享线性解

\[
 w_L=Q D_L^\top(D_LD_L^\top)^{-1}h_L,
 \qquad\|w_L\|_2^2=Q^2h_L^\top(D_LD_L^\top)^{-1}h_L.
\]

右侧同理。满行秩的5×32 controls矩阵也有右逆；控制系数仍必须满足原L1约束，可先使用最小L2解并检查实际L1。每列独立，原bias可取0。以上是确切实数构造，尚未给任何新策略的参数可行结论。

若有限响应满足所选策略全部必达row的严格动作比较，可统一正比例缩放响应与权重。缩放上界由原C、clip headroom及量化余量共同决定；下界由每个row预先计算的eta与实际响应gap决定。必须核两个界有交集。

原C中每侧L2上界rho/8，controls L1上界rho/2，bias绝对值上界rho/8，rho=65535/65536。若从实系数精确RNE到Q24整数p，可预留每侧10/Q、controls16/Q、bias1/(2Q)的充分余量，然后以p/Q作为可精确表示的F64 master。最终仍核原整数C不等式、typed export及原reader。

逐row充分gap采用 eta=(ceil(sum(abs(x))/Q)+5)/Q；见 FIXED_PUBLIC_INPUT_QUANTIZATION_BOUND_ZH.md。目标3用严格最高仅是充分构造；原tie→3析取保留。没有满足某个充分gap或200步未收敛不得写成native无解。

## 完整240行响应实际只有90维

以每个choice的左packet、右packet、controls类别构造B∈{0,1}^{240×101}，每行各块恰有一个1。原native preclip每列始终可写为m=B u；单侧与controls的RNE已全部包含在u内。这一式对任意原参数成立，不依赖连续仿射近似。

模消元给rank≥90；独立BigInt矩形Bareiss对全部矩阵作1,006,752次已检查整除，得到90个pivot及150个严格为零的剩余行，选中90×90 minor行列式为1。因此rank(B)=90。由于三个packet矩阵均满行秩，连续共享输入矩阵的列空间等于B的列空间；增加一列常数bias不会扩大它，因为B中任一块的所有列之和就是常数列。

原800×4+bias共3204个master参数在这个固定输入集上，每列连续preclip响应只有90个有效自由度。原native整数preclip也满足同一组150个线性恒等式；最终非线性clip后的分数向量不被称作90维。

这给出较小的可行性构造问题：先在B的响应空间选择四列分数，再通过左右及controls右逆求原权重，并验证C与定点动作。它不能表达违反加性恒等式的旧四点目标；旧XOR反证仍然成立。

## 比两动作环更强的必要条件

对每个非3目标t及其他合法b，原整数preclip必须满足m_t-m_b≥1；目标3不被强行替换为固定方向。把m=B u代入，得到共享的有限线性不等式。若这些必要不等式有一个非负有理对偶组合，所有u系数严格消为0而右端为正，即得到原native结构反证；它同时覆盖跨controls和多动作耦合，范围大于逐pair cycle。

无反证或松弛可行仍不是原C、真实tie或量化实现证明。原生正收益只在新策略完整Rpi的实际原reader选择一致、参数/导出核通过后才能继承。

## 计算范围

本次为functions.exec V8上的整数矩阵计算；无新的H或外部模型执行。完整数据和两条算术路线可复核，未把满秩推成NDU提升，也未给出新参数、训练速度或多模态规模化结果。
