# 对原 CI/R3 只读报告的一处更正

原件保留：hepta-private-ci blob 6d383c5ba5ed2be573709c8127fdab82e4e4c3cd，11913 B，SHA256 f966144f99da7bfbc71417407d7e633d8e1c806f3c8d4bda0d4f32bfb7cd52c3。本更正不重写或覆盖该历史原件。

原报告在建议required改为!cancelled()后写道：“这样取消事件只能终止，不能得到成功资格。”这句话过度推断，作为当前结论应撤回。

正确边界是：若cancelled()为true，!cancelled()条件为false，该job没有执行新的成功验收；但GitHub required status check可能接受skipped/neutral，所以不能从不执行推出远端合并一定被拒绝。本次未观察取消后的新check终态，legacy main protection读取又返回403，无法用假设补齐该资格。原queued/pending本身也不是测试失败或通过。

官方依据：[受保护分支](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)、[状态检查](https://docs.github.com/en/pull-requests/reference/status-checks)。取消状态、执行结果、分支保护采用条件必须分别记录。

独立候选001只作为未发布源保存，状态HOLD_SOURCE_ONLY。新独立候选002基于原62cbdff构造，保留required原always及全部拒绝门；不通过把取消事件跳过required来减少等待。候选002同样没有运行资格或发布资格。本更正是静态解释修正，不是新的CI实验。
