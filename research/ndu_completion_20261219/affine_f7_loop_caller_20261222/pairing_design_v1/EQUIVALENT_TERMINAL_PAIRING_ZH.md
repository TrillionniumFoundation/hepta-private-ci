# F7 R3：用终态配对替代长合并链
状态：SOURCE ONLY；0 parser/simplify/SMT/Native/模型/新 H。原 V1/R2/R3 全部保持。
## 实际事实与范围
Root 报告 H 1a2a98a0be8-d253-1f8c4 actual 1、三终态标志、双 EOF 285/0。本代理完整读取三 metadata；没有重新查询 H。
六次 Solver.check 为 1 SAT、4 UNSAT、1 UNKNOWN(timeout)。原第六义务耗时 53.99403945892118 s；60 s 总门实际结束。
R3 的 enum 映射、DAG 序列化、逐根 AST 等价与 solver.assertions 门均已成功。coverage 为 399346 B、5886 nodes、depth15，实际 UNSAT。
第六 return/abort/caller-bytes 为 703677 B、15403 nodes、53064 edges、depth406。双方各 385 个终态；原 merge 分别生成顺序 If 值链和整 Array 链。
上述是结构事实与实际超时，不足以证明 Z3 内部超时仅由某一种结构造成。以下只给等价、更浅的表示，不预报性能 PASS。
## 原义务
每个终态为 (P_i,K_i,V_i,M_i)。默认结果字为 0、默认内存为同一初始字节 Array M。
原 merge 从前向后执行 V←If(P_i,V_i,V)、M'←If(P_i,M_i,M')，因此最后一个为真的路径优先。
A=Or{P_i:K_i=abort}；C=Or_i P_i。两模型得到 (C_R,A_R,V_R,M_R) 和 (C_M,A_M,V_M,M_M)。
原第六 violation：
D_old=(A_R!=A_M) OR ((NOT A_R) AND (V_R!=V_M)) OR (M_R!=M_M)。
地址、ABI、覆盖、cutoff/invariant 五项其余义务仍按原公式执行；不从旧 R3 的部分 UNSAT 回填本次结果。
## 固定执行器的互斥分区引理
这一引理限定 SOURCE_BINDINGS 中原字节的 LoopCallerTheory.reference 与 LoopCallerExecutor.run，不适用于任意外部 outcomes。
初始 pending 只有真路径。每个 branch/Jcc 将 P 划为 P AND c 与 P AND NOT c；两者互斥、并集仍为 P。
Core checked shift 和摘要 abort 也先输出 P AND bad，再在 P AND NOT bad 继续。原 f6 摘要 abort 常假，不影响该通用分流证明。
jump/回边只有一个后继；普通指令只改状态表达式。fork 克隆其余状态，不复制两个非互斥路径。终态/cutoff 从 pending 退出。
simplify 只删除解释域为空的常假路径。对有限工作队列归纳，所有返回终态路径两两互斥；不要求 coverage 已证。
该源码归纳给全部终态对的互斥证明，不用“385 行相同”或路径名称猜测。若后继改变分流代码，必须重新核该引理。
机器 call 的 abort/normal 分流和 frame projection 仍用原合同。所有 cutoff 保留在原 Q04/Q06，不可当作返回。
## 有限结构证书
只消费两固定执行器本次原返回对象；machine.outcomes 必须就是被消费列表，theory/machine 必须为精确原类，源身份按原入口首末核。
不重新构建 reference/machine，不重放 f6/旧叶查询。每个原行保留序号和 guard/value/memory 身份，完整处理，不能只选容易的行。
允许删除的只有经默认纯 simplify 得到字面 False 的路径，须记原行和理由。其他行全部要求 kind=return。
若有非假 abort 行，方法停止为 unsupported/incomplete，不能将它丢弃。全 return 在结构上令两个 A 都是 False。
guard 仅用默认无 solver 的 z3.simplify，加 And 交换、结合、幂等及 True/False 恒等式；禁止 ctx-solver-simplify、tactic、额外 Solver.check。
将 And 平铺后的 literal AST 排序去重，两边规范 guard 必须唯一、完整双射。用 AST .eq 核相同，SHA 只作身份记录。
逻辑等价但未被此规范化识别的 guard 将明确未决；不得自动改为更小域、忽略行或增加证明预算。
对每行 v=simplify(V_i)，定义 W(M,v) 为向 M 的固定地址 0..7 顺序写 little-endian Extract 的 8 次 Store。
要求 simplify(M_i).eq(simplify(W(M,v)))。因此既核返回字与已写字一致，也核没有其他可观察写入；不能只看 result_stores 计数。
默认 simplify 是当前 Core/x86 模型本已依赖的 Z3 语义保持组件；新报告须明列该信任边界，不称为另一个已求解引理。
## 严格等价定理
假设上述互斥引理、全部结构门成立。设 π 是 guard 双射，共同路径为 P_i，两个返回字为 r_i,m_i。
新 violation 定义 D_pair=OR_i(P_i AND (r_i!=m_i))。
无 P_i 成立时，双方原 merge 都留下 0 和 M，两个 abort 均假，因此 D_old=D_pair=False。
有 P_i 成立时，互斥给唯一 i，原列表优先顺序无关。两个结果字为 r_i,m_i，内存为 W(M,r_i),W(M,m_i)。
r_i=m_i 时函数性保证两内存相同；r_i!=m_i 时 D_old 的结果字项已为真。因此逐赋值 D_old iff D_pair。
该等价包括所有 u64 与初始 Array，且不依赖 coverage。故对原 ABI/address assumptions H，H AND D_old 与 H AND D_pair 等价。
这里只省去了已由固定 Store8 结构证明冗余的内存比较，没有假设 memory 相同或忽略 abort。
反例边界一：若两个 path 可重叠，双方列表顺序不同即可改变 priority merge，单凭 guard 双射不足。
反例边界二：若返回相同字但另改地址 8，省掉 W 门会漏检。正确方法必须在结构阶段拒绝。
## 查询与身份
原七主义务不删：前五构造逻辑原样；第六换成经上述证书等价的 D_pair；第七完整 invariant/cutoff/abort 原样。
仍实际执行原 7+4 次计划查询。D_pair 即使化成 False，也必须保存脚本、parse、Solver.check，得到真实 UNSAT；不能跳过 check。
保存脚本与实际 check 继续经 R3 的同 context parse、逐根 .eq、solver.assertions .eq。一切 kind/1MiB 门保持。
新增转换记录须保存原 D_old 的有界 DAG 身份、全部行原/规范身份、双射和 W 门、D_pair 身份及实际费用。
R3 第六原 assertion 指纹为 394a7e6e17840dcc09eb09ebbf701108d9a311d1f2c95a8c6b5a12d92385488e；按原 descriptor 规则可核原目标未改。
原目标与经证明等价的 formula 须分栏。serializer 的 original_assertion_sha256 仍只指本次实际交给它的 ordered AST，不能冒充转换前身份。
R3 原 703677 B 查询仍为 timeout/UNKNOWN。新公式未运行，也没有 f7/F8/full-affine 完成结论。
## 费用及停止
具体限额见 COST_PLAN。两模型仍只构建一次，不新增 AD/数值输入/Native 或 SMT 义务。
每模型辅助表≤512 行（原实际385），超限为未完成，不截断。最多4096次默认 simplify，每次前后 checkpoint。
最多两遍有界 DAG 身份：各≤65536 nodes、262144 edges、4096 roots、32MiB descriptor；Store/Extract 各≤8192。
最多512对值比较、512个 path∧difference、1个全局 Or。没有 n×m 个结果对比较或每行一个 Solver.check。
保持 query≤1MiB、主 proof60s、负例40s、最终 IO/post-stdout160s、H180s/512MiB/CPU100及原输出上限。
Z3 simplify 的内部执行时长不能由输入节点数独立保证；全部仍计入原60s及硬外层H，不能另设不计费阶段。
先计尝试再调用，finally留耗时。任何结构不支持、超限、时间门、parser失败、SAT/UNKNOWN都保留首错与 partial 状态并停止。
不保证第六或未运行的第七项能在原时间内完成；本方案不增加 cap、不缩域、不吞 UNKNOWN。
## 最小源码范围与未证部分
下一片新增薄 pairing/纯身份 helper；reference/machine/decode/binding/summary 原字节保持。
proof 只接第六项转换与记录；receipt 核转换完整和新源身份；入口只增 helper pin、明确 revision/key，复用原 owner。
不将原引用循环/位算术证明改成量化样本证明；不改变 f7 实际 flat image/compiler。
immutable text、与可写区分离、loader、硬件 ISA、whole-affine、公共 lowering_refinement/production 门仍未闭合。
F8 后续须显式更新新 F7 来源与实际结果；F8 R3 目前仅绑定失败的 F7 R3，空 transport 不可执行。
