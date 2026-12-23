# 原 R3 控制错误的定点观察候选

此候选不是云端科学任务，也不改变账号/manager/dispatcher/认证/资源合同。只对原 provision 再作一次 read-only reconcile；不调用 create、bind、unassign 或 run，不安装、不读真实权重。
原 dispatcher 的 make_plan 原样校验账号、当前控制闭包、全部模块字节、解释器及参数；本源必须使用其固定 SDK Python 的原 -I -B -X pycache_prefix=/dev/null 条件运行。
差异仅在同一解释器中通过 runpy 调用原 account_launcher.py（它本来继续 runpy manager），并在两个已固定官方控制文件上观察 exception 事件。它不是未插桩 CLI 的重现，不改变原函数或异常处理。
只记录 filename/function/line/exception class；不记录异常消息、locals、headers、tokens、URL 或 SDK response。原 CLI stdout/stderr 独立私有保存，上限各1MiB。
事件最多256，日志失败锁存；诊断只写新 actual_v1 目录。结果明确 underlying_cli_exit，与 H 诊断进程退出区别。H supervisor90秒；无自动重试。实际原工具/双EOF另保存。
当前源码仅准备、AST；root审阅后才执行一次。目的仅辨别 BOOTSTRAP_OPERATION_FAILED 的具体源位置，不解除旧key状态、不扩大权限、不作为释放成功。
