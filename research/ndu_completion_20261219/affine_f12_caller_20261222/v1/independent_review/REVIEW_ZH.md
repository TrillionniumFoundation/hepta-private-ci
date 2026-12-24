# f12 A/B/C：调用组合与栈帧投影独立静态审阅

## 结论

限定已读范围未发现确定阻断。三个批次的 12 件 payload 和 3 份 manifest 已完整初读、末读，逐字内容/长度/SHA 相同；另读现存 qualification_cases.py，合计 16 件 79,504 字节。该 qualification 文件不在 A/B/C 清单内，本审阅只绑定当前字节，不把它当已封完整资格入口。

固定源根：`/home/qian-qi/.cache/ndu-affine-f12-caller-checker-source-282018167c22-v1`。三个清单分别为 A 1,051 B / `1920a627c8ca243504d1ec6840c68e94be3742b468ea904c15477dd10088bb40`；B 774 B / `ce36596c9abb3cbb4b64b2bb236fcce58637bac767af3baab339a1b05b5bb15e`；C 763 B / `924f84b87985e2b3884e467757d427369dae48a4225739993ffee160ccc2ffa4`。

没有 import、AST、SMT、编译、Native、模型、H 作业或 Git 执行。没有重新读取并求解旧 callee 的 25 项查询；本轮检查的是完整旧证据的消费源码。Root 对实际旧 H 终态与原件的核验是另一条证据，未由本报告替代。

## 1. 全本体和实际调用参数

binding 固定原 image、完整 f12 [23309,26802) 的 3493 字节、17 个 Core 块、46 个操作、105 个 SSA 名和 2272 B frame。四 E8 位于局部 PC 106、495、2052、2410，目标固定为 f10/f10/f11/f11。每个窗口核 typed source 参数、16 B 步幅 scratch、目的槽、MOV/LEA/E8/后继载入的实际序列；完整 source/image SHA 也保留。

decoder 消费全部函数字节，拒绝未审指令、非边界跳转、错误 CALL 目标、循环或逃逸。Core 图与完整机器图都要求 DAG，不以某个输入的可达路径代替完整菜单。

CallerTheory 为每个 callee 共享 A(args) 与 V(args)。Core 从当前 SSA 变量取参数；machine 从当前实际 RDI/scratch 槽读参数，之后才调用同一函数。没有提前假设两端实参相同。对所有共享 A/V 的 caller 等价成立后，才可代入满足相应 ABI/frame/终止合同的具体 callee。

## 2. return word、寄存器与 abort

每次 E8 先核实际 RBP/RSP/RDI/RSI 与对齐，执行八字节 push，写入 C+23309+pc+5，再读取实际 scratch 实参。正常结果写入私有 result scratch；实际 return word 被重新读取并核 continuation 和栈对齐，之后恢复 caller RSP。

六个 callee-saved 的保持是单独声明的被调用者合同；其余九个 volatile 寄存器和 CF/ZF 在每次调用后为新鲜任意值。后续原 caller 指令继续解释，不能依赖摘要暗中保存 volatile。

abort outcome 在正常 scratch 写入前保存，并把继续路径收缩到非 abort；完整 caller 执行循环不会在 abort guard 上继续。构建被剪枝符号表达式可能仍有模型操作计数，但这些不被称为实际子指令或 Native 执行。机器 child 指令计数明确为零。

## 3. child-private 投影

本轮额外完整读取实际 LeafExecutor 和 Executor 基类。LeafExecutor 将栈地址交给 Executor.memory；后者要求当前 RSP <= 访问起点，读上界为初始 RSP+8，写上界不越初始 RSP。越界 path 会进入 faults 并失活，后续证明必须排除原故障 path。

validate_caller_frame 对完整 decoder 结果核普通 RSP/RBP 写只在 PC1 与 PC4，普通 PUSH 只在入口，LEAVE 后立即 RET。结合 DAG，prologue 不能再次执行；正常 CALL 返回后 parent RSP 保持不变。所有可写普通帧寄存器的已准入操作均被此检查覆盖。

初始 parent RSP 为 S。调用前 RSP=S−2280，push 后 child entry 为 S−2288。child-private 区域是 [S−6384,S−2288)，不含 return word。parent 的后续普通读取不能观察该区域；新 CALL 只复用并覆盖自身 return word，摘要实参/结果槽在 parent frame 内。LEAVE/RET 也只读取更高的保存帧与返回槽。

