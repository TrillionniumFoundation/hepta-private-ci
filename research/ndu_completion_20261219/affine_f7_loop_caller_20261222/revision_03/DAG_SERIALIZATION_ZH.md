# F7 查询共享 DAG：R3 固定声明 kind 映射
状态：SOURCE ONLY；0 次 parser、0 次 Solver.check、0 次资格/Native/模型执行。
本修订消费同一实际 image、完整原 Core、原六输入与原33件叶子证据；不改任何模型转移、输入域、循环界、cutoff、不变式或七个义务。
## 1. 实际原因与保存边界
V1 H 1a2a95254d7-d253-1f31f 实际 exit1；Root确认完整、持久、终态和双EOF。
N01通过，N02在 all_inputs_reach_a_terminal_model_outcome 的序列化字节门停止。
此前只有四次真实 check：新完整f6 jam UNSAT、非空 SAT、memory UNSAT、ABI UNSAT。
覆盖义务未开始check；后两义务、其余14项case未运行。没有得到F7反例或完整通过结论。
V1 RESULT 2089B/732a311c6e3fa2043916f12df65def3874a243493ac9e7d76598c779eb8ecc33；
F7_PROOF 18766B/e42e9a2fe919da7c6a49f8783cd5b8f1bfbe4212d06cd22646f906b28901393f；
OUTPUT_MANIFEST 1902B/8dd409d503832263a328d1c34571eab8b18f46d665b449450801a7a68d5d0140。
原源、失败和25件F8 v1均不改。这里没有运行旧key或本修订。
R2 H 1a2a973f058-d253-1f6b0 实际exit1，首错为 f7 DAG unsupported operator:if。
错误发生在 f6_core_formula inventory，22 nodes/35 edges；parser/check均0，原三件输出保持。
R3只把声明内部display name改为固定decl.kind到SMT-LIB head的映射；不是新公式或简化。
## 2. 唯一表示变化
原 query_once 对完整 solver.sexpr() 打印；V2改为无重写的共享SMT-LIB表示。
断言仍按原顺序为 assumptions 列表后接原 violation；根数上界64。
对这些根按子节点有序、去重的拓扑遍历建立真实Z3 AST DAG。
只支持当前模型的无量词Bool、1..64位BV、Array(BV64,BV8)；未知算子/类型明确拒绝。
R3按固定Z3 4.15.4整数decl.kind选择原30种普通head与4种参数化head；ITE kind260打印ite，不使用内部名if。
整数值逐项来自已保存z3consts.py，8062B/SHA59737a55612e9bddb33f7ec4a27db9fbc880a92053fa8a88919fcc934e1f7573；完整表在OPERATOR_KINDS.json。
参数化extract/extend/const保持原参数/sort检查；display name仅用于原自由常量名称和错误诊断，不能决定操作语义。
保存每节点完整sort、声明kind、原子词或参数化head和有序子节点Merkle SHA。
有序根SHA是原断言的结构身份；不是Z3进程局部get_id，也不是求解结论。
共享非原子节点（入边计数加根出现次数大于1）各定义一次零参数 define-fun。
每个宏体只引用拓扑上已经定义的宏及原自由常量；非共享节点原样内联。
原自由常量按原名字、原sort声明，不增加自由变量，不加入等式约束或假设。
生成宏名固定前缀 __f7d；遇到任何原自由名字用此前缀即拒绝，不能遮蔽原名字。
同名不同原声明亦拒绝；原子及sort由固定Z3打印，参数化extract/extend逐参数保留。
不调用 simplify、tactic、ctx-solver-simplify、Optimize或任何隐藏求解器。
## 3. 表示等价引理
设原有限有向无环表达式图为G，根为有序向量(A0,...,Am)。
按拓扑顺序，设宏Dj为一个共享节点Nj原运算符作用于其原有序孩子的打印。
每个子宏已定义且名字新鲜。拓扑归纳给出展开Dj恰为Nj。
非共享内联节点同样按原参数、顺序、sort打印，因此每个assert展开为原Ai。
宏没有参数和递归，没有自由辅助常量；每个原变量赋值保持相同真值。
这里是宏展开恒等，不是仅equisatisfiable的额外变量编码，也没有证明新数学命题。
即使打印器某分支实现错误，下面运行时的完整AST round-trip门必须拒绝不相同结果。
## 4. 保存脚本与实际check的同一性
脚本由原声明、拓扑define-fun、有序assert和唯一末尾(check-sat)构成。
仅前面的声明/定义/断言交固定Z3.parse_smt2_string，以原context解析；parser本身没有check命令。
要求解析返回数量完全相同，且每个 reconstructed.eq(original) 都成立。
这是固定Z3的 Z3_is_eq_ast 结构相等，不是布尔表达式==后当真，也不是32位hash相等。
只有这一门成功才把完整脚本保存到原QueryFiles、再把这些parsed AST放入唯一Solver。
随后再次要求 solver.assertions() 按序逐个eq原根。失败不能开始check。
实际 Solver.check 的断言因此同时等于原模型与所保存脚本展开；timeout在序列化/parse之后按原总deadline剩余量设置。
保存原query SHA/长度、独立完整result、根结构SHA、parser返回/相等数和solver断言一致标记。
原main仍7次check、四负例仍4次check；成功预期仍5SAT+6UNSAT，总上界11。
新parser不是新solver obligation；不能把其次数计作SAT或UNSAT。
## 5. 为什么共享减少重复以及不能承诺的事项
若非原子节点入度>1则为宏，剩余每个非原子节点最多从一个位置展开。
全脚本的项访问次数因此至多 E+V+R；别名根额外展开已计入V。
各定义和根都用同一有界增量writer，不先产生可能膨胀的完整旧sexpr。
节点头/原子/引用长度有界，文本体积随DAG的V、E、R线性增长，不按展开树路径指数增长。
这不等于已证明当前实际七个脚本均小于1MiB；源码阶段没有构造/序列化它们。
实际新资格必须报告每项原DAG大小、宏数、实际脚本字节与完整round-trip。仍超限即失败，不能升帽或省义务。
## 6. 每查询新增有限工作
节点≤65536、边≤262144、每节点arity≤8192、根≤64、自由常量≤256。
显式DFS深度≤4096；这是实现遍历栈的观测上界，不冒称所有路径最大语法深度。
遍历pop≤2×65536+262144+64=393280；每次循环检查原theory deadline。
每项原子text≤256B、sort≤96B；结构摘要输入合≤32MiB，不写盘。
每次递增输出前连末尾check-sat一起核≤1048576B；不先生成第二MiB。
每次最多1次parser；parser前/后检查原deadline，记录开始、返回和耗时。
parser内部不提供强制中断；原60秒合作门和H180秒/512MiB外层边界不变。
单进程全部11次的新增上界为720896节点、2883584边、4326080遍历pop、
最多11次parser、352MiB累计摘要输入；不是这些上界内必能完成的承诺。
不新增源读取通道：helper进入原source freeze/source_identity与首末读。
原book256MiB、单query1MiB、每目录18MiB、总输出32MiB/64文件均不扩张。
成功仍25文件；增加的结构统计只进入既有query.result/F7_PROOF/RESULT。
## 7. 失败传播
传入的serialization状态先登记phase和实际计数；任何类型、拓扑、字节、parse或eq错误均保留在原义务行。
发生拒绝时started=false，不把序列化或parse冒充Solver.check。
序列化耗时由finally保存；parser失败亦保留实际调用/返回状态和耗时。
原first_error、partial query、cleanup、not_run、最后库存和stdout后deadline路径保持。
单次CPU/内存/H/时间和11个check预算不增；没有新owner、进程、安装、编译或Native任务。
## 8. 来源及后继
固定Z3 Python源已只读核 AstRef.eq/get_id/sexpr、FuncDeclRef及parse_smt2_string；
本实现调用既有公开parse/AST API，沿原binding/lib实际SHA身份门。
parser及Z3 AST语义仍属于原可信基础，绝不由此宣称硬件或公共lowering_refinement完成。
F8 v1硬绑F7 v1七源与freeze；不得只替换transport让它接受V2。
F8 R2已显式绑定F7 R2但同样被实际失败阻断；后继须另存修订绑定F7 R3来源/helper/receipt及真实证据，不得只换transport。
