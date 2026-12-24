# f12 完整机器本体与 private-call frame 投影
本批 SOURCE ONLY，只新增完整 caller 的机器模型和摘要 transformer。原 image、compiler、R2、已封 A 以及实际 leaf/call/f10 结果不改；没有新模型或 SMT 运行。
## 每个 E8 的实际前后接线
机器解释全部 f12 指令；普通整数/flags/checked shift/UD2/RET 沿 R2 原语义。遇四个固定 E8，先核 target 和 actual RBP/RSP/RDI/RSI 布局，将真实 continuation=C+23309+pc+5 写入 PUSH 的八字节。
实参从当时机器 argument scratch 按 16 字节步长实际读出，才代入与 Core 共享的 A_f/V_f。这里不预设读出的机器参数等于源参数；若其不同，完整 caller 的违例查询应能找到反例。
abort outcome 不写公共结果且没有 caller continuation；正常路径把 V_f 写 result scratch，读取实际 return word核 continuation/对齐，再恢复 RSP。caller 的六个 callee-saved 保持是被调用者合同前提；其余九个 volatile register 和 CF/ZF 任意且每次新鲜。
机器之后仍实际解释原结果 scratch→SSA 槽、全部分支与结尾返回；不把 CALL 后的窗口直接跳过。ABI/内存故障先登记 path，覆盖与无故障义务必须同时排除它们。
## child-private 投影的明确证明义务
不能把未模拟的 child-private 当成未改。摘要允许 child 在 entry RSP 以下至多 4096 B 任意 havoc；这部分不属于 external result/其他 caller 可观察内存。
为使投影可靠，validate_caller_frame 对实际完整 decoder 结果逐项检查：普通 RSP/RBP 写仅 PC1 的 MOV RBP,RSP 和 PC4 的 SUB RSP,2272；唯一普通 PUSH 是入口 PC0；每个 LEAVE 后立刻 RET。未准入其他重新分配栈的指令。
结合本体 CFG 为 DAG，prologue不会二次执行；首个 CALL 后至 LEAVE，ordinary caller 的 RSP 恒为 B−2272。原 memory 门拒绝读取当前 RSP 以下地址。CALL 的新增 PUSH/RET-read 只接触再低八字节的 return word；child-private 严格在该 word 以下。
因此任意两个只在 child-private 区不同的物理状态，对全部后继 caller 读取、源值、分支、公共八字节及 caller ABI 具有同一投影。摘要无需给这些不可读取字节选定数值；它记录 arbitrary projection，而非 unchanged。
callee 自身必须只改它的 private 区和约定的 caller result scratch，保持 argument bytes、return word、其余 caller frame和保存寄存器。这是组合前提，不能用 caller 的检查器循环论证。
## 范围及边界
parent 初始 RSP−8−2272；CALL 后 child entry 为 RSP−2288，准入的 private 区在 [RSP−6384,RSP−2288)。固定 8192 B 合成范围覆盖这些地址，并与 external arguments/result、完整 immutable text 分离。
父本体的普通访问仍沿原 4096 B parent 栈模型，未扩大旧 R2 profile。增加的 8192 B 只明确合成的地址前提，不能伪报是旧单函数合同。
callee-return 的证明依赖同一 image 的 f10/f11 完整字函数/ABI事实和同一 Core/private 语义；新 f12 资格入口须实际绑定这些原件。尚未封存的 entry 不可自行派发，新的 caller 完成标志仍未产生。
## 工作与局限
summary_counts/events 分开保存已尝试/完成的模型调用、argument/return word 读取、PUSH/result scratch 写和 permitted havoc region；child_machine_instructions_executed 固定 0。这是符号建模费用，不当成真实 Native/机器/模型调用。
全部普通 caller steps、states、公开 result stores、partial 错误与超限仍由完整模型记录。实际 child 指令没有在这里内联重跑；已证明 callee 的运行代价不能漏记成整 affine 性能结论。
结论最多是固定 Python Core/x86 模型中的条件化 f12 全本体 refinement；硬件 ISA、公共 wrapper/三个外部 buffers、其他函数、公开 lowering_refinement 和生产采用仍未证明。
