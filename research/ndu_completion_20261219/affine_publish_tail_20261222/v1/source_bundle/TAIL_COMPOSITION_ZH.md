# 同一尾段的条件摘要、机器状态与九个目标

## 1. 新旧边界

本批沿 Batch A 的原 image [8160,8323) 和同 image f3 继续；原 binder、原 163 B 指令及既有所有源码均不改。
三个新 Python 是显式尾段模型、固定九目标和原 buffer R4 完整证据消费者；本次只有源码与保存字节操作。
没有执行 Python/import、AST、Z3/parser、Native、编译或模型；所有未来查询结果均未填。
retained 原件的 Git 完整读取只认证字节和查询结果记录，不能提供本次调用点的内存或 loader 事实。

## 2. 旧 f3 事实的准确来源

BUFFER_EVIDENCE_PLAN.json 固定原 revision_04/qualification_run_v1 的全部 39 文件，619419 B。
消费者逐文件整读/hash，核原完整清单、原 37 个 source identity、Z3 身份首末、10 个案例及全部 18 个查询和独立 result。
原 f3 的完整正常/abort/prefix/Array/ABI/cutoff 事实保持；不把旧 10 案例替代本次九目标。
新 subject 必须与原 proof 的完整 source/Core/image 及 f3 子区间/text SHA 全等。
原 H 的状态字段明确来自固定 ROOT_ACTUAL_REVIEW.json，并记录该正常 ref/path/blob/SHA；不是本次直接观测 H。
原 source 阶段读取的 buffer_memory V1 与实际 R4 的来源不混用：
实际 R4 memory 为 5397 B，SHA256 9354543082f34366cccfa140f99b1ffad6d8320ae0bc1d9b0d25148b4df69664；
相对原 V1 仅登记完整 byte_bounds，原 assumptions 的 20 条和各读写/剪枝语义不变。
本批已完整读取该 R4 源；固定20式在 TailModel.callee_assumptions 中逐式实例化。

## 3. 参数域与状态关系

本次 28 条调用者假设就是 Batch A 的有界非回绕、五区间分离和五个初始 frame word 关系。
初始 Array M 是任意字节内存；F、P、L、O、N、R、C、保存 RBP、返回 PC、观察地址均为自由 u64。
没有将实际某个 buffer 值、模型权重或有限地址样本代入全域命题。
独立 reference 是 Store8(Store8(M,P+24,1),R,256)，仅在私有 S 之外比较。
每一实际指令按严格模板解释；CALL 压入 C+8269，不能只写裸 flat offset 8269。
尾段本身无依赖算术 FLAGS 的指令，所以只声明其可观察寄存器/内存/控制流，不声明任意 FLAGS 值。
顺序无故障、映射权限和 immutable text 是保留的 caller/loader 前提；只给地址 SMT 约束不能证明实际页映射。

## 4. 摘要实例与私有内存投影

实际参数表从同一当前 Array 在 B+0/8/16/32 读取，不能直接把 expected 参数填成 actual。
序号1目标证明这些值和指针/continuation 正确；序号2目标证明原20条H和八个合法 byte index 全成立。
因此可应用原 f3 正常分支：workspace 存入 little-endian word，临时返回槽存0，正常回到同一 continuation。
invalid index 下不使用这个正常摘要；模型没有把原 abort 的已写前缀改成 rollback。
callee 可改变全部 caller-saved 寄存器，模型用独立自由字代表它们；callee-saved 只按原已证 ABI 合同保持。
callee 私有栈 [F-7480,F-3376) 的具体内容被投影掉，不假称其保持入口 Array。
序号3目标逐项覆盖实际五次调用后读取：临时结果、常量槽、外层 result 指针、保存 RBP、外层 return PC。
这五个8 B区间都与整个 callee-private 区间分离。故任意被省略的私有写都不能改变后续可观察计算。
对任何两个只在该私有区间不同的内存，按余下 load/store/leave/ret 逐条归纳，它们在私有 S 外的输出和返回寄存器相同。
此归纳与原 f3 的全域条件合同组成摘要合法性；不是以某次静态样本替代调用证明。

## 5. 固定九目标

|序号|目标|预期|
|---|---|---|
|0|28条调用者合同可满足|SAT|
|1|实际参数表/调用槽/真实续点及全部尾段word访问|UNSAT|
|2|原f3的20条合同和正常八字节域|UNSAT|
|3|完整五次调用后读取不碰callee-private|UNSAT|
|4|任意非私有地址的完整Array reference差异|UNSAT|
|5|256返回字、RDX/RSP/RBP/续点与callee-saved|UNSAT|
|6|只改completion offset为8的反例|SAT|
|7|只改completion word为0的反例|SAT|
|8|只改return value为255的反例|SAT|

三个负对照仍保留原28条H、正常callee域和全部尾段访问合法，区别只在所列人工语义突变。
它们不是实际 image 的运行，也不把 SAT 的打印文本称为完整 valuation。
目标4的自由观察地址将全Array不等化为存在反例地址；UNSAT 即所有非私有地址相等，不只比较两个位置。
九目标分别执行一次，计划4 SAT/5 UNSAT；任何 UNKNOWN、不符、来源拒绝或超限均使本片未完成。
不新增辅助 Solver.check，不借未执行的目标当作假设。摘要条件由同批目标2证明且总结果只在全部九目标闭合后成立。

## 6. 精确工作及读取上限

模型最多4次完整尾段，96条指令步骤、4次摘要；word load/store 各128，byte load/store 各1024。
按当前完整源码手计，含28条H的5次word读及独立reference的2次word写，总57 word loads/50 word stores，即456/400 byte操作。
这是源码计划，不是本次实际返回计数；实际入口将保存每次已经开始的计数、失败位置与完成的run数。
证据每遍39次、619419 B，前后两遍78次、1238838 B；逐件额外1 B哨兵预留后为1238916 B读取帽。
read_original 失败时保留 started 与先前 returned bytes；若其内部失败未返回计量，明确 unknown，不能填0。
其他编译器/源/solver读取沿旧有独立帽计，不能并入这78次而谎报总IO。
最终完整入口仍待封存；本批不是可派发资格包，也未增加旧proof的60s或H的180s上限。
