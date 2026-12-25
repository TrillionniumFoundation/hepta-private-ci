# F7 R5：以本次 coverage 证明消去冗余 Array 差

## 1. 范围与不变对象

本修订只改固定 F7 第六个主查询的待反驳命题；索引从零计为 5。
原始 Core、actual flat image、两个执行模型、15 个假设 H、原 7 个主查询和 4 个负对照不变。
原 R4 的失败、5 次实际检查及全部原件保留；R4 的 coverage UNSAT 不授权 R5 跳过任何查询。
R5 必须先在自己的同次 validate_f7 调用中实际完成第 0 至第 4 项。
本定理不需要两侧 guard 双射、同侧 guard 互斥、删去不可达行或重排终态。
它保留原始 rv、mv 的全部优先 ITE；不把纯化后的返回字或重新构造的 merge 换进去。
实际新查询尚未运行；本稿不是机器证明、公用 lowering_refinement、硬件 ISA 或整个 affine 的通过记录。

## 2. 固定源语义

固定 d3 的 hepta/hia_safe_core.py 中 _Theory.merge 初值为 word 0 与初始 byte Array M。
它按给定列表原顺序遍历，每行同时执行：
    value = If(path, row_value, value)
    memory = If(path, row_memory, memory)
coverage 为所有 path 的 Or；abort 为所有 kind=abort 的 path 与 False 的 Or。
因后处理行在 If 外层，活动行有多个时取列表中最后一个活动行。
该解释依赖固定源码语义，不依赖 Z3 优先选择规则或 guard 唯一性。
原 proof 在 reference、observed 完成后恰调用这一个 _Theory.merge 两次；R5直接传入那两个四元组。
新 helper核 _Theory.merge 的真实 bound-method身份和固定 source_identity，既不 remerge 也不重建模型。

令 S(M,v) 为依序在 BV64 索引 0,…,7 写入 Extract(8i+7,8i,v) 的八次 Store。
所有索引是原结果字的抽象 byte 坐标，保持小端序；其余全部 Array 字节仍是同一 M。
该 Array 是原条件化模型的可观察结果内存，不声称是实际进程地址或 loader 映射。
helper 对两侧完整终态列表逐行要求 kind=return，并对整个 row.memory 核 S(M,row.value)。
实际核法是默认纯 simplify 后完整 Array 的结构 .eq；不只读取结果八字节，也不忽略其他地址。
默认 simplify 的语义保持属于显式可信前提；没有 ctx-solver-simplify、tactic、parser 或 Solver.check。

## 3. 单侧优先 merge 引理

取任意有限有序列表 (g_i,v_i)，每行内存 A_i=S(M,v_i)。
定义：
    V[-1]=0，W[-1]=M，C[-1]=False；
    V[i]=If(g_i,v_i,V[i-1])；
    W[i]=If(g_i,S(M,v_i),W[i-1])；
    C[i]=Or(C[i-1],g_i)。
对每个 i 有 C[i] ⇒ W[i]=S(M,V[i])。

证明对列表长度归纳。
当 g_i 为真，V[i]=v_i 且 W[i]=S(M,v_i)，命题立即成立。
当 g_i 为假且 C[i] 为真，有 C[i-1] 为真；两 ITE 同时选择此前分支，使用归纳假设。
空前缀 C[-1] 为假，因此基例成立。
证明没有使用 g_i 与任何其他 guard 的关系；重叠 guard 也被原相同优先次序正确处理。
等价的逐赋值论证是选择最后一个真 guard；coverage只负责保证这个下标存在。

## 4. 原第六目标的严格等价约简

原 proof 中 rc,ra,rv,rm 和 mc,ma,mv,mm 分别是两侧原 merge 的四元组。
原第 4 项实际检查：
    H ∧ (Not(rc) ∨ Not(mc) ∨ cutoff)
其返回 UNSAT，故在 H 下 rc、mc 均真，cutoff 为假。
两侧完整终态都为 return，故原 merge 所得 ra、ma 均恒假。
由第 3 节，H 蕴含 rm=S(M,rv)、mm=S(M,mv)。
原第 5 项违例是：
    D = (ra != ma) ∨ (Not(ra) ∧ rv != mv) ∨ (rm != mm)。
因此在 H 下：
    D = (rv != mv) ∨ (S(M,rv) != S(M,mv))
      ⇔ rv != mv。
最后一步只需函数同余：rv=mv 时两个相同 S 表达式相等；不需要 Store8 的单射性。

