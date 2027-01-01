# HIA renderer 固定 12 案与全缓冲独立整数参考 V1

状态：SOURCE_ONLY。作者没有导入、实例化案例、运行整数参考、编译或执行 HIA。
候选固定 13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc；保留 V1 源及 R1 修订。
候选独审 e5f9394fd188a7653b38cefcb91ad421a7cde5c9 与 ROOT 接受
cb8ec6f979c2ffda7cea892a350311e7052b704b 不等于新准备源码已获独审。

## 1. 固定范围

完整 image n=784 与 speech n=4096，各取 k=0、Q、Q/2、
0x12345678_9abcdef0_01234567_89abcdef，Q=2^127，共 8 个正常案例。
其后 4 案为 image 最后右字负最小次正规数、speech 最后右字 NaN、
image k=Q+1、speech 四字节 padding 非零；预期 Core 状态为 11、11、10、10。
它们是数值 ABI 案例，没有读取媒体、模型、训练标签、私有 outbox 或生成音频。
向量含零/负零、次正规端点、正常边界、正常中点偶数取舍、接近 1 的进位、
有号抵消、指数 1..126 的固定循环；1 本身另列。不是随机采样。
首 16 对原字固定，speech 另有 4 对；其余用固定整数公式，不按结果增加案例。

## 2. 不同算法的参考

正有限单位 F32 raw word 恰为整数区间 0..0x3f800000。
以 2^-149 为单位，U(w)=f（e=0）或 (2^23+f)2^(e-1)（e>0），严格递增。
对通过原域门的两字求有号整数 N=k U(left)+(Q-k) U(right)，|N|<=2^276。
参考不模拟 HIA limb、carry、原地移位或 guard/sticky：
它对完整正 raw word 区间二分，找满足 Q U(w)<=|N| 的最大 w；
集合大小 0x3f800001<2^30，至多 30 次比较。
比较相邻 w 与 w+1 的精确整数距离，取较近者；相等取 raw word 为偶数者。
此奇偶性正是末有效位，包括 binade/次正规边界。最右端单独处理，零规范为正零。
最后施加 N 的符号；没有 host float、NumPy、Torch 或旧 renderer import。
U 至多 150 bit，k 至多 128 bit；加权绝对和先受 Q*2^149 约束，
N、Aout 至多 277 bit。二分比较仍在同域，已证明 E<=2^251。
源码 maximum_integer_bits 仅观测 N；全算术位宽由上述推导给出。

## 3. 整个输出

正常参考新建全零 516+4n 字节，写 magic/version、n/kind、count=n、commit=1、
Q-k 的四槽、全部输出字、最大 E 的十槽、最后一字 Aout/E/|N| 各十槽。
各 u64 槽只装规范 u32 limb；状态、416..511 保留区域及尾四字节为零。
scratch 来自数学值，不取候选 scratch 作参考。
完整 expected_output.bin 保存并取 SHA256；ORACLE/PREPARATION.expected_observation
绑定 input 与完整 output 的长度/SHA。HIA WORKLOAD 省略可选 expected；先由
原服务保留两边 VM/native 报告，再由只读 checker 比对独立 expected。
服务返回实际缓冲摘要，expected 原字节不是
一次 native 字节捕获，不能互换这两个范围或称为全域机器精化。

正常案例初始保留区/scratch/padding 为 A5，检验完整清零。
4 个拒绝案例初始缓冲是合法旧零向量结果（旧 k=Q），commit=1、count=n；
完整原字节须不变。Core 10/11 与旧 commit=1 可以同时出现。
只有本次正常返回、ABI status=0、Core status=0、完整匹配、count=n、commit=1
及绑定后的末期限检查共同成立，才接受正常输出。

## 4. 手算锚和前缀

