# Q48/Q61 的 HIA scalar limb 阶段

本目录以当前 `main=036e737ce7c5ba3c811ff5eaef6444c1569acd3a` 为输入，
衔接上一轮 `positive_weight_q48_20261229`。它保留原151项正权重、整数和
`2**48`、状态绝对 raw 值上界 `2**64` 与累加器上界 `2**112`，没有缩小
Q61 数值域。当前 native 资格与完整151元素 buffer kernel 的资格分开记录。

真实HIA native阶段已经完成：471个唯一输入、两侧共942次native调用，
其中926次正常返回、16次确认abort，逐例符合独立大整数oracle。完整ELF、
object、5项独立模型证明及原始执行回执均保留。详见 `RESULTS.native.v1.json`
和 `research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md`。

## 为什么选择 mac32

当前 HIA 独立 supplied-ELF 验证模型支持 unsigned wrapping multiply、
checked add/sub、bitwise 和 select；checked multiply、division/shift
并不在此模型支持集合内。语言/后端会编译某个 opcode，不代表现有独立
refinement checker 为它出具证明。参见 `DISCOVERY.v1.json` 保存的原始文档。

选取 `B=2**32`，定义四个 u64 参数上的受限原语：

```text
mac32(a,b,c,d) = a*b + c + d,  0 <= a,b,c,d < B
```

程序首先分别执行 checked `(B-1)-argument`。任何非规范 limb 在乘法前
abort。合法参数满足

```text
0 <= a*b+c+d <= (B-1)**2 + 2*(B-1) = B**2-1 = 2**64-1.
```

故 wrapping u64 multiply 在被 guard 的输入域里等于自然数乘法，随后
checked additions 不会溢出。程序只有1个函数、1个block、4个ABI word、
8个operation，符合已发现的 scalar profile 的结构容量限制。

## 组合不变量

一个Q48整数权重由2个B进制limb表示，`abs(X)<=2**64` 由3个limb表示，
包括恰好 `2**64` 的合法端点。学校式乘法的内层步骤只调用 mac32，
将其64位返回值的低32位写回并把高32位作为carry。每个输入limb与carry
始终在 `[0,B-1]`。乘法数组有5个位置，最高limb在声明范围下严格为0，
剩余4个limb精确表示 `q*abs(X)`。

4-limb加法用 `mac32(1, lhs_limb, rhs_limb, carry)`；此处carry至多1。
正负状态分别累加绝对值，再相减。对任一部分索引集，正性与总质量给出
`sum(q_i*abs(X_i)) <= 2**48 * 2**64 = 2**112`。因此两个非负部分和
与最终有符号差都不需要超过原来声明的 signed i128 界。

最后除以 `2**48`，按最近、正负对称、ties-to-even舍入；单次物理Q61
舍入误差至多 `2**-62`。这里的分割、carry提取、符号处理、数组遍历和
最终舍入目前在 Python host reference 中执行，尚非 HIA native 整核。

## 固定的验证输入

`python tools/hcsn/hia_weighted_aggregate_20261229_r2/qualify.py` 检查原Q48
compiler及原始浮点源的SHA256，重新生成完全相同的151项整数权重。
它以独立 `Fraction` 点积和精确有理数舍入为oracle，覆盖172个151维向量：
零、正负最大端点、正的最大端点减1、交替正负、151个基向量、16个固定seed
随机有符号向量；另覆盖918个完整权重/状态边界乘积。

冻结的 HIA workload 为463个正常输入与8个非法limb输入，总471个唯一输入，
含 `{0,1,2**31,2**32-1}**4` 网格、实际151项权重的低/高limb、最大carry，
以及逐参数的 `2**32` 和 `2**64-1` 越界。HIA输入保留精确十进制文本，
避免经过JavaScript number解析而破坏u64返回值。

`RESULTS.host.v1.json` 只描述 host reference。实际 HIA 请求和原始回执
另存；只有原运行的最终 measurement、retained object/image 身份、独立
native refinement 与 runtime 回执完整后，才可报告已执行的native结果。
相同Core/ELF作为baseline和candidate是功能资格，不代表优化或提速。

运行 `python tools/hcsn/hia_weighted_aggregate_20261229_r2/audit_receipts.py`
会校验完整原始字节并逐条复核观测；该脚本支持从已保留的 `.json.gz` 解压，
不执行ELF。`MEASUREMENTS.raw.v1.json.gz` 与 `COST_LEDGER.raw.v1.json.gz`
保存完整服务产物；其解压后SHA必须与运行回执完全一致。

## 尚未关闭的整核接口

1. Agent独立refinement目前仍无borrowed/foreign entry授权；151-element
   buffer传递与循环未由本阶段证明。
2. 内层carry提取和符号/舍入需要独立模型中扩展shift/division，或另行
   证明受支持指令组合；现阶段不能借外部执行来绕过runtime的门。
3. 本阶段没有声称NDU/HCSN状态演化、指数衰减或解析特殊函数已native化。
4. 未改任何生产槽位、未adopt候选；ROI/端到端提速需要独立任务与完整成本。

## 系数门限如何传递到输出

`precision_boundary.py` 补充检查误差指标的量纲。原Q48协议的 `1e-12`
作用于系数L1。对当前物理状态域 `abs(X/2**61)<=8`，一致输出误差界
应为 `8*coefficient_L1 + 2**-62`。程序保存了一组完全合法的151维端点
状态：每项取量化系数误差的符号乘 `2**64`。该向量没有最终舍入误差，
实际物理输出偏差恰为 `8*L1 = 1.0220349737801633e-12`。

若后续接口另外要求全状态域上的物理输出误差严格小于 `1e-12`，当前固定
权重使用Q49即可得到经精确有理数计算的界 `5.677977232869529e-13`；
只使用事先的 `151/2**p + abs(sum(w)-1)` 通用界时，Q51是所列候选中
第一个可保证该输出要求的精度。对应累加器界分别为 `2**113`、`2**115`，
仍落在signed i128范围。此诊断保留Q48现有协议和native workload，尚未
部署新的精度或把该附加输出指标冒充原Q48系数资格的失败。
