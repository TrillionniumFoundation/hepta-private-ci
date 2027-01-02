# 原 prior reference R1 失败后的独立控制修订 R2
原 run 53287665678 / attempt1 的完整失败原件保持。根因是工作准备没有创建 stages 父目录，首个阶段在 OUT.mkdir 即失败；原 cleanup 对空 ControlGroup 只接受成功终态，终态观察与finally再次拒绝。旧record不证明原组已关闭，不能事后补造。

本修订在create-only工作准备中创建stages父目录。identity默认成功条件完全不变；仅stop_original显式cleanup_failed=True才可识别已经由原pidfd证明退出的失败终态。Id、Description、InvocationID、原ExecMainPID及held cgroup身份仍必须匹配，实际original group必须empty或removed。stop之后若仍是failed-retained，则完整终态字段必须与stop前相等；该事实仅证明cleanup，不满足资格成功。

run_service完整函数保持原字节，包括严格exit0、成功Result、group空以及最终闭合检查。失败仍抛出原异常，launch与collector原成功验收均不变。识别的失败结果限定exit-code/signal/core-dump以及有真实非零退出或信号终态的timeout/watchdog/oom-kill；未知状态、权限不可读、PID/invocation不符、held路径替换仍拒绝并保留unknown。

所有prototype、source、inputs、CONTROL_PLAN与数值案例、51参考/78原生计划、资源上限保持原字节。此次只发布reference R2独立workflow；REFERENCE_ACCEPTANCE仍false，native不准入。runtime schema与内部服务前缀仍为r1，以新run ID和新protocol SHA唯一绑定；r2的workflow、工作目录和operation key独立，不复用旧任务。控制源AST/字节比较不代表实际服务清理或科学执行资格。
