# 浮点 partition bounds 到 HIA u64 的外向量化

## 实现范围

已有 HIA kernel 只接收六个 u64。调用者在同一状态、模型、风险参数、费用及完整后续控制类上提供 sound bounds；本模块把已经成立的 bounds 转成保持方向的整数输入。partition_quantization.py 不产生置信区间，不估计 critic，不计算 exp，也不验证外部 bound 的真实性。

令所有从当前状态首先 refinement 的合法完整策略构成集合 C。固定 eta>0 和同一个中心/尺度，调用者保证

\[
0<Z_{\rm STOP}\le U,\qquad 0\le L\le\inf_{\pi\in C}Z_\pi.
\]

公共单位 Delta 是显式正 Fraction，两个整数为

\[
u=\lceil U/\Delta\rceil,\qquad l=\lfloor L/\Delta\rfloor .
\]

源 U 可为正 int、Fraction 或有限 Python float，L 可为非负同类值。float 以其实际 binary64 值的精确有理数解释，不能把一个已经向错误方向舍入的普通估计自动变成 sound bound。bool、非有限值、负值、零 U、非正单位和超出声明有理数位数上限的输入拒绝。

## 1. 方向与停止判定

精确计算给出

\[
(u-1)\Delta<U\le u\Delta,\qquad
l\Delta\le L<(l+1)\Delta.
\]

数据类独立检查这四个不等式。若 u<=l，则

\[
Z_{\rm STOP}\le U\le u\Delta\le l\Delta\le L\le Z_\pi
\]

对 C 中每条策略成立。因为同一 root 上 -log(Z)/eta 严格递减，这足以保证原 ABI 的 weak STOP dominance。它没有增加严格提升、训练可微性或全模型最优性的结论。若外部 bounds 只在事件 E 上有效，整条推论也仅在 E 上成立；失败概率仍由原统计合同负责。

不同 prompt、eta、中心、decoder/scorer、预算时点或参数版本的 bounds 不得混配。L 必须覆盖全部声明的首动作和 suffix，不能使用一个旧 rollout policy 的值替代最优 continuation 下界。

## 2. 锐的量化分辨率

在整数没有溢出的前提下，若 L-U>=Delta，则 u<=l，证明是

\[
u\le U/\Delta+1\le L/\Delta,\qquad u\in\mathbb Z
\Longrightarrow u\le\lfloor L/\Delta\rfloor=l.
\]

因此，当实数 bounds 本身已经分离、量化却不能判 STOP 时，必有

\[
0\le L-U<\Delta.
\]

这个统一常数不能缩小：令 Delta=1、U=1/n、L=1-1/n、n>2。实数间隔趋近 1，但 u=1、l=0 始终不能判定。精确等号 U=L 只有恰在公共格点时才能保留。

这是 bounds 的可判定分辨率，不能直接称为部署 regret 上界：返回 code4 后究竟执行什么动作、额外成本和真实质量，仍由后续控制器决定。两个方向各有小于 Delta 的舍入误差，但利用同一整数格点可得到上述 Delta 的锐充分间隔，而不必放宽到2Delta。

## 3. u64 与有限表示

设 M=2^64-1。无饱和的可表示条件是

\[
0<U\le M\Delta,\qquad 0\le L<(M+1)\Delta.
\]

上界使用弱不等号、下界使用严格不等号。即使 L 稍大于 MDelta，其 floor 仍可能为 M；不能因此错误拒绝已可表示的保守下界。反之 U 稍大于 MDelta 就必须拒绝。

实现先用有理整数商得到 ceil/floor，再检查0..M。没有 float乘除后转int，没有C cast、取模或静默饱和。最小正subnormal除以大单位时，浮点商可下溢成0，精确 ceil 仍是1。Fraction 分子/分母各限4096bit，运算中间量由该输入限制界定；本限制是实现域，不是全部实数的表示定理。

record() 用十进制字符串保存u64，避免经过JavaScript Number丢失端点。arguments() 返回精确Python int tuple；跨语言调用必须继续使用精确u64传输或原始整数JSON字节，不能先解析为binary64再序列化。

## 4. 外部事实、费用和风险中性分支

arguments(..., bounds_valid=...) 要求调用者明确给bool，而不根据数值看似有利自动设为true。该字段不是权限或真实性证明。budget_only_arguments() 将valid设0，并使用未启用的零bounds，保留原kernel的预算不足/仅STOP可行分支。

remaining 必须是本量化与gate调用工作已经支付后的总预算；reserve和min_refine_cost沿用原合同。量化器不扣费、锁预算、运行decoder或证明动作集合真实。真实动作若有零成本，不能借min_refine_cost=0伪装成空集。

eta=0时partition恒为1，应使用原风险中性价值接口。对一般非线性NDU的递推，也不能仅靠这个整数比较替代其完整价值算子。

## 5. 前瞻有限工程检查

独立读取器使用小有理数格点的显式枚举作为参照，不使用ceil/floor公式：
U=i/11，i=1..32；L=j/11，j=0..32；Delta为1/3、1/7、2/5。
共3168组，每组记录输入、两个整数和判定，核对方向、无假STOP和锐间隔条件。

另外保留u64边界、subnormal、大单位、float2^64、源表示位数、负值/非有限值、伪造数据类、显式bool与预算传输等正反例；没有模型、随机抽样、HIA重发射/重执行或自然质量试验。

本说明和源码须先固定，再运行独立的小型stdlib gate。预算为1CPU/256MiB、CPU5/6秒、墙钟10秒；完整日志、失败和原结果保留。工程结果仅覆盖所声明有限域用例；方向与分辨率结论来自前述证明。

对应原kernel合同见 ../CONTRACT_ZH.md，原生结果见 ../results/native_gate_20261217/README_ZH.md。

