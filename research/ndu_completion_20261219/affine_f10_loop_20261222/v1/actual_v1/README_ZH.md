# 完整 f10 循环的实际条件验证

H `1a2a907df97-d253-1e7c0` 已 exit 0、完整/持久/终态确认及双 EOF。10/10 有限案例通过，10/10 Solver.check 真实返回，4 SAT、6 UNSAT；无 unknown。

完整固定 f10 共 428 字节，实际模型处理 65 个循环头、最多 64 次回边、3303 条机器指令、65 个 return 终态。Core 共195 processed blocks/323 operations。源、R2依赖、1080个编译器来源和六实际输入首末均相等。原三调用窗口的结果没有替代此次证明。

七个主义务涵盖前提非空、内存界、ABI恢复、完整终结、Core/机器可观察一致、循环不变量/无cutoff，以及精确 u64 bit_length。三个错误模型的精确输入反例分别为 `0000000000000001`、`0000000000000004`、`8000000000000000`；最后一个对应错误的63次展开上限。

23原件2,324,701 B均经Root全文SHA/清单/逐次query结果比对，ZIP原样保存。归档使用Root已有ZIP32 STORE构造器，并逐成员核偏移及原始SHA；没有另跑ZIP库、Native、编译器或神经模型。SAT模型printer文本明确只是诊断；精确scalar witness另存。

结论限定于固定Core/x86 Python模型、正确私有入口、代码不可变且与可写栈/result分离、有效独占存储等明确前提。f12完整caller、其余函数、全affine三缓冲区、硬件ISA和production仍需要独立闭合。
