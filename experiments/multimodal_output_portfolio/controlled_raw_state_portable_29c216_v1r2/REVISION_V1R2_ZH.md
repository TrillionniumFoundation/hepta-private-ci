# V1R2：同一绝对关闭截止及不可捕获退出

V1与V1R1全部原件、两份独立HOLD及其完整原文均保留。R1采用绝对deadline，但guard安装timer后到executing=True之间仍可丢失一次性闹钟；另根最终要求轻receipt也不得获得更晚的entry+540宽限，截止时不得经过ZipFile.__exit__/close等异常展开继续I/O。

本版完整源路径只保留一个关闭截止 D=min(entry_started+540, math_end+60)。ClosingBudget构造时安装一次SIGALRM，所有guard仅检查同一个D，不重置、不延长timer。handler及guard发现到期均直接os._exit(124)，不抛出可捕获异常。它因此不进入Python finally、ZipFile.__exit__、entry的fallback receipt或任何解释器finalizer。截止后的保全语义是此前已经fsync并全字核过的原前缀，以及外层normal非零终态；不承诺补写完整ZIP/receipt。

普通非截止错误仍可在同一D之前保存并尝试后续关闭；每次heavy阶段之前和返回后都guard。原PRIMARY_FAILURE写入也移入这个已启用硬截止的关闭阶段，避免错误报告I/O处于已消费的math闹钟之后。receipt编码、写入、fsync、全字读回与最后stdout也受D约束，均无额外时间。正常最终stdout flush后os._exit(0或1)，不留下未计时finalizer工作。准入必须同时核normal exit0、完整receipt和完整原件；任何中途passed字段不能单独准入。

R2在本次根追加要求前尚未生成MF、ENTRY或归档。此前未封runtime草稿17705字节/SHA f46f6190d14cc4994e2a500fb9ac0168ee811e052dbf22af0f9bbb1c7637383a原字另存provenance/pre_freeze_v1r2/runtime.guard_window_fixed.original.py，不能作为最终运行入口。原R1保全要求与P01措辞修正作为历史保留，不追认其B01关闭结论。

五个数学/原件模块 action_portfolio_solver.py、model.py、exact_oracle.py、experiment.py、records.py与V1/R1全字相同。protocol.py仅KEY改为v1r2；训练样本、两个115词臂、16步、两次固定FD、费用、5537调用/11084帧、480/60/540、CPU500/540、AS512MiB及全部输出门不变。bootstrap原字不变；source packager仅版本身份变化和原有生成文件。

本片只有源修订、字节/AST/compile-only及完整源码打包，没有timer fixture、候选函数、dataset、DP、梯度、量化、云端或模型执行。上限不是实测耗时；根独立审阅及实际owned Colab准入仍必须完成，首次科学由根统一启动。
