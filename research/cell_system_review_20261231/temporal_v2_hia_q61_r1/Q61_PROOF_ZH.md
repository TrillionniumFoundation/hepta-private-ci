# Q61 整数推导与完整前缀有限编辑

## 原 transition

固定 temporal_trace_v2.rs 的状态定义为Q61整数S；输入drive D和prediction P为Q24整数。令F=2^37、H=2^27、T=DF。有：

- |S|、|T|≤2^64。
- |D|、|P|≤H。
- 1≤τ≤86400000000<2^37。
- 有前态时1≤Δ≤2^64−1；原正时钟前缀实际最大Δ为2^64−2。
- 首事件直接S₁=T₁。

设trunc0为对整个有理值向零截断。有前态时：

$$
S'=\operatorname{trunc}_0\left(\frac{\tau S+\Delta T}{\tau+\Delta}\right).
$$

令a=τ+Δ、n=τ(S−T)，q=trunc0(n/a)，r=n−qa，B=T+q。则|r|<a，r与n同号或为零，原值精确为B+r/a。因此：

$$
S'=\begin{cases}
B-1 & B>0\land r<0,\\
B+1 & B<0\land r>0,\\
B & \text{其他情况}.
\end{cases}
$$

仅写T+trunc0(n/a)会在整值与余数反号时错误一单位。B=0时|r/a|<1，正确结果仍为0。该修正覆盖正负target，不需要浮点近似。

## 当前u64指令如何实现

本内核没有新增i128 opcode。两个u64 limbs保存二补码；高字合法状态只可能为0、1或u64::MAX。其中high=1必须low=0；high=0表示非负小于2^64；high=u64::MAX表示[-2^64,-1]。

S−T的绝对值不超过2^65，模2^128 subtraction和符号恢复无歧义。绝对值使用pair_negate，不接近最小i128。τ<2^37，故|n|<2^102；32-bit partial products、显式进位和高limb累加可精确形成该乘积。a<2^65，u64加法carry保存在第二limb，不能丢弃。

102轮restoring division从最高位到最低位扫描numerator。每轮前维持0≤R<a及“已扫描前缀=Qa+R”。加入下一位b得到2R+b<2a；若≥a则减一次a并置当前quotient位1，否则置0。两字足以保存小于2^66的中间余数。102轮覆盖全部有效位，最终获得floor(|n|/a)及余数非零标志；恢复n的符号，再执行上述整值修正。高位为零的轮次也确实执行。

未量化的状态是S、T的凸组合，截断后仍|S'|≤2^64。Q24投影Y=trunc0(S'/F)通过对magnitude右移37位再恢复符号实现；不能把负数算术右移当向零截断。于是|Y|≤H，标量error=|Y−P|≤2^28、active=1[Y>0]。宽度≤256时error和≤2^36；runner按原语义作整数平均。

上述证明针对声明整数域和算法。Core admission、真实自举编译和有限机器执行提供额外证据；没有声称机械证明全部编译器或所有机器执行路径。

## 研究ABI

入口沿用现有HIA borrowed-byte profile：f0(readbuf,mutbuf,mutbuf)->u32，对外为三个pointer/length对。请求固定64bytes，每项little-endian u64：

| offset | 内容 |
|---:|---|
| 0 | 本研究envelope marker 2 |
| 8 | has_previous，严格0或1 |
| 16 | τ |
| 24 | Δ |
| 32 | old Q61 low limb |
| 40 | old Q61 high limb |
| 48 | drive的i64 bit pattern |
| 56 | prediction的i64 bit pattern |

无前态时old=0、Δ=0；有前态时Δ>0。marker是研究输入协议字段，不是新增HIA opcode，也不冒充原产品wire protocol。

先验证整个请求，后检查容量，再计算和写入。非法输入返回u32::MAX；合法输入容量<112返回u32::MAX−1。两种路径均不改输出或workspace；非法输入优先于容量不足。调用者提供有效、独立且有界的buffer，不对无效裸指针或任意别名作产品承诺。

正常返回112。前64bytes回显原输入，64..79为新状态二补码，80..87为Q24 i64 bit pattern，88..95为abs error，96..103为positive active flag，104..111为实际除法轮数（首事件0，其余102）。未使用的output suffix不变；workspace不用且不变。

## 候选τ的完整前缀

历史保留原sequence、monotonic time、drive和prediction。对每个候选τ′，先校验整个前缀：exact int而非bool/float，sequence从1连续，时钟严格正递增，维度和数值域一致。然后逐维从首事件genesis起，按原时间差完整重放，保留每步Q61状态与Q24输出。

比较的是最后一步Y(τ′;h)−Y(τ;h)。不会给旧τ的checkpoint换上新τ后只跑最后一步；实际结果不是shadow derivative。此处的状态闭包属于研究标量模型，原owner权限、typed动作/权重版本和反馈采用仍需后续Cell bridge。

独立oracle直接以无界整数计算τS+ΔT的numerator，与native差分、多字长除和余数修正走不同实现路径。它可容纳dt·T的大整数，不复刻i128溢出回避结构；没有Fraction或浮点。

## 保留的反例与有界结论

| 情况 | 实际证据 |
|---|---|
| 量化plateau | 原两步drive 0→1、时间1→2，τ1000→999，Q61 137301651→137438953，两个Q24均0 |
| 恶化候选 | case1，τ7→86400000000，响应[82125606,−24413278,−243893089]，MAE reduction −16919519，24次调用 |
| 恒等编辑仍有重放成本 | case0，τ1→1，响应和reduction均0，实际8次调用 |
| 局部代理目标改善 | case0，τ1→2，MAE reduction 34411104，8次调用 |
| 最大原时间差 | 时间1→18446744073709551615，τ86400000000，drive −H→H，最终Q61 18446743900909552425，Q24 134217726 |

若baseline已经存在，候选成本C次调用、假设费用λ，则代理净值为ΔMAE−λC；改善例的ΔMAE/C=4301388只是在指定单位下的参数化阈值。它没有摊销baseline、其他候选、自举，也不是原NDU tariff或未来收益证明。

本次不覆盖生产并发、owner签收、恢复/取消、跨请求预算、真实数据分布、未来泛化或长期学习。不得把shape上限当CPU/账本限额保证。1024×256形状在大量候选下仍可能超出批次10秒CPU或16MiB输出限额；生产接入必须显式预算。
