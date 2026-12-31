# storage_gap.py 独立数学与数值资格

## 结论

批准 SHA256 `a48eb074824f36d172168d4c68495e4301fff809410f3c4560650e8f40cd0f5b` 的核心在 **little-endian** 环境进入 adapter freeze；没有发现实质数学错误。实际 adapter 须硬检查 `sys.byteorder == "little"`，因为核心 uint view 使用 native endian。本资格不扩展到 big-endian。

独立资格只执行一轮：4080 个 finite F32、32752 个 finite F64 位型全部匹配 Python `float.as_integer_ratio()`，32 个 inf/NaN 全部拒绝，16 个 tiny seeded direct Fraction 矩阵全部通过。没有导入或调用作者的 test oracle；作者已执行的 12 项控制仅作绑定的历史证据。

真实 NPZ、实际 candidate、actual storage-gap、native forward、packet decode 均为 0。合成 bit decode 与矩阵算术实际发生，不能描述为零计算。

## 位模式解码

F32 采用统一单位 2^-149：subnormal 单位整数是 fraction bits；normal 单位整数是 `(2^23 + fraction) * 2^(exponent-1)`，再应用 sign。F64 normal 的值为 `(2^52+fraction)*2^(exponent-1075)`，subnormal 为 `fraction*2^-1074`。代码消去可约的 2 因子；+0/-0 的实数值为 0，而字节变化由另外的 bitwise 标志保留。

F32 finite exponent 0..254、F64 finite exponent 0..2046 全部覆盖。每个指数取八个代表 mantissa（0、1、2、半范围前一点、半范围、最大值前一点、最大值、交替位）及两种 sign。**这不是全部 2^32 或 2^64 位型遍历。** 预期答案由 struct 解读后调用 Python as_integer_ratio 得到，未复用作者的 exponent/significand 解码公式。F64 numerator 和既约 denominator 也逐项相同。

## Body 与未选行

选定权重行 r_j 的理想第 i 项为 `(a0_i+u*a1_i)*w_j + v_i*kappa_j(u)`，对应列族向权重行的转置。共同 dyadic denominator 仅作精确整数移位。实际更新是两个 F32 存储字的精确实数差，不能先作 F32 subtraction。

未选行的理想更新为 0，但实际改动仍进入 stored norm 和 gap。测试分别覆盖数值非零改动、仅 signed-zero 改动、完全不变与没有未选行。仅 signed-zero 改动可以使实数 gap 为 0，同时 bitwise unchanged 必须为 false。

## 倒数 head 的共同分母

写 u=n_u/2^e_u、w_j=n_j/2^e_w，令 E=max(e_w,149)。共同分母应为 `M=n_u*2^E`；ideal numerator 为 `n_j*(2^e_u-n_u)*2^(E-e_w)`，stored numerator 为 `delta_units*n_u*2^(E-149)`。误差 numerator 的平方和除以 **M^2**，不能忽略 n_u 的非二次幂因子。

独立 oracle 以 `u.numerator*lcm(2^149, w 各项既约分母)` 核对 M，并验证 ideal/stored/error 乘 M 后逐项为整数。测试包含 u=3/4、5/8、float(1/3)、float(2/7)、紧邻 1 的 F64 等情形。

## 范数界

令 S、I、G 为 stored、ideal、gap squared norm。代码核对 `(S+I-G)^2 <= 4*S*I`，即精确 Cauchy 不变量。能量差上界 `2*sqrt(I)*sqrt(G)+G` 与 `sqrt(G)*(sqrt(S)+sqrt(I))` 均成立，取各自向上界的最小值仍有效。由理想 norm 下界减 gap norm 上界后截 0、以及二者上界相加再平方，得到 stored energy 包络。

sqrt helper 的整数 isqrt 给出 96-bit dyadic 包络。16 例全部独立核对 `lo^2 <= exact <= hi^2` 与宽度 <=2^-96。固定 integer/Fraction cap 超限是失败；integer-check 计数不是底层全部大整数算术操作计数，完整成本由 child receipt 计量。

## 实际覆盖、身份和成本

16 例包括 4 个实际 F-order body view、4 个负 stride body view、10 个非 C-contiguous body。全部输入 view 只读；所有 carrier 原始字节和 readonly flags 前后不变。

矩阵核心累计 body entries 285、head entries 59、选定 body entries 174、选定 head entries 37、constraint lines 61、F32 解码 688、F64 解码 352、sqrt intervals 48。这些与标量 decoder sweep 分开记账。

唯一 child wall **0.7515139999995881 s**，CPU **0.716488 s**，peak RSS **25404 KiB**。预算一 CPU、一 BLAS 线程、512 MiB、180 秒 CPU/wall、8 MiB 单文件，没有重试。原 workspace 核心与被执行的 verified copy 在执行前后 SHA 都保持 a48eb...。

冻结：`7ea006eab310933e7572fe9a1112e5454179798d2c50c96d6c8e57f5529ea015`。
结果：`f26e31fe20d4054459a83a7d56e35b3c71644fafc4ea97dfbcce22d6e5ff1791`。
operator receipt：`4d2cd6d6458b4bf1c3a4efd0cc26dd2558f3cb87a004278807358873aa28912d`。

## 范围

此核心仅审计 base_w1/base_w3 两块的单点精确 gap，返回 `other_parameters_bound_unchanged_here=False` 是正确的范围声明。完整十字段、source/candidate/选择行/proxy 身份由 adapter 绑定。单点 gap 不能代替整个存储流水线的统一误差，也不是全部 F32 权重最优性证明。
