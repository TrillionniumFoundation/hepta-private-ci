# 工作区 fixed-prime 诊断的独立静审

最终 wrapper 6,090 字节、SHA `704303cb36c11c7c022fd739ddf5639d2fbcd2636501df23306d6dccc10aed7c`，protocol SHA `970d5f267987debf521ead5e61fbb6424e1f1390ec48b168a7b05d9fd1d16b24`，静审通过。审核只有源码和协议元数据读取，没有执行 wrapper、科学模块、模型、矩阵运算或云调用。

## 原意见与针对性修复

初稿 wrapper 5,345 字节、SHA `b93b853ff05c4cf3358db1ca78984ceabe5fee249e3b45fc3b4a4d61ea60fad6` 在验证 SOURCE_FREEZE、protocol 和任务源码 SHA 之前就 import 任务模块。事后拒绝不能撤销模块顶层已发生的执行，弱于原 cloud loader 的先验 raw bytes 再执行顺序。该原意见保留，初稿绑定也由 SOURCE_FREEZE_INITIAL.json 保存。

最终版先由标准库核对 wrapper、实际 Python executable、protocol 和全部 q.sources 的完整字节 pin，然后才导入任务模块，逐件核对五个实际模块的 __file__。早期信号使用本地 Unresolved，导入后由原科学异常类替换；source 拒绝时的 terminal writer 完全依赖标准库。

## 原门、预算和结果保留

调用仍为原 cloud_modular_worker.experiment，经原 admit / recheck 绑定原 72 条捕获、父/当前 adapter、B 秩 2/2/4 与输入字节。prime 65521、504 列、固定消元/独立验证、逻辑预算和科学函数保持；只有 binding KEY 和协议执行环境另行版本化。原 cloud unknown 没有被重分类，本地环境没有被称为 HeptaRuntime 云资格。

CPU 40 秒、wall 55 秒合作预算接入原 Budget.check_time；CPU soft/hard 45/46 秒、AS 1 GiB、FSIZE 4 MiB、nofile 64、core 0、单核、nice 至少 15 在任务模块导入前施加。alarm 60 秒，拟用 GNU timeout 65 秒 TERM、2 秒 KILL grace。外层命令必须真实记录；已有更低 hard limit 等情况可能 fail closed。

Runtime.import_numeric、before origins、audit、原 experiment、RESULT、Runtime.finish 和 after 的顺序保留；只有 after.ending_passed 且无被拒网络/进程调用才沿用科学结果状态。后验环境失败时原 RESULT 仍已保存，可与外层失败共同审查。硬终止或设备失败不保证最终回执完整，部分证据须保留，不能由此自动重算。

本次没有重跑此前资格，也没有验证实际 NumPy 映像或数值输出。这些只能由独立运行的真实 before / after 和结果证明。修复后未见新的源码门、预算或结果保存阻断项。
