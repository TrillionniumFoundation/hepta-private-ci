# 有界 Q24 环形延迟记忆：源码与资格合同 V1

## 1. 本切片处理什么

这是 **MEM 职责内的有限工作记忆算子**，不是第八种细胞职责。它保存最近至多 64 个标量输入，支持 PUSH、按事件滞后读取和 RESET。明确的有限延迟目标需要明确保存相应历史；不能仅因为 PRED 有递归状态，就假设它已经满足精确延迟合同。

本目录交付独立整数规格、HIA 源生成器、冻结来源、固定 B3 构建入口和真实 native 资格 CLI。源码准备、Python 规格检查、编译成功、native 资格、持久 owner 接线、任务质量、adoption 和 RSI 是不同证据层。当前初始交付没有执行新 native 库，不沿用先前 persistent_memory 的 PASS 作为本算子的结果。

这份 checkpoint 是本算子全部数值状态。没有隐藏 Python 历史供 native 读取；资格脚本中的 Python 列表仅用于事后核对。模块名为 **cell_ring_delay_q24**，资格 ABI 标识为 **hepta.hia.ring-delay-q24.v1**。值为有符号 i32，数值解释是整数除以 \(2^{24}\)，本算子只复制值，不执行重新缩放、浮点计算或在线拟合。

## 2. 三个互不重叠的 buffer

沿用固定 B3 已支持的入口：f0(readbuf source, mutbuf output, mutbuf workspace) → u32。CPU 目标是 Linux x86_64。调用者必须提供有效、互不重叠、在调用期间不被其他线程修改的三段内存。workspace 在 ABI 类型上可写，本实现只读它。任意原始指针别名和并发外部写入不属于已证明条件；资格器使用三个独立 live allocation，并检查 source、workspace 和首尾 guard。

所有字段为 little-endian。标识常数是 u64 数值 **0x4845505441444C31**，专门区分旧 first-cue register 帧；它不是能力、签名或可信来源证明。令 \(C\in\{1,\ldots,64\}\)，\(Q=2^{24}\)，\(L=8Q\)，\(M=2^{63}-1\)。

### 2.1 Source checkpoint

前 64 字节是 8 个 u64：

| u64 位置 | 字段 | 合法范围或含义 |
|---|---|---|
| 0 | magic | 等于本 ABI 标识常数 |
| 1 | capacity | \(1\le C\le64\) |
| 2 | generation | \(1\le g\le M\)，数值调用不改变它 |
| 3 | epoch | \(1\le e\le M\)，只在成功 RESET 后增加 1 |
| 4 | revision | \(0\le r\le M\)，每个成功操作增加 1 |
| 5 | request sequence | \(r\le s\le M\)，最近成功请求的序号 |
| 6 | next_head | \(0\le h<C\)，下一次 PUSH 将覆盖的位置 |
| 7 | count | \(0\le n\le C\)，当前有效历史长度 |

随后是 C 个 i32 物理槽，每个值属于 \([-L,L]\)。source 长度必须恰好为 \(64+4C\) 字节，拒绝尾随数据。

还必须满足以下结构不变量：

- 当 \(n<C\)，\(h=n\)，且所有位置 \(i\ge n\) 的槽为零；零输入本身仍是有效输入，是否存在由 count 判定。
- 令最少 PUSH 数 \(p_{\min}=n\)（未满）或 \(C+h\)（已满），要求 \((e-1)+p_{\min}\le r\)。已满时 head 为 h 至少需要自最近 RESET 起完成 \(C+h\) 次 PUSH；这里给的是必要的有限历史一致性条件。
- revision 为零时，必须是 epoch=1、sequence=0、head=count=0，全部槽为零。generation 可以是任何合法正值。

这些检查保证帧结构和数值历史可行性，不认证帧来自哪个 owner。旧 checkpoint 被外部重新提交时，kernel 无法自行知道它已经过期；全局防回退和并发提交仍需持久 owner。

### 2.2 Workspace 请求

前 64 字节仍为 8 个 u64：

| u64 位置 | 字段 | 合法范围或含义 |
|---|---|---|
| 0 | magic | 与 source 相同的固定常数 |
| 1 | opcode | PUSH=1，READ=2，RESET=3 |
| 2 | expected generation | 必须与 source generation 相等 |
| 3 | expected epoch | 必须与 source epoch 相等 |
| 4 | expected revision | 必须与 source revision 相等 |
| 5 | new request sequence | \(1\le s'\le M\)，并且 \(s'>s\)；允许间隙 |
| 6 | target epoch | RESET 时 \(e+1\)，其余操作为 e |
| 7 | lag | READ 时 \(0\le\ell<C\)，其余操作必须为零 |

