# 为什么 Calc 已恢复而 Undo 回调仍为 false

本次使用构建标识 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`，按同一提交的上游源码检查了事件路径。正式记录中的 12 个失败回调与 12 次内容恢复可以同时成立。普通单视图撤销分支执行撤销后，没有在该路径中把分派请求标为完成，也没有返回一个成功值。该静态解释与观察一致。未向 LibreOffice 进程插入逐指令追踪，也未更改其代码。

1. [Calc 命令映射](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sc/sdi/tabvwsh.sdi#L264-L265) 将撤销和重做都交给 ExecuteUndo。其[普通执行路径](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sc/source/ui/view/tabvwshb.cxx#L746-L847) 默认撤销一次，调用 UndoWithContext，随后刷新绑定状态。在本次单视图情形下，没有对 SfxRequest 调用 Done 或设置正常结果。不同视图间发生冲突时的特殊返回值不能当作正常撤销成功的证据。
2. [请求初始状态](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sfx2/source/control/request.cxx#L66-L86) 为未完成。[调用分派器](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sfx2/source/control/dispatch.cxx#L257-L286) 执行命令函数后读取 IsDone，没有无条件标记成功。
3. [UNO 的分派成功条件](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sfx2/source/control/unoctitm.cxx#L713-L741) 在无变换参数的绑定路径上要求请求完成或存在返回项。有变换参数的路径同样检查执行后返回项。[分派结果封装](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sfx2/source/control/unoctitm.cxx#L775-L793) 根据这一布尔量产生成功或失败事件。
4. [LibreOfficeKit 回调](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/desktop/source/lib/init.cxx#L5145-L5166) 只将结果状态映射到 success 字段，没有读取已保存工作簿。另一个对照是 [GoToCell 的命令绑定](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sc/sdi/scalc.sdi#L2726-L2727)，其[实现会返回地址](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/sc/source/ui/view/tabvwsh3.cxx#L662-L681)。同一驱动器可以正常收到该命令的 true。

因此，实验把 Undo 回调当成一条需要记录的信号。回调为 false 时检查实际格值并将恢复版另存到新的临时路径，不自动再次撤销。只有原格值恢复、另存、另一进程实际重开，以及独立读取数值和公式均相符，才允许发布恢复后的回执。回调契约本身没有因此改变，仍保留 0/12 的成功标识记录。没有证据可以对其他命令、版本、多人协作或多视图行为作相同推断。
