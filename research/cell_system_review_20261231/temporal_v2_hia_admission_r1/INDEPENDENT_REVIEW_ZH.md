# Temporal V2 HIA Q61 scalar reply admission：独立静态复核

本复核只读 Rust 4451 B（SHA256 fd90e18ff7759bab74a62af84e1a82246270a81c42a567f8eb1455e667f39b8a）及 Python 3681 B（SHA256 72d632a1d2a8967526ec0b3bbb75c50bacfe490d524ecc76d21ea60c00e3fb73）。未编译、未执行 verifier、未启动 HIA 或模型；不能计入新增 native 样本、运行成本或效用。未发现阻断这个独立 numeric-admission 候选的源码或数学问题。

## 整体向零截断

令 F=2^37，T=drive·F，a=tau+dt>0，n=tau·(old−T)，真实有理值 V=T+n/a。候选 Z 的 residual 为 rho=n−a(Z−T)=a(V−Z)。

- Z>0：trunc0(V)=Z 当且仅当 Z≤V<Z+1，即 0≤rho<a。
- Z<0：当且仅当 Z−1<V≤Z，即 −a<rho≤0。
- Z=0：当且仅当 −1<V<1，即 −a<rho<a。

因此源码的三分支是 whole-value trunc0；跨零时不会误用 trunc0(n/a)+T。两端的严格/非严格不等号均正确，整数点 rho=0 被正确接受，邻近整数的 rho=±a 被正确拒绝。生产候选的 transition admission 不计算宿主 quotient。

## i128 与 Q24 界限

输入先保证 tau≤86,400,000,000<2^37，old、T、Z∈[−2^64,2^64]。所以 old−T、Z−T 均在 ±2^65 内，n 的绝对值严格小于 2^102；a≤u64::MAX+MAX_TAU<2^65。对正确 Z，|rho|<a，故 |a(Z−T)|=|n−rho|<|n|+a<2^103。正确候选不会触发 checked_mul 或 checked_sub 溢出；不正确的大候选溢出时拒绝即可。前置的 target、denominator、numerator 普通 i128 运算也由这些域界保证安全。

Q61 投影先 unsigned_abs 再右移 37 位，最后恢复符号，得到向零 Q24；绝对值≤2^27，转 i64 及取负安全。Rust 先核 activation==projection，随后才计算 activation−prediction，其绝对值≤2^28，不会发生 i64 溢出。误差、active 的 0/1 精确值以及 previous 对应的 0/102 rounds 均被核对。

## ABI 与身份范围

source 严格 64 B，reply 严格 112 B，written 严格 112；reply 前 64 B 与原 source 逐字节相等。version、previous、tau、dt、128-bit old、drive、prediction 全部覆盖；返回 state、activation、error、active、rounds 覆盖余下 48 B，无未验证填充区。previous=0 必须 old=0、dt=0，并精确返回 drive·F；previous=1 必须 dt>0。

Python 的外部值要求 exact bytes 与 exact int，transition 所有整数参数明确排除 bool/float；解码后的整数与 Rust u64/i64/i128 域一致。Rust 的 written:u32 和各数值参数为静态类型。两份源码对同一 64/112 B ABI 的拒绝边界相符。

raw scalar ABI 允许 dt=u64::MAX；完整 Temporal V2 正整数时钟前缀是否可到达该间隔、代际、sequence、definition、action 绑定仍需原 typed owner 上游校验。numeric echo 是原请求字节一致性，并不自行证明某次 HIA 调用发生；返回的固定 rounds 也不等于实测 CPU 时间或 NDU 成本。源码文档将其限定为 standalone numeric admission，未接入生产、未发布 checkpoint、未授予权限，边界表述正确。

未把 R0 写文件 ENOSPC 的零字节结果当成成功；后续对已保存 R1 ledger 的 readback 验证应独立记录，不增加 native 执行次数。