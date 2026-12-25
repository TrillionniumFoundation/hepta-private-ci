# 完整 f10 的机器循环与七项条件证明
本批为 SOURCE ONLY；既有 d3 完整 image 不变，不启动 SMT、Native、编译器或模型。新范围只有 f10 的全部 428 字节与对应四个 Core block；它无 CALL，但有一条实际回边，是后继 f12 所需的最小循环前提。
## 实际机器状态与循环
固定入口 19648、末端 20076；局部 header 114、回边 400→114、UD2 308、RET 427。decoder 逐字节覆盖整个范围，仅删除这条回边后的图必须为 DAG；其余跳转、指令边界和终点全部核实，不能丢弃难处理的路径。
原 R2 LeafExecutor 的 word、stack、private argument/result ABI、ALU/CF/ZF 与 memory 方法原字节复用。新 run 逐条同样解释，唯一控制扩展是 pending 携带回边数 k、visited 使用 (k,PC)，同一迭代中重访仍拒绝。
每次到 header，额外观察实际 RBP−64 的 x 和 RBP−80 的 n，保存 path∧¬(x=LShR(x0,k)∧n=k)；这些公式是待证反例，不作为约束假设。两个观察读另计，不混为原机器指令。
k 达到 64 后如仍能从 PC400 跳回，则保存 cutoff path；它不算 return/abort，也不会被默默剪掉。完整覆盖及循环义务都必须排除此路径。
checked SHR 的机器 JB/UD2 与 D3 的低六位 count、count=0 保留 flags 仍使用原语义；本函数源 shift 常数为 1，但检查器不以跳过机器 guard 代替证明。
RET 核实际 return-address pop、RSP 恢复、六个 callee-saved register 和八个 result 字节；全部越界/非法写通过原 memory faults 进入否定义务。
## 七项实际 Solver.check
|次序|义务|固定预期|
|---|---|---|
|0|调用前提存在满足赋值|SAT|
|1|任何路径存在非法机器内存访问|UNSAT|
|2|任何 return 破坏 private/SysV 恢复条件|UNSAT|
|3|Core 或机器未完整终结，或出现 cutoff|UNSAT|
|4|Core 与机器的 return/abort、返回 word 或调用者可观察字节不同|UNSAT|
|5|任一实际 header 违反循环不变量，或存在 cutoff|UNSAT|
|6|发生 abort、返回值不同于独立 64 项 bit_length 定义，或值超过 64|UNSAT|
原五项与两项循环/规格增量统一保存 SMT 原字节及逐次返回；unknown、超时、未开始和未返回均不能补成预期结果。每项 Solver.check 的实际开始/返回/答案/耗时独立记录。
## 边界与可信前提
完整 text 在执行期间不可变且与可写 result/stack 分离；codebase 的无溢出及两段分离进入模型 assumptions。文件 SHA 只绑定被解释的字节，不证明实际加载页满足这些条件。
入口已经是固定 f10 offset，private argument/result/stack 合法初始化、区域分离、无并发写或异步硬件故障；UD2 按非返回 abort 解释。固定 Python Core/x86 模型和固定 Z3 属可信前提。
完整 caller 到此入口的可达性、f12 的调用接线、其余函数、三外部 buffer affine、真实硬件 ISA、公共 lowering_refinement 与生产准入仍不闭合。receipt 明确不给执行或采用权限。
## 实际工作与失败
固定限制由 binding.LIMITS 同时供模型与 receipt 使用：Core 512 processed blocks/2048 operations、机器 256 popped paths/16384 instructions、64 backedges、4096-byte private stack、16-byte arguments、8-byte result、64-bit word、8-bit memory。声明的是上限，不声称实际已返回计数。
七项总 60 s，每个 query/result 普通文件最多 1 MiB；原 QueryFiles 的 40 文件/18 MiB 拒绝门保持。保存实际前缀及首错，任何不完整结果的 full_function_in_python_models 都为 false。
SAT 诊断同时给精确的每个 scalar u64 witness_hex。diagnostic_model_text 只是 Z3 printer 文本，可能自带省略；manual_16384_character_truncation 仅描述自定义长度裁剪，diagnostic_text_is_complete_valuation 固定 false。
来源/solver 首末比较和 caller assumptions 都属于最终结果；当前源码封存没有调用 AST、import、solver 或任何执行资格。
