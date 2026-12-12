# 原 cce6 全部 12 表的独立严格区间验证方案

状态：纯数学及实现计划，0 本轮公式扫描、0 矩阵指数验证。完整程序、owner 与最终可执行协议还须审查。该方案检验原字，不重放或替换 Torch，不进行神经计算、优化器训练、策略 DP 或候选选择。

## 1. 三层对象及身份

令 q_raw 为固定 cce6 的八个 F64 参数按精确二进制有理数解释。令 Q* 为原 `joint_kernel.py` 公式在理想实数中求值的有限 CTMC generator，源码十进制浮点常量按 Python 实际 binary64 常量精确解释，正态 CDF、exp、sigmoid、tanh 按对应实函数解释。令 Q_s 为 checkpoint 已存的 generator 字值，T_s(t) 为已存 table 字值。三者不可互相偷换。

从原 archive 到当前 core 的完整 typed 身份已经独立核对。验证须重新绑定 cce6、原 84c、原 STARTED/COMPLETE、六个源码和本轮身份结果的完整 SHA。必须核每个 dt×drive 一次且不缺、不重、无额外表，shape 为 33×33。固定顺序：drive=-1,0,1；每个 drive 的 dt=1/4,1/2,3/4,3/2。

## 2. 向外舍入的整数区间原语

使用 Python 任意精度整数，区间 [l/2^p,u/2^p]，l≤u。每个加减、乘、除、定点精度转换均对下端 floor、上端 ceil；除法只准分母区间不含零。平方须处理跨零区间；sqrt 由整数 isqrt 给下端，再按平方是否精确决定上端加一。所有 F64 先按位解码为精确 dyadic，拒绝 NaN/Inf 和非规范类型；禁止把 decimal 文本重新作为数学实数常量。

参数与 Gaussian 计算固定 p=2048。矩阵计算固定 p=192。转换只向外；不截断负结果来隐藏误差。对已证明的概率实函数，可以与 [0,1] 求交，但该逻辑必须在源码中明确并核区间交非空。所有运算调用和输入范围有固定计数/上限，预算失败不降低精度、不放宽门。

## 3. raw→Q* 的实式区间

固定接收域 |raw_i|≤2，因此 sigmoid/tanh 所需 exp 的自变量绝对值≤4。对 x≥0，以 k=0..512 的非负 Taylor 和包围 exp(x)。首省略项为 x^513/513!，后续项之比≤4/514<1/2，所以余项≤2x^513/513!；负 x 用正区间的倒数。若源公式需要更大输入范围则本协议拒绝，不另开精度分支。

pi 用 Machin 恒等式 `pi=16 atan(1/5)-4 atan(1/239)`，每个 atan 固定 k=0..1023 的交错和，余项以首省略项的绝对值界定。对 sqrt(2*pi) 使用上述整数 sqrt；由此得到 1/sqrt(2*pi) 的严格区间。

标准正态 CDF 使用

\[
\Phi(z)=\tfrac12+\frac1{\sqrt{2\pi}}
\sum_{k=0}^{\infty}\frac{(-1)^k z^{2k+1}}{2^k k!(2k+1)}.
\]

原有限体积的归一化 reset means、sd 和 bin edges 逐步使用原实式。实际区间必须证明 |z|≤32。固定计算 k=0..2047；绝对项的比例满足

\[
\frac{a_{k+1}}{a_k}=\frac{z^2(2k+1)}{2(k+1)(2k+3)}\le\frac{512}{k+1}.
\]

因此从 k≥511 后单调不增，首省略项 k=2048 给交错尾界。前面各项可能很大；必须使用完整 2048-bit 向外区间累加，不能浮点求和后补一个经验 epsilon。区间宽度门会检验抵消误差是否仍足够小，超门即失败。

每侧 reset 的 32 个 edge CDF 只算一次并共享，31 个 bin 为相邻差；总分母是末端 CDF 减首端 CDF。必须证明分母下界>0、每个理想 bin 非负、全部边界严格递增；理想求和为一来自代数望远镜恒等式。不能把每个已舍入比率的 F64 求和一当作该证明。

按原 formula 生成三份 Q* 区间；active 的左右率必须分别有严格正下界，recovery rate 有严格正下界。ideal row-sum=0 来自构造恒等式；不需要强迫包含同一实数的独立 interval endpoints 求和恰零。保存每个物理量、每个 generator entry 的区间和实际存储字的精确偏差界。

## 4. Q_s→全部十二张指数表的区间

先对实际 Q_s 的精确字值检查：offdiagonal≥0，diagonal≥-512，并令

\[
B=I+Q_s/512\ge0,\quad \|B\|_\infty\le2.
\]

这两项是本次原件准入，不预设已通过。设 h=1/2048，xi=512h=1/4，则

\[
e^{hQ_s}=e^{-\xi}\sum_{k=0}^{\infty}\frac{\xi^kB^k}{k!}.
\]

固定截取 k=0..32。由 xi||B||∞≤1/2，尾部的 row-infinity 范数不超过

