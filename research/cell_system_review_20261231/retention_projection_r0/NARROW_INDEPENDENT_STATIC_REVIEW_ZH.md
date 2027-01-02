# 窄域 Bernoulli 保持原语 R0：独立静态审阅

**结论：所审四份固定源码未见必须修改的数学或整数安全问题。** 仅建议把文档的“再次投影逐位不变”明确限定为 selected 概率字，不能解释为整个 96 字节回复不变。本人只读取和核对源码，没有导入、运行 reference/builder、组装 HIA、调用 VM/native，也没有追加测试；作者已有执行结果不作为本次独立执行。

## 固定读取身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| reference.py | 1867 | 95d69cd8f1fda288ac713966f0190c634d27606666f0eabdc0702f9fb8f8fbde |
| generate_hia.py | 4669 | 1df20209bba9e2680d748964a7830d272c0b090996d5dfd9f9fbe2bbeeb81944 |
| bernoulli_retention_narrow.hepta | 9051 | e560ffbe1842106f3b5ee8eb0683f2642050e83095f6eb99b0238065704e6d9b |
| THEORY_AND_BYTE_CONTRACT_ZH.md | 4446 | cf2d6c6446ebb56dd5b8b6763ec0b3d41fa8774609cf83a18a6d40c4fb304a6b |

## 核查结果

1. **一般 d 的等价式成立。** 对整数 P、D 与 2≤d≤2³²−1，ceil((d−1)P/d)=P−floor(P/d)，floor((D+(d−1)P)/d)=P+floor((D−P)/d)。因此 L≤Q≤U 恰好表达两标签的 β=(d−1)/d 数学概率保持。parent 本身满足约束，离散可行集不空。实现没有形成 dP 或 dD。

2. **域检查确实先于危险运算。** Core 首块先核 40/96/0 长度，之后才加载五个字；第二道 guard 核 magic/version、parent 的窄域、proposal≤1.0 的无符号规范位域及 d 范围，随后才除法或调用 retention_numerator。正 binary64 位字范围排除了负零、负数、NaN、无穷。proposal 可以是正 subnormal 或 +0，但从不传给窄域缩放函数。

3. **移位与全部算术都有余量。** parent 和搜索中点始终处于 MIN_BITS..MAX_BITS，所以指数 E∈[1016,1022]，M∈[2⁵²,2⁵³)，移位 E−1016∈[0,6]。P=M<<(E−1016)<2⁵⁹=D。分母非零，D−P 非负，0≤L≤P≤U≤D；d−1、count+1 也不会溢出。该证明针对所有允许的 d，不只 1001。

4. **两个 eager select 分支安全。** lower_step 只有 lo<hi 时进入，向下取中点满足 lo≤mid<hi，故即使提前算 mid+1 也≤hi。upper_step 向上取中点满足 lo<mid≤hi，故提前算 mid−1 也≥lo。hi−lo+1、小幅加法和两个中点均不越 u64，且中点留在原窄域；安全性不依赖 select 是惰性求值。

5. **110 比较上界及最大离散区间成立。** MAX_BITS−MIN_BITS+1<2⁵⁵；每段二分每步将剩余元素数缩至至多原数的一半向上取整，各至多 55 步。lower 的 count<55 与后继累计 count<110 守卫不会拒绝合法终止路径：循环先检查 lo<hi，最后一次比较后 count 可达边界，收敛时直接进入下一段或 publish。两端分别是首个 numerator≥L 和末个 numerator≤U 的字。夹取 proposal 因而给出窄域最大可行网格区间内的最近可行值，并位于 parent 到 proposal 的线段上。110 是搜索中的 numerator 比较次数；初始 parent 缩放和其它域/循环检查不属于此计数，也不是总机器指令上界。

6. **拒绝和字节发布边界正确。** 两种拒绝块均没有 store；全部 12 次输出 store 集中在 publish，所有偏移 0..88 均在先前核过的 96 字节范围。workspace 不写，source 只借读。发布前的 d−1 已由 d≥2 保护。合法输入的预算错误在数学上不可达，仍保留 fail-closed 返回。正式 wrapper 的借用/alias/extent 与实际机器行为尚须其独立资格，不能由本源码审阅代替。

## 文档限定

“可行输入和再次投影都逐位不变”对 **selected 的 64 位概率字**成立。但若第一次 proposal 越界，第二次以 selected 作 proposal，则输出的 proposal 回显字段会变化；整个 96 字节记录不能称字节幂等。建议增加这一句说明，不需要修改运算源码。

每标签额外数学 NLL 上界 −ln β、相同合法历史下的均值/固定子组/最坏 k 项平均上界均可由点态不等式推出；不同尾部排序不影响 max-subset 形式的界。实际 log 舍入、跨时刻累计预算、上层完整模型/状态/currentness/采用权仍另验。该原语不构成净收益或 owner 授权证明。
