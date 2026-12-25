# F7 终态配对设计：独立静态审阅

## 结论与范围

在原稿明示的固定执行器、完整 guard 双射、互斥、全 return 与 Store8 前提下，未发现确定数学阻断。原合并义务与配对义务逐赋值等价；没有活动路径时也成立。
这是一份设计及其固定依赖的审阅，不是新 helper 已通过准入、parser 或 SMT 的结论。R4 新增的“在原 H 下删除已假定 literal”尚不包含在本报告中，需另核其真实代码和条件化结论。
原 5 件设计文件共 13,718 B 已完整读取并末次逐字回读相等。另读或复用此前完整读取的 8 件固定执行依赖，身份列于 READ_IDENTITIES.json；未声称本轮对依赖做了末次重复读取。
本轮没有执行源码、import、AST、simplify、parser、Solver.check、H、Native、模型或 Git；没有改动任何原件。

## 绑定

设计根：/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/pairing_design_v1。
清单准确名称为 MANIFEST.json，824 B，SHA256 62c468e9707b914195903aded790c7cc1019138a1705c62f32f7e2cef57c90ef。
正文 EQUIVALENT_TERMINAL_PAIRING_ZH.md 为 7,874 B，SHA256 3d5a699a557eb580931dd49c3e30fab91937b8b449491f508a477b0eeda788fa。
依赖包含 R3 reference/machine/summary/proof/dag、固定 hia_safe_core.py、hia_safe_core_x64.py 及原 LeafExecutor。没有把其他解释器或任意外部 outcome 列表纳入引理。

## 固定执行器的互斥归纳

已核 LoopCallerTheory.reference 与 LoopCallerExecutor.run 的真实分流；初始只含一个真路径。
分支把当前 P 分成 P∧c 与 P∧¬c。checked shift、摘要 abort 分流同理，旧 f6 abort 虽恒假仍按完整结构处理。单后继 jump 和回边不会复制路径。
State.fork 复制 registers、flags、stack、stack_words 字典；共享的是不可变 SMT 表达式。父路径的条件表达式随后分别收窄，不存在两个未分割的 P 同时继续。
call layout、合法地址等额外谓词会收窄路径；非法内存可终止路径并留下 fault。收窄或删除路径保持互斥，但不能据此推 coverage。
终态和 cutoff 不再进入待执行队列；纯 simplify 删除字面 False 只删除空域。因此 pending 与已完成分支的互斥不变式足以归纳到全部返回终态。
该论证不来自 guard 名称唯一、双方各 385 行、旧 coverage UNSAT 或先前的有限样例。后继如果改变分流、fork 或路径收窄方式，不能自动继承本结论。
cutoff 和 fault 仍需保留在原独立义务中，不能被当作正常返回或由配对转换掩盖。

## 配对定理与默认情形

原 _Theory.merge 从前向后叠加 If，因此最后一个活动路径优先。互斥成立后，此优先顺序才不影响值。
结构门须消费两次固定构建的原列表，记录全部行；只允许删除纯 simplify 后的 False。任何非假 abort 都使此方法 unsupported/incomplete。
规范 guard 必须是原语义保持的规范化结果，按 AST .eq 建立完整双射。哈希只能标识，不能替代 AST 相等；独一性不能替代互斥。
每个返回行还须把整个可观察 Array 核成 W(M,v)：同一初始 M，在固定 0..7 写返回字的八个小端字节。仅 result_stores=8 不足证明没有额外写入。
无活动 guard 时，双方原合并保持共同默认字 0、共同初始 M，abort 都是假；D_old 与空活动项的 D_pair 同为 False。这不需要 coverage。
存在活动 guard 时，互斥和双射给唯一配对。返回字相同则 Store8 函数性给两内存相同；返回字不同已使旧 value 差与新配对项为真。
故在本稿全部结构门成立时，对所有输入及初始 Array 有 D_old↔D_pair，进而对原 H 有 H∧D_old↔H∧D_pair。
反例边界保持正确：重叠 guard 配不同顺序会改变 priority merge；相同返回字而修改地址 8 会破坏 Store8。两种情况都不能默认忽略。
原机器 guard 可能包含 layout 约束，故本稿条件定理不保证当前纯规范化必能找到双射。若后继借原 H 删除 literal，必须明确改为 H 条件下的等价，不宣称全域 guard 相同。

## 义务、身份与费用

原七主义务仍需重新执行本次固定公式；第六只在完整结构证书成功后替换，其他地址、ABI、coverage、cutoff/invariant 和 abort 门不变。
即使 D_pair 化为 False，也仍需保存、parse、核逐根 AST 与 solver.assertions，并执行真实 Solver.check。不能把结构转换当 UNSAT 回执。
转换前 D_old 的身份、全部原行与规范行、双射、Store8 门和转换后公式身份应分开；serializer 字段只能绑定本次实际输入公式。
COST_PLAN 明示主 60 s、负例 40 s、最终 IO 160 s、H 180 s/512 MiB、每 query 1 MiB，以及原 7+4 checks。未见借转换扩大预算的声明。
512 行/模型、合计 1,024 行、4,096 simplify、两遍有界 DAG 身份及 Store/Extract 上限是待实现的成本门，不是已经发生的计数。
纯 simplify 的内部耗时没有被节点数证明为有界；仍必须计入原实际 deadline，超限保留 partial 和首错，不 fallback。
未来实现需在调用前登记尝试、finally 记录实际耗时，并保证结构不支持、SAT、UNKNOWN、序列化和终态失败都不被写成成功。

## 原失败与未闭合范围

原 R3 H 1a2a98a0be8-d253-1f8c4 仍是 exit 1；作者保存投影为六次 check：1 SAT、4 UNSAT、1 UNKNOWN(timeout)。本审没有重新查询该 H。
第六 703,677 B、depth 406 与 53.99403945892118 s 的数据只解释已观察结构和失败，不能证明具体超时根因或保证新形式更快。
F7 新实现、F8 依赖准入、whole-affine、loader/immutable text、硬件与 lowering_refinement 都未由此设计闭合。