\[
r_{33}=2\frac{(1/2)^{33}}{33!}.
\]

e^-xi≤1 已用于这个保守界。每个 entry 的尾部非负且≤r33，因此向 interval 上端添加该有理界、下端不添加。所有有限项/矩阵乘法本身另由定点区间覆盖。尾项代表任意多次内部跳转及 reset；不是人为限制 jump/reset 次数。

对该 h 时间区间矩阵固定平方九次得到 t=1/4 的指数区间。再由精确 semigroup 恒等式派生：E(1/2)=E(1/4)^2，E(3/4)=E(1/4)E(1/2)，E(3/2)=E(3/4)^2。每个 drive 都做同样完整过程，共三个基准指数、十二个目标 interval。全部表单独对原 T_s 进行逐项比较；不是只验一张表就把其他表按源码宣称通过。

每个 drive 固定 32 次 power matrix multiplication、9 次 squaring、3 次派生 multiplication，即 44 次 33×33 区间乘法；三 drive 合计132次，4,743,684个标量点积乘项，非负区间上下端合计9,487,368个整数乘项，另有系数缩放与严格尾界计算。不使用 BLAS/Torch/SciPy；不安装环境。

## 5. 从存储 generator 到 raw 理想 CTMC 的误差桥

由第三节的逐项区间计算严格有理 epsilon，使 `||Q_s-Q*||∞≤epsilon`。由原 Q_s 字值计算

\[
\eta=\max\left(0,\max_i(q_{ii}+\sum_{j\ne i}|q_{ij}|)\right).
\]

Q* 为精确 Markov generator，故 `||exp(tQ*)||∞=1`；一般矩阵对数范数给 `||exp(tQ_s)||∞≤exp(t eta)`。Duhamel 恒等式于是给

\[
\|e^{tQ_s}-e^{tQ^*}\|_\infty
\le\epsilon\int_0^t e^{u\eta}du
\le\frac{t\epsilon}{1-t\eta},\qquad 0\le t\eta<1.
\]

最后一步来自 exp(x)≤1/(1-x)，因此全部桥接检查只需有理运算。t=0/eta=0 都按同一右端有限定义处理。将此界加上第四节的原 table 到 exp(tQ_s) 上界，即得到原 table 到 raw 理想有限 CTMC 的严格误差界。它不能证明每条 Torch 原语正确舍入，但可以独立验证最终导出结果的误差。

## 6. 冻结数值门与失败含义

下列门在任何本轮数值扫描前固定，不按观察的误差调整：

| 门 | 固定要求 |
|---|---|
| raw 范围 | 各项有限且绝对值≤2 |
| Gaussian argument 域 | 每个完整区间绝对值≤32 |
| physical 实式区间宽度 | 各项≤2^-400 |
| physical stored→ideal 最大偏差 | 各项≤2^-45 |
| Q* 区间 row-infinity 宽度 | 每个 drive≤2^-400 |
| Q_s→Q* row-infinity 偏差 | 每个 drive≤2^-38 |
| Q_s offdiag 与 uniformization 域 | offdiag≥0、diag≥-512、B≥0、||B||∞≤2 |
| E(tQ_s) 区间 row-infinity 宽度 | 每张表≤2^-120 |
| 原 T_s 值 | 全部有限且逐项≥0 |
| 原 T_s 精确行质量误差 | 每张表≤2^-36 |
| T_s→exp(tQ_s) row-infinity 偏差 | 每张表≤2^-36 |
| T_s→exp(tQ*) 组合偏差 | 每张表≤2^-35 |

源 provenance、数值 profile 字符串和所有原件身份分别报告；即使最后全部门通过，也只称“在本协议严格误差范围内的最终表资格”。不称逐字重现原 Torch，不称实际 F64 表恰好质量守恒，不称连续 Brownian 精确首达。

任何门、预算、完整收据/工件或源身份失败，保留全部已完成 prefix、原输入和成本；不降低位宽、不更换 solver、不改 table、不重跑。若某一个门失败，只能如实报告本次有限方案未闭合，不能据此证明该物理模型错误。

## 7. 成本与输出范围

拟完整 owner 合并上限60 CPU秒、90 wall秒，唯一子进程；这只是执行前预算计划，尚无本轮科学运行。Gaussian固定64次×2048项；如果共享边界未严格复用导致超过固定计数则拒绝。矩阵固定132次乘法。实际计数需源码明确输出并由 owner 重核。

0神经前向、0反向、0梯度训练、0新策略 DP、0新世界、0候选、0随机熵、0部署。区间与原表/参数只读；全部原件保持不变。完整结果包括所有3 generator、12 table、所有entry误差界、质量缺陷、失败门、源/原件 pins 和完整成本；预计原始输出≤32MiB，最终上限会在源码工件集合冻结时落实。owner沿用已审的单child portable范围、明确home41容量/1MiB收据reserve，不宣称未知后代运行时隔离证明。

不因这一表检查追加 NN/DP。将小表误差传递到实际模型动作或价值还需要独立的 margin/Belief/normalization 条件；本协议不代替这些问题。
