# Buffer R3：完整 frontier 守恒与 coverage 的等价约简

## 1. 命题与适用域

本稿只对应同一保留 image 的 f1、固定 Core/机器执行器及原二十条调用者前提 H。自由 u64 参数、寄存器、初始字节 Array 和既有未定义标志符号均保留；没有新增 Solver.check、缩域或借用未来结果。

R/M 为原 Core/机器全部 return 与 abort 终态 guard 的 Or，Cr/Cm 为各自全部 cutoff guard 的 Or，F 为完整 machine.faults 的 Or；空并集为 false。原第四目标 D=¬R∨¬M。

对完整正常返回、pending 为空、没有吞异常且列表完整的固定执行器，下面逐源守恒归纳给出：R 与 Cr 是 true 的互斥分割，M 与 F∨Cm 是 true 的互斥分割。因此 ¬R↔Cr、¬M↔F∨Cm，故 D↔F∨Cr∨Cm。此结论不是从“九条终态”或唯一 guard 键推出来的。

原 R2 区间引理及本次实际返回 F′ 给出 H⇒(F↔F′)。R3 只使用 D′=F′∨Cr∨Cm，所以 H⇒(D↔D′)。原 H 加一个 goal 的查询接口和全部变量域保持。

不必先假定 F 不可能，也不必借用第六个 cutoff/index 目标。原控制流程先运行第二目标，但 solver 答案不是新约简的数学前提。helper 不读取 solver result，也不追加 Not(F)；所有 cutoff 都保留，历史运行中 cutoff 为空不能替代当前列表。

## 2. Core 的逐源归纳

归纳对象为 pending/current frontier、已经保存的终态和 cutoff guards。初态只有 true。普通计算或 memory 更新不改变 path；其余操作都是下列守恒替换。

- checked shift：把 path∧bad 保存为 abort，再继续 path∧¬bad。即使继续为 false，后续构造的零 guard 也不改变分割。
- buffer.load/store：对同一 index≥length 做相同 abort/继续分流；abort 是已覆盖的终态，已写前缀不影响覆盖恒等式。
- branch：cond≠0 与 cond=0 互补；jump、边参数重绑定不删除 guard。
- 原计数回边超过八次时，把整个 guard 移入 cutoff；不能静默删除。
- ret 把 guard 移入终态；outcome/frontier 处仅省略纯 simplify 返回字面 False 的零分量。
- 时间、块数、操作数、边元数、未知操作或类型失败全部抛异常，不准进入本约简。

完整 while pending 结束后 frontier 消失；core_counts.complete 仅在最后 check_time 成功后设真。计数与该标记用于连接实际调用事实，守恒来自逐源分流而非这些数值。

## 3. 机器的逐源归纳

State.fork 复制 registers、flags、stack、stack_words；memory AST 与 visited frozenset 均不可变，后续替换不改兄弟状态。初态 path=true。

- jcc 把 path 分为 fork 的 path∧condition 和继续的 path∧¬condition。机器 undefined-ZF 仍是原自由符号，不替换为概率或硬件观测。
- 普通寄存器/flags/寻址操作不裁剪 path。
- byte 检查保存 path∧¬allowed 到完整 faults，再继续 path∧allowed。连续多个内存动作逐个守恒。
- 无效 stack 范围、权限、size 或未支持区域保存整个 path 到 faults，再置当前 path=false。全部这些 fault 均计入 F，不能只取八个 byte 事件。
- 合法参数/结果槽投影和 stack 访问不删 guard。依据实际 BufferMemory→Executor.memory 分派及 LeafExecutor.stack_offset，而非单看调用名称。
- ret/ud2 分别保存 return/abort。ret 内若发生 fault，它已登记且当前 path 归零；零终态不改变分割。
- ABI/index invariant 只登记义务，不裁剪路径；原第三、第六目标保持。
- 达到唯一回边展开界时保存完整 cutoff；其余 jmp 不分流。
- 只裁剪纯 False。任何 cap、异常、未知指令或时间失败不能返回成功模型。

新增 run_complete 仅在 run 入口置 false，原 pending 循环耗尽且原最后 check_time 成功后置 true。不改任何指令、flags、memory、fault、分支或 cutoff 运算。于是完整返回时 M 与 F∨Cm 互补。

## 4. 同次 AST 与来源接线

helper 固定九份完整源码 SHA：原 Core merge、State.fork/Executor.memory、LeafExecutor stack 门、buffer binding/decode/reference、R2 memory/bounds、仅加首尾标记的机器源。原源码首末身份与精确载入继续保留；pin 本身不是守恒证明。

proof 直接传本次 reference、observed、两条原 merge 四元组、完整原 H、原第四 goal，以及 (原 H,原 F,返回 F′,原 bounds 记录) 四元组。不从日志解析或重建 F′，也不消费 R2 历史结果。

helper 核 observed 就是 machine.outcomes，两个模型完整返回且全部终态为 return/abort。逐 .eq 核：原 R/M 等于完整原终态 guard 的 Or；原 F 等于全部当前 machine.faults 的 Or；原 D 等于两条原 coverage 的 Not/Or；二十条 H 与 bounds 调用的 H 相同。完整 cutoff 列表直接形成 Cr/Cm。

保存九根 D、F、F′、R、M、Cr、Cm、F∨Cr∨Cm、D′，以及二十条 H 的完整 sexpr、字节数、SHA。F/F′/H 完整文本必须等于同次 bounds 记录；SHA 不替代活 AST 相等或上述归纳。

query_join 连接原/新目标、partition、R2 fault join 与 H 到原第四 query 及其独立结果。B03 核29根和完整列表计数；它是保存身份核查，不独立重证守恒，也不把外来 receipt 变成机器证明。

## 5. 有限费用与拒绝边界

仅 f1 第四目标新增方法；原 R2 的 f1 第二目标照旧，其他十二目标、模型语义、七目标声明、query_once、differences 不改。f3 不作新变换。

上界为每边 terminal/cutoff 各128条、完整 faults4096槽、H20；成功24次 .eq、11次 Boolean 构造、29次 sexpr。新增 simplify/parser/SMT 均为0。每根返回文本≤64KiB、合计≤256KiB，记录 started/returned/返回字节/elapsed/首错；不能截去超限列表。有限帽超限是未完成，不是将输入域缩小后宣称证明。

B03 再核29根和≤256KiB哈希输入，报告实际数量与时间。原主60秒、负例20秒、外层160秒、H180秒/512MiB/CPU100及原10case/18check不改。原每query1MiB、metadata每件2MiB、成功39文件/总32MiB不改。文本帽不冒称printer内部峰值分配测量；原进程内存门继续约束。

原 R2 coverage UNKNOWN/H/原件保持。R3 新根、新 freeze、新 key，由 Root 唯一审发；源码与字节回读不算实际 PASS。f0、loader、硬件 ISA、公开 lowering_refinement 和 whole affine 都未因此闭合。
