# Production Riccati Q48 核：尾界、舍入与 128 位安全证明

本文审核一个限定接口：原 P→a、整数服务时长、同一条件 law 的正整数质量、mean-before-flow。
这里的 JavaScript 是独立整数参考与固定向量生成器；不等同于 Rust 已编译、已执行或已接入 owner。
原 owner、profile、费用位置与合法动作均不变。重叠区间只返回 ambiguity，不伪称精确 argmax。

## 1. 精确来源与输入域

原 common_clock_reference.py（18142 bytes，
SHA256 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed）定义
\[
Q=2^{32},\quad a=\frac{4Q-P_L-P_R}{256Q},\quad
P_L,P_R\in[-Q,Q]\cap\mathbb Z,\quad d\in\{0,\ldots,9\}.
\]
所以
\[
u=4ad=\frac{U}{D},\quad D=2^{38},\quad
U=(4Q-P_L-P_R)d,\quad0\le U\le54Q,\quad u\le27/32.
\]
不得先把 \(4aQ=(4Q-P_L-P_R)/64\) 舍入成整数。
任意合法 P 并不保证这个商为整数；该预舍入会改变原 profile。
Q64 表示只有在精确设置 \(X=U\,2^{26}\) 时才是同一个参数，本文主接口仍为原 Q38。

原 conditional_mean 先按正整数 count 聚合，再调用 flow。
count≥1，项数≤64，质量 \(1\le M=\sum c_j\le64\)。
每个 child 的 Q32 raw 端点满足 \(-4Q\le b_j^-\le b_j^+\le0\)。
不能先把条件均值舍入成一个 Q32 点，也不能把 flow 移入求均值。

## 2. Q48 正 Taylor 的逐项包围

令 \(S=2^{48}\)，真实缩放项 \(T_k=S u^k/k!\)。
从 \(\ell_0=h_0=S\) 开始，对 k=1..40，
\[
\ell_k=\left\lfloor\frac{\ell_{k-1}U}{kD}\right\rfloor,\qquad
h_k=\left\lceil\frac{h_{k-1}U}{kD}\right\rceil.
\]
因 U≥0，逐项归纳给 \(\ell_k\le T_k\le h_k\)。
sum 包含 k=0..40；“40 项”在本接口指 40 个正阶项，常数项另含在内。
u=0 时可直接返回 [S,S]。

被省略的首项为 \(T_{41}=T_{40}u/41\)。
其后连续项的比率最多 u/42，因此
\[
\sum_{k=41}^{\infty}T_k
\le \frac{T_{40}u/41}{1-u/42}
\le \frac{h_{40}U\,42}{41(42D-U)}.
\]
由于 \(u\le27/32<42\)，尾界分母严格为正。
取
\[
t_{\rm tail}=\left\lceil\frac{h_{40}U\,42}{41(42D-U)}\right\rceil,
\quad E^-=\sum_{k=0}^{40}\ell_k,\quad
E^+=\sum_{k=0}^{40}h_k+t_{\rm tail}
\]
就有 \(E^-\le S e^u\le E^+\)。不能把 tail 改成向下取整。

## 3. 累计宽度最多 54 个 Q48 tick

这个界使用原 Q38 整数参数，没有扩成任意实数参数的近似接口。

首先 S/D=2^10，所以第一项完全精确：
\(\ell_1=h_1=1024U\)。
第二项区间宽度最多 1。
若上一步宽度≤2，k≥3 时未舍入两端距离最多
\(2u/k\le9/16<1\)；对这样的实区间分别 floor/ceil，整数宽度最多 2。
故 k≥3 的逐项宽度均≤2。

另令单侧项误差 \(e_k^+=h_k-T_k\)、\(e_k^-=T_k-\ell_k\)。
它们都非负，第一项为 0；以后满足
\[
e_k^\pm < (u/k)e_{k-1}^\pm+1.
\]
k≥2 时 u/k≤27/64，所以归纳给 \(e_k^\pm<2\)。

