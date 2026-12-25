# 复制窗口 B：同一模型的12个查询与保存回执

本批新增proof与receipt，A的绑定、模型、引理保持原字节；当前只有源码，不是新的实际通过。
source_identity沿原SafeCore模块、原6个leaf源和本4模块完整哈希；额外核Core的program/opcodes/runtime三个已在实际d3 build里的源。每遍现有源最多128个、完整读取总5MiB；原QueryFiles、bounded_read与solver_identity原字节复用。
完整305440 B六输入仍经原binder，实际完整d3/1080来源与原28例provenance不会由新fixture替代。正例始终读取同一个201 B窗口，不产生新的ELF或Native。
固定Z3身份沿既有4.15.4 binding/library；source与solver首末身份相等是通过条件。未调用原15个leaf SMT或旧call资格。
所有模型为64位指针/长度/寄存器和64→8位Array，0量词。40条前缀模板只构造一次，保留四abort、一个copy与一个待证不可达empty；实际步数/读写在partial report里保留。
正常完成的独立预期是6状态、40次局部指令分派、12个私有word读、5个私有word写。该计数来自40指令模板的全部分支，receipt据固定数检查；实际资格前不宣称已发生。
全域字节归纳只构造2个move_byte实例：一个正向单步，另一个未清DF反例。256是证明的正常运行步数，不是本资格执行了256次Native指令。
查询序号固定，保存的SMT-LIB来自同一个将要check的solver；逐项structural eq核solver.assertions与原H/goal相同。没有simplify tactic、隐藏check或额外solver。
每脚本最多1MiB；每次timeout是min(20秒,剩余总时间)，证明全程60秒。脚本序列化、结果保存与最终首末身份也在总截止内；UNKNOWN、超限或未完成直接保留partial并非零。
12脚本与12独立result合计24文件，仍使用原QueryFiles的40件/18MiB写门。每个SAT的model_printer_text只作诊断；manual_length_truncated仅描述手动16KiB截断，明确不是完整valuation。

| 序号 | 目标 | 预期 |
|---|---|---|
| 0 | H与有效长度非空 | SAT |
| 1 | 原六路径完整覆盖、容量/拒绝、frame、DF和寄存器 | UNSAT |
| 2 | 两选区不回绕且不相交 | UNSAT |
| 3 | P0与原内存相同 | UNSAT |
| 4 | 已写目标前缀不改将读的源字节 | UNSAT |
| 5 | 任意地址a上的Store归纳步与两指针/余数递推 | UNSAT |
| 6 | P256等于独立非模的完整区间参考 | UNSAT |
| 7 | 每一步原buffer范围与严格递减整数秩 | UNSAT |
| 8 | 缺CLD时DF=1的指针递推不相等 | SAT |
| 9 | 计数255漏最后一字节 | SAT |
| 10 | 源偏移32遗漏 | SAT |
| 11 | 删除分离前提、取d=s+1时源会被改 | SAT |

0–7使用原完整H；5只增加全Array归纳假设在a、s+k两个实际读取点的实例。归纳结论仍需A已写出的任意a、基步和有限步数学论证，不将两个点误当整个Array的直接样本。
第11项是明确的前提负对照，保留原其他非回绕条件，不能称原H内存在重叠反例。其余三项只改变待验证的公式，不改原机器字节/Core/正常目标。
receipt要求原12项名称/顺序/预期、全部started/returned与实际结果、脚本完整bytes/SHA、每个独立JSON等于原row、原精确assertion数、IO总量与源身份相接。query文件要完整回读，无隐式重新求解。
原image、入口活值/借用、真实内存映射、私有栈分离、immutable text仍是不同层次的前提；frame前缀5次写不可谎称全局内存没改，M定义为复制前完整内存。
正常内存结论不允许并发观察、fault或中断，也不证明原子发布。f0前序循环/全部call点及末尾完成字尚未组合。
即使未来12项全过，receipt仍显式whole_f0=false、whole_affine=false、hardware=false、public lowering未闭、production权限false。外层Root H0和完整EOF尚需未来真实闭合。
后继薄入口将复用原有限IO和single process合同；16项资格（12实际查询、保存回执、三个固定模板拒绝）及27最终文件是下一批源码，不在本批预填通过。
