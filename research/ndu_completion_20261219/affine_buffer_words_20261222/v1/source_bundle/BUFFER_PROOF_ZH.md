# f1/f3 的固定图像条件证明接线（Batch C）

本批只增加两个函数的证明与保存结果消费者，不修改 A/B、d3 编译器、原 image 或公开 lowering_refinement。尚未执行模型构造、Z3、parser、Native 或资格；本文件没有实际 PASS。

## 实际目标

每函数在同一个新 Z3 Context 内共享自由 u64 参数、初始 caller-byte Array、result 地址与调用前提。按原顺序构造 Core、真实 923 B 机器体和独立八字节规格。原五项义务保留：

1. 调用前提可满足：SAT。
2. 所有实际机器内存访问合规：UNSAT。
3. 正常 RET 恢复返回地址、栈与 SysV 保存寄存器：UNSAT。
4. 两模型每个输入均有终态：UNSAT。
5. 原 Core 与机器的 abort、正常返回字和完整可观察 Array 不同：UNSAT。

再追加两项 UNSAT：两模型的第九回边及循环头 index≠turns 不可达；原 Core 与独立八字节规格在覆盖、abort、正常返回字及完整可观察 Array 上不能不同。两函数固定十四次 main Solver.check；调用前提二 SAT、其余十二 UNSAT。不会把裁去的第九回边当作完成：显式 cutoff 与覆盖目标必须同时通过。

## 字节与异常语义

f1 按 offset+i mod 2^64 逐个检查 index<length，并读八字节小端 u64。f3 依次写 word 的八个小端字节。第 i 次越界在访问该字节之前 abort；此前 f3 已写的 i 字节留存。正常 f1 才向 exclusive result 写返回字，正常 f3 写零；abort 不改 result。规格直接按八个字节与输入 word 构造，不取机器产生的 passed 或输出作真值。

本批必须保留完整 Array 比较。F7 的全 return/Store8 标量约简不适用于这里的真实 abort 与部分 buffer 写入。private stack、只读参数和 immutable code 是显式分离的存储投影，不声称物理栈字节未修改。

## 核心前提和范围

caller 提供非空 buffer 的存活、非空指针、非回绕 extent；空 buffer 可有任意指针。buffer 与 argument/result、4 KiB private stack 和整个 35,798 B code 区间两两分离；argument/result/code 本身非空、有效且非回绕。entry offset、初始化的 16-byte Core slots、代码期间不可变及无并发/异步故障是未由文件 SHA 证明的 loader/caller 前提。没有新增 SMT 假设来把 offset 限成“小数字”；offset 保持自由 u64 和源码原 wrap 加法。

独立机器模型解释实际 byte load/store、IMUL、checked-shift 分支、UD2、RET 和原全部 CFG；硬件 ISA、Python 模型/Z3 声明的语义、实际映射与服务公开准入仍是未闭合前提。f0 三 buffer、borrow/copy_range、32×128 loop 与调用点不由这两个局部结论推出。

## 资源、身份和保存

保留 A 的 8 回边、Core 64 block/256 op/128 state、machine 4,096 step/128 state/256 decoded、4 KiB stack 门。每函数二十条显式调用假设，加一条实际目标；每个 query 中 assertion_count=21，并在同一个 Solver 对象上核 admitted AST 与原参数逐根 eq。标准 solver.sexpr 字节在 check 前保存，随后原同一 Solver.check；不引入 parser、simplify tactic、隐藏 check 或自定义等价变换。

main 共十四检查，统一 60 s deadline，每 query≤1 MiB。复用原 QueryFiles：至多四十件、总预留/完整写≤18 MiB；完整 main 为十四脚本加十四独立结果，即二十八件。达限、UNKNOWN、异常与源变更均 incomplete；已花费模型计数、序列化字节/耗时、检查 started/returned 和写入账不抹除。

开始/结束核原 d3 已加载源、六个原 Leaf R2 模块、七个新 buffer 模块及实际选定 Z3 的完整身份；绑定六份原 image/source/build 原件。这里没有声称旧 leaf 结果可代替这十四次新检查。身份读取没有逐字节 API 计量，因此 report 明写 identity_read_actual_bytes_measured=false，外层字节入口继续独立计量其自身读写。

receipt 要读全部十四脚本和十四独立结果，与 report 精确逐项相等，并核全部模型完成、界、显式前提、原始 source/solver 首末。部分报告只能给 partial custody，不能 pass。SAT printer 文本最多手动保留 16,384 字符；手动未截断也不表示 Z3 给出了完整 valuation。

后继有限资格拟复用原单进程 Book 与正常请求，不另建 owner：检查完整十四目标，另四个明确错误规格各一次 SAT，单列费用；其源码/完整请求尚待下一批冻结。此 Batch C 不启动或代派资格。