固定整数不等式
\[
27^{16}<2^{32}\,16!
\]
恰好等价于 \(S(27/32)^{16}/16!<1\)。
因此所有合法 u 的 \(T_{16}<1\)，于是 \(\ell_{16}=0\)、\(h_{16}\le2\)。
以后 lower 都是 0。
U>0 时 \(h_{17}=\lceil h_{16}u/17\rceil=1\)，其后一直到 h40 均为 1。
对应尾界的未舍入值位于
\[
0<\frac{42u}{41(42-u)}
\le\frac{1134}{53997}<1,
\]
所以 tail_ceil 恰为 1。
U=0 的整个区间则精确为 S。

汇总：
\[
E^+-E^-
\le 1 + 14\cdot2 + 24\cdot1 + 1=54.
\]
四项分别是 k2、k3..16、k17..40、尾界。
该宽度包含全部逐项累计舍入与截断尾，不只是最后一次除法误差。

还可用
\[
e^u\le1+u+\frac{u^2}{2(1-u/3)}
\le\frac{3443}{1472}
\]
和 \(54\cdot1472<237S\) 得到严格的
\[
S\le E^-\le E^+<\frac52S.
\]
此处的几何级数从二阶项开始，其后比率最多 u/3。

## 4. 保留条件均值的精确 Mobius 整数式

给一个端点集合，定义
\[
Z=-\sum_jc_j b_j,\qquad 0\le Z\le4QM.
\]
真实条件均值是 \(-Z/(MQ)\)，不预先量化。

若 e 是 Q48 的 E 端点，负的 Mobius 输出的 Q32 幅值为
\[
Q[-F(e/S,-Z/(MQ))]
=\frac{N(e,Z)}{D_f(e,Z)}
=\frac{4eZQ}{4SMQ+(e-S)Z}.
\]
e≥S，所以分母≥4SMQ>0。

对下/上 child 端点分别得 \(Z^-\ge Z^+\)。
F 对 y 单调递增，对 E 单调递减；因此最终 Q32 区间取
\[
b_{\rm out}^-=-\left\lceil\frac{N(E^+,Z^-)}{D_f(E^+,Z^-)}\right\rceil,\qquad
b_{\rm out}^+=-\left\lfloor\frac{N(E^-,Z^+)}{D_f(E^-,Z^+)}\right\rfloor.
\]
这个式子同时保留随机条件质量和原 late-backup 顺序。
它也不把 terminal 费用搬进 running driver 或即时 reward。

值域保持可直接验证：
\(N\le4Q D_f\) 等价于 \(Z\le4QM\)，所有 raw 输出仍在 [-4Q,0]。
y=-4、0 两个固定点都能精确返回，不产生域外 outward tick。

## 5. 所有主要中间量的 i128/u128 上界

先完成输入域检查，再做乘加、取负或转换。特别是不能先对任意 i64::MIN 取绝对值。
下面是整个已声明域的上界，不是仅固定测试点的观察。

| 项 | 界 |
|---|---|
| 4Q−P_L−P_R | [2Q,6Q]，严格小于 2^35 |
| U | ≤54Q<2^38 |
| 逐项 lo/hi | ≤S |
| 项乘积 term·U | <2^86 |
| 项分母 kD | ≤40D<2^44 |
| 正整数 ceil 若用 n+d−1 | <2^87 |
| 每个累计 sum 的粗界 | ≤41S<2^54 |
| tail numerator h40·U·42 | <2^92；实际 h40=1 还更小 |
| tail denominator 41(42D−U) | 正且 <2^49 |
| tail ceil 加分母形式 | <2^93 |
| 正 ceil 后加入 sum 的粗界 | ≤42S<2^54 |
| M、Z | M≤64，Z≤4QM≤2^40 |
| Mobius N=4eZQ | <40SMQ²≤40·2^118<2^124 |
| Mobius Df | [4SMQ,10SMQ)，严格小于 2^90 |
| Mobius 正 ceil 若用 N+Df−1 | <2^125 |
| signed −N、−ceil(N/Df) | 原幅值 <2^124；最终商≤4Q |

