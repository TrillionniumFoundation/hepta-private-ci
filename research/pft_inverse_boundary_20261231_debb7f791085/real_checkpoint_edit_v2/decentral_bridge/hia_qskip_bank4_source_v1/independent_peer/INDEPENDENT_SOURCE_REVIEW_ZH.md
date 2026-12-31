# qskip 四字银行候选独立源级复核

## 结论与固定范围

固定提交：`fe40ecc1d0978ec7dc03d84efb9b49278b65ba6a`。在既有主入口已经建立的合法输入、完整 workspace、私有 helper 不被外部绕过调用这些条件下，没有发现四条 q 路径的整数进位、低字保留或高位拒绝阻断错误。这只是源级数学与差量审查，不是 HIA 官方 verifier、backend refinement、编译资格或性能结论。

本次完整读取 4840 B 生成器、5440 B 理论、5365 B 自有检查器、1668 B 原静态结果及 13823 B 原 bank 作者源码；读取两份完整 Core 固定字节，逐条审阅新四个 add_suffix block 与 place 成功参数映射，并以保留整数十进制 token 的 JSON 比对确认未修改部分。没有重新生成 Core，没有运行作者检查器、HIA、Gram、native 或模型。

## 四条进位路径

令 U=2^64。对 i<q，旧程序执行 a_i+0+carry，初始 carry=0，归纳得到原值 a_i 且下一 carry=0。新程序只迭代 range(q,4)，低字保持原值，没有被清零。

| q | 新参数映射 | 所保留拒绝条件 | 后缀 |
|---:|---|---|---|
| 0 | z0=d0,z1=d1,z2=d2 | 原 word3=0 的 top-term 门 | word0 首加，word1/2 双加，word3 仅加 carry |
| 1 | z1=d0,z2=d1,z3=d2 | d2<2^56 | word1 首加，word2/3 双加 |
| 2 | z2=d0,z3=d1 | d2=0 且 d1<2^56 | word2 首加，word3 双加 |
| 3 | z3=d0 | d1=d2=0 且 d0<2^56 | word3 首加 |

首个活跃字用 v=(a+z) mod U、c=[v<a]。之后 p=(a+z) mod U、v=(p+c) mod U，c0=[p<a]、c1=[v<p]。若 c0=1，则 p≤U−2，故 c1=0；因此 c0 OR c1 正是完整加法的唯一溢出位。q=0 的最高字仍实际执行 a_3+carry，未丢掉 word2 的进位。

每条路径完成最高字存储后仍要求 carry=0 且最高字<2^61。原 Core 的阈值 token 是精确整数 2305843009213693952；审阅没有把一般 JSON Number 的显示舍入当作原文。

## 域、内存与差量

entry、32+21 位乘积、shift_gate、shift_nonzero、route 和错误状态 block 与原 Core 逐 token 一致。四个 place 的全部 ops、条件与失败边一致，仅成功边的活跃参数及目标改变。q=2/3 的越界高分量仍要求为零，没有截断放行。

合法 |Z|<2^124 给出单项 magnitude<2^248；每个符号银行最多 32 项，其任意前缀<2^253，所以最高字<2^61。正负银行仍分别增加非负 magnitude。相减、零规范化与九个 radix31 limb 输出由未修改的 finalizer 完成。

活跃 word 下标 561+9t+bank+i，其中 t≤560、bank∈{0,4}、i≤3，最大 5608，低于 mantissa 起点 5610，并在 5832-word workspace 内。新代码不写另一个符号银行、低字或相邻槽。主入口和 finalizer 两个完整函数与原 Core 的 JSON 对象逐整数 token 相等。

这不主张对伪造内部 helper 参数、错误长度内部 buffer、并发外部写或损坏 workspace 保持任意 trap 时序等价。内部错误可能发生于部分银行写入之后，与原合同相同。

每个活跃字的一次 checked byte offset 供同一 load/store 使用；实际 Core 保留 int.mul.checked 和两个 buffer 资源操作。第一次相同整数乘法成功后，重复计算不能新增溢出。未复用内存读取，未跨块移动计算。

作者检查器覆盖 SSA 引用、call/edge 参数类型、place 拒绝边、完整函数相等、同 offset 及无新 opcode；它没有验证完整 opcode 类型、borrow/resource 或机器码。本次未重跑作者 108-edge 原结果。独立差量比对采用数字 token 保真表示，避免大整数舍入掩盖差异。

## 针对性边界的静态核算

作者随后提出的合法两行单列输入可专门触发 q=0 的最高字仅 carry 路径。设 Z1=(2^53−1)2^43、Z2=(2^53−1)2^31：

Z1²=2^192−2^140+2^86，故 word1=2^22、word2=U−4096；
Z2²=2^168−2^116+2^62，故 word0=2^62、word1=U−2^52、word2=2^40−1。

累加时前两字无进位，word2 必向 word3 进位 1。两个 Z/2^124 都是合法有限 F64。另四行单列 Z=[1,2^32,2^64,2^96] 的平方分别落在四个字，确实覆盖 q=1/2/3 保留已有非零低字。这是代数核对，没有构造 fixture 或运行 Gram；不能把尚未冻结的补充案例写成已通过。

## 成本与尚未闭合的执行边界

新后缀各 54/47/36/25 个 value ops、读写字数 4/3/2/1；静态 helper 总 ops 从 152 增至 250，Core 从 106090 B 增至 120422 B。已有路径统计预计动态 helper ops 降约 15%，不足以推出整体时间下降。

专门化可能增加 frame、机器码、边参数拷贝、栈 spill 与缓存成本，这些均未测量。固定 workspace 未变不等于 frame 未变。若后续获准新编译，应独立核官方 verifier、真实 frame/代码尺寸和针对性原生资格；原 82-call 实验不能替新 Core 担保。本 peer 没有启动或授权该执行。