因此保持一个任意代表状态、不显式填入 child havoc，可表示对这些不可观察字节的投影；它不意味着那些字节保持不变。外部 argument/result 与完整 8192 B 合成栈、immutable text 的分离是明确额外前提。callee 本身必须不改 return word、argument bytes、其余 parent frame，并仅在正常返回时写约定结果槽；caller 检查不能循环证明这些前提。

## 4. 五项义务和失败

新入口固定五个 Solver.check：前提可满足 SAT、内存故障 UNSAT、ABI 故障 UNSAT、Core 与 machine 双 coverage 缺口 UNSAT、abort/正常返回值/完整外部 memory 差异 UNSAT。

已读 _Theory.merge 的实际实现：coverage 是全部 terminal path 的并集，abort 单独合并，值与 memory 按 path 合并。fault 原 path 单独保存，并不因为执行状态失活而消失；双 coverage 门还会拒绝未达到 terminal 的情况。

每项先保存 SMT-LIB 再调用 solver，并记录 started/returned、实际答案与 elapsed。unknown、超时、预算、非预期 SAT/UNSAT 或身份变化均走 incomplete；最终 source/solver 身份重新读取。query/result 原文保留，模型字符串的 16384 字符人工截断明确不等于完整 valuation。

模型/费用上限原样声明：Core 1024 块/8192 操作，machine 512 状态/65536 步，1024 summary 应用，768 解码指令；证明 60000 ms、单 query 1 MiB、QueryFiles 40 件/18 MiB。受限未完不能写成证明失败的数学反例或通过。

## 5. 实际 f10/f11 证据消费

verify_callees 复用已固定 verify_leaf_evidence，读取 leaf 全 33 件/128365 B 与 f10 全 23 件/2324701 B，总 56 件/2453066 B。清单自身有固定 SHA；所有成员的路径、长度、SHA、原报告/RESULT 和独立 query/result 配对都检查，不只读取一个 passed bool。

f11 来源还由原 leaf receipt 强制三个完整函数及 15 项查询的顺序、答案、开始/返回和原 image/Core 来源。f10 强制同 image/Core、六个 checker 源身份、七项主证明、三个反例及实际资格计数；循环 invariant/no-cutoff 和 exact bit-length 证据明确保留。

新 f12 还将 callee canonical Core 与当前完整 Core 相等，并绑定相同 solver。原 H job 字段只说明 Root 另外读取过的运行范围；API 不查询 H，也不提供签名或执行授权。实际这些旧原件的全字节再次读取由未来入口负责，本报告没有执行该消费器。

## 6. 额外有限例的范围

当前 qualification_cases.py 的七个指定拒绝针对 image、E8、缺失/变动 f10 原件、缺失新 query、缺少 text 前提及错误 whole-promotion。拒绝必须匹配指定异常类型和文本，不能把任意异常当 PASS。

四个错误 Python 模型分别修改实参槽、return word、abort 外部写和保留寄存器，要求实际 SAT；它们没有修改或执行原 image。源码明确记录部分模型计数和 query 状态。但整个资格入口及最终 inventory 尚未在本轮范围内，不能据此宣布有限资格已过。

## 固定身份及未证明范围

| 源 | 字节 | SHA256 |
|---|---:|---|
| hia_affine_f12_summary.py | 5562 | fbd8c47ebf122207dabcc1bbf0fd5c4e465303425ce0b14123a4c31da93e72ef |
| hia_affine_f12_machine.py | 8106 | 701dae57d166562b39ec0c5c5dc1f20513e256f5297ee6a73229aba844fdc003 |
| hia_affine_f12_reference.py | 5140 | c5ea0b396d1aac412c8a5fea7b503665473ee626c656736bc85d3530bada593d |
| hia_affine_f12_evidence.py | 7266 | a71573b1b12f574d05e1cdd98c8ea720c13bd0f88ab447102a620f7cb1503dc9 |
| hia_affine_f12_proof.py | 11982 | 378114fa9c8252894485fc2b90391b5211d9a5836e8e01fd94baae701fd3c59b |
| hia_affine_f12_receipt.py | 4763 | 98c4a22462899af5ab82614325bbbed1f7a41b0eae1f585b989a9a9021433dd4 |

完整字节身份与继承依赖见 READ_IDENTITIES.json。本报告最多支持上述固定 Python Core/x86 模型内条件化 caller 的源码审阅。公共 caller 可达性、loader 实际映射、硬件 ISA、其他函数、整个 affine 三缓冲副作用及原 lowering_refinement 未闭合；所有 production/whole/hardware 字段保持 false。