字节 64..67 是有符号 i32 push_value，必须属于 \([-L,L]\)；非 PUSH 操作必须为零。字节 68..71 是 u32 reserved，必须为零。workspace 长度必须恰好是 **72 字节**。generation、epoch、target epoch 属于 1..M；expected revision 属于 0..M。

### 2.3 Output

output 长度必须恰好为 \(84+4C\) 字节：

| 字节位置 | 字段 |
|---|---|
| 0..7 | read_valid，只有 0 或 1 |
| 8..15 | read_epoch |
| 16..\(79+4C\) | 完整下一 checkpoint，与 source 同布局 |
| \(80+4C\)..\(83+4C\) | 一个有符号 i32 read_value |

PUSH/RESET 输出 read_valid=0、read_epoch=0、read_value=0。READ 输出 read_epoch=当前 epoch。当 lag 不小于 count 时，READ **成功但历史不足**，read_valid=0、read_value=0；不能把它当作观测到目标值零。成功且历史充分时，read_valid=1，read_value 精确等于指定历史输入。成功 READ 同样推进 revision 和 sequence；它不推进 head 或 count。

最大帧大小分别是 source=320、workspace=72、output=340 字节，三个数值帧合计 732 字节。这不包括 allocator、guard、运行时、journal、IPC、保留旧版本等开销，不代表整个系统的内存预算。

## 3. 状态转移和返回状态

PUSH 将 push_value 写入旧 head 槽，令 head 增一并回绕，count 饱和到 C。满环时覆盖最旧输入；不因为已满而拒绝。一次输入在之后少于 C 次 PUSH 时仍可读，完成 C 次后可能被覆盖。

READ 不改变环槽、head、count 或 epoch。lag=0 表示最新一次 PUSH 的值，lag=4 表示最新值之前第 4 次 PUSH 的值。这里的年龄按 **PUSH 事件** 计数，不按 READ 数、总调用数或墙钟时间计数。没有独立 HOLD opcode；不发请求时 checkpoint 保持不变。

RESET 将全部槽、head、count 置零，epoch 增加 1；即使当前已经为空，RESET 也建立新 epoch。所有成功操作保持 generation，revision 增加 1，并将 sequence 更新为本次请求序号。

| 返回 u32 | 含义 | output 行为 |
|---|---|---|
| \(84+4C\) | 成功，包括历史不足的合法 READ | 写出完整新帧 |
| 0xFFFFFFFF | INVALID：格式、范围、结构、值、保留字段或 target epoch 错误 | 整帧零写 |
| 0xFFFFFFFE | STALE：expected generation/epoch/revision 不匹配，或新序号不大于旧序号 | 整帧零写 |
| 0xFFFFFFFC | EXHAUSTED：revision 已达 M，或 RESET 的 epoch 已达 M | 整帧零写 |

校验优先级固定为：全部格式、结构和值 → expected 字段匹配 → revision/RESET epoch 耗尽 → sequence 严格前进 → target epoch 等式 → 成功输出。多种错误同时出现时，以此优先级返回。source sequence=M 且 revision<M 时没有合法后继序号，重复序号返回 STALE；不会回绕。请求 target epoch 自身超出合法范围属于 INVALID，即使源 epoch 已耗尽；耗尽专门用范围内 target 进行资格测试。

没有数值层重试幂等回执：重复请求拒绝。未来 owner 若要恢复已完成请求，必须读取自己的真实持久结果，不得重跑 f0 冒充恢复。

## 4. 索引与精确性证明

### 4.1 一次条件减法足够

READ 使用当前 checkpoint 的 next_head。数学索引是

$$
j=(h+C-1-\ell)\bmod C.
$$

由于 \(0\le h<C\)、\(0\le\ell<C\)，

$$
0\le z=h+C-1-\ell\le2C-2<2C.
$$

所以

$$
j=z-\begin{cases}C,&z\ge C,\\0,&z<C.\end{cases}
$$

代码先选择减数 C 或 0，再做一次 checked subtraction。**不会**先计算可能下溢的 \(z-C\)，然后依赖 select 屏蔽它。计算 z 的顺序为 \(((h+C)-1)-\ell\)：\(h+C\ge1\)，且 \(h+C-1\ge C-1\ge\ell\)，各次减法均合法。最大中间值 \(h+C\le127\)。容量 1 时 h=lag=0，得到 j=0。

PUSH 的下一 head 同理：\(h+1\in[1,C]\)，减数选择 C 或 0。生成的 HIA 没有 modulo、division 或未知新 opcode。Python 规格可使用 Python 取模，但不作为 native 计算结果。

### 4.2 逻辑队列与物理环等价

