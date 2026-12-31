# 完整六 limb Gram：独立静态算术与 ABI 审查

## 结论与身份

完整读取生成器、固定 Core JSON 的身份/结构、设计及原 IR 作者辅助类，并读取真实 borrowed-byte ABI/native export 路径。没有运行生成器、Core verifier、编译器、native 程序、矩阵或模型。对声明输入域及下述 ABI 前提，未发现要求修改整数算法的错误。正式 Core 准入和全核 native 资格仍待执行，原组件资格不能替代。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| make_gram6.py | 19418 | 261fb6b36432485ab9487f04a83937ca7d6241ad148c665df9102c0d4328a270 |
| gram6.core.json | 70224 | 586c302a215169e6d7b895be4a557361c5fbcd83a25686a170287f58cd926fd0 |
| DESIGN_ZH.md | 3585 | 01210f14e812e3ff5c84e8f8393915ff1903fc0c99f4f7d9ddce76615113deeb |
| hia_native_byte_abi.py | 6602 | 65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39 |
| hia_program_native.py | 60943 | 32b2d3462726775686f43380a8c5667dcb67a623f1851b89fa2009135567078e |

原辅助作者 SHA 为 9240af0f1287cbb8fc4fa6732be3ff67c79a8e99f94123b100f24e0a8518ffc1。本次未独立重新生成 Core；数学审查对象是冻结作者描述的控制流，IR 的正式类型/效果/loan 准入仍由原 verifier 负责。

## 1. 全部输入先验证，再写入

输入为小端 u64 words：m、k、N[m]、Z[m*k]，Z 按 i64 位型解释。先查 input≥16 B、workspace=4210×8 B，随后要求 1≤m≤32、1≤k≤33，再计算精确 input=8(2+m+mk) B，最大8720 B。维度约束先于长度乘法，usize 计算不溢出。

validate_test 完整遍历 m+mk 个值。N 按 u64 要求 <2^52，负数补码不能通过；Z wrap 为 i64 后要求严格处于 (−2^62,2^62)。整个遍历完成才进入 zero_test。长度、维度、权重和 source 范围拒绝均不改 workspace。后续内部 invariant 错误可留部分输出，必须与外部拒绝区分且不能当成功。

checked negation 虽在 select 前求值，对全部合法 Z 仍安全，因排除了 i64 最小值。mask 与 u64 右移得到合法31-bit limbs，row sign∈{−1,0,1}。

## 2. 乘法与 row-end carry

令 b=2^31。各 digit、old 和 carry 均小于 b，因此
\[
a_i z_j+old+carry\le(b-1)^2+2(b-1)=b^2-1=2^{62}-1.
\]
各中间 checked u64 运算均安全，甚至小于 signed64 正上界。低31位存回，右移31给 carry<b。

输出 w+2 个 digits 先清零；第 i 行开始前只可能写到 i+1，因此 row_end 的 i+2 槽必为零。代码再检查 old==0、carry<b 后写入；没有遗漏需要传播的旧高位。

内部调用分别为 WEIGHT×ABS[j]→WEIGHTED[j] 的2×2，和 WEIGHTED[j]×ABS[ell]→TERM 的4×2，三个区间均互不重叠。helper 自身不验证任意 offset/digit/alias，只适用于主程序建立的前提，不能作为另一个不受约束的公共 API。

## 3. signed-magnitude 累加与 canonical 零

TERM 六 digits 全零时直接返回，既有 canonical accumulator 不变。TERM 非零意味着 N>0 且两 Z 非零，故 term_sign 必为±1，不会把 sign0 的非零 term 写入合法 accumulator。

acc sign0 时复制六 digits 与 term sign。同号时逐位相加，临时量≤2b−1<2^32、carry≤1，最后检查 carry0。异号时先从最高位比较整体大小，选择较大者符号，再从最低位做 large−small−borrow。临时差在[−b,b−1]，负时加 b，borrow∈{0,1}。每步先读该位两数再写 accumulator；未来高位未改，TERM 不重叠，故原地写安全。较大数减较小数最终 borrow 必为0。

