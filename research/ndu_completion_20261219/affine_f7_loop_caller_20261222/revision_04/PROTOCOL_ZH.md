# 同一实际 image 的完整 f7 条件化模型资格：revision_04
状态：SOURCE ONLY。此修订未执行 parser、simplify、Solver.check、资格、Native、编译器或模型。
原 V1 的 1 MiB 序列化拒绝、R2 的 if/ite 首错、R3 的真实 UNKNOWN(timeout) 均保留，不能称为完整 F7 通过。
Root 是唯一发布者和实际派发者；本包只在新的 revision_04 写入源码和元数据。
## 1. 范围和固定来源
固定 f7 [13576,16276)、原两个循环、全部分支/UD2/RET 与 f6 私有调用合同不变。
六件 binding/decode/reference/summary/machine/qualification_cases 与 R3 逐字相同；DAG serializer 也保持 R3 原字节。
固定 d3 compiler 的 1080 件/35976762 B、原六输入305440 B、原33叶子证据128365 B均完整首末读取。
九件继承源、原实际 Z3 4.15.4 binding/lib、Python及 selection 不变，不下载、安装或重新编译。
输入任意u64、原15地址/分离假设、完整原 image/Core不缩减；不使用先前部分UNSAT替代本次查询。
## 2. 原七义务与唯一等价表示
七主义务按原顺序：f6总jam、非空、memory、ABI、coverage、返回/abort/可观察字节、循环不变式/无cutoff/无abort。
第0项实际UNSAT后才建完整f7；前五项真实求解完成后才进行第5索引的配对变换。
第5项的原15假设与原goal先按R3算法求DAG身份，并核定为原R3实际保存的16个指纹。
精确结论是 H∧D_old ↔ H∧D_pair，不宣称原/新goal无条件AST相同。
原全部终态列表、两个默认值0/M、全部非false终态的return标签与完整Store8(Array,value)都受检查。
每个路径先仅default simplify与And的结合/交换/幂等规范化；只移除H中已有的同号字面量，反号可证H下false。
无新增SMT假设、无tactic/ctx-solver-simplify、无隐藏check、无额外parser。
完整守卫双射必须存在；AST相等的返回字可省掉相等项，但新goal即使恒false仍真实保存并Solver.check。
任一不支持结构、未匹配行、非false abort或memory不等即incomplete；不筛子集、不回落旧大式、不放宽帽。
PAIRING_LEMMA_ZH及PAIRING_SOURCE_BINDINGS给出固定fork/narrowing/merge的逐源归纳；unique guard本身不是互斥证明。
## 3. 实际查询与可回读来源
其余六主查询及四个固定SAT负对照完全保留；成功仍必须11次新check=5SAT+6UNSAT、0unknown。
实际新goal继续经过未改R3 DAG serializer；完整同context parse后的每根AST与实际solver.assertions均再核。
原goal/原H、全部raw行、规范化行、H字面量删除依据、配对与两个identity遍历均保存于terminal_pairing。
最终receipt独立复核完整双射、Store8状态、根身份顺序、实际API计数及第5query的变换/序列化身份。
这组receipt不凭字符串字段证明数学定理；其可信范围仍包括已固定并审阅的source partition lemma和Z3纯简化语义。
## 4. 工作、费用与不变预算
主proof仍60秒；四负例合计40秒；IO和stdout后总门160秒；H仍180秒/512MiB/CPU100。
每query仍1MiB、每目录40件/18MiB预留、三个metadata各2MiB、最终64件/32MiB；完整成功仍25件。
两个新helper无文件IO；额外两个有界DAG身份遍历仅访问现有AST，不建新机器或Core模型。
PAIRING_LIMITS逐项固定outcomes_each512、simplify4096、Store/Extract各8192、structural_eq34816及遍历/guard上限。
两个identity各最多65536节点/262144边/4096根/32MiB身份hash输入；所有时间计入原60秒，不另预留时间。
完整的旧模型/decoder/summary费用仍按原plan；额外8个索引字和2个Bool常量不增加自由变量。
原book256MiB、source_identity两次各5MiB、solver身份3×132MiB、bootstrap19059 B仍相同；显式读API上包694176371 B。
这些是失败停止帽，不保证配对必成功、记录必低于2MiB或求解必在60秒内；超帽必须如实失败。
## 5. 条件边界
固定reciprocal-fork、State.fork隔离、summary只收窄、cutoff/abort终止及同默认merge是路径互斥引理前提。
原代码区执行期不可变并与可写result/8192B组合栈分离，仍是caller/loader前提，未验证真实内存映射。
原私有ABI、内存有效/初始化/分离、无并发/异步故障、callee已绑定事实与Z3/ISA模型可信基础不升级。
whole-affine、hardware、公共lowering_refinement、production adoption全部false。
## 6. 失败、库存和唯一请求
原case16、25文件成功库存、完整首末身份、首错/cleanup分离、RESULT及MANIFEST后库存和stdout后截止均保留。
SOURCE_FREEZE件数是本次精确payload；每件新源不超过65536 B，入口仍拒绝超过32件或不匹配。
QUALIFICATION_REQUEST以-v4新key、原selection及最终freezeSHA绑定；尚无R4实际H或通过值。
旧R3 actual1/UNKNOWN保持原身份，不以新源码、静审或配对理论改写。
F8后继必须独立修订F7新helper/source_revision及完整实际receipt来源；在R4真实完整H0之前不得执行F8。
