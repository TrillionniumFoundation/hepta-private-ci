# NF4 作业之后的端点状态

正常 release 命令实际退出 2：`FIXED_RUNTIME_NOT_FOUND` 发生在 assignment 匹配处，早于 provider unassign。科学作业已成功结束和云进程组停止，不等于管理释放步骤成功。

第一次独立观察采用了系统 dispatcher 的解释器，因缺少 SDK 依赖退出 1；assignments 查询次数为 0。完整失败原件保留。核对官方 launcher 绑定后，第二次仅改用该绑定 SDK venv 与正常隔离参数，未安装包、改认证或修改资源管理状态。

第二次 H 实际退出 0，时间为 2026-12-21 17:23:09.545976–17:23:15.310061 UTC。恰好一次 assignments 查询中，原 endpoint 匹配数为 0，因此没有发送 kernel/session GET。准确结论是 **该次读取未找到原端点**；不能从中恢复释放历史，也不能把仍为 bound 的本地记录写成 closed。

两个版本都确认原 record/profile 与 17 个官方源文件前后不变。脚本没有请求 provider 变更、release、reconcile 或 journal 写入；正常 SDK 可能维护既有认证状态，这一点在原记录中明确保留。最初关于 `PYTHONNOUSERSITE=0` 的原因猜测已按 CPython 源码纠正：该值不会启用禁止 user site 的数字标志；真正差别是系统 dispatcher 与绑定 SDK venv 的依赖环境。

RESULTS.json 是去除账号、端点明文与工具能力字段后的原观察投影。科学小矩阵测试没有再次执行；本项也不宣称旧的其他云请求已解除未知状态。