定义 source 的逻辑历史 H 为从旧到新的输入列表。未满时 \(H=\text{slots}[0:n]\)；已满时 \(H=\text{slots}[h:C]+\text{slots}[0:h]\)。规格的 READ 直接使用 \(H[-1-\ell]\)，不导入 native 索引公式。

初始/RESET 状态 H 为空，结构不变量成立。PUSH 写旧 head：

1. 未满且未达到容量时，旧 head=n，正好在 H 后追加，剩余未用槽仍为零。
2. 由 \(C-1\) 项变满时，写最后一槽后 head=0，物理顺序即逻辑顺序。
3. 满环时，旧 head 对应 H 最旧项；覆盖后 head 前进，新逻辑历史恰好是去掉最旧项再追加输入。

READ 不改变 H；RESET 清空 H。由归纳法，每次有效调用后都保存最近至多 C 次 PUSH 的完整精确历史。在历史充分时，上述索引是 H 的倒数第 \(1+\ell\) 项。值只在整数位模式间复制，故没有舍入误差。

计数不变量也保持：READ 增加 revision 而不增加最低所需步骤；PUSH 令最低所需 PUSH 增加 1，或在满环回绕时降低这个下界；RESET 使最低步骤成为新 epoch−1。新 sequence 严格大于旧 sequence≥旧 revision，因此仍不小于新 revision。所有加一操作都在耗尽检查之后进行。

这是有界、条件化的功能正确性推导。它不证明任意时间长度无限存储，不把该算子的保持子空间说成严格收缩，也不保证不受可信边界外的帧替换影响。

## 5. 为什么拒绝能做到整帧零写

入口先检查 source/workspace 至少有完整头，再读取 8 个 u64；capacity 和有界 metadata 合法后，检查三个 buffer 的精确长度及 source 结构。随后检查请求 value/reserved，再遍历 **全部 C 个槽**，包括本次 READ 不会选到的槽。最后才判断 expected 字段、计数器、sequence 和 target epoch。

成功分支还在第一条 store 前计算读取索引、选中值和新 header。所有 INVALID/STALE/EXHAUSTED 分支均在首个 store 之前返回。成功写阶段剩余的循环地址和算术由已经通过的边界保证：

- source 的 i32 索引为 16..\(15+C\)，最大字节地址 319；
- workspace 的两项 i32 读取止于字节 71；
- output header 是 10 个 u64，环槽 i32 索引为 20..\(19+C\)，最后 readout 索引为 \(20+C\)，最大字节地址 339；
- 环扫描与复制索引最多增加到 C≤64，不依赖值的符号；
- 源计数相关的最大中间和是 \((M-1)+127<2^{64}\)，通过检查后的 revision+1≤M。

因此在有效内存、互不别名、调用期间输入不变的条件下，不会在开始输出后遇到一个尚未检查的输入错误或可预见的 checked-arithmetic 溢出。OS 故障、进程终止、机器故障不属于“成功写出具有持久原子性”的证明；本函数没有持久事务。

## 6. 实现来源和冻结编译链

emitter.py 是既有 persistent_memory/emitter.py 的逐字节副本，SHA256：

    a7db48980e851cfce1c913dfd73c500b3536cfb056e36e7673429bb88749d478

它只拼接 HIA 文本，不计算状态或预期结果。EMITTER_ORIGIN.json 记录直接来源、其上游 native_head 来源，以及本次参考的 persistent_memory build/generator/reference/cases/verification/contract 的准确源码 SHA。新环语义由本目录代码实现；没有把旧 first-cue 行为重命名成 delay。

固定编译身份：

| 项目 | 固定值 |
|---|---|
| compiler revision | ef784f65c50bcc3c72ffffbb715caadcf0f96b44 |
| recovered B3 大小 | 679927 字节 |
| B3 SHA256 | 8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a |
| 原 qualify_hia_selfhost.py SHA256 | 09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d |

build.py 沿用原 compile_stage 和 inspect_selfhost_object，验证 recovery receipt、编译器源导出、B3、原 driver 和生成源身份；用原三 buffer 入口检查后编译成 ELF object，再经显式 argv 调用 ld。它不安装工具、不联网、不生成 host 替代实现。输入快照、链接命令、stdout/stderr、编译回执、object/library SHA 和失败原因均保留；输出目录必须是新的、位于冻结源码目录之外。

## 7. 资格程序与证据范围

文件分工如下：

