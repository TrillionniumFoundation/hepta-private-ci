# 用两个 u64 精确表达 one-hot 严格 margin 判据

## 目标与资格

本构造解决一个具体表达障碍：现有 Rust margin 推导中的乘积最多需要 100 位，而当前 HIA Core scalar 合同没有原生 u128。下文给出只需要 u64 checked 乘加、固定宽度移位/位运算、无符号比较和有界控制流的精确构造。它不要求向 HIA 增加一种整数类型。

这是一份数学构造及独立整数参考核查计划，不是已经编写、admit、emit 或部署的 HIA 程序。原 HIA UNKNOWN、真实 ABI、编译器正文、调用授权和全成本测量仍各自保留。候选 gap 仍须由原可信 statistics 和真实量化 candidate 重新计算；对任意来路 JSON 作同样比较不会生成证明权力。

来源：`hia-current-manifest-root-v1/CURRENT_CORE.md` 56,879 B / SHA256 `3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65`；原 `cell_head_ridge_certificate.rs` 9,213 B / SHA256 `71e2529ed9f0e991fa3c8c780bed06e514c8b7aef907aacd1d1a571d6b5fde6a`；`local-read-onehot-margin-integer-bound-v1/PROOF.zh-CN.md` 6,171 B / SHA256 `a36fea04b1cbec6f13db4a14e2cceba492710e16d4ba22f47f8258743d4f6105`。

## 1. 明确输入域

令 Q=2^24，正整数正则编码 L≤10^6 Q，正整数动作 margin M≤2^28。原证书的非负 gap 为 G=N·2^e，0≤N<2^128，e 为 i32。规范零为 N=0、e=0；非零 N 为奇数。要判定的严格条件为

\[
G < A2^{-74},\qquad A=LM^2.
\]

输入把 N 表示为 `(n_hi,n_lo)` 两个 u64，N=n_hi·2^64+n_lo。指数采用有偏无符号表示 E=e+2^31，范围为 0…2^32−1。这个表示是新接口提案，不能直接把既有 wire bytes 换一种含义；若输入本来是 i32 的 32 位二补码，可在边界用符号位 XOR 得到此偏置表示，仍须明确端序与类型。

非法 L、M、word、E 或不规范 gap 应先拒绝。M=0 不满足严格正 margin 的前提，不在有效比较域中。所有后续算术建立在这些前提上。

## 2. 100 位乘积只需五次 u64 乘法

设 B=2^32，先计算 S=M*M≤2^56，故该乘法不溢出 u64。分解

\[
L=l_0+Bl_1,\quad S=s_0+Bs_1,
\]

其中 0≤l0,s0<B，l1<2^12，s1≤2^24。计算四个积 p00=l0*s0、p01=l0*s1、p10=l1*s0、p11=l1*s1。分别小于 2^64、2^56、2^44、2^36；每项均可使用 u64 checked multiply。

依次定义

\[
d_0=p_{00}\bmod B,
\quad t_1=\lfloor p_{00}/B\rfloor+(p_{01}\bmod B)+(p_{10}\bmod B),
\]

\[
d_1=t_1\bmod B,
\quad t_2=\lfloor p_{01}/B\rfloor+\lfloor p_{10}/B\rfloor+p_{11}+\lfloor t_1/B\rfloor,
\]

\[
d_2=t_2\bmod B,\qquad d_3=\lfloor t_2/B\rfloor.
\]

t1<3B<2^34，t2<2^37，所有加法也在 u64 中。按进位展开可直接得到

\[
A=d_0+Bd_1+B^2d_2+B^3d_3.
\]

最终 `(a_hi,a_lo)=(d2+B*d3,d0+B*d1)` 精确表示 A。已知 A<2^100，所以 a_hi<2^36。输出拼接可用无重叠位 OR，不需要两个已满 u64 的 checked 相加。

这里的“五次乘法”仅指构造 A 的数学原语数，不是整个判据、原证书、HIA 指令数、CPU 周期或端到端训练成本。

## 3. 不移动巨大指数的精确 dyadic 比较

对正数 pair 定义 bitlen：高 word 非零时为 64+bitlen(hi)，否则为 bitlen(lo)。逐次无符号右移 1 即可求单 word bitlen，最多 64 次；不依赖未声明的 leading-zeros 指令。

G=0 时，A>0，严格比较直接为真。否则令 bN=bitlen(N)，bA=bitlen(A)，两者均在 1…128，且 bA≤100。计算两个**无符号有偏最高位阶**

\[
T_N=E+b_N,\qquad T_A=2^{31}-74+b_A.
\]

它们都是非负且小于 2^33 的 u64。对全 i32 指数域，比较 TN 与 TA 等价于比较 e+bN 与 −74+bA；不需要把 e 强转成移位数。最高位阶不等时，TN<TA 当且仅当 G<A·2^-74。

位阶相等时，有 e+74=bA−bN。只把较短 mantissa 左移长度差，再作两个 u64 pair 的字典序**严格**比较。移位量最多 127，而且结果 bitlen 恰好等于较长者、至多 128，不丢有效高位。若 bN=bA，直接比较 N 与 A。相等返回 false，保留严格 margin 要求；没有把 ≤ 判据误用在平局上，也没有把阈值粗减 1。

## 4. pair 左移必须分支避开 shift-by-64

对 `(hi,lo)` 左移 s，且已证明 bitlen+s≤128：

- s=0：原 pair。
- 0<s<64：高 word 为 `(hi<<s) OR (lo>>(64−s))`，低 word 为 `lo<<s`；每个 word 的左移按固定 64 位保留低位。
- s=64：由宽度前提知 hi=0，结果为 `(lo,0)`。
- 64<s≤127：同样 hi=0，结果为 `(lo<<(s−64),0)`。

这样每次实际 word shift 的计数均为 1…63，不会把 HIA 的 checked shift 调成 64。宽度前提保证高 word 被舍弃的位本来为零。无符号字典序 `(hi1<hi2) 或 (hi1==hi2 且 lo1<lo2)` 与两个 128 位非负整数的大小完全一致。

## 5. 这关闭了什么

在上述有限输入域内，证明覆盖所有合法整数输入，表明“缺少原生 u128”本身不是这个严格 margin 谓词的表达不可能性。它也适用于 Core 的无符号语义子集；具体 self-hosted v9 是否能承载所需 CFG、函数、预算和边界，仍需实际编译器检查。

此构造只比较一个已经有效的 gap 上界，不生成原 gap，也不替换证书中的 residual、平方和、授权、数据读取、父版本或候选绑定。它不扩大 one-hot 表示能力，不消除 teacher 调用，不证明泛化或 useful work，也没有得到训练提速。

## 6. 有限核查方法

`PLAN.json` 在执行前固定脚本身份、源身份、次数及资源上限。`verify_integer_construction.py` 的候选路径只按 u64 word primitive 和显式 pair 规则求值；独立参考使用 Python 任意精度乘积及 Fraction，直接计算原数学不等式。极端 i32 指数由其已证明的全域上下界给参考答案，避免分配 2^31 位的整数。

预定覆盖合法极值、严格等号、紧邻阈值的上下点、零、128 位 mantissa、极端指数和固定种子的随机合法输入；非法输入单独记录拒绝。核查只在本地运行一次，不调用 HIA、Cargo、GPU、teacher 或任何项目执行器。实际 case 数、CPU/墙钟和失败均以 `RESULT.json` 为准；本文件不预写 PASS。
