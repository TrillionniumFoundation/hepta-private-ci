# Buffer R2：同一 H 下的 u64 地址区间约简

本稿只给源级等价及固定接线，未调用 AST、simplify、parser、SMT、Native、H 或模型。旧 V1 源、一次真实 UNKNOWN、全部查询/结果不改。本修订只改 f1 的第二目标；其余十三目标、原 Core 和机器路径以及四负例保持。通用引理将来可以用于 f3，但本版未这样接入。

## 1. 实际失败与要改写的精确式

旧 H 1a2a9ebdb92-d253-20534 已实际 exit 1，完整持久终态及双 EOF。f1 的合法合同 SAT 后，machine_memory_access_bounds 在原60秒总门内返回 UNKNOWN(timeout)，不是反例、证明或 PASS。

原失败脚本 queries/f1-01-machine_memory_access_bounds.smt2 是15303 B，SHA 0e16cad1a88ea692c1f02b33beef7e4c9e8b2ac71c933169b9064bf7a68014e1。源码/原脚本表明同一八次 byte load 各有 fault = path ∧ ¬allowed；allowed = L≠0 ∧ UGE(A,P) ∧ ULT(A,P+L)。脚本中的八个实际 A 是 P+offset+i 的 u64 地址，i=0..7；接线不把这一观察当作新的假设，也不从此猜索引。

同次原20个 H 的第9项（从0计）恰为 L=0 ∨ (P≠0 ∧ UGE(P+L,P))。所有加减和比较均64位 unsigned，地址、长度、偏移无缩域。原其他地址分离、live mapping、immutable text 等前提照旧。

## 2. 任意 u64 地址的等价引理

令 M=2^64，将 P,L,A 各解释为 [0,M−1] 的整数。定义 I=(A−P) mod M，E=(P+L) mod M，N := L=0 ∨ (P≠0 ∧ E≥P)。

在 N 下，严格成立：
    [L≠0 ∧ P≤A<E] ⇔ [I<L]。

空 L=0：左式的非空项为假；I是非负整数，I<0亦假。P和A任意，不需要非空地址。

L>0：原 N 给 E≥P。若 P+L≥M，则 E=P+L−M<P，因为 L<M，矛盾。因此整数 P+L<M，E=P+L；反向也直接成立。原 P≠0 保持，但这个代数引理本身不需要它。

A≥P 分支：I=A−P，故 I<L ⇔ A<P+L；左边 P≤A 已成立。

A<P 的回绕分支：I=A−P+M≥M−P。由 P+L<M 得 L<M−P，所以 I>L，右式为假；左式的 P≤A 为假。两边仍相等。

这证明覆盖所有 A，而非仅机器当前写成 P+offset 的地址。实际 offset+i 即使按u64回绕，也未被排除。没有假定 path 互斥、coverage、offset+8不回绕或一块大物理可写区域。

必须保留 N。反例边界：P=M−2、L=4、A=M−1 时 I=1<L，但 E=2 且 A<E 为假。该输入不满足原 N；不能把本引理用到允许跨 M 环绕的物理缓冲区。

## 3. 逐项 fault 与整个原目标

设原 faults 有有限有序列表 F，原目标 D=Or(F...,False)。只对从实际 byte 分支捕获的槽 k，保存原不可变 AST 对象 (k,path,A,allowed,fault)。在原列表中核 F[k] 与保存 fault 结构相同，且 fault 与 And(path,Not(allowed)) 结构相同；allowed 与由同一 machine.loan 的 P/L、同一保存 A 构成的原三项式相同。

再核 D 与原完整 Or(F...,False) 同 AST，并核同一次 machine.assumptions()[9] 与 N 同 AST。H数组未重建替换，仍传原 query_once。

仅令 F'[k]=simplify(path ∧ ¬ULT(simplify(A−P),L))。没有登记的槽保持原对象；任何栈、参数、result 或错误权限的其他 fault 不会被删。最后 D'=simplify(Or(F'...,False))。逐项引理给 H ⊨ (D↔D')。因此以原 H 检查 D' UNSAT 与检查原 D UNSAT 严格等价，并非单向加强或新加假设。

纯 simplify 的语义保持是已固定 Z3 实现的前提；没有 ctx-solver-simplify、Solver.check、parser 或隐含求解调用。没有在执行器中用 D' 缩窄路径，原 state.path 更新、outcome、Array、abort prefix 均不变。

## 4. 精确源接口及同次原件相接

BufferMemory 增加被动 byte_bounds 列表；在原允许的一字节分支，把同一个 fault 同时加入原 faults，并记下原 path/address/allowed/slot。随后原 path= simplify(path∧allowed) 逐字保持。旧 stack/arg/result/非法权限分支仍原样。

proof 在原 f1 第二目标进入 query_once 前调用 reduce_memory_bounds。传入刚构造的原 goal、原 machine 和同次 H；返回 D' 原对象直接给原 query_once。其原 solver.assertions().eq 与保存脚本/实际 check/独立 result 接线不变；其余十三目标不调用本 helper。

完整记录含 P/L、原目标、改写目标、全部20条原H和每条byte的七个语义根；每根保存完整 sexpr 字节、长度和 SHA。SHA是字节身份，不代替运行时 AST .eq。query record 的 method/原目标/改写目标/20个H身份，必须与本次 body 中的 reduction record 一一相接，独立 result JSON 仍须逐字段等于 query record。

## 5. 费用与失败

每次仅1个 f1 reduction，byte事件 N≤8、fault总槽≤4096；不得重复槽，byte事件数必须等于实际 byte_loads+byte_stores。实际成功时 .eq 次数精确2+3N，simplify精确2N+1，sexpr精确24+7N；N=8时分别26、17、80。

附加明确上界：每根返回文本≤65536 B、全部语义根文本≤131072 B，最多32次.eq、17次simplify、80次sexpr。所有started/returned、文本返回字节与elapsed均保留；异常、大小或时间超限使 complete=false 并保留首错。其他fault槽原样留下，不用“只有byte”假设删掉它们。

纯工作从原main60秒中扣除，每次操作前后查同一deadline，不增加时间预算。无新增 Solver.check，仍十四main+四负例；main60s/negative20s/outer160s/H180s、512MiB、CPU100、1MiB/query、原18MiB main query文件帽和32MiB/64文件总帽不变。完整输出仍39件。新增根文本直接存入原2MiB BUFFER_PROOF.json，不增加文件；超原metadata帽仍明确失败。

本版没有运行，不能预报其他十三目标必能在剩余预算内通过；特别 f3 bounds 仍为原目标。source-level区间定理、固定Python模型、实际solver完整终态、硬件/公开lowering/whole affine是不同结论，后四者不因本稿被提前提升。
