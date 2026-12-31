# 自有合成子树的 kernel 生命周期提案 V1

本对象不属于8组mock资格，尚未获准执行。kernel_lifecycle_probe.py仅源码，未来须root独立冻结精确请求并准入。它不调用normal_trace_operator/hepta-compute/Colab Provider/auth/inventory/plan，不使用任何旧UNKNOWN身份。

## 最小新增对象

probe → 固定strace → 标准库Python toy → toy的一次fork子进程。toy子进程setsid，父子各设12秒SIGALRM安全寿命；父接收子自报PID/SID/PGID并向probe写一行固定JSON，然后两者只signal.pause。0SDK/第三方/认证/网络/科学。

固定strace：2370264 B / f47342683309e807bca57d6d89b82f94a9b39aa614e9c28c2b67cefbc35eee58。
固定/usr/bin/python3.14：7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
未来执行须同固定SDK Python指向该real binary；当前仅继承已观察身份，不新探测。

复用生产owned_children.py原字节：7137 B / 4cc13f1fb9c0681320f62eb35418b05a0f68a323e5f410389b99ea2aad0d91e7。probe先enable并确认无已有孩子，才唯一Popen strace。只用-f、--kill-on-exit、--trace=none、--signal=none、--interruptible=1、-o /dev/null；不采集文件trace，不attach/注入，不触碰外部PID。

## 判定不能依靠fallback

ready后仅对两个固定toy PID读/proc/stat，核toy父直属strace、toy子直属toy父、子SID=PGID=子PID。随后生产signal_child/pidfd只给拥有的strace发一次SIGKILL。

先被动观察≤2秒。只有原tracer及两toy全部wait4收到SIGKILL，reaped集合恰为三者，且signals_sent仍仅1，才exitkill_passively_observed=true。此阶段不向toy发送其他信号。

finally总调用owner.cleanup；未完整被动结束时仍TERM2秒/KILL8秒清理，但failed且fallback_cleanup_required=true。不能把fallback杀死子树当作EXITKILL通过。Popen无返回handle仍UNKNOWN，即使后见children为空也不能假称原启动和费用均闭合。探针另有PDEATHSIG保全，明确该额外条件不证明生产normal operator具有同一行为。

## 预算和成本

单CPU/nice≥15；父CPU5/8秒，继承子CPU5/7秒；AS256MiB/NOFILE48/core0。ready≤5秒且距body开始≤8秒；passive2秒；父20秒SIGALRM；finally cleanup≤10秒，收流1秒，final来源预算5秒且总body35秒前。正常外层须40秒最终界；普通I/O仍受OS，非不可阻塞保证。

stdout≤512 B，stderr≤4096 B，超限失败；stdio仅存字节/hash，toy自有PID元数据在私有receipt；结果≤65536 B、目录create-only。源/解释器/strace前后核验；probe自身SHA由未来冻结请求传入。

子树raw wait4逐项保留，不盲加为去重全树费用；父CPU/wall/RSS另列。外层真实费用待正常回执。没有任何正常计划或云资源分配，因此不能拿该对象恢复旧UNKNOWN。

即使未来通过，也仅证固定二进制/内核的一棵有限树；不证明任意daemon、恶意CLONE_UNTRACED、完整normal路由或所有生产闭包。该脚本在八组执行器中仅被hash，绝不自动执行。