| 文件 | 作用 |
|---|---|
| reference.py | 独立整数规格，以时间顺序列表读取历史 |
| cases.py | 预先写明状态码的结构、数值、序列和容量边界 |
| check_oracle.py | 纯 Python 预检；枚举全部合法 capacity/head/lag，核对索引及逻辑列表；不调用编译器或 native |
| generate_source.py / cell_ring_delay_q24.hepta | HIA 文本生成器和冻结生成物 |
| build.py | 通过固定原 B3 构建真实库 |
| verify_native.py | 每次实际调用 f0，与独立规格逐字节比较整帧，并核对 guard/只读输入/拒绝零写 |

native 资格包括容量 1、2、5、64 的各 257 次 PUSH、257 次 READ、1 次 RESET 和 7 次重复序号拒绝。RESET 在第 129 个输入之前发生；每条轨迹只有 515 个成功操作。容量 5 前 128 个输入不重置，固定读 lag=4；前 4 次 read_valid=0，后 124 次应当精确等于对应输入。其他容量轮换 lag，覆盖回绕、多次覆盖与 RESET 后重新填充。

冻结前的本地纯整数预检已完成：97 个预声明边界、89,440 个 capacity/head/lag 组合、2,060 个逻辑轨迹转移；结果为 ORACLE_PREFLIGHT.json 的 PASS_ORACLE_ONLY，native_calls=0。另已核对 7 个 Python 文件的 AST、生成源和源出处；新生成 HIA 的 opcode 集合是先前 persistent_memory 已使用集合的子集。上述静态/规格结果不替代真实 B3 执行。

待执行的 native CLI 按固定计划应产生 2,185 次 f0 调用：97 个边界加四条各 522 次调用的轨迹，预期有 98 次整帧零写拒绝。这是预先声明的调用计划，实际结果必须由真实 QUALIFICATION.json 和 trace 给出。

资格脚本保存每个调用前的三个原始帧、预期整帧、调用后的实际整帧、状态码、输入不变和 guard 检查、调用时间；用 gzip 保存 JSONL。native 调用时间和整轮 wall time 是这次资格的实测开销字段，不是相对其他模型的性能结论。

预检示例；它不执行 native：

    python -B check_oracle.py --output /tmp/hepta-ring-oracle-new

审阅并冻结后，由 root 在已有固定 B3 环境执行：

    python -B build.py \
      --compiler-root /path/to/fixed/compiler-export \
      --bootstrap /path/to/recovered/B3 \
      --recovery-receipt /path/to/RECOVERY_RESULT.json \
      --output /path/to/new/ring-build

    python -B verify_native.py \
      --build /path/to/new/ring-build \
      --output /path/to/new/ring-qualification

资格器不从 build receipt 推断已经执行测试。只有它自己的 QUALIFICATION.json 和原始调用 trace 才能支持本次 native 结论。进程若在 f0 内发生不可捕获的硬故障，最后一条已 flush 的 before 记录与父进程退出状态应一起保留；不能把缺少完成报告视作成功。

## 8. 接入既有有限 delay 任务时的精确对应

现有 [fair-budget 数据/目标代码](../fair_budget_study/run_fair_budget.py) 的 delay 目标在 n=events 次输入后取 u[n−5]。**PUSH 后 lag=0 对应刚收到的 u[n−1]，因此 READ(lag=4) 才对应 u[n−5]**，不能偏一位。原 test_raw.npz 的 codes 是跨四个 gate family 共享的输入矩阵；不同 family 的 write/reset gate 用于其他 cue 目标。该 delay 目标没有按 family 的 MEM reset 清除输入历史。

所以后续真实数据资格应当：每个 seed 读取原始文件的 codes[0, :128]，在每个输入上都 PUSH，随后 READ(lag=4)，容量至少为 5；不能只 PUSH cue/write 事件，也不能把另一个 MEM 的 RESET 擅自施加到此 delay ring。对该已保存任务，输入整数 code 的 scale=2048，转换为 Q24 是精确整数 \(code\times8192\)，无浮点舍入。前四次历史不足应明确标注；既有评分 events≥8 的末端目标已有足够历史。

本轮标准资格轨迹是预先固定的整数边界/长轨迹，不冒充上述 NPZ 的真实数据。8 个 seed×4 个 family 的后续资格需保留原 NPZ 字节身份、读取 key/row/shape、输入帧、输出和独立目标。因为各 family 共享同一 seed 的 codes，不能把 32 条相同来源前缀称为 32 个独立随机 seed。

该算子只闭合“有限 lag 数据如何被明确保存和读出”的功能缺口。接入既有 population/owner、真实持久 cold restore、同等所有成本的组合再评估、独立质量准入和实际下一任务消费仍是后续工作。本轮不改这些实现，也不把两个 f0 调用/输入、O(C) 的全量校验与 checkpoint 复制声称为常数总成本或预算公平优势。只有索引计算是常数步。