因此每个表中整数均在 u128 范围内；需要作为有符号量时也严格处于 i128 范围内。
这不授权不受限输入或先溢出再检查的实现。
参考模块逐个乘加检查 unsigned128，符号端点另检查 signed128，并记录实际最大位宽。

若只做精确 Q64 嵌入 X=U<<26，乘 term·X<2^112，
tail h40·X·42<2^118，tail denominator<2^75，ceil 加分母<2^119，
同样安全；公共因子2^26在每个 ratio中约去后与 Q38 逐项结果完全相同。
这不是开放任意 fractional clock 或改变 P coefficient 的许可。

## 6. 负数 floor/ceil 必须正确

Rust 对有符号整数的普通 / 截向 0，不是负数的 floor。
对 N≥0、Df>0，本接口使用
\[
\lfloor-N/D_f\rfloor=-\lceil N/D_f\rceil,\qquad
\lceil-N/D_f\rceil=-\lfloor N/D_f\rfloor.
\]
可把所有除法保持在正幅值域，最后取负。
正 ceil 可用 quotient + (remainder!=0)，避免额外加法；
即使用 (N+Df−1)/Df，上节也已给完整非溢出界。
直接把正数 ceil 公式用于负数是错误的。
例如 −1/2 必须包围为 [-1,0]，−65/64 必须为 [-2,-1]。

## 7. 输出宽度与递归传播边界

在 E≥1、y∈[-4,0] 上，
\[
0<F_y=16E/[4+(1-E)y]^2\le E,\qquad |F_E|\le1.
\]
若所有 child 都是精确点，则条件均值虽然可能不是 Q32 点，仍是一个确定有理点。
E 的区间只贡献
\[
Q(E^+-E^-)/S\le54/65536<1
\]
个 Q32 tick 的未舍入宽度。
两端 outward 后，整数宽度最多2 tick。

更一般地，令
\(W=\sum c_j(b_j^+-b_j^-)/M\) 为条件均值在 raw Q32 tick 下的宽度。
则最终 raw 宽度最多
\[
\left\lceil (E^+/S)W+(Q/S)(E^+-E^-)\right\rceil+1.
\]
因此 “2 tick” 只针对 point-child 条件均值，不能宣称完整多层 Bellman 根误差始终2 tick。
递归必须保留各层 interval，不能用中点代替真值后重新归零误差。
d=0 时 E 精确为1，但非整数条件均值仍需最多1 tick outward。

## 8. 选择语义与接口限制

只有某个合法动作 a 满足 \(L_a>U_b\) 对所有其他合法 b 成立，才有严格 interval winner。
重叠、仅端点接触或无法分辨的相等都返回 ambiguity。
不采用区间中点，不把浮点容差当证据，不生成伪精确 argmax。
原 1e-12 尺度小于一个 Q32 tick，这不能消除 interval 的真实不确定性。
只有单个合法动作时该比较条件为空，返回它不依赖数值排序。
本数学模块没有 owner state，因此没有任何 confirm、扣费或状态变更；实际 adapter 必须保持失败前不改 state。

## 9. 固定向量与独立对照

入口预固定8组 P/clock，含 d0、a/u 两端、P抵消、单个 P tick 的精度边界。
每组6个条件 law：两个固定点、中点、mass64 的近零/近−4 subtick 均值和宽度1 tick 的 child interval。
共48 mean-before-flow向量。再固定6个负数舍入向量、5个严格选择/ambiguity向量。

独立 checker复用已接受的精确48项Taylor/Q96 flow，保留原 bytes/SHA。
对每组先核 Q48 E 包含原精确 E 区间，再核新的 Q32 late backup 包含原 Q96 late backup。
同时核所有逐项记录、54tick界、点均值2tick界、未舍入质量与 128位上界。
该对照不执行 Python reference、更不执行生产Rust；Rust实际准入仍需其原测试流程。
有限向量是实现证据，全域结论来自上述逐式证明。

所有源码、请求、输入和帽先冻结；一次纯数学入口，保存全部返回前缀、计数与首次失败。
任何失败都不能通过静默放宽帽、重选P、降低域或改预期消失。
