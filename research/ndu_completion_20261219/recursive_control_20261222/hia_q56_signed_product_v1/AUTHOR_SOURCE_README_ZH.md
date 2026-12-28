# Q56 HIA 整数叶：待审源码包

本包只冻结整数源、数学证明、原始只读契约与未执行参考。没有修改Rust父源、52/47/38、参数、安装、selector或Git普通引用。原BSDE404由Root完成，和本1737设计检查无继承关系；本参考仍0调用。

先读PROOF_ZH.md、ABI_AND_INTEGRATION.json，再读SOURCE_PROGRAM.json和EXACT_REFERENCE_BODY.js。高/低两个显式scalar export各返回一个u64；低词用32位安全拆分，所有checked乘/加/移位逐项有界，高词仅两处显式int.sub.wrap。源17+28=45个Core操作；此数不是机器指令、service费用或速度结果。

原c609仿射域与完整i128积/checked累加/outward Q32规则保留。本叶只提供一个完整乘积；区间排序、累加、源身份与同私有Episode账户继续由原调用链承担。没有把native两次scalar返回冒成单次tuple ABI。

当前语言/后端文档实际支持这些指令和ABI，但没有调用权威Core verifier，也没有新emit、机器证明、native执行或采用。现有受限Safe Core证明profile不覆盖该完整双出口主体，原资格不能借用。

403项已完成的检查只是作者文本/局部SSA/类型/effect/catalog接合。第一次作者静态检查器把bool字面类型误作type_group而报TypeError，原错误与仅检查器表达式修正保留；候选Core从未因此修改。这不是候选执行失败。

精确参考入口预定319乘积行＋42区间、1737记录检查，含原域拒绝与三种错误变体；EXECUTION_CELL未执行。Root全文审查后才能单次进入，保留RUN_STARTED和完整结果。未来native gate另冻结原输入、source/object/ELF、实际符号、状态和完整返回，不由本包自动授权。
