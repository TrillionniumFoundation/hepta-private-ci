# HIA CellHead 数值协议独立静态复核

## 结论与审阅版本

**批准完整声明域上的数学方案与帧布局；未发现阻断性算术错误。** root 可在冻结具体 corpus/源码身份后进入既定 qualification，无需另加用户确认。此批准不是 native candidate、编译器或运行结果的资格结论：本次未执行候选、未生成数据、未运行或扩展测试，也未修改其余文件。

| 对象 | SHA-256 |
|---|---|
| ABI_AND_PROOF.md | 95643ab2655897e9066b71310fa3a1a6ea6d78202753b4769a40a67b8cfcaacd |
| QUALIFICATION_PLAN.md | bd9134b5bd79f2d331fbec066d79eb1e6e0a856783d72003b61a57e1dfd5385e |
| e76b324a… 的 cell_head.rs，11391 bytes | 1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7 |
| e76b324a… 的 shared_encoder.rs，10276 bytes | 7b83939d1df31021d0a5fc040a0f44d807cc860afc644bbd2300de363b8d4624 |

固定源提交为 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`。本复核依据该提交；没有以 root 对后续 main 移动的说明替代此源版本检查。

## 1. Rust 声明域与输出语义

`cell_head.rs` 的常数及 `validate_head_shape` 明确：D∈[1,4096]、K∈[1,16]，weights/bias ∈[−8Q,8Q]，threshold∈[0,8Q]，Q=2^24。`SharedFeatureBatchV1` 的特征界来自 `shared_encoder.rs::validate_output`；其私有字段的正常构造路径检查非空、宽度≤4096、每个 feature∈[−8Q,8Q]。因此 HIA frame 独立验证 features 是必要的对应边界，不能因为 Rust head.evaluate 没重复检查它们就省略。

原 `evaluate` 对每行精确计算 S=bQ+Σxᵢwᵢ，再做**唯一一次**有符号 i128 除 Q，转换为 i64 后检查闭区间 [−8Q,8Q]。所有行通过后，最后一行 uncertainty 的最终 Q24 整数还必须≥0；abstain 精确为 `uncertainty > threshold`。动作 logit/value 可以为负。协议保持了这些语义。

在声明域内 |S|≤2^66+2^51，远小于 i128 范围；截断商绝对值≤2^42+2^27，亦小于 i64 范围。因此 Rust 的 ArithmeticOverflow 在这组已验证域中不可达；frame 将非法参数归 status 1、最终 score/uncertainty 越界归 status 2，在已声明的 numeric-only 范围内合理。绑定、generation、成员身份与 digest 的错误没有被悄悄等价成 numeric success。

## 2. i64 商余分解逐步界

以下仅为数学核对；没有运行实现。

| 步骤 | 经核验的界/理由 |
|---|---|
| 输入与乘积 | M=8Q=2^27；|x|,|w|,|b|≤M，故 |p=xw|≤2^54，可直接以 i64 相乘。 |
| 初始 signed div/rem | q₀=trunc(p/Q)，r₀=p−q₀Q，|q₀|≤2^30、−Q<r₀<Q。这里必须是协议声明的 signed trunc/rem 语义。 |
| Euclidean 修正 | r₀<0 时 q=q₀−1、r=r₀+Q；否则不变。得到 p=qQ+r、0≤r<Q、−2^30≤q≤2^30。最低端 p=−2^54 恰为整除，不能再减 1；其余负 remainder 情形 q₀≥−2^30+1。 |
| 任意前缀 A | A=b+Σq，故 |A|≤2^27+4096·2^30=2^27+2^42<2^43。初值、逐次加法均安全。 |
| 任意前缀余数 | 0≤R≤4096(Q−1)=2^36−2^12<2^36，逐次加法安全。 |
| 最终 carry | c=floor(R/Q)≤4095；A←A+c 后保守界仍 <2^43，R←R mod Q 后在 [0,Q)。 |
| 最终趋零修正 | A≥0 或 R=0 时 score=A；A<0 且 R>0 时 score=A+1。该 +1 同样远离 i64 界。 |

归一化后的数学恒等式是 S=AQ+R。A<0、R>0 时 S 仍为负，除 Q 向零截断恰为 A+1；其他两种情况直接为 A。故该算法与 Rust 单次 i128 除法等价，包括强抵消与负非整除情形。**恒等式中的 AQ 只用于证明，不应在 i64 实现里重新构造**：它可达约 2^66，而算法本身完全不需要这个中间值。

输出界必须在最终趋零以后检查。例如 S=MQ+(Q−1) 的 score 仍为 M；负端对称。uncertainty 的负性也按最终 score 判断：−Q<S<0 会截为 0，应接受，不能按 numerator 的负号拒绝。

## 3. 帧大小与失败原子性

令 R=K+2，最大 R=18。weights 为 R·D≤73728，符合原 Rust 的 weights 参数计数上限 262144（该常数不把 bias 算入 weights 数）。总字节数：

`64 + 8*(4096 + 18*4096 + 2*18) = 622944`。

最小合法帧 D=1、K=1 为 144 bytes。最大帧的块边界（右端不含）为：

| 块 | 字节区间 |
|---|---|
| header | [0,64) |
| features | [64,32832) |
| weights | [32832,622656) |
| biases | [622656,622800) |
| scores | [622800,622944) |

成功只写 scores 与 [48,56) 的 abstain word；它们与所有读入字段不重叠。初始 score/abstain 内容被忽略，所以不能把这些 sentinel 当参数做 ±8Q 校验。

三阶段设计的错误原子性证明成立：先验证全部输入，再只读计算/检查全部输出，最后重新计算并提交。调用期 exclusive ownership、各 allocation 互不重叠以及上述帧块互斥，使最后一次计算读取的输入与检查阶段相同；后写的 score 不能改变尚未重新计算的行。包括最后 uncertainty 行失败在内，所有正常返回的 status 1/2 都发生在任何 frame 写入前。

这个结论按协议只覆盖有效 descriptor/live buffer 的正常返回路径；机器故障不被包装成 status 1/2 或持久化 crash-atomic 证明。result_slots 与 frame 分配不重叠，写 result_slots[0] 不破坏整帧不变性；第二 result word 未被定义，oracle comparator 不应将它误当有约定的输出字节。

## 4. 冻结时应明确的两处实现细节

这两点是把现有协议落实为无歧义控制流/期望值的要求，**不是在未执行候选的情况下宣称已发现实现 bug**，也不要求扩展计划中的 corpus 类别。

1. **读前界与尺寸计算顺序。** 先拒绝 byte_length<64，才读完整 header；先验证 D/K 上下界，才计算 R、R·D 和 expected length；尺寸完全匹配后才读取参数块。signed 极值的域校验应直接做区间比较，不能先对 i64::MIN 做取绝对值/取负。由已验证 D/K 计算的偏移均≤622944。Phase 1 全量参数验证意味着即便一个早期行会数值越界，存在晚期非法输入时也应先返回 status 1，且不改帧。
2. **uncertainty/threshold 端点。** uncertainty 的负性检查在最终趋零后；−Q<S_uncertainty<0 归为 score=0。threshold=0、score=0 不 abstain，正的合法 score 才 abstain。threshold=8Q、score=8Q 不 abstain；score>8Q 是 status 2，不能列为成功的“above threshold”。同理 threshold=0 下最终负 uncertainty 是拒绝情形，而非成功的“below threshold”。计划已有这些边界类别，冻结 manifest 时需把成功/拒绝预期写明。

## 5. Qualification 设计评价及批准范围

原 Rust i128 row loop 加 frame adapter，与独立 Python arbitrary-int `S=bQ+Σxw`/显式 signed trunc 构成适当的独立参考。Python oracle 不复用 quotient/remainder 算法，可避免把同一种分解错误复制进双方。计划包含全宽/全动作数、超过正负 i64 prefix 后抵消、残余 carry、单次截断、输入/输出端点、late input/late uncertainty failure 及全帧不变性，覆盖了本证明直接对应的主要数值风险；本次没有添加或运行测试。

最终必须由 root 先冻结具体 deterministic corpus/seed/count、候选/原参考源码、compiler/object/runtime 身份，再执行资格运行。这是原计划已声明的顺序，不是新的用户确认门槛。代码实现仍须静态/运行核对上述控制流及 signed div/rem 语义；仅证明算法不能自动证明 HIA compiler/backend 正确。

本复核允许的结论是 **numeric-only 协议设计通过静态审查**。不据此声称 actual native parity、速度改善、Cell owner 接入、generation/digest/adoption 完整性、学习效用或 RSI。

固定源码依据：[cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_head.rs)；[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/shared_encoder.rs)。
