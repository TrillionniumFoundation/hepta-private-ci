# Warm v7 walk-error 修订 01
仅 source-only；首批 CORE_INDEX 011774390a174bd6eed0059e00ead4a4851a2212 保留，本修订不覆盖其 blob。
同行审阅发现 protected_snapshot 与 inventory 的 os.walk 未传 onerror。作者相邻静查 tree_identities 存在同类遗漏。
若额外普通目录被父目录枚举，但 scandir 因权限拒绝，默认 os.walk 会跳过它；所有已知 expected 文件在其它可读目录时，完整 files-set 相等不能发现该额外目录内文件。这是确定源码边界，不是声称 v6 或 v7 实际发生过该权限场景。
三个后继均仅新增局部 walk_error(exc): raise exc，并传给原 os.walk；三 hunks 合计 +12/-3。
warm_state 的 admit/after 原异常与 IO finally 接管；tree_identities 经原 admission/close_check 接管；inventory 经原 finish 捕获并保存 FINALIZATION_FAILED/非零。
原首错、文件读帽、目录/文件帽、所有文件 SHA/metadata 门、无目录链接门及 inventory 两次等值门不放宽。普通可读遍历的元素与处理次序不变。
静态反例域：
- 额外无权限目录：旧实现可静默漏过；新实现必须因原 PermissionError 拒绝。
- 已知文件所在目录无权限：仍拒绝；新实现提前报告原异常，不能冒称文件不存在。
- 目录 I/O 错误：新实现原错误传播，不能当作空目录。
- 全部目录可读：候选只是新增未触发的错误回调，不新增扫描或 payload 读取。
上述是源码推导，未创建目录、未运行候选/AST/H。新运行 40 项尚未执行，也不声称旧资格覆盖新 warm 准入。
最终 runtime 仅替换三个完整候选；其余首批四核逐字不改。最终 freeze/map 必须消费本修订三 SHA。
