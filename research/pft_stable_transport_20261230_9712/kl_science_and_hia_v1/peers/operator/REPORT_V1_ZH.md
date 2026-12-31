# KL 独立数组审计器：operator 与资格入口静态复核

## 结论和范围

绑定 SOURCE_REVIEW_MANIFEST_V1.json（2744 B，SHA256 721460133a4e69c5a2ebb62e19291e361033d1fc266e98aa5ce9e85dae5e377d），未发现此范围内的剩余准入阻断。本结论是静态源码审阅，不是资格通过、数组审计通过或科学门通过。

完整阅读 operator_kl_audit.py、audit_runtime.py、test_new_audit.py、new_audit_test_helpers.py、audit_kl_new.py、协议和 request 模板；audit_contract.py 阅读请求准入、固定来源与 producer receipt 部分。cleanup 使用之前已完整阅读的同 SHA 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2，本次再次核身份。其余模块仅哈希不计全文阅读。producer→consumer 科学字段由另一 reviewer 独立核对。

本次没有 import 被审模块、执行资格或审计、打开科学 NPZ、运行模型/forward/求解器/旧 suite 或调用远端。

## 核实的接线

1. qualification 禁止 request 参数；actual 要求 request 与完整 SHA，child 再做 typed request_contract、source-freeze 绑定、7 输入 roster、固定 capsule/协议、旧归档拒绝，之后才读科学输入。PENDING 模板不能准入。
2. parent 在 dispatch 前后核完整 source roster 和逐文件身份；actual child 再核源/输入/request 前后。create-only 目录、单次 Popen、无重试。
3. preexec 设置单 affinity、nice≥15、AS512MiB、CPU60/65s、FSIZE2MiB、NOFILE64、CORE0。资格第一组和 actual 科学输入前均实测 observed_limits；设置失败不放宽门。
4. qualification 前四组的临时五字节文件 I/O 已在安装 guard 前退出 with 并清理。第五组真实 install_readonly_guard([], out, qualification=True) 之后才首次 ZIP；cp437 顶层显式预载，未开放整个标准库路径。其后 ZIP/NPY 为内存合成字节，只允许 CONTROLS.json 写出。
5. actual guard 在七份科学输入的首次 read_spec 前安装，只许已绑定读路径与两个输出名，拒绝 socket/进程。它约束可信串行 Python，不是恶意代码安全沙箱。
6. wait4 必须确认自有 PID；wall90s及最多5s cleanup，迟到终态不能当预算内成功。资格通过须 exit0、无超时、cleanup完成无错、完整成本可得及8/8；actual另核 private/public完成和源/输入未变。
7. 无handle/未知终态的完整CPU/RSS为null，已观察reaped量另存。完整wait4涵盖子进程启动/import/工作/退出；child self cost是子集，不重复相加。operator self仅main到receipt序列化前，不声称全解释器退出成本。
8. actual工件读取：private2MiB、public256KiB、日志各256KiB、dispatch64KiB，总上界小于3MiB；资格CONTROLS512KiB。漏件/超限/JSON错误/额外文件/source后读失败均使整次失败，exit0不足以通过。

## 控制和剩余实际证据

从源码计数，新八组计划30次具名helper：11次正常返回、19次预期拒绝。这不是已执行次数。只有一个新微型NPZ/3NPY；不重复旧核心资格。

仍需主线程唯一执行新资格；新科学完整归档收到后，另绑定真实request并唯一只读审计。源码审阅不证明候选成功，不把producer记录当独立重算全部模型权重；未知终态或失败保留原件，不自动重跑。

