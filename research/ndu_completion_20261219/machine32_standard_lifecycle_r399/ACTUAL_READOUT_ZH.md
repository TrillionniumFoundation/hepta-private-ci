# Machine32：正常 Colab 生命周期的最新实际观察

原科学作业仍使用原 job、provision key 和提交记录；本次没有科学重放、cancel、release、reset 或修改原 ledger。

正常 manager reconcile 在原 endpoint 上返回 FIXED_RUNTIME_NOT_FOUND。该错误本身可能来自零匹配或非唯一匹配，故单独不能解释为运行停止。

随后正常 manage inventory 完整成功：原 H job 1a2d44c9f8b-5600-3a83，exit 0，双流 EOF 1737/0，output_complete/output_durable/terminal_publication_confirmed 均为真。账户返回的 assignments.status=available，runtimes=[]；单独的 consumption 观察 count=0、rate=0。这支持该次有效账户列表中没有原 endpoint，不提供原科学执行的结果或历史停止时刻。完整原件在对应 packet 中。

原 manager reconcile 的 H job 1a2d443e53b-5600-39a5 为 exit 2，完整原输出保留。既有 UNKNOWN、原 upload/readback OSError 及没有科学完成回执的事实均保留。后续资源恢复必须使用符合正常契约的独立操作，不能把账户空列表改写成一次成功 release，也不能覆盖旧 job 为科学成功。

已完整留存正常 manager、SDK typed list 与其依赖源码；空列表来自有效 typed 响应，不来自异常处理把失败改为空集合。SOURCE_ONLY 的旧范围检查没有被删除或放宽。
