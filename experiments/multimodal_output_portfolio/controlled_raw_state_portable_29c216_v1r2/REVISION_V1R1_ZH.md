# V1R1：绝对关闭截止时间修复

V1 的完整原件、MF9a4a1d11和正式HOLD不改变。peer仅确认B01：finally的一次性SIGALRM可能被局部BaseException捕获，之后继续新的source/readback/archive重阶段；P01为warmup文字超出实际留存范围。

## 唯一执行语义修复

math480、close60、overall540、CPU500/540、AS512MiB和原件/ZIP预算全不变。模型、反向、数据、48/48拆分、16×1/16更新、两FD、DP以及5537调用/11084帧全不变。

在math退出时固定一次：

    close_deadline = min(entry_start + 540, math_end + 60)

ClosingBudget.guard只将同一绝对deadline的剩余时间重臂，不重新给60秒。alarm先设置永久expired标志；在实际重函数执行中才抛出ClosingDeadlineExpired，glue中只置标志、由下次guard处理。stage在调用前与返回后都核期限。即使函数内部或stage边界捕获异常，expired也不清零。

状态只能由active变为expired，不能恢复。expired后的store close、typed readback、source-after、public result、PROCESS及archive全部记录skipped，不进入函数。源/输入hash、完整投影和ZIP操作没有遗留在deadline检查之外。

最小终止receipt使用已持有的pin和已保全返回，不重新读source/result或创建archive。若关闭期已耗尽，它必须passed=false；这项小失败报告仍受原entry+540的不可捕获退出timer约束，不获得新timeout。整体到期以os._exit(124)结束，不能被BaseException吞掉。若receipt自身或最终summary跨关闭期限，正常exit0被禁止；正式准入必须同时核normal成功和完整receipt，不能只信曾写出的passed字段。

这里不承诺操作系统不可中断I/O的纳秒级截止；外层正式public600仍保留。源码保证的是到期后不调度任何新的重关闭工作，成功路径只能在原关闭与总期限内结束；失败不借关闭异常重新执行数学或重打包。

## 原失败与新身份

原runtime完整原字、原MF/HANDOFF、peer HOLD在provenance/portable_v1。新执行key尾缀v1r1；数学PROFILE仍是原v1。ROOT_PLAN/ENTRY/MF必须使用新字节，不准把V1的旧source plan当本修复已准入。

THEORY只把warmup留存声明改为原动作路径、每次raw、warmup endpoint字节；没有新增计算或制造中间字节。

本修订只做静读、bytes/hash、AST/compile、源码封包。没有跑ClosingBudget fixture、数据、梯度、FD、DP、云任务或模型。根负责后续唯一实际启动。

