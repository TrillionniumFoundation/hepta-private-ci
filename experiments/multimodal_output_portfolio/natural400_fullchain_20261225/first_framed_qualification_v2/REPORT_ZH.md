# 自然400整链首次分帧运行：数值完成，最终索引失败

实际 normal h 作业 1a2b12d55f3-d253-2d44b 退出码为1，没有触发外层超时。原件状态保留 FAILED。

原 PROCESS 明确记录 science_returned_passed=true、科学 error=null；完成39棵动态树、3棵静态树、19项中心差分、17个解析方向、1次完整反向传播和12480个批量物理步。9个无效树拒绝与8组分帧存储资格均已执行。科学结束前墙时210.454151秒，进程用户/系统CPU分别67.987508/5.585079秒；这些时间不等同于研究人员或agent的持续工作时长。

唯一 finalization_errors 为 recorder_finish 的 TypeError: Unsupported frame metadata type。Meter 的完成调用表以整数call id为键，而分帧元数据只允许字符串键；失败发生在数值工作和全返回读回之后。两个原始大归档已由原执行器完整核验所有SHA与CRC，外归档2,409,897,729字节，科学归档1,204,645,396字节。根本次读取原收据和小控制文件，没有独立重传这两个大归档。

接下来的具体修复是完成索引的字符串键编码、独立小型最终写入资格，以及对本次原结果的独立只读核验。原结果不改写，不能把 science_returned_passed 当成原整次运行成功，也不能把合成critic方向检查当成自然终端收益。完整KERNEL_RESULT、RESULT和1.199GB返回帧均保留在原目录及两层归档，其身份在原FILE_MANIFEST中。
