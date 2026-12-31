# 文件写入记账修正

历史源 e1fbc367612f482e523a14700233b220297927b2 保留。根节点完整静审后发现两个记账问题：旧 parameter_files_written 在 open 前增加，把失败尝试混作成功完成；旧 parameter_adoptions=2 的名字会把输出文件误表述成运行时采用。

本增量仅修复这些问题，不修改目标、原小域、单调二分、18+2 次 solve 上限、rate/Fano 误差门或原 R11 核。

- 写入前先建立逐文件记录，单独累计 parameter_write_attempts。
- 分别记录 opened、bytes_written、flush_completed、fsync_completed、readback_completed；只有成功 fsync 并读回字节相等才设置 verified_complete 并增加 parameter_write_completions。
- 完成是已经发生的事实；随后超时或日志失败时保留完成计数和 completed_but_later_rejected 状态，不倒写为未完成。
- 出错时保存部分内容/长度/摘要、异常及失败事件错误；函数失败前记录已挂入外层结果。
- 采用副本改名 QUALIFIED；qualified_copies_written 从实际已完成前缀累计。runtime_adopted 始终为 false，没有任何运行网络采用动作。
- 最终 accepted=false 时全部文件 eligible_for_use=false，文件名与先前单项通过不能替代最终准入。

当前为源修订，0 科学执行、0 ODE、0 参数字段写入。旧 AST 请求若仍处 UNKNOWN，仅沿原身份恢复；其结果不能冒充修订源的语法检查。最终资格入口和独立资源包装另行冻结审阅。
