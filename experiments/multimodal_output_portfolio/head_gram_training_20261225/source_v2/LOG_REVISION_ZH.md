# GT-LOG-1：保留原稿的最小运行边界修订

原候选 cbada849 已在 6b38fe7b 发表，原 science9413296f、executor88e4ca99 与107文件/75 Python AST静态收据完整保留，原版没有运行 QP、装配或训练。独审发现：solve_and_consume finally 结束请求日志后，实际头转换还调用同一个 Work 的378次float_parses tick；若此时期限到达，work_refused 找不到当前请求日志，从而被 RuntimeError 遮盖。这是保全接线缺陷，不是一次被删除的数值失败。

修补不改 Work、Gram、神经元、梯度、菜单、步数、alpha、费用或任何旧数值预算。QPLog 增加一个固定 role_events 的原Store。活动请求内写请求日志，其他时候写角色日志；两者都计原256MiB聚合cap和各自原64MiBcap。实际工作计数仍是同一个 Work，不在边界创建新 Work 或退款。

work_refused 在quota/物理写入前将完整序列化字节保留为不可变快照。正常写入成功时原Limited原样传播；quota或I/O本身失败时原字前缀及该尝试快照仍可恢复，错误明确是实际I/O/保全失败，不伪称未来尚未抛出的Limited已经发生。返回的metadata副本不能再修改内部快照。

请求关闭和角色关闭分别尝试；任何错误都记录原type/message，并使最终close失败。运行器仍独立写FAILURE、QP_FINAL_COUNTERS、PROCESS、FILE_MANIFEST和外层archive。科学RESULT在finalization之前，不能单独作为总体成功。正常外层及下一角色准入需实际最终role-close成功、计数一致、无close_errors。

新增纯资格固定10项：请求外deadline、请求关闭后deadline、请求内deadline、请求外算术cap、双通道共同聚合cap、request close失败、role close失败、两者同时失败、角色日志17字节部分写入、不可变拒绝快照。每项原RETURN_BEFORE_ASSERT先落盘，再断言；0 QP、0模型、0旧输入、0exp/log。声明注入的计数/配额只服务这些故障夹具，不假称进行了真实F64解析或优化。原32训练与新2/4行装配必须在该新源资格完整成功后才允许首次运行。

当前修订仍source-only。纯I/O资格、装配、训练均需实际发表与父任务授权后顺序开始；它们是三次明确角色尝试，不是失败后的隐式重试。独立v2目录不覆盖v1任何文件。