整体大小不等时结果幅值非零，所选符号正确；相等则清六 digits 并写 sign0。有效成功路径没有负零、非零幅值配 sign0 或零幅值配±1。sign−1 以 u64 wrap 位型保存，host 必须按约定解码。

任一行前缀均满足
\[
|\sum N_rZ_{rj}Z_{r\ell}|
\le\sum N_r|Z_{rj}||Z_{r\ell}|
<32\,2^{52}\,2^{62}\,2^{62}=2^{181}<2^{186}.
\]
六个31-bit limbs 足够，最后同号 carry 不会真实溢出；容量依据不依赖符号抵消。

## 4. workspace 与输出

word 区间依次为 sign[0,561)、magnitude[561,3927)、weight[3927,3929)、abs[3929,3995)、row sign[3995,4028)、weighted[4028,4160)、term[4160,4166)、预留[4166,4210)，内部不重叠，全部访问不超过 word4209。

每行 t 从0重置，按 j=0..k−1、ell=j..k−1 紧密排列当前 k 的上三角，得到 k(k+1)/2≤561 个槽。下一行重复同一映射累加，row_count 检查精确数量，不使用 j=0 下溢的 j−1。

canonical 输出只包含前3927words。k<33时未使用的输出槽保持零；后283words为 scratch，不应要求成功后全零或混入 Gram 输出哈希。33680 B 是显式缓冲区，不能当 native 栈或进程 RSS 上界。

静态 digit 乘法数为 m[4k+8k(k+1)/2]，row-end carry 数为 m[2k+4k(k+1)/2]。k=33：28行129360/64680，32行147840/73920。地址计算、符号累加、清零、验证与 host/ABI 成本另计，这些不是实测 native 计数。

## 5. 实际 ABI 与必须冻结的 harness 条件

已读 reference wrapper 把 loan 展开为 pointer/length，进入 Core 前拒绝 extent 越界、非空 null、地址加法 wrap；任一涉及 mutable 的非空区间重叠返回 ABI_ALIAS。因此该 wrapper 路径能够在清零前拒绝 input/workspace alias。仅靠 Core 的 readbuf/mutbuf 类型不能省去外部别名门。数值地址检查不证明 allocation 活着或真实容量；host 还必须提供真实、存活且无并发修改的两块 allocation。

三个 Core 函数都有 buffer 参数，默认 scalar wrapper 路径会跳过它们。新 harness 须冻结 foreign_buffer_exports=((pft_gram6,33680),)，核 ELF exports 精确仅 pft_gram6，并按协议核 imports。helper 内部 symbol 不应暴露为公共入口。

外部 native ABI 返回打包 u64，高32位为 ABI status、低32位为 Core u32。若 ctypes 错用 u32 restype，ABI_ALIAS=4 会被截断成低位0，导致假成功。harness 必须显式 u64 restype，并分别检查两层状态。

normalize_exports/emit_wrapper 还会经 HEPTA_HIA_BYTE_WRAPPER_MANIFEST 或 context owner 选择分派。本次逐步审的是 reference wrapper；正式 build/receipt 必须记录实际 selection/implementation identity 或受审的未选路径，不把 reference SHA 当任意 owner 的行为。原“选中后拒绝不回退”规则应保留。

正式 verifier/编译后仍需 max-domain、zero、混合符号和完全抵消的独立 oracle；输入长度、维度、N/Z 边界、alias/null/extents 拒绝须保持 output canary。未用输出槽、ABI两层状态和尾部 canary 也要独立检查。内部失败与外部拒绝不可混淆。

## 6. 既有 payload 与结论边界

REFERENCE_INPUT_RECEIPT 记录既有 payload SHA 7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b，两父各28×33、561项；reference kernel 为 ad7b65e04100f8b755357b64e29219a6b5b53b2ae9445b17853ec6bf93e866e8。其原 dyadic source/context/exponent 核验不由整数核替代。

完整核资格后应分别保留两父原28行及加4个零权行的32行调用，不能把32行成本说成28行。native次数、host复核、编译成本与峰值存储分别记录。

本次 peer 对上述执行计数全部为0。没有形成 Typed wire、物理分布式节点、Colab/Kaggle、训练、模型部署或端到端加速结论。既有组件144项记录不等同本完整Gram核已通过；本次未重跑组件测试。
