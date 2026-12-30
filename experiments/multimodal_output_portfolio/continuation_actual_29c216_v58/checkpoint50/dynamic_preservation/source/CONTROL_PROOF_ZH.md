# 两个期限门的有限不变量

设入口时间为 e，工作 end 为 W=e+14400，总 end 为 T=e+16200。原时间值均为 monotonic 同一时钟中的有限数。原同步调用与 Python 主线程 signal callback 是本命题的运行域。

## 一次关闭，不增加预算

初始状态为 WORK；第一次关闭发生在 t，发布不可分字段组 `(D,t,reason)`，其中 D=min(T,t+1800)。此后不再改这组字段。`begin_close` 的后续调用仅安装指向同一 D 的硬 handler。因此 D≤T，且第一次关闭后的时长≤1800。早失败 t<W 也没有获得到 T 为止的额外工作。

真实 signal 回调在开始异常展开前调用这个转换。合作式门也在抛错前调用同一转换。`work_expired` 只从 false 变 true，不会被普通 finally 回写成 false。不是多个独立 mutable deadline 在稍后“尽量同步”。

这里不要求任意线程竞争的 CAS；原代码仅主线程执行。若工作 signal 打断普通 `begin_close`，signal 在发布并 arm 后抛出异常，原被中断路径不会继续覆盖状态。close signal 本身直接 `os._exit(124)`。若未来引入多线程修改，必须另证同步条件，不能直接套用。

## 工作准入与保全准入

WORK 且 now<W 时，work/preservation 门都可继续。WORK 且 now≥W 时，两种合作门都先转换再抛 WorkExpired；这个首次异常令正在执行的路径展开。此后 now<D 时 preservation 允许，work 必须抛 WorkClosed；now≥D 时重装同一硬 end，并终止。

所以原反例“已经转换关闭但内层保存器仍用旧 W”被结构上消除。Store、native before_compute 和所有原 request ACK 读取的是同一个对象。

工作期限不是完成科学运算的承诺。原长 C 调用已经开始、Python signal 尚未交付或内核 I/O 尚未返回时，不能由 Python 单行代码证明硬实时抢占。实际硬终态仍受原 CPU/外部 normal 上限和平台行为约束。命题保证的是控制序列：一旦 preservation 状态建立，任何后续经过原注册请求门的科学入口不再被准许；正在执行的操作可被异常中断，其原字应按保全门保存。

## 慢请求的两次检查

原请求顺序为 `request capture → durable ACK → operation → return capture`。对 request，capture 开始时工作门检查一次；原完整保存/读回完成后、返回 ACK 前再检查一次。若保存跨越 W，第二次检查转换并拒绝 ACK，调用者不会进入 operation。durable request 仍占用原非退款名/字节；不能把“已保存请求”改称“操作已完成”。

对返回/失败/release 原件不运行新的 operation，允许在 now<D 时保存。类型判定精确对应已读 H2、Recorder 和 NativeClient request envelope；它不是任意 label 的通用安全过滤器，新增调用点需源审。

## 成功与失败不互相覆盖

原 `passed` 仍要求无 error、无 work_expired、无 preservation_errors、完整科学 result、完整 typed retention close、source-after、资源 close、native complete 和 archive。允许失败原件保存并不会使科学 success 变 true。新增关闭 marker 明示 full_readback_completed=false，不作为准入。

完整保全仍可能超出剩余 close 或存储帽。此时硬关闭保留已完成的文件和外部日志；不推导完整 archive/receipt 存在。目录 stat、最后可解析 JSON 和已完成 request 都不能单独升级为 capture、完整 source 或数学实际。

## 与有限诊断的关系

12 个虚拟时钟例覆盖本有限状态转换，包括 first-error、late-signal、总期限端点、慢请求跨期和三种原请求 ABI；保存 checker 以分段整数公式独立核完整事件。它们不是对所有调度、文件系统和科学函数的测试。真实故障注入仍单列，actual 全空。
