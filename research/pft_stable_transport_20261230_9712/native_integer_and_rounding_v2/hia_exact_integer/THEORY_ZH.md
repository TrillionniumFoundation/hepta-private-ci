# HIA 精确整数原语：两种输入宽度与实际证明边界

## 1. 两个不同的问题

完整宽乘积比较的规格是四个 `u64` 输入，输出 `u32`：小于返回 0，相等返回 1，大于返回 2，比较对象为实整数乘积 `a*b` 与 `c*d`，不是模 `2^64` 的乘积。本文给出这个规格的完整数学构造，但当前独立机器核验配置没有右移操作，故该构造保留为未接通原生核验的方案。

本轮实际候选是另一个明确限定的原语：四个 `u32` 输入，先精确提升到 `u64`，再比较完整乘积。它适合作为未来 32 位 limb 整数运算的底座，不代表四个 `u64` 的原问题完成，也不代表 8192 位有理数求解器或模型训练已经 HIA 化。

## 2. `u64` 乘积高半部的无溢出构造

令 `B=2^32`，`a=a1*B+a0`，`b=b1*B+b0`，各 limb 属于 `[0,B-1]`。下面每个变量存于 `u64`：

\[
p_0=a_0b_0,\quad t=a_1b_0+\lfloor p_0/B\rfloor,
\quad r_0=t\bmod B,\quad r_1=\lfloor t/B\rfloor,
\]
\[
t_2=a_0b_1+r_0,\qquad
h=a_1b_1+r_1+\lfloor t_2/B\rfloor.
\]

每次右移都是常数 32，小于操作数的 64 位宽度。位掩码 `B-1` 得到低 limb。

逐项精确上界为：

| 中间值 | 闭区间上界 |
| --- | --- |
| 任一 limb 乘积 | `(B-1)^2=B^2-2B+1` |
| `floor(p0/B)` | `B-2` |
| `t` | `B^2-B-1` |
| `r0` | `B-1` |
| `r1` | `B-2` |
| `t2` | `B^2-B` |
| `floor(t2/B)` | `B-1` |
| `a1*b1+r1` | `B^2-B-1` |
| `h` | `B^2-2` |

以上均非负且严格小于 `B^2=2^64`，因此源码采用的 wrapping 加法与乘法在这些中间值上等于实整数运算。最后独立的 `lo=mul.wrap(a,b)` 则有意计算模 `2^64` 的低半部。

设 `s0=p0 mod B`。由 `t=r1*B+r0` 以及 `t2=a0*b1+r0`，直接展开得到

\[
ab=(a_1b_1+r_1)B^2+t_2B+s_0
  =hB^2+(t_2\bmod B)B+s_0.
\]

最后两项合计在 `[0,B^2-1]`，故 `h=floor(ab/2^64)`，`lo=ab mod 2^64`。两个 128 位非负整数的大小等价于先比较高半部，再在高半部相等时比较低半部。源文件中的 Boolean 组合与 select 正是这个词典序。

在极端输入 `a=b=2^64-1` 时，完整乘积为 `2^128-2^65+1`，高半部为 `2^64-2`，低半部为 1；这个边界也包含在本地控制中。

## 3. 当前 HIA 配置为何不能直接核验上述构造

完整工具目录 451,950 字节的 SHA 是 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。它明确允许 `observation_key`。本轮新键 `pft971240-hia-u64cmp-discovery-20261231-v1` 已被服务回显，并发行当前 manifest `e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53`；旧 discovery 原件仍单独保存，未冒充当前观察。

一般 direct backend 的操作表含 `int.shr.checked`。独立标量调用资源 `0bc0d4d6cd57025bb20b3058f855ed38b3314a8b476488b1aedd3dbe0e7ae801` 的 `scope.operations` 则没有 shift 或 div。其发行的验证 profile 为 `hia-validation_scalar_calls-v1`、SHA `a5e07e3bd9813c1d3672268f82eee911c61f89ea5ddcf743fd909afd4b5c3426`。

默认单函数 profile 原件 SHA `df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b` 也已读；它对应的 `machine_validation_guide`（SHA `a3907ed1290fdea13e9803514d74617a68d7732671406029c4a87b9e81236d7e`）列出的接受操作同样没有 shift。将两个 helper 展开为单函数可以减少调用边界，却不能补上机器语义白名单缺口。

这是已观察的契约范围限制，不是一次假造的 `hia_verify` 失败回执。宽版本尚未提交 admission、emit 或 native proof。没有修改验证配置、绕过所需证明、把人工数学证明当作服务回执，或声称所有可能的无 shift 算法都不可能实现。

## 4. 本轮实际原语的全输入证明

对于 `a,b` 属于 `[0,2^32-1]`，向 `u64` 的 wrapping cast 是精确零扩展，因为每个值已小于 `2^64`。且

\[
0\le ab\le(2^{32}-1)^2=2^{64}-2^{33}+1<2^{64}.
\]

因此提升后的 `int.mul.wrap` 没有数值回绕，得到完整实整数乘积。`c*d` 同理。`u64` 比较必须是无符号比较；源码使用类型化的 `compare.lt` 与 `compare.eq`，而不是有符号 reinterpret。

先计算 `not_less=select(equal,1,2)`，再计算 `answer=select(less,0,not_less)`，由整数三歧性可知结果恰好符合规格，且属于 `{0,1,2}`。helper 与入口各一块、纯运算、正常返回、无循环、无内存、无 trap 声明，唯一显式导出为 `compare_u32_products`。helper 放在前、导出入口放在后，调用两次都使用各自参数。

静态操作数为 helper 3 加入口 9，共 12；两个 call 展开后为 13 个标量操作。若同时计入 2 个源 call，则执行树中记录 15 个操作节点。二者均低于 64 static / 256 expanded 的已发行上限；该计数说明不取代服务的实际计数。

## 5. 控制和原生结果各自说明什么

本地独立小解释器读取冻结 Core JSON，按所需 opcode 子集执行，并与 Python 任意精度整数的乘积比较相对照。32 位与 64 位方案各检查 6,561 个边界笛卡尔组合与 128 个确定种子随机组合；另有 36 个高半部直接控制、4 个非法本地输入拒绝和 96 条冻结 workload 的本地期望核对。这些只是有限控制，不是 HIA admission、全输入机器证明或原生执行。

真实链要求服务首先接纳完整 Core，再取得单独 Core admission 回执，direct emit 保留 object 和最终 ELF，随后使用已发行 `validation_scalar_calls` 且仅 `claims=["lowering_refinement"]` 核验实际保留字节。只有回执满足所需条件，才调用 evaluate。原生证明的范围是独立 Core/x86/ELF 模型和显式 caller、loader、OS、Z3 假设下的全输入 return/abort、内存与 SysV 条件；它不是完整硬件 ISA 或所有 HIA 程序的形式正确性。

固定 workload 有 16 条手选边界、64 条随机输入和 16 条交换因子相等输入，共 96 条，warmup=0、repetitions=1。baseline 和 candidate 引用同一份实际 native artifact，只验证这条原语的可达链与正确性，不声称相对优化或净收益。API 型别保证输入范围；脏上半寄存器位的全输入 ABI 语义应由机器证明明确覆盖，不能由这 96 条普通调用推断。

本轮无模型、NPZ、权重、训练、实际有理求解器迁移，也无 adoption。
