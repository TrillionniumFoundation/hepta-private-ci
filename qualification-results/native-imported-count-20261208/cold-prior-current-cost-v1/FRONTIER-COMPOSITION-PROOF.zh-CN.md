# 当前 cut 与保护时钟的最小组合优化

## 实际瓶颈

唯一 v5b 正链在 116.282 秒失败于恢复 preview 的 Dataset postcheck。原 scope 33.079240302 秒，超过未改动的 30 秒 Replay 预算；尚无第二更新 worker。完整 Dataset 初始准入 6.956138453 秒，8 次 Dataset 当前性检查共 11.597065327 秒。7 次 Artifact CURRENT 磁盘读取仅 0.312506803 秒，4 次真实 owner 复验 0.000050989 秒；同一 Artifact 包装内的 14 次 Memory 检查达到 10.981599045 秒。prior、callback 与这些分量有包含关系，不能相加当独立成本。

旧 live Replay 时间闭包依次执行：实际外部 cut 读取与绑定、第一次 authority.check_current、完整 authority.current_unix_milliseconds。最后这个方法自身仍执行 check_current → 真实保护时钟 → check_current；因此首个 authority check 与下一个之间没有读取学习正文、await、子进程输入、更新或其他业务使用。

## 修改的精确范围

源码阶段 f120f40 只把原 require_current 拆成私有 require_current_frontier 加原 authority.check_current。所有普通 require_current 调用保持原行为。仅 live Replay 时间闭包使用 require_current_frontier，然后紧接原完整 current_unix_milliseconds；后续 Replay 原始授权检查不变。

每次调用仍读取真实外部 frontier。failed 标记、外部读取失败或不相等时的永久关闭、实际 owner/root/scope binding 和 Current anchor 检查全部保留。原保护时钟、真实注册表、lease 字节、版本、撤销检查、时间期限、SQLite writer exclusion 与 CurrentCut mutex 不变。没有缓存 grant、frontier 或先前读取结果，也没有把时间戳变成权限。

原代码只在外部 frontier 不确定/变化时写 sticky failed；本次没有把其他 authority 错误改成永久失败，也没有移除已有 sticky 路径。新的私有 frontier 函数自身不能产生可使用的权限，唯一新调用者立即组合完整真实 authority 时间门。

## 能证明和不能声称的等价性

任一进入业务使用的结果，仍必须通过相同的实际 cut 条件、真实 lease 的前后当前性条件、真实保护时钟与 Replay 条件。持续撤销、过期、Pending、错误 owner、旧 scope 和外部 cut 变化都不能通过这次合并获得使用权。

这不是逐故障轨迹或完整执行时间的等价：原先多出来的第一次 authority 观测若恰好发生瞬态读取失败，而后两次本会成功，新程序不再采样那次冗余失败。保留的是明确使用边界上的当前授权检查；没有承诺观测所有瞬时状态，也不声称成本不变。

独立审阅逐项核对了上述实现和锁作用域。实际性能与拒绝行为须由后续原生门禁报告；本文件不是 PASS 回执。实际 worker 25 秒、Replay 30 秒、ModelUpdate 60 秒不变。新增 Artifact 读后时效复验保持独立，不得为了过性能门删除它。
