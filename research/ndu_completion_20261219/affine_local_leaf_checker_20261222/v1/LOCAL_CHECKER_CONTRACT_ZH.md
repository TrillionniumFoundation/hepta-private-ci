# 同一实际 affine image 的三叶子局部机器检查

## 状态与对象

本包为独立 revision_02 的可审源码，尚无候选 import、AST、SMT、Native、编译、模型、H 或 Git 执行。父根七份初稿及 batch A manifest 保持原字节；原 d3 checkout、installed runtime、actual image 和所有历史结果不改。

SOURCE_BINDINGS.json 固定六原件完整路径/大小/SHA，共 305440 B；其中 source 为 29964 B、actual flat image 为 35798 B。原 28 案例 RESULT、compile receipt 与 build 只作来源绑定，不能作为新 query 的正确性 oracle。

| 原 Core | actual image 半开区间 | 字节 | frame | 原 blocks/ops |
|---|---:|---:|---:|---:|
| f4 | [11252,11431) | 179 | 688 | 1/5 |
| f6 | [12809,13576) | 767 | 992 | 5/17 |
| f11 | [20076,23309) | 3233 | 2288 | 13/70 |

先核全 image，再核各片段 SHA。原 build 没有函数 offset map：这些是明确选定的局部 subject，必须独立 decode/比较语义；原 caller 如何到达它们、是否按声明的 ABI 调用仍未证明。没有重新发出或编译替代 image。

完整 15 函数原 source 经固定 d3 assemble_program/verify_program 读取，HEPTA_HIA_* selector 必须全部缺席。不调用 emitter。资格首末核原 build.compiler_dependency 的全部 1080 字节身份；不把这说成重扫全部 2580 tracked 文件。

## 局部模型

decoder 只承认所需 REX.W 整数指令、固定 RSP probe、近 JMP、unsigned 近/短 Jcc、低字节 SETcc/MOVZX、CMOVNE、D3 CL shift、leave/ret、UD2。它核完整字节耗尽、指令边界及全 decode 图无环。CALL、间接跳转、循环、范围逃逸、跳入指令中间和未知编码拒绝。

参考解释器只执行原三个 scalar DAG，不引入调用、buffer、浮点或新 Core opcode。每叶结构上限 16 blocks/80 ops；执行上限另为 1024 processed blocks/8192 processed ops。8192 只从 binding.LIMITS.executed_core_operations_per_leaf 取，receipt 同字段导出。f11 的 70 个操作不冒称符合旧 64-op profile。

机器模型复用原 Executor 的 State、64-bit ALU、CF/ZF、unsigned condition 和私有栈字节/重叠失效缓存。新增语义明确为：

- D3 取 RCX & 63；count=0 保留 CF/ZF，非零按移出位/结果零性更新。
- SETcc 仅写低 8 位；无 REX 的 MOVZX r32,r8 清零其余位；CMOVNE 不改 flags。
- 8/32-bit immediate ALU 操作数先符号扩展到 64 位。
- UD2 在此模型中是不可返回 abort，保留此前结果字节；没有声称 signal 或 hardware fault 已建模。
- RET 读回原 caller_return_address，RSP 恰为初始 RSP+8，RBX/RBP/R12–R15 全部恢复。没有把任意 RET 当正确 continuation。

### 必须显式保留的代码前提

模型把 decoded text 固定为不变数据。因此所有局部结论均以代码在执行期间不可变、代码区与可写 result/stack 区分离为 caller/loader 前提。当前地址 assumptions 没有 codebase/code-range 约束，也没有观测真实可执行映射；source/image 首末 SHA 不能证明映射不可写或分离。本修订选择显式文档前提，不扩大 SMT 地址模型，不重编 image，不声称这项硬件事实已核实。

## 私有 ABI、内存与比较对象

入口 RDI 指向参数表，槽相隔 16 B、每槽低 8 B 是一个 u64；RSI 指向独占结果 word。三函数分别读 1/2/3 参数，结果恰 8 B，f4 布尔值零扩展到 word。RSP mod16=8，入口栈含原有效返回地址。

参数、结果、4 KiB 活跃私有栈及返回槽需为有效非回绕、相互分离的活存储。参数不可写；结果仅可 offset0/size8；其他非栈地址访问构成 fault。栈访问沿用精确 offset/活跃 RSP 门，写不可覆盖返回槽。

初始结果任意。Core return 写 8 B，abort 保留原结果；机器模型比较整个抽象 caller byte array，不能消掉结果之外的 caller bytes。实际地址可用性、页映射、可执行返回目标和无并发也是调用前提，不由本包推得。

## 原五义务

每叶严格执行原 ARTIFACT_OBLIGATIONS，顺序不变，最多 15 次实际 Solver.check：