k=0/Q 须逐字等于所选向量，只规范负零，最大 E 严格为 0。
half 前 11 对有固定手算结果：半个最小次正规取零、1.5 取偶数 2、2.5 仍取 2、
最大次正规中点取最小正常数、0.5 邻接字的偶数取舍、接近 1 的进位。
half 第 5/6 对使 max E 精确为 2^251。当前这些检查尚未运行。
prepare 只调现有 retainer/同一绝对 checkpoint，不开进程、网络或 HIA。
每案先保留 input/initial，调用一次 oracle，保留 expected，再做锚与 ORACLE。
失败不重算；caller partial 保留输入生成前缀、已生成原字节、当前 oracle 前缀、pending、
尝试/返回计数和原异常。retainer 返回只报告交付，Runtime 仍核真实不可变回执。

## 5. 真实调用与费用单位

数据准备恰 12 次 oracle 返回（8 正常/4 拒绝），正常总 19,520 字，
域检查 48,800 字，二分比较<=585,600。它们是 Python 整数参考工作量，
不是 HIA VM tick，也不等于实际 CPU 时间。
一次 hia_evaluate 将同一 artifact 作 baseline/candidate，两边各跑 VM/native：
完整计划 24 次 VM、24 次 native，每案每边一次，0 warmup、repetitions=1。
通常为两个 reference child、两个 native child，各处理 12 案；实际失败/返回
以原报告计，不预填成功。artifact_bytes 指标的同制品结果应为 unchanged，
这个有限正确性工作负载不声称优化收益，也不调用 adopt。

正常 VM 手证上界 171+2180n；用更宽 171+2181n 做预算。
最后字域拒绝<=84+64n，weight/padding 各<=84。
完整双边保守上界 85,774,288 tick，单次最大 8,933,547<10,000,000。
10M 每次门保持；不将汇总误称一个 10M，也不将手证上界标成实测。
原生没有 VM tick 等价承诺；编译、context、candidate、两边参考/原生、
打包、hash、原件收取、wall/CPU/内存和失败全留存，不删除重复成本。
外部模型/研究成本未知保留 null，external_costs_complete=false；
expected_invocations=0 表示无计划未来采纳，不是本轮调用数为零。

## 6. 固定数据容量

正常准备 52 件：每案 input/initial/expected/ORACLE 共 48，
加 WORKLOAD、OBJECTIVE、COST_POLICY、PREPARATION 四件。
12 案为 6 image+6 speech：input=235,056 B，initial+expected=246,624 B，
binary 共 481,680 B。workload 外部 input+initial=358,368 B<32MiB；
最大单缓冲 32,836 B，foreign export 精确用此门。
hex 主体 716,736 B，每案 metadata 按 4,096 B、顶层 4,096 B，
WORKLOAD 上界 769,984 B<1MiB；产生后仍过单件硬门。
ORACLE 每件硬门 4,096 B；PREPARATION 硬门 65,536 B。
一般单件硬门 1MiB、总 4MiB、64 件，均在 retainer 前检查。
即把 workload/objective/cost 各按 1MiB：
481,680+12*4,096+3*1,048,576+65,536=3,742,096<4MiB。
PREPARATION 中 12 case<=49,152，51 索引每件<=192 B
（真实最长路径<=52），其他固定字段<=4,096，共<=63,040 B。
checkpoint 上界 fixture486+oracle653944+anchors174+saves104+entry/final2
=654,710<代码 660,000。原始失败保留在同 caller partial，不重置计数。

上述证明仅固定数据准备；不推断任意编译器诊断/provider 回执必放得下。
真实工具原件另绑定有限收取帽；容量超限保留已收原件和原 identity，
报告未完整交付，不能删案例、诊断或源迎合限额。

## 7. 只读结果检查的有限边界

renderer_result_check.check_retained 不执行候选/参考；读取五份已保留原件，
先核实际 SHA 与 schema，再核同一 context/Core/native/workload/objective/ledger，
两边每案分别比较完整返回值与 buffer SHA/长度，保留实际 24 个 label-case 比较前缀。
JSON 规范比较区分 bool 与整数。最后 checkpoint 失败仅留下 provisional，不交付 PASS。
固定 raw 门为 workload1MiB、prep64KiB、measurements8MiB、evaluation1MiB、ledger4MiB，
至多 32 次 checkpoint；JSON/hash/比较仍计入实际外层成本和原件闭合截止。
不把服务同制品 unchanged 自动当独立正确性通过；未返回的服务内部报告仍不能伪造。