所以本次第 4 项 UNSAT成立时，原 H∧D 与 H∧(rv!=mv) 严格等价，具有相同可满足性。
新第 5 项仍使用原 15 个 H，不把 coverage 添加成新 SMT 假设，也不删掉其中任何假设。
若第 4 项 unknown、超时、保存失败或 AST/H 不一致，helper不得开始约简；整个调用保持 incomplete。
后面的第 6 项 invariants/no-cutoff/no-abort 仍按原目标实际求解，不从上述定理省略。

## 5. 必要条件与反例边界

如果没有 coverage，单侧没有活动行时默认内存为 M，通常不等于 S(M,0)。
例：左侧无活动行、默认返回 0/M；右侧一个返回 0/S(M,0) 的真 guard；令 M[0] 非零。
两侧返回字相同，但完整可观察 Array 不同；因此不能无条件删除 Array 比较。
即使一侧有多个重叠活动行也不影响引理，但必须保持 value 与 memory 的同一顺序及同一 guard。
若任一行 abort、内存不是同一 M 的固定 Store8、存在额外可观察写或返回 sort 不是 u64，则此 helper拒绝。
未通过结构条件不能改为 false，不能称程序等价，也不回退到已超时/失败的旧查询或自动重跑。
proof和receipt均保留文本不可变、代码与可写 result/stack 分离等 caller/loader前提；文件SHA不证明该映射条件。

## 6. 同次 coverage 与目标身份接线

helper仅接收本次 proof 局部列表 rows，不从磁盘载入旧 coverage 结果。
到调用点列表长度为 6，第 5 项本身尚未开始；前 5 项恰为 UNSAT/SAT/UNSAT/UNSAT/UNSAT。
QueryFiles 在此必须恰完成 10 件 query/result 写入，且无失败。
第 4 项的实际 serialization 必须完整、原上下文解析回同一16个断言、solver.assertions再逐项 .eq。
其 original_assertion_sha256 必须等于本次原 H15 与本次 coverage goal 的完整有序 DAG 身份。
不把“某文件声称 unsat”当作新事实；依赖的是固定 query_once 内实际返回并保存的本次 Solver.check。
receipt随后把此项再与完整 report.obligations[4] 的文件、SHA、字节数、结果和断言序列逐字段相接。

第一遍 identity 保存 H15、原 D、coverage goal、原 rv!=mv、公共 M、原两四元组及全部行的原三元组。
原 H 与 D 同时匹配已冻结固定模型的 AST身份；若固定模型结构意外改变便拒绝，不追认新对象。
每行纯化只用于检查全 Array 的 Store8 恒等式；原 guard 和原 rv/mv 不变。
第二遍 identity保存原 scalar goal 及所有行的纯化 word/expected Array/actual Array。
实际第 5 项 serialize_exact 对原 H+原 scalar goal作原有结构往返和 solver.assertions核对，完整query/result成对保存。
这是条件化目标等价定理加固定实现核验，不谎称 D 与 scalar 的无条件 AST同一。

## 7. 有限费用与失败行为

两侧各最多512行，N为总行数，N≤1024；不丢行、也不尝试构造跨侧配对。
helper成功时固定计费：simplify=3N+2；Store=Extract=8N；structural_eq=N+2；
neq=3、Not=3、And=1、Or=2；BV64常量8个。
上限保持 simplify4096、Store/Extract各8192，结构比较收紧为1026；其余是上述确切常数。
两次原 identity helper 的 typed roots 上界分别为27+3N≤3099、1+3N≤3073，各仍≤4096。
每遍原上限不变：65536节点、262144边、深度4096、identity编码输入32MiB；两遍≤64MiB。
原终态、规范化字/内存、每个API attempted/started/returned/elapsed 和失败phase均保存。
每次API前后以及每行都有同一 proof deadline检查；没有增加时间。
同一次非抢占API仍可能越过deadline，其返回后必须失败；外层原H仍负责进程终态与完整流。
本片没有新增Solver.check、parser、模型、解码、Native、编译、H或网络动作。
原1MiB/query、主证明60秒、4负例40秒、post-stdout160秒、H180秒/512MiB/CPU100不变。
完整输出仍25件；单metadata2MiB、最终32MiB/64文件、Book256MiB等原界保持。
费用更小不等于实际必能在60秒求完原 scalar ITE；unknown/超限仍真实失败并保留原件。

## 8. 保存记录的含义

新 observable_reduction记录必须写明依赖本次coverage及原 merge，没有 guard双射或互斥要求。
原R4 identity helper的 profile名称包含 pairing，但字节原样复用；它只做有界typed DAG身份，不做任何配对。
R5 source-only状态为 execution_performed=false、actual_passes=0，资格仍原16项，不扩大或替代原claim。
原R1字节上限、R2内部if名、R3timeout、R4guard对应失败全部作为历史事实保留。
任何R5实际H和F8下游准入只能由Root在完整本次结果后另行决定。