1. caller_contract_nonvacuous：SAT。
2. machine_memory_access_bounds：UNSAT。
3. sysv_stack_alignment_and_preservation：UNSAT。
4. all_inputs_reach_a_terminal_model_outcome：UNSAT。
5. core_to_final_image_return_abort_and_caller_bytes：UNSAT。

第五项比较 abort、return word 和完整 caller bytes。第三项只涉及该无 CALL 叶子的入口/返回；第四项只给有限局部模型覆盖，不是 f0 循环及其余十二体的终止性。

query 在 Solver.check 前 create-only 写入/flush/fsync/close，返回后保存完整结果 JSON、实际请求 timeout 和 solver 墙钟。意外 SAT 保留 query 和精确 u64 十六进制反例；unknown、超时、源码/solver 变化或 I/O 失败均停止，不换 solver/预算重试。

## 字规范

令 M=2^64。f4 是 ((w>>52)&2047)!=2047。f6：c=0 返回 x；1<=c<64 返回 (x>>c) OR 1[x mod2^c!=0]；c>=64 返回 1[x!=0]。

f11 令 U=H*M+L。c=0 返回 L；1<=c<=128 时 q=floor(U/2^c)、r=U mod2^c，inc=1[r>2^(c-1) 或 (相等且 q 奇)]，返回 (q+inc) mod M；c>128 返回 0。模 M 不可删：H=M-1,L=2^63,c=64 的整数 RNE 为 M，word 返回 0。f12/f13 合法域中结果最多 2^53 是另外的源证明前提。

本次自动 query 比较原 Core 与局部机器模型；上述规范来自已冻结源推导，不额外运行另一个 oracle。局部通过也不等于 f8/f13 全机器 RN-even、完整 affine 或原生 F64/SIMD 支持。

## 执行边界与费用

source/qualify_affine_leaves.py 是一次单进程有限入口；没有新 owner、subprocess、compiler、HIA dispatch、Native/模型调用或网络。只有 Root 可在审阅/发布后派发。实际 Python、已有 Z3 站点和两个 solver SHA 必须由 Root 填 selection。

每叶最多 1024 decoded instructions、4096 machine paths、65536 machine steps；Core executed ops 8192。整数/地址 64 bits，内存 byte8bits。Core 验证工作不是 0。部分 decoder/解释失败保留已返回计数；未能取得的计数为 null，不能补造。

proof API 最多 60000ms，各 query 按剩余时间请求；入口在读取/案例/最终 stdout 后检查 160s，控制 H 180s/512MiB/CPU100。内部调用晚返回仍失败，不增加时间；极端超时/内存杀死可能只留已经写出的前缀。

每个完整 SMT 序列化数据最多 1MiB，query 目录最多40文件/18MiB。这是 retained-byte 门，不声称 Z3 生成 sexpr 之前绝不分配更大临时对象；H 内存上限涵盖所有瞬时分配。全输出最多64文件/32MiB，成功须恰33文件：15query+15结果+LOCAL_PROOF+RESULT+OUTPUT_MANIFEST。

入口文件读取预留总额256MiB；1080源每遍总额80MiB。原整个 tracked 树已保存实际大小72,216,576B仍不是跳过本次 SHA 的理由。source/solver 内部身份读取另外最多两遍(128+4)MiB，加三遍(4MiB+6*32768B)；连同有界EOF探针及入口预留小于576MiB。内部身份读取未设实际byte counter，不伪写0；该上界与实测入口I/O分开。总读字节不是驻留内存。

保存 Core/机器实际解释前缀、query attempted/returned、solver时间、query写入返回字节/失败、入口读取预留/返回字节及总墙钟。RESULT中的I/O是最终metadata前快照；最终stdout另报实际入口I/O/库存/字节，不把两窗口相加。H0、三终态、双EOF由Root实际收取；文件passed不能代替控制结果。

## 有限资格与消费链

QUALIFICATION_PLAN.json 固定18案例；反例不执行机器。后续叶子失败时，前面已返回的查询仍保留为实际前缀，不误写未运行。primary不被清理错误覆盖；截止失败尽力保存有界失败RESULT后直接非零。

hia_affine_leaf_receipt.py 复用既有 ArtifactStore.put/get 和 machine-validation-query 类型做原query留存/读回；资格只用文件原件，不私自调用服务或装载store。该 reader 仅校验 custody/shape，不能把可伪造JSON的status当执行授权。

成功状态为 smt_validated_local。whole_affine_lowering_refinement、machine_checked_hardware_ISA_refinement、production_adoption_authority、serialized_receipt_authorizes_execution 永远false。公开服务 flat subject 接入、caller→offset/参数准备、其余十二体、三buffer全链与硬件模型一致性未闭合；原 lowering_refinement 不删、不降格、不伪通过。
