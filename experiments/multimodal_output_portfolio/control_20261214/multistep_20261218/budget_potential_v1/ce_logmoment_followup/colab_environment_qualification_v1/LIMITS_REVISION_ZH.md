# 限额单调收紧修订（尚未派发）

原 prepared v1 的源码 091c591a0ba5312f0c901619a55e53af586e36b5、请求 7792693494a8efb1235be50d5d0cb33ee998a6c3 完整保留。该 v1 没有 stage/plan/allocate/execute。

修订后的源码 6bbd83fd6db96a50ebfafdd043836b49782d670c，SHA256 87202044d809d715812799320e8fc0a7d2fc2e73d30ef239c41d043fb928be26。新请求 6328906c3016c09dc2312680c7bfe005205d0224，源创建 payload 与源字节完全相等，管理 request-id/各 key/CPU 路线/90秒 wall/各管理外限均未变化。

每类 child limit 的 target = min(请求上限, 继承的有限 soft, 继承的有限 hard)，soft/hard 都设为该 target。resource.RLIM_INFINITY 仅在求有限最小值时排除；0 等更低限制保留，不提高任何一项。父外层记录 dispatch 前实际继承值和 clamped target；preexec 再核实际继承值没有改变，然后应用。只有子进程回读与 target 相等才写 limits_applied_confirmed=true；更低的实际限制不会被当成原60 CPU秒/512MiB合同已满足。若极低限制导致 child 无法启动，保留完整 fatal/stdout/stderr/qualification，不自动重跑或抬高限制。

这个修订只涉及非科学 qualification 的限制设置与记录；零 CE 导入/零872案例/零模型/零安装仍成立。尚未静态 AST 或实际执行，root 可全文审阅源后冻结。
