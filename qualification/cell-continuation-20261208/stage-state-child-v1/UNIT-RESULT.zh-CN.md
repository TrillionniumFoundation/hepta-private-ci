# 公开 Artifact ABI 的五项检查通过

在 TEST-ALLOCATION-v1 预先固定的十四个源码/协议文件上实际执行一次 unittest 进程，五项全部通过。完整原 stdout/stderr 保留于 TEST-RESULT-v1；完整测试子进程 CPU 1.470737 s、外层 CPU 0.001632478 s、wall 1.475335722 s。测试内部 1.340 s 不含完整进程启动成本。未调工具/模型、未分配新 heldout，科学 N=0。

真实旧 Artifact09 经迁移获得 9 完整 public sources 和 1 个窗口，续入既有后五条原观察成为 14 sources/2 windows；完整恢复得到与续入结果完全相同的 Artifact 和 SHA。三次 API 调用分别实际执行两、两、一次 checkpoint 重算，含验证 prior 的整数函数求值数为 104、152、80，不能仅计最终状态的 72、80、80。事实为5→6→6，候选映射24→24→24。

严格拒绝：缺失/更改原 prior、混用迁移 epoch、伪造旧 derived summary、私有多余请求字段、缺失来源/window、错误 SHA/非 canonical stdin、声明 runtime 不符、处理中实现身份改变。公开副本允许明确注册的十文件或旧七文件配置，额外 private_owner 文件和任意 caller entrypoint 拒绝。原七文件没有改写。

这些是同一 unittest 进程内的 ABI/状态调用检查。实际三冷进程、持久输入/输出和独立 PID 在下一阶段单独冻结与执行；不将本结果称为 native CURRENT/采用或工具任务新收益。
